from __future__ import annotations

import ctypes
import struct
import time

import memscan as m

MEM = 0x3000
ROOM = 1 << 22
RW = 4
LONG = 20.0
MARK = b"FnafLnch"
SELF, NOTHING, END, NULL, TRUE, FALSE = b"\x17", b"\x0b", b"\x16", b"\x2a", b"\x27", b"\x28"


def q(a: int) -> bytes:
    return struct.pack("<Q", a)


def integer(v: int) -> bytes:
    return b"\x1d" + struct.pack("<i", v)


def byte(v: int) -> bytes:
    return b"\x24" + bytes([v])


def real(v: float) -> bytes:
    return b"\x1e" + struct.pack("<f", v)


def double(v: float) -> bytes:
    return b"\x37" + struct.pack("<d", v)


def boolean(v) -> bytes:
    return TRUE if v else FALSE


def obj(a: int) -> bytes:
    return b"\x20" + q(a) if a else NULL


def text(s: str) -> bytes:
    return b"\x34" + s.encode("utf-16le") + b"\0\0"


def soft(path: str) -> bytes:
    return b"\x67" + text(path)


def vector(x: float, y: float, z: float) -> bytes:
    return b"\x23" + struct.pack("<3d", x, y, z)


def rotator(pitch: float, yaw: float, roll: float) -> bytes:
    return b"\x22" + struct.pack("<3d", pitch, yaw, roll)


def transform(x: float, y: float, z: float, sx: float = 1, sy: float = 1, sz: float = 1) -> bytes:
    return b"\x2b" + struct.pack("<10d", 0, 0, 0, 1, x, y, z, sx, sy, sz)


class Gone(RuntimeError):
    pass


class Blueprint:
    def __init__(self, ue, handle_all: int):
        self.u, self.p, self.h = ue, ue.p, handle_all
        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k.VirtualAllocEx.restype = ctypes.c_void_p
        self.k.VirtualAllocEx.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32]
        self.nt = ctypes.WinDLL("ntdll")
        self.nt.NtSuspendProcess.argtypes = self.nt.NtResumeProcess.argtypes = [ctypes.c_void_p]
        self.room = self.used = 0
        self.token = int(time.time()) & 0x3FFFFFFF
        self.rescan()
        self.heal()

    def rescan(self) -> None:
        u = self.u
        self.fn, self.cl, self.live, self.idx, self.st = {}, {}, {}, {}, {}
        for i, o in u.objects():
            c, n = u.name(u.cls(o)), u.name(o)
            self.idx[o] = i
            if c == "Function":
                self.fn[(u.name(u.outer(o)), n)] = o
            elif c == "Class" or c.endswith("GeneratedClass"):
                self.cl[n] = o
            elif c == "ScriptStruct":
                self.st[n] = o
            elif not n.startswith("Default__"):
                self.live.setdefault(c, []).append(o)

    def alive(self, o: int) -> bool:
        return o in self.idx and self.u.obj(self.idx[o]) == o

    def prop(self, cls: int, name: str) -> int:
        u = self.u
        while cls:
            f = u.u64(cls + 0x50)
            while f:
                if u.fname_at(f + 0x20) == name:
                    return f
                f = u.u64(f + 0x18)
            cls = u.u64(cls + 0x40)
        raise KeyError(name)

    def at(self, o: int, name: str) -> int:
        return o + self.u.i32(self.prop(self.u.cls(o), name) + 0x44)

    def get(self, o: int, name: str) -> int:
        return self.u.u64(self.at(o, name))

    def call(self, cls: str, name: str, *args: bytes, on: int = 0) -> bytes:
        f = self.fn[(cls, name)]
        if not on:
            return b"\x68" + q(f) + b"".join(args) + END
        inner = b"\x1c" + q(f) + b"".join(args) + END
        return b"\x19" + obj(on) + struct.pack("<I", len(inner)) + q(0) + inner

    def on(self, target: bytes, cls: str, name: str, *args: bytes) -> bytes:
        inner = b"\x1c" + q(self.fn[(cls, name)]) + b"".join(args) + END
        return b"\x19" + target + struct.pack("<I", len(inner)) + q(0) + inner

    def struct(self, name: str, size: int, *fields: bytes) -> bytes:
        return b"\x2f" + q(self.st[name]) + struct.pack("<i", size) + b"".join(fields) + b"\x30"

    def spawn(self, cls: str, x: float, y: float, z: float) -> bytes:
        where = transform(x, y, z)
        born = self.call("GameplayStatics", "BeginDeferredActorSpawnFromClass", SELF, obj(self.cl[cls]), where, byte(1), NULL, byte(0))
        return self.call("GameplayStatics", "FinishSpawningActor", born, where, byte(0))

    def table(self) -> dict[int, int]:
        u, out = self.u, {}
        total, chunks = u.count(), u.u64(u.objs)
        for c in range((total + 65535) >> 16):
            n = min(65536, total - (c << 16))
            raw = self.p.read(u.u64(chunks + c * 8), n * 24) or b""
            out.update((struct.unpack_from("<Q", raw, i * 24)[0], (c << 16) + i) for i in range(len(raw) // 24))
        out.pop(0, None)
        return out

    def newborn(self, *classes: str) -> None:
        kinds, table = {self.cl[c]: self.live.setdefault(c, []) for c in classes if c in self.cl}, self.table()
        for o in table.keys() - self.idx.keys():
            self.idx[o] = table[o]
            known = kinds.get(self.u.cls(o))
            if known is not None and not self.u.name(o).startswith("Default__"):
                known.append(o)

    def create(self, cls: str, spots: list[tuple[float, float, float]]) -> list[int]:
        made = []
        for spot in spots:
            before = self.table()
            if not self.run(self.spawn(cls, *spot)):
                raise RuntimeError(f"no se pudo crear {cls}")
            new = {o: i for o, i in self.table().items() if o not in before and self.u.cls(o) == self.cl[cls]}
            if len(new) != 1:
                raise RuntimeError(f"creados {len(new)} de {cls}")
            self.idx.update(new)
            made += new
        return made

    def host(self):
        for c, objs in self.live.items():
            f = self.fn.get((c, "ReceiveTick"))
            if f and self.want(c):
                for o in objs:
                    if self.alive(o):
                        return o, f
        raise Gone("nadie a quien darle el guion")

    want = staticmethod(lambda c: "PlayerCharacter" in c or "PlayerController" in c)

    def heal(self) -> None:
        for (_cls, name), f in self.fn.items():
            if name != "ReceiveTick":
                continue
            for _ in range(8):
                now = self.p.read(f + 0x60, 16)
                note = self.p.read(struct.unpack_from("<Q", now)[0] - 32, 24) if now and any(now[:8]) else None
                if not note or note[:8] != MARK:
                    break
                self.p.write(f + 0x60, note[8:24])

    def slot(self, size: int) -> int:
        if not self.room:
            self.room = self.k.VirtualAllocEx(self.p.handle, None, ROOM, MEM, RW)
        if not self.room or size > ROOM // 4:
            raise MemoryError("sin sitio para el guion")
        if self.used + size > ROOM:
            self.used = 0
        spot = self.room + self.used
        self.used += (size + 31) & ~15
        return spot

    def run(self, *steps: bytes, wait: float = 1.5) -> bool:
        o, f = self.host()
        flag = self.prop(self.cl["Actor"], "InputPriority")
        spot = o + self.u.i32(flag + 0x44)
        old_flag = self.p.read(spot, 4)
        orig = self.p.read(f + 0x60, 16)
        data, num, _ = struct.unpack("<Qii", orig)
        stub = self.p.read(data, num)
        self.token += 1
        var = b"\x01" + q(flag)
        same = b"\x68" + q(self.fn[("KismetMathLibrary", "EqualEqual_IntInt")]) + var + integer(self.token) + END
        body = b"\x0f" + q(flag) + var + integer(0) + b"".join(steps) + b"\x0f" + q(flag) + var + integer(-self.token)
        skip = 5 + len(same) + len(body)
        code = b"\x07" + struct.pack("<I", skip) + same + body + stub
        spot_code = self.slot(len(code) + 32) + 32
        self.p.write(spot_code - 32, MARK + orig + bytes(8) + code)
        self.nt.NtSuspendProcess(self.h)
        try:
            if not (self.alive(o) and self.alive(f) and self.p.read(f + 0x60, 16) == orig):
                raise Gone("cambió la pantalla")
            self.p.write(spot, struct.pack("<i", self.token))
            self.p.write(f + 0x60, struct.pack("<Qii", spot_code, len(code), len(code)))
        finally:
            self.nt.NtResumeProcess(self.h)
        start, done = time.time(), False
        while not done:
            now = self.p.read(spot, 4)
            done = now == struct.pack("<i", -self.token)
            if time.time() - start > (LONG if now == bytes(4) else wait):
                break
            time.sleep(0.002)
        self.nt.NtSuspendProcess(self.h)
        try:
            if self.alive(f) and self.u.u64(f + 0x60) == spot_code:
                self.p.write(f + 0x60, orig)
            if self.alive(o):
                self.p.write(spot, old_flag)
        finally:
            self.nt.NtResumeProcess(self.h)
        time.sleep(0.03)
        return done


def attach(pid: int):
    import ue5
    ue = ue5.attach(pid)
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype = ctypes.c_void_p
    return Blueprint(ue, k.OpenProcess(0x0800, False, pid))
