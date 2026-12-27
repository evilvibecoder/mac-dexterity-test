"""Reads text off a picture with the text reader that is built into Windows 10 and 11.

Called directly through ctypes: nothing to install, no other program is started and nothing
leaves the PC. `read(image)` gives the lines with their places, best effort: [] when Windows
has no reader for the user's languages.
"""
from __future__ import annotations

import ctypes
import re
import threading
import time
from ctypes import POINTER, byref, c_float, c_int32, c_ubyte, c_uint32, c_void_p, c_wchar_p
from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np

BGRA8 = 87


class _GUID(ctypes.Structure):
    _fields_ = [("a", c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", c_ubyte * 8)]


class _Rect(ctypes.Structure):
    _fields_ = [("x", c_float), ("y", c_float), ("w", c_float), ("h", c_float)]


def _guid(a, b, c, *d) -> _GUID:
    return _GUID(a, b, c, (c_ubyte * 8)(*d))


OCR_STATICS = _guid(1543481434, 13188, 13632, 153, 64, 105, 145, 32, 212, 40, 168)
BITMAP_STATICS = _guid(3741550043, 26415, 19101, 128, 110, 194, 68, 47, 52, 62, 134)
BUFFER_STATICS = _guid(839613986, 15536, 19679, 134, 99, 29, 40, 145, 0, 101, 235)
ASYNC_INFO = _guid(54, 0, 0, 192, 0, 0, 0, 0, 0, 0, 70)


@dataclass
class Line:
    text: str
    x: int
    y: int
    w: int
    h: int

    @property
    def center(self) -> Tuple[int, int]:
        return self.x + self.w // 2, self.y + self.h // 2


class TextReader:
    """One per thread that reads."""

    def __init__(self) -> None:
        self.dll = c = ctypes.WinDLL("combase")
        c.RoInitialize.argtypes = (c_uint32,)
        c.WindowsCreateString.argtypes = (c_wchar_p, c_uint32, POINTER(c_void_p))
        c.WindowsDeleteString.argtypes = (c_void_p,)
        c.WindowsGetStringRawBuffer.argtypes = (c_void_p, POINTER(c_uint32))
        c.WindowsGetStringRawBuffer.restype = c_void_p
        c.RoGetActivationFactory.argtypes = (c_void_p, POINTER(_GUID), POINTER(c_void_p))
        c.RoInitialize(1)                       # already initialised is fine
        self._bitmaps = self._factory("Windows.Graphics.Imaging.SoftwareBitmap", BITMAP_STATICS)
        self._buffers = self._factory("Windows.Security.Cryptography.CryptographicBuffer", BUFFER_STATICS)
        ocr = self._factory("Windows.Media.Ocr.OcrEngine", OCR_STATICS)
        self._engine = self._get(ocr, 10)       # TryCreateFromUserProfileLanguages
        self._release(ocr)
        if not self._engine:
            raise OSError("Windows has no text reader for your language")

    # ---- plumbing
    @staticmethod
    def _call(obj, slot, types, *args) -> None:
        vtable = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
        hr = ctypes.WINFUNCTYPE(c_int32, c_void_p, *types)(vtable[slot])(obj, *args)
        if hr < 0:
            raise OSError(f"text reader error {hr & 0xFFFFFFFF:#x}")

    def _get(self, obj, slot, types=(), *args):
        out = c_void_p()
        self._call(obj, slot, (*types, POINTER(c_void_p)), *args, byref(out))
        return out.value

    @staticmethod
    def _release(obj) -> None:
        if obj:
            vtable = ctypes.cast(obj, POINTER(POINTER(c_void_p))).contents
            ctypes.WINFUNCTYPE(c_uint32, c_void_p)(vtable[2])(obj)

    def _factory(self, name: str, iid: _GUID):
        s, out = c_void_p(), c_void_p()
        self.dll.WindowsCreateString(name, len(name), byref(s))
        hr = self.dll.RoGetActivationFactory(s, byref(iid), byref(out))
        self.dll.WindowsDeleteString(s)
        if hr < 0:
            raise OSError(f"text reader missing {hr & 0xFFFFFFFF:#x}")
        return out.value

    def _string(self, obj, slot) -> str:
        s = c_void_p(self._get(obj, slot))
        n = c_uint32()
        p = self.dll.WindowsGetStringRawBuffer(s, byref(n))
        text = ctypes.wstring_at(p, n.value) if n.value else ""
        self.dll.WindowsDeleteString(s)
        return text

    def _items(self, view):
        n = c_uint32()
        self._call(view, 7, (POINTER(c_uint32),), byref(n))
        for i in range(n.value):
            item = self._get(view, 6, (c_uint32,), i)
            try:
                yield item
            finally:
                self._release(item)

    # ---- reading
    def read(self, image: np.ndarray, scale: int = 1, timeout: float = 4.0) -> List[Line]:
        """image: BGR or BGRA. scale 2 helps with small text."""
        img = np.asarray(image)[:, :, :3]
        if scale > 1:
            img = img.repeat(scale, axis=0).repeat(scale, axis=1)
        h, w = img.shape[:2]
        if h < 8 or w < 8:
            return []
        bgra = np.full((h, w, 4), 255, np.uint8)
        bgra[:, :, :3] = img
        raw = bgra.tobytes()
        buf = bitmap = op = info = result = view = None
        try:
            buf = self._get(self._buffers, 9, (c_uint32, ctypes.c_char_p), len(raw), raw)
            bitmap = self._get(self._bitmaps, 9, (c_void_p, c_int32, c_int32, c_int32), buf, BGRA8, w, h)
            op = self._get(self._engine, 6, (c_void_p,), bitmap)
            info = self._get(op, 0, (POINTER(_GUID),), byref(ASYNC_INFO))
            end = time.perf_counter() + timeout
            state = c_int32()
            while True:
                self._call(info, 7, (POINTER(c_int32),), byref(state))
                if state.value:
                    break
                if time.perf_counter() > end:
                    return []
                time.sleep(0.004)
            if state.value != 1:
                return []
            result = self._get(op, 8)
            view = self._get(result, 6)
            lines = []
            for line in self._items(view):
                text = self._string(line, 7)
                boxes = []
                words = self._get(line, 6)
                try:
                    for word in self._items(words):
                        r = _Rect()
                        self._call(word, 6, (POINTER(_Rect),), byref(r))
                        boxes.append((r.x, r.y, r.x + r.w, r.y + r.h))
                finally:
                    self._release(words)
                if text and boxes:
                    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
                    x1, y1 = max(b[2] for b in boxes), max(b[3] for b in boxes)
                    lines.append(Line(text, *(int(round(v / scale)) for v in (x0, y0, x1 - x0, y1 - y0))))
            return lines
        finally:
            for obj in (view, result, info, op, bitmap, buf):
                self._release(obj)


_local = threading.local()


def read(image: np.ndarray, scale: int = 1) -> List[Line]:
    if getattr(_local, "reader", None) is None:
        _local.reader = TextReader()
    return _local.reader.read(image, scale)


def available() -> Optional[str]:
    """None when text can be read, else why not."""
    try:
        read(np.zeros((40, 40, 3), np.uint8))
        return None
    except Exception as e:
        return str(e)


def plain(text: str) -> str:
    """Letters and digits only, for comparing."""
    return re.sub(r"[^a-z0-9]+", " ", text.lower().replace("'", "").replace("\u2019", "")).strip()
