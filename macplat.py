# -*- coding: utf-8 -*-
"""
TamaPet — macOS-ийн платформын давхарга. winplat.py-тэй ижил нэртэй функцүүд.
Нэмэлт сан шаардахгүй: CoreGraphics / AppKit-ийг ctypes + Objective-C runtime-аар дуудна.

Windows-оос ялгаа:
  - Цонхны ирмэг дээр суух (perch), цонхны ард нуугдах боломжгүй (бусад цонхны байрлал уншдаггүй).
  - Гарын идэвх: macOS "Input Monitoring" зөвшөөрөл өгөөгүй бол 0 гэж уншигдана (дуурайх л унтарна).
"""
import ctypes
import fcntl
import hashlib
import math
import os
import platform
import plistlib
import struct
import subprocess
import sys
import threading
import wave

if sys.platform != "darwin":  # pragma: no cover
    raise ImportError("macplat зөвхөн macOS-д")

# ------------------------------------------------------------ Frameworks ----
_cf = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
_cg = ctypes.cdll.LoadLibrary("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
ctypes.cdll.LoadLibrary("/System/Library/Frameworks/AppKit.framework/AppKit")  # Tk Aqua аль хэдийн ачаалсан
_objc = ctypes.cdll.LoadLibrary("/usr/lib/libobjc.A.dylib")


class CGPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


class CGSize(ctypes.Structure):
    _fields_ = [("width", ctypes.c_double), ("height", ctypes.c_double)]


class CGRect(ctypes.Structure):
    _fields_ = [("origin", CGPoint), ("size", CGSize)]


_cf.CFRelease.argtypes = [ctypes.c_void_p]
_cg.CGEventCreate.argtypes = [ctypes.c_void_p]
_cg.CGEventCreate.restype = ctypes.c_void_p
_cg.CGEventGetLocation.argtypes = [ctypes.c_void_p]
_cg.CGEventGetLocation.restype = CGPoint
_cg.CGEventSourceSecondsSinceLastEventType.argtypes = [ctypes.c_int32, ctypes.c_uint32]
_cg.CGEventSourceSecondsSinceLastEventType.restype = ctypes.c_double
_cg.CGEventSourceCounterForEventType.argtypes = [ctypes.c_int32, ctypes.c_uint32]
_cg.CGEventSourceCounterForEventType.restype = ctypes.c_uint32
_cg.CGEventSourceButtonState.argtypes = [ctypes.c_int32, ctypes.c_uint32]
_cg.CGEventSourceButtonState.restype = ctypes.c_bool

_COMBINED, _HID = 0, 1  # CGEventSourceStateID
_ANY_EVENT, _KEY_DOWN = 0xFFFFFFFF, 10

# ------------------------------------------------------- Objective-C runtime ----
_objc.objc_getClass.argtypes = [ctypes.c_char_p]
_objc.objc_getClass.restype = ctypes.c_void_p
_objc.sel_registerName.argtypes = [ctypes.c_char_p]
_objc.sel_registerName.restype = ctypes.c_void_p
_MSG = ctypes.cast(_objc.objc_msgSend, ctypes.c_void_p).value
# x86_64 дээр 16 байтаас том struct (CGRect) буцаах үед objc_msgSend_stret хэрэгтэй; arm64-д байхгүй
_MSG_STRET = (ctypes.cast(_objc.objc_msgSend_stret, ctypes.c_void_p).value
              if platform.machine() == "x86_64" else _MSG)


def _proto(restype, *argtypes, addr=_MSG):
    return ctypes.CFUNCTYPE(restype, ctypes.c_void_p, ctypes.c_void_p, *argtypes)(addr)


_msg_id = _proto(ctypes.c_void_p)
_msg_id_idx = _proto(ctypes.c_void_p, ctypes.c_ulong)
_msg_ulong = _proto(ctypes.c_ulong)
_msg_int = _proto(ctypes.c_int)
_msg_cstr = _proto(ctypes.c_char_p)
_msg_void = _proto(None)
_msg_set_bool = _proto(None, ctypes.c_bool)
_msg_bool_long = _proto(ctypes.c_bool, ctypes.c_long)
_msg_rect = _proto(CGRect, addr=_MSG_STRET)
_SEL = {}


def _sel(name):
    s = _SEL.get(name)
    if s is None:
        s = _SEL[name] = _objc.sel_registerName(name.encode())
    return s


def _cls(name):
    return _objc.objc_getClass(name.encode())


def _str(obj):
    if not obj:
        return ""
    raw = _msg_cstr(obj, _sel("UTF8String"))
    return raw.decode("utf-8", "replace") if raw else ""


def _items(arr):
    if not arr:
        return []
    return [_msg_id_idx(arr, _sel("objectAtIndex:"), i) for i in range(_msg_ulong(arr, _sel("count")))]


class _Pool:
    """NSAutoreleasePool — Tk-ийн after() callback-аас дуудахад autorelease объект хуримтлагдахгүй."""

    def __enter__(self):
        self.p = _msg_id(_msg_id(_cls("NSAutoreleasePool"), _sel("alloc")), _sel("init"))

    def __exit__(self, *_):
        _msg_void(self.p, _sel("drain"))


OWN_PID = os.getpid()


# ------------------------------------------------------------- Дэлгэц ----
def _screens():
    """[(frame, visibleFrame)] Tk-ийн координатаар (зүүн дээд өнцөг = гол дэлгэцийн (0,0), y доошоо)."""
    out = []
    with _Pool():
        rects = [(_msg_rect(s, _sel("frame")), _msg_rect(s, _sel("visibleFrame")))
                 for s in _items(_msg_id(_cls("NSScreen"), _sel("screens")))]
    if not rects:
        return [((0, 0, 1440, 900), (0, 25, 1440, 900))]
    h0 = rects[0][0].size.height  # гол (цэстэй) дэлгэц; Cocoa-д y доороосоо дээшээ

    def conv(r):
        top = h0 - (r.origin.y + r.size.height)
        return (int(r.origin.x), int(top), int(r.origin.x + r.size.width), int(top + r.size.height))

    for frame, visible in rects:
        out.append((conv(frame), conv(visible)))
    return out


def cursor_pos():
    ev = _cg.CGEventCreate(None)
    if not ev:
        return 0, 0
    try:
        p = _cg.CGEventGetLocation(ev)
    finally:
        _cf.CFRelease(ev)
    return int(p.x), int(p.y)


def primary_work_area():
    return _screens()[0][1]


def monitor_work_area(x, y):
    best, best_d = None, None
    for (l, t, r, b), visible in _screens():
        dx = max(l - x, 0, x - r)
        dy = max(t - y, 0, y - b)
        d = dx * dx + dy * dy
        if best_d is None or d < best_d:
            best, best_d = visible, d
    return best


def virtual_screen():
    frames = [f for f, _ in _screens()]
    return (min(f[0] for f in frames), min(f[1] for f in frames),
            max(f[2] for f in frames), max(f[3] for f in frames))


def system_scale():
    return 1.0  # Tk Aqua цэгээр (point) зурдаг, Retina-г систем өөрөө томруулна


def fix_unicode_entry(_entry):
    """Windows Tk-ийн cp1251 алдааны засвар — macOS-д хэрэггүй."""


def idle_seconds():
    try:
        return max(0.0, _cg.CGEventSourceSecondsSinceLastEventType(_HID, _ANY_EVENT))
    except Exception:
        return 0.0


def foreground_app():
    """Идэвхтэй аппын нэр жижиг үсгээр (жишээ: 'google chrome'). Цонхны гарчгийг уншдаггүй."""
    try:
        with _Pool():
            ws = _msg_id(_cls("NSWorkspace"), _sel("sharedWorkspace"))
            app = _msg_id(ws, _sel("frontmostApplication"))
            if not app:
                return None
            name = _str(_msg_id(app, _sel("localizedName")))
        return name.lower() or None
    except Exception:
        return None


# Бусад цонхны байрлал уншдаггүй тул суух/нуугдах боломжгүй (дэлгэцийн ирмэгт нуугдана)
def perch_window():
    return None


def hiding_windows():
    return []


def window_at(_x, _y):
    return None


def is_window(_hwnd):
    return False


def _hideable(_hwnd):
    return False


def _frame_rect(_hwnd):
    return 0, 0, 0, 0


# ---------------------------------------------------------- Гар/хулгана ----
_last_key_count = None


def new_key_presses():
    """Сүүлийн дуудлагаас хойш дарагдсан товчны тоо: (бүгд, modifier-гүй).
    kCGEventKeyDown тоолуур modifier-ийг (flagsChanged) тоолдоггүй тул хоёр утга ижил."""
    global _last_key_count
    try:
        n = _cg.CGEventSourceCounterForEventType(_COMBINED, _KEY_DOWN)
    except Exception:
        return 0, 0
    prev, _last_key_count = _last_key_count, n
    if prev is None:
        return 0, 0
    d = (n - prev) & 0xFFFFFFFF
    d = d if d < 50 else 0  # тоолуур шинэчлэгдсэн / хэт том үсрэлт
    return d, d


def left_button_down():
    try:
        return bool(_cg.CGEventSourceButtonState(_COMBINED, 0))
    except Exception:
        return False


# ------------------------------------------------------------- Dock ----
def hide_dock_icon():
    """Dock-ийн дүрс, дээд цэсийг нууна (NSApplicationActivationPolicyAccessory = 1).
    Tk Aqua эхлэхдээ апп-ыг Regular болгодог тул Info.plist-ийн LSUIElement үл тоогддог; Tk-ийн дараа дахин тохируулна."""
    try:
        with _Pool():
            app = _msg_id(_cls("NSApplication"), _sel("sharedApplication"))
            return bool(_msg_bool_long(app, _sel("setActivationPolicy:"), 1))
    except Exception:
        return False


# ------------------------------------------------------------- Тунгалаг цонх ----
TRANSP = "systemTransparent"


def set_transparent(win):
    win.attributes("-transparent", True)


_ct_seq = [0]


def click_through(win):
    """NSWindow.ignoresMouseEvents = YES. Tk-ийн цонхыг түр гарчгаар нь NSApp.windows-оос олно."""
    try:
        win.update_idletasks()
        _ct_seq[0] += 1
        tag = f"tamapet-overlay-{_ct_seq[0]}"
        win.title(tag)
        win.update_idletasks()
        with _Pool():
            app = _msg_id(_cls("NSApplication"), _sel("sharedApplication"))
            for w in _items(_msg_id(app, _sel("windows"))):
                if _str(_msg_id(w, _sel("title"))) == tag:
                    _msg_set_bool(w, _sel("setIgnoresMouseEvents:"), True)
                    return True
    except Exception:
        pass
    return False


# ------------------------------------------------------------------ Дуу ----
HAS_SOUND = True
_CACHE = os.path.join(os.path.expanduser("~/Library/Caches"), "TamaPet")


def _tones_wav(seq, rate=22050):
    key = hashlib.md5(repr(list(seq)).encode()).hexdigest()[:12]
    path = os.path.join(_CACHE, f"tone_{key}.wav")
    if os.path.exists(path):
        return path
    out = bytearray()
    for freq, dur in seq:
        n = int(rate * dur / 1000)
        edge = max(1, min(n // 4, rate // 200))  # товшилт гаргахгүй зөөлөн эхлэл/төгсгөл
        for i in range(n):
            v = math.sin(2 * math.pi * freq * i / rate) * 0.35 if freq else 0.0
            out += struct.pack("<h", int(v * min(1.0, i / edge, (n - i) / edge) * 32767))
    os.makedirs(_CACHE, exist_ok=True)
    tmp = path + ".tmp"
    with wave.open(tmp, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(out))
    os.replace(tmp, path)
    return path


def play_tones(seq):
    """Windows Beep-тэй ижил дууг нэг wav болгоод afplay-аар тоглоно. Дуудсан thread-ийг блоклоно."""
    subprocess.run(["afplay", _tones_wav(seq)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


_loop = {"stop": None, "proc": None}


def play_loop(path):
    stop_loop()
    stop = threading.Event()
    _loop["stop"] = stop

    def run():
        while not stop.is_set():
            p = subprocess.Popen(["afplay", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            _loop["proc"] = p
            p.wait()

    threading.Thread(target=run, daemon=True).start()


def stop_loop():
    if _loop["stop"]:
        _loop["stop"].set()
    p = _loop["proc"]
    if p and p.poll() is None:
        p.kill()
    _loop["stop"] = _loop["proc"] = None


def speak_command():
    return ["say"]  # текстгүй бол stdin-ээс уншина


# -------------------------------------------------------- Файл / процесс ----
DATA_BASE = os.path.expanduser("~/Library/Application Support")
UI_FONT = "Helvetica Neue"
EMOJI_FONT = "Apple Color Emoji"
SCRIPT_LAUNCHER = None  # python + скрипт


def open_path(path):
    subprocess.Popen(["open", path])


def popen_hidden(cmd, **kw):
    return subprocess.Popen(cmd, start_new_session=True, **kw)


_lock_fh = None


def single_instance(data_dir):
    """Өөр TamaPet ажиллаж байвал False. Процесс дуусахад түгжээ автоматаар чөлөөлөгдөнө."""
    global _lock_fh
    os.makedirs(data_dir, exist_ok=True)
    fh = open(os.path.join(data_dir, ".lock"), "w")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        return False
    _lock_fh = fh
    return True


AUTOSTART_FILE = os.path.expanduser("~/Library/LaunchAgents/com.tamapet.pet.plist")


def autostart_enabled():
    return os.path.exists(AUTOSTART_FILE)


def set_autostart(on, cmd):
    """Нэвтрэх үед асах LaunchAgent. Дараагийн нэвтрэлтээс үйлчилнэ (launchctl дуудахгүй)."""
    if on:
        os.makedirs(os.path.dirname(AUTOSTART_FILE), exist_ok=True)
        with open(AUTOSTART_FILE, "wb") as fh:
            plistlib.dump({"Label": "com.tamapet.pet", "ProgramArguments": list(cmd),
                           "RunAtLoad": True, "ProcessType": "Interactive"}, fh)
    elif os.path.exists(AUTOSTART_FILE):
        os.remove(AUTOSTART_FILE)

