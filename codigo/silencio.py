from __future__ import annotations

import ctypes
import os
import uuid
from contextlib import contextmanager
from pathlib import Path

import memscan as m

_holders: dict[object, str] = {}


def _mark() -> Path:
    return Path(os.environ.get("APPDATA", ".")) / "FnafLauncher" / "juego_silenciado.txt"


class _GUID(ctypes.Structure):
    _fields_ = [("data", ctypes.c_ubyte * 16)]

    def __init__(self, text: str):
        super().__init__((ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le))


def _call(obj, index: int, argtypes: tuple, *args) -> None:
    table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    method = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *argtypes)(table[index])
    method(obj, *args)


@contextmanager
def _com(fill):
    obj = ctypes.c_void_p()
    fill(ctypes.byref(obj))
    try:
        yield obj
    finally:
        table = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(obj)


def _set_mute(pid: int, on: bool | None) -> bool | None:
    ole = ctypes.OleDLL("ole32")
    try:
        ole.CoInitialize(None)
    except OSError:
        pass
    pointer, dword = ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint
    result = None
    enumerator_class = _GUID("BCDE0395-E52F-467C-8E3D-C4579291692E")
    with _com(lambda out: ole.CoCreateInstance(ctypes.byref(enumerator_class), None, 23,
                                               ctypes.byref(_GUID("A95664D2-9614-4F35-A746-DE8DB63617E6")), out)) as devs:
        with _com(lambda out: _call(devs, 3, (ctypes.c_int, dword, pointer), 0, 1, out)) as active:
            count = dword()
            _call(active, 3, (ctypes.POINTER(dword),), ctypes.byref(count))
            for d in range(count.value):
                manager_id = _GUID("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F")
                with _com(lambda out: _call(active, 4, (dword, pointer), d, out)) as device, \
                        _com(lambda out: _call(device, 3, (ctypes.c_void_p, dword, ctypes.c_void_p, pointer),
                                               ctypes.byref(manager_id), 23, None, out)) as manager, \
                        _com(lambda out: _call(manager, 5, (pointer,), out)) as sessions:
                    total = ctypes.c_int()
                    _call(sessions, 3, (ctypes.POINTER(ctypes.c_int),), ctypes.byref(total))
                    for s in range(total.value):
                        one = _session(sessions, s, pid, on)
                        if one is not None:
                            result = bool(result) or one
    return result


def _session(sessions, index: int, pid: int, on: bool | None) -> bool | None:
    pointer = ctypes.POINTER(ctypes.c_void_p)
    query = (ctypes.c_void_p, pointer)
    control_id = _GUID("bfb7ff88-7239-4fc9-8fa2-07c950be9c6d")
    volume_id = _GUID("87CE5498-68D6-44E5-9215-6DA47EF883D8")
    with _com(lambda out: _call(sessions, 4, (ctypes.c_int, pointer), index, out)) as session, \
            _com(lambda out: _call(session, 0, query, ctypes.byref(control_id), out)) as control:
        owner = ctypes.c_uint()
        try:
            _call(control, 14, (ctypes.POINTER(ctypes.c_uint),), ctypes.byref(owner))
        except OSError:
            return None
        if owner.value != pid:
            return None
        with _com(lambda out: _call(control, 0, query, ctypes.byref(volume_id), out)) as volume:
            muted = ctypes.c_int()
            _call(volume, 6, (ctypes.POINTER(ctypes.c_int),), ctypes.byref(muted))
            if on is None:
                return bool(muted.value)
            if bool(muted.value) == on:
                return False
            _call(volume, 5, (ctypes.c_int, ctypes.c_void_p), int(on), None)
            return True


def _apply(game: str, on: bool | None) -> bool | None:
    pid = m.find_pid(game)
    if not pid:
        return None
    try:
        return _set_mute(pid, on)
    except OSError:
        return None


def callar(holder: object, game: str) -> None:
    _holders[holder] = game
    if _apply(game, True):
        try:
            _mark().parent.mkdir(parents=True, exist_ok=True)
            _mark().write_text(game, encoding="utf-8")
        except OSError:
            pass


def soltar(holder: object) -> None:
    if _holders.pop(holder, None) is not None:
        recuperar()


def recuperar() -> None:
    mark = _mark()
    if _holders or not mark.is_file():
        return
    try:
        game = mark.read_text(encoding="utf-8").strip()
        if _apply(game, False) or _apply(game, None) is False:
            mark.unlink()
    except OSError:
        pass
