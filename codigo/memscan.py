from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import struct
import sys
import threading
import time
from dataclasses import dataclass
from typing import Callable, Iterator, Optional

ALLOWED = {
    "ultimate custom night.exe",
    "pizzeria simulator.exe",
    "fnaf-world.exe",
}
DEFAULT_PROCESS = "Ultimate Custom Night.exe"

PROCESS_VM_OPERATION, PROCESS_VM_READ, PROCESS_VM_WRITE, PROCESS_QUERY_INFORMATION = 0x8, 0x10, 0x20, 0x400
MEM_COMMIT, PAGE_GUARD = 0x1000, 0x100
WRITABLE = {0x04, 0x08, 0x40, 0x80}

FORMATS = {"i32": ("<i", 4), "f32": ("<f", 4), "f64": ("<d", 8), "u8": ("<B", 1), "i16": ("<h", 2)}
CHUNK = 8 * 1024 * 1024
MAX_CANDIDATES = 3_000_000


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p), ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wt.DWORD), ("PartitionId", wt.WORD), ("RegionSize", ctypes.c_size_t),
                ("State", wt.DWORD), ("Protect", wt.DWORD), ("Type", wt.DWORD)]


def _kernel32():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.argtypes, k.OpenProcess.restype = [wt.DWORD, wt.BOOL, wt.DWORD], wt.HANDLE
    k.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                    ctypes.POINTER(ctypes.c_size_t)]
    k.ReadProcessMemory.restype = wt.BOOL
    k.WriteProcessMemory.argtypes = k.ReadProcessMemory.argtypes
    k.WriteProcessMemory.restype = wt.BOOL
    k.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(MBI), ctypes.c_size_t]
    k.VirtualQueryEx.restype = ctypes.c_size_t
    k.CloseHandle.argtypes, k.CloseHandle.restype = [wt.HANDLE], wt.BOOL
    k.CreateToolhelp32Snapshot.argtypes, k.CreateToolhelp32Snapshot.restype = [wt.DWORD, wt.DWORD], ctypes.c_void_p
    k.Process32FirstW.argtypes = k.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    return k


K32 = _kernel32() if sys.platform == "win32" else None


class _PE(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.c_void_p), ("th32ModuleID", wt.DWORD), ("cntThreads", wt.DWORD),
                ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", wt.LONG), ("dwFlags", wt.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


def find_pid(name: str) -> Optional[int]:
    if K32 is None:
        return None
    snapshot = K32.CreateToolhelp32Snapshot(0x2, 0)
    if not snapshot or snapshot == ctypes.c_void_p(-1).value:
        return None
    try:
        entry = _PE()
        entry.dwSize = ctypes.sizeof(entry)
        ok = K32.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            if entry.szExeFile.lower() == name.lower():
                return entry.th32ProcessID
            ok = K32.Process32NextW(snapshot, ctypes.byref(entry))
        return None
    finally:
        K32.CloseHandle(snapshot)


class Proc:
    def __init__(self, pid: int):
        access = PROCESS_VM_OPERATION | PROCESS_VM_READ | PROCESS_VM_WRITE | PROCESS_QUERY_INFORMATION
        self.handle = K32.OpenProcess(access, False, pid)
        if not self.handle:
            raise OSError(f"No se pudo abrir el proceso {pid} (código {ctypes.get_last_error()}).")
        self.pid = pid

    def close(self) -> None:
        if self.handle:
            K32.CloseHandle(self.handle)
            self.handle = None

    def read(self, addr: int, size: int) -> Optional[bytes]:
        buf = ctypes.create_string_buffer(size)
        got = ctypes.c_size_t(0)
        if not K32.ReadProcessMemory(self.handle, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)) or got.value != size:
            return None
        return buf.raw

    def write(self, addr: int, data: bytes) -> bool:
        wrote = ctypes.c_size_t(0)
        return bool(K32.WriteProcessMemory(self.handle, ctypes.c_void_p(addr), data, len(data), ctypes.byref(wrote))) \
            and wrote.value == len(data)

    def regions(self) -> Iterator[tuple[int, int]]:
        addr = 0
        mbi = MBI()
        while addr < 0x7FFFFFFFFFFF:
            if not K32.VirtualQueryEx(self.handle, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
                break
            base, size = mbi.BaseAddress or 0, mbi.RegionSize
            if mbi.State == MEM_COMMIT and mbi.Protect in WRITABLE and not mbi.Protect & PAGE_GUARD:
                yield base, size
            nxt = base + size
            if nxt <= addr:
                break
            addr = nxt


@dataclass
class Cand:
    addr: int
    kind: str
    value: float


def _pack(kind: str, value: float) -> bytes:
    fmt = FORMATS[kind][0]
    return struct.pack(fmt, int(value) if kind == "i32" else value)


def read_value(proc: Proc, addr: int, kind: str) -> Optional[float]:
    fmt, size = FORMATS[kind]
    data = proc.read(addr, size)
    return struct.unpack(fmt, data)[0] if data else None


def first_scan(proc: Proc, value: float, kinds=("i32", "f32", "f64"),
               progress: Optional[Callable[[int], None]] = None) -> list[Cand]:
    patterns = {}
    for kind in kinds:
        if kind == "i32" and int(value) != value:
            continue
        try:
            patterns[kind] = _pack(kind, value)
        except (struct.error, OverflowError):
            continue
    found: list[Cand] = []
    for base, size in proc.regions():
        off = 0
        while off < size:
            n = min(CHUNK, size - off)
            data = proc.read(base + off, min(n + 7, size - off))
            off += n
            if not data:
                continue
            for kind, pat in patterns.items():
                i = data.find(pat)
                while i != -1 and i < n:
                    if (base + off - n + i) % 4 == 0:
                        found.append(Cand(base + off - n + i, kind, float(value)))
                    i = data.find(pat, i + 1)
            if len(found) > MAX_CANDIDATES:
                return found
        if progress:
            progress(len(found))
    return found


def first_range(proc: Proc, lo: float, hi: float, kinds=("f32", "f64", "i32"),
                extra: tuple = ()) -> list[Cand]:
    import numpy as np
    dtypes = {"i32": "<i4", "f32": "<f4", "f64": "<f8"}
    ranges = [(lo, hi), *extra]
    found: list[Cand] = []
    for base, size in proc.regions():
        off = 0
        while off < size:
            n = min(CHUNK, size - off)
            data = proc.read(base + off, n)
            start = off
            off += n
            if not data:
                continue
            for kind in kinds:
                width = FORMATS[kind][1]
                usable = len(data) // width * width
                if not usable:
                    continue
                arr = np.frombuffer(data[:usable], dtype=dtypes[kind])
                with np.errstate(invalid="ignore"):
                    mask = np.zeros(arr.shape, dtype=bool)
                    for a, b in ranges:
                        mask |= (arr >= a) & (arr <= b)
                    idx = np.nonzero(mask)[0]
                for i in idx:
                    found.append(Cand(base + start + int(i) * width, kind, float(arr[i])))
            if len(found) > MAX_CANDIDATES:
                return found
    return found


def next_scan(proc: Proc, cands: list[Cand], mode: str, ref: Optional[float] = None,
              tol: float = 0.5, hi: Optional[float] = None) -> list[Cand]:
    keep: list[Cand] = []
    for c in cands:
        new = read_value(proc, c.addr, c.kind)
        if new is None or new != new:
            continue
        old = c.value
        if mode == "decreased":
            ok = new < old
        elif mode == "increased":
            ok = new > old
        elif mode == "changed":
            ok = new != old
        elif mode == "unchanged":
            ok = new == old
        elif mode == "between" and ref is not None and hi is not None:
            ok = ref <= new <= hi
        elif mode == "equals" and ref is not None:
            ok = abs(new - ref) <= (0 if c.kind == "i32" else tol)
        else:
            raise ValueError(f"Modo no válido: {mode}")
        if ok:
            keep.append(Cand(c.addr, c.kind, float(new)))
    return keep


def write_value(proc: Proc, c: Cand, value: float) -> bool:
    return proc.write(c.addr, _pack(c.kind, value))


class Freezer:

    def __init__(self, proc: Proc):
        self.proc = proc
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None

    def start(self, targets: list[tuple[Cand, float]]) -> None:
        self.stop()
        self._stop.clear()

        def run():
            while not self._stop.is_set():
                for c, v in targets:
                    write_value(self.proc, c, v)
                time.sleep(0.025)

        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1)
            self._thread = None

    @property
    def active(self) -> bool:
        return self._thread is not None and self._thread.is_alive()


HELP = """Comandos:
  first <valor>              busca ese valor (p. ej. first 100 con la energía al 100 %)
  first between <min> <max> [<min> <max> ...]  busca todo valor en esos rangos (varias escalas a la vez)
  next decreased|increased|changed|unchanged   filtra según cómo cambió desde la última vez
  next equals <valor>        filtra por un valor concreto (p. ej. next equals 87)
  next between <min> <max>   filtra por rango (p. ej. next between 850 870, útil si la energía baja sola)
  watch                      muestra en vivo cada segundo el valor de las direcciones (Ctrl+C para parar)
  list                       muestra las direcciones que quedan (hasta 30)
  set <n> <valor>            escribe un valor en la dirección nº n de la lista
  freeze <n> <valor>         mantiene ese valor sin parar (energía infinita)
  unfreeze                   deja de mantenerlo
  help | quit
"""


def repl(process_name: str = DEFAULT_PROCESS) -> int:
    if process_name.lower() not in ALLOWED:
        print("Este escáner solo se conecta a:", ", ".join(sorted(ALLOWED)))
        return 1
    pid = find_pid(process_name)
    if not pid:
        print(f"{process_name} no está abierto. Ábrelo, entra en una noche y vuelve a ejecutar esto.")
        return 1
    proc = Proc(pid)
    freezer = Freezer(proc)
    cands: list[Cand] = []
    print(f"Conectado a {process_name} (pid {pid}).\n{HELP}")
    try:
        while True:
            try:
                line = input("memscan> ").strip().split()
            except EOFError:
                break
            if not line:
                continue
            cmd, args = line[0].lower(), line[1:]
            try:
                if cmd in ("quit", "exit", "q"):
                    break
                elif cmd == "help":
                    print(HELP)
                elif cmd == "first" and len(args) >= 3 and args[0].lower() == "between":
                    t = time.time()
                    nums = [float(a) for a in args[1:]]
                    if len(nums) % 2:
                        raise ValueError("los rangos van en pares: mín máx mín máx ...")
                    pairs = list(zip(nums[::2], nums[1::2]))
                    cands = first_range(proc, *pairs[0], extra=tuple(pairs[1:]))
                    print(f"{len(cands)} direcciones ({time.time() - t:.1f} s).")
                elif cmd == "first" and args:
                    t = time.time()
                    cands = first_scan(proc, float(args[0]))
                    print(f"{len(cands)} direcciones ({time.time() - t:.1f} s).")
                elif cmd == "next" and args:
                    mode = args[0].lower()
                    ref = float(args[1]) if mode in ("equals", "between") and len(args) > 1 else None
                    hi = float(args[2]) if mode == "between" and len(args) > 2 else None
                    cands = next_scan(proc, cands, mode, ref, hi=hi)
                    print(f"{len(cands)} direcciones.")
                elif cmd == "list":
                    for i, c in enumerate(cands[:30]):
                        now = read_value(proc, c.addr, c.kind)
                        print(f"  {i}: 0x{c.addr:X}  {c.kind}  último filtro: {c.value:.3f}   ahora: {now if now is None else round(now, 3)}")
                    if len(cands) > 30:
                        print(f"  ... y {len(cands) - 30} más")
                elif cmd == "watch":
                    print("Mirando los valores en vivo (Ctrl+C para parar). Busca el que siga el % de la pantalla.")
                    try:
                        while True:
                            vals = [read_value(proc, c.addr, c.kind) for c in cands[:12]]
                            print("  ".join(f"{i}:{'?' if v is None else round(v, 2)}" for i, v in enumerate(vals)))
                            time.sleep(1)
                    except KeyboardInterrupt:
                        print()
                elif cmd == "set" and len(args) == 2:
                    ok = write_value(proc, cands[int(args[0])], float(args[1]))
                    print("Escrito." if ok else "No se pudo escribir.")
                elif cmd == "freeze" and len(args) == 2:
                    freezer.start([(cands[int(args[0])], float(args[1]))])
                    print("Fijado. Escribe 'unfreeze' para soltarlo.")
                elif cmd == "unfreeze":
                    freezer.stop()
                    print("Soltado.")
                else:
                    print("No entiendo. Escribe 'help'.")
            except (ValueError, IndexError) as e:
                print("Error:", e)
    finally:
        freezer.stop()
        proc.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(repl(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PROCESS))
