from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import struct
import sys
from dataclasses import dataclass
from typing import Optional

import memscan as m

MEM_COMMIT_RESERVE = 0x3000
PAGE_EXEC_RW = 0x40
MAGIC = b"UCNT"
COIN_TMPL = [(0, 427), (4, 578), (76, 180), (84, 118), (88, 26), (92, 56), (96, 26), (100, 56), (104, 154),
             (108, 62), (112, 180), (116, 118), (124, 32), (132, 14), (188, 462), (260, 180), (264, 118),
             (280, 154), (284, 62), (288, 180), (292, 118), (496, 265), (524, 65535), (544, 49613), (620, 578)]
COIN_MIN_SCORE = 20
COIN_CNTR_OFF, COIN_VALUE_OFF, COIN_SPAN = 0xB4, 0x20A, 0x280
COIN_MAX = 99999
NIGHT_END_MS = 270_200

SIG_ENERGY = bytes.fromhex("8b870a020000f7d0894424" "18f20f104c241833c9eb34")
SIG_TIME = bytes.fromhex("2bb2d8000000" "8b8ad4000000" "89b2d4000000" "2bf1")
ORIG_ENERGY = SIG_ENERGY[:6]
ORIG_TIME = SIG_TIME[:6]
EXEC = (0x10, 0x20, 0x40, 0x80)


_ADDR_CACHE: dict[int, dict[str, int]] = {}


class TrainerError(Exception):
    pass


def _k():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.VirtualAllocEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD, wt.DWORD]
    k.VirtualAllocEx.restype = ctypes.c_void_p
    k.VirtualProtectEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t, wt.DWORD, ctypes.POINTER(wt.DWORD)]
    k.VirtualProtectEx.restype = wt.BOOL
    k.FlushInstructionCache.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_size_t]
    k.FlushInstructionCache.restype = wt.BOOL
    k.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
    k.GetExitCodeProcess.restype = wt.BOOL
    return k


K = _k() if sys.platform == "win32" else None


def _suspend(pid: int, on: bool) -> None:
    h = K.OpenProcess(0x800, False, pid)
    if h:
        (ctypes.windll.ntdll.NtSuspendProcess if on else ctypes.windll.ntdll.NtResumeProcess)(h)
        K.CloseHandle(h)


def _exec_regions(proc):
    addr, mbi = 0, m.MBI()
    while addr < 0x7FFFFFFF:
        if not m.K32.VirtualQueryEx(proc.handle, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
            break
        base, size = mbi.BaseAddress or 0, mbi.RegionSize
        if mbi.State == m.MEM_COMMIT and mbi.Protect in EXEC:
            yield base, size
        if base + size <= addr:
            break
        addr = base + size


@dataclass
class Site:
    name: str
    addr: int
    state: str
    cave: int = 0


class Trainer:
    def __init__(self):
        pid = m.find_pid(m.DEFAULT_PROCESS)
        if not pid:
            raise TrainerError("Ultimate Custom Night no está abierto.")
        self.pid = pid
        self.proc = m.Proc(pid)
        self._coin_obj = 0
        self._cave = 0
        self._addrs = _ADDR_CACHE.setdefault(pid, {})

    def close(self) -> None:
        self.proc.close()

    def alive(self) -> bool:
        code = wt.DWORD(0)
        return bool(K.GetExitCodeProcess(self.proc.handle, ctypes.byref(code))) and code.value == 259

    def _find_all(self, sig: bytes, orig_head: bytes) -> list[int]:
        found = []
        tail = sig[6:]
        for base, size in _exec_regions(self.proc):
            d = self.proc.read(base, size)
            if not d:
                continue
            i = d.find(tail)
            while i >= 0:
                if i >= 6:
                    found.append(base + i - 6)
                i = d.find(tail, i + 1)
        return found

    def sites(self) -> dict[str, Site]:
        out = {}
        for name, sig, orig in (("energy", SIG_ENERGY, ORIG_ENERGY), ("time", SIG_TIME, ORIG_TIME)):
            if name in self._addrs:
                a = self._addrs[name]
            else:
                cands = self._find_all(sig, orig)
                if len(cands) != 1:
                    raise TrainerError(f"No encuentro de forma única el punto '{name}' ({len(cands)} coincidencias). "
                                       "¿Otra versión del juego?")
                a = self._addrs[name] = cands[0]
            head = self.proc.read(a, 6)
            if head == orig:
                out[name] = Site(name, a, "original")
            elif head and head[0] == 0xE9:
                rel = struct.unpack("<i", head[1:5])[0]
                target = (a + 5 + rel) & 0xFFFFFFFF
                magic = self.proc.read(target - 4, 4)
                out[name] = Site(name, a, "patched" if magic == MAGIC else "foreign", target)
            else:
                out[name] = Site(name, a, "foreign")
        return out

    def _write_code(self, addr: int, data: bytes) -> None:
        old = wt.DWORD(0)
        if not K.VirtualProtectEx(self.proc.handle, ctypes.c_void_p(addr), len(data), PAGE_EXEC_RW, ctypes.byref(old)):
            raise TrainerError(f"VirtualProtectEx falló ({ctypes.get_last_error()}).")
        ok = self.proc.write(addr, data)
        tmp = wt.DWORD(0)
        K.VirtualProtectEx(self.proc.handle, ctypes.c_void_p(addr), len(data), old.value, ctypes.byref(tmp))
        K.FlushInstructionCache(self.proc.handle, ctypes.c_void_p(addr), len(data))
        if not ok:
            raise TrainerError("No pude escribir el parche.")

    def install(self) -> str:
        s = self.sites()
        if any(x.state == "foreign" for x in s.values()):
            bad = ", ".join(f"{x.name}@0x{x.addr:X}" for x in s.values() if x.state == "foreign")
            raise TrainerError(f"Otro programa ya parchea el juego en {bad} (¿Wand abierto?). Ciérralo y vuelve a intentarlo.")
        if all(x.state == "patched" for x in s.values()):
            self._cave = s["energy"].cave - 0x10
            return "Ya estaba instalado."
        cave = K.VirtualAllocEx(self.proc.handle, None, 0x1000, MEM_COMMIT_RESERVE, PAGE_EXEC_RW)
        if not cave:
            raise TrainerError("No pude reservar memoria en el juego.")
        e, t = s["energy"].addr, s["time"].addr
        fe, fs = cave + 0, cave + 4
        c1 = cave + 0x10
        c2 = cave + 0x60
        code1 = (bytes.fromhex("81bf840000000600" "0000")
                 + b"\x75\x16"
                 + b"\x83\x3d" + struct.pack("<I", fe) + b"\x00"
                 + b"\x74\x0d"
                 + b"\xb8\x10\x27\x00\x00"
                 + b"\xf7\xd0"
                 + b"\x89\x87\x0a\x02\x00\x00"
                 + b"\x8b\x87\x0a\x02\x00\x00")
        code1 += b"\xe9" + struct.pack("<i", (e + 6) - (c1 + len(code1) + 5))
        code2 = (b"\x83\x3d" + struct.pack("<I", fs) + b"\x00"
                 + b"\x74\x18"
                 + b"\xc7\x05" + struct.pack("<I", fs) + b"\x00\x00\x00\x00"
                 + b"\x89\xf1"
                 + b"\x81\xe9" + struct.pack("<I", NIGHT_END_MS)
                 + b"\x89\x8a\xd8\x00\x00\x00"
                 + b"\x2b\xb2\xd8\x00\x00\x00")
        code2 += b"\xe9" + struct.pack("<i", (t + 6) - (c2 + len(code2) + 5))
        blob = bytearray(0x100)
        blob[0:4] = b"\x00\x00\x00\x00"
        blob[4:8] = b"\x00\x00\x00\x00"
        blob[0x0c:0x10] = MAGIC
        blob[0x5c:0x60] = MAGIC
        blob[0x10:0x10 + len(code1)] = code1
        blob[0x60:0x60 + len(code2)] = code2
        if not self.proc.write(cave, bytes(blob)):
            raise TrainerError("No pude escribir mi código en el juego.")
        K.FlushInstructionCache(self.proc.handle, ctypes.c_void_p(cave), 0x100)
        _suspend(self.pid, True)
        try:
            self._write_code(e, b"\xe9" + struct.pack("<i", c1 - (e + 5)) + b"\x90")
            self._write_code(t, b"\xe9" + struct.pack("<i", c2 - (t + 5)) + b"\x90")
        finally:
            _suspend(self.pid, False)
        self._cave = cave
        return f"Instalado (cueva en 0x{cave:X})."

    def _cave_base(self) -> int:
        if self._cave and self.proc.read(self._cave + 0x0C, 4) == MAGIC:
            return self._cave
        s = self.sites()["energy"]
        if s.state != "patched":
            self._cave = 0
            raise TrainerError("El trainer no está instalado.")
        self._cave = s.cave - 0x10
        return self._cave

    def energy(self, on: bool) -> None:
        if not self.proc.write(self._cave_base(), struct.pack("<I", 1 if on else 0)):
            raise TrainerError("No pude escribir en el juego.")

    def energy_on(self) -> bool:
        d = self.proc.read(self._cave_base(), 4)
        return bool(d and struct.unpack("<I", d)[0])

    def skip_night(self) -> None:
        if not self.proc.write(self._cave_base() + 4, struct.pack("<I", 1)):
            raise TrainerError("No pude escribir en el juego.")

    def _coin_score(self, obj: int) -> int:
        d = self.proc.read(obj, COIN_SPAN)
        if not d or d[COIN_CNTR_OFF:COIN_CNTR_OFF + 4] != b"CNTR":
            return 0
        return sum(struct.unpack_from("<I", d, k)[0] == v for k, v in COIN_TMPL)

    def coin_object(self) -> int:
        if self._coin_obj and self._coin_score(self._coin_obj) >= COIN_MIN_SCORE:
            return self._coin_obj
        self._coin_obj = 0
        best: list[tuple[int, int]] = []
        for base, size in self.proc.regions():
            d = self.proc.read(base, size)
            if not d:
                continue
            i = d.find(b"CNTR")
            while i >= 0:
                o = i - COIN_CNTR_OFF
                if o >= 0 and o + COIN_SPAN <= len(d):
                    sc = sum(struct.unpack_from("<I", d, o + k)[0] == v for k, v in COIN_TMPL)
                    if sc >= COIN_MIN_SCORE:
                        best.append((sc, base + o))
                i = d.find(b"CNTR", i + 1)
        if not best:
            raise TrainerError("No encuentro el contador de Faz-Coins (¿estás dentro de una noche?).")
        best.sort(reverse=True)
        if len(best) > 1 and best[0][0] == best[1][0]:
            raise TrainerError("Hay más de un contador que encaja; no toco nada.")
        self._coin_obj = best[0][1]
        return self._coin_obj

    def coins(self) -> int:
        d = self.proc.read(self.coin_object() + COIN_VALUE_OFF, 4)
        if not d:
            raise TrainerError("No pude leer las monedas.")
        return (~struct.unpack("<I", d)[0]) & 0xFFFFFFFF

    def set_coins(self, n: int) -> None:
        n = max(0, min(COIN_MAX, int(n)))
        if not self.proc.write(self.coin_object() + COIN_VALUE_OFF, struct.pack("<I", (~n) & 0xFFFFFFFF)):
            raise TrainerError("No pude escribir las monedas.")

    def add_coins(self, n: int) -> int:
        new = self.coins() + n
        self.set_coins(new)
        return max(0, min(COIN_MAX, new))

    def uninstall(self) -> str:
        s = self.sites()
        if any(x.state == "foreign" for x in s.values()):
            raise TrainerError("Hay parches de otro programa; no los toco.")
        _suspend(self.pid, True)
        try:
            for name, orig in (("energy", ORIG_ENERGY), ("time", ORIG_TIME)):
                if s[name].state == "patched":
                    self._write_code(s[name].addr, orig)
        finally:
            _suspend(self.pid, False)
        self._cave = 0
        return "Parches quitados; el juego vuelve a su código original."


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "status"
    t = Trainer()
    try:
        if cmd == "status":
            for x in t.sites().values():
                print(f"{x.name}: {x.state} en 0x{x.addr:X}" + (f" (cueva 0x{x.cave:X})" if x.cave else ""))
        elif cmd == "install":
            print(t.install())
        elif cmd == "uninstall":
            print(t.uninstall())
        elif cmd == "energy":
            t.energy(argv[1] == "on")
            print("energía infinita:", "ACTIVA" if t.energy_on() else "apagada")
        elif cmd == "skip":
            t.skip_night()
            print("saltando noche...")
        elif cmd == "coins":
            if len(argv) > 2 and argv[1] == "add":
                print("monedas:", t.add_coins(int(argv[2])))
            elif len(argv) > 2 and argv[1] == "set":
                t.set_coins(int(argv[2]))
                print("monedas:", t.coins())
            else:
                print("monedas:", t.coins())
        else:
            print("Uso: python trainer.py status|install|uninstall|energy on|energy off|skip|coins [add N|set N]")
    except TrainerError as e:
        print("Error:", e)
        return 1
    finally:
        t.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
