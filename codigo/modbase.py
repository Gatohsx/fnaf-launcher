import ctypes, ctypes.wintypes as wt, struct
import memscan as m

class ME(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("th32ModuleID", wt.DWORD), ("th32ProcessID", wt.DWORD), ("GlblcntUsage", wt.DWORD),
                ("ProccntUsage", wt.DWORD), ("modBaseAddr", ctypes.c_void_p), ("modBaseSize", wt.DWORD), ("hModule", ctypes.c_void_p),
                ("szModule", ctypes.c_wchar * 256), ("szExePath", ctypes.c_wchar * 260)]

def modules(pid):
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    k.Module32FirstW.argtypes = k.Module32NextW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    h = k.CreateToolhelp32Snapshot(0x18, pid); e = ME(); e.dwSize = ctypes.sizeof(e); out = []
    ok = k.Module32FirstW(h, ctypes.byref(e))
    while ok:
        out.append((e.szModule, e.modBaseAddr or 0, e.modBaseSize)); ok = k.Module32NextW(h, ctypes.byref(e))
    k.CloseHandle(ctypes.c_void_p(h)); return out

if __name__ == "__main__":
    pid = m.find_pid(m.DEFAULT_PROCESS); p = m.Proc(pid)
    def U(a):
        d = p.read(a, 4); return struct.unpack("<I", d)[0] if d and len(d) == 4 else None
    for name, base, size in modules(pid):
        if base >= 0x80000000 or "\windows" in name.lower(): continue
        for off in (0xB49D4,):
            if off < size:
                rh = U(base + off); lst = U(rh + 0x1278) if rh else None
                first = U(lst) if lst else None
                if first and U(first) is not None:
                    print("OK", name, hex(base), "RH_PTR", hex(base + off))
        print(name, hex(base), hex(size))
