# -*- coding: utf-8 -*-
"""
TamaPet — Windows-ийн платформын давхарга (Win32 / ctypes).
macplat.py нь ижил нэртэй функцүүдийг macOS-д зориулж хэрэгжүүлдэг; tamapet.py аль нэгийг нь import хийнэ.
"""
import ctypes
import os
import subprocess
import tkinter as tk
import time
from ctypes import wintypes

try:
    import winsound
except ImportError:  # pragma: no cover
    winsound = None

# ---------------------------------------------------------------- Win32 ----
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)  # per-monitor
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
dwmapi = ctypes.windll.dwmapi
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
user32.MonitorFromPoint.restype = wintypes.HANDLE
user32.IsZoomed.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
dwmapi.DwmGetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
_ENUM_PROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [_ENUM_PROC, wintypes.LPARAM]
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.IsWindow.argtypes = [wintypes.HWND]


OWN_PID = os.getpid()


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]


user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]


def cursor_pos():
    p = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def primary_work_area():
    r = wintypes.RECT()
    user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(r), 0)  # SPI_GETWORKAREA
    return r.left, r.top, r.right, r.bottom


def monitor_work_area(x, y):
    mon = user32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)  # MONITOR_DEFAULTTONEAREST
    mi = MONITORINFO()
    mi.cbSize = ctypes.sizeof(MONITORINFO)
    if mon and user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
        r = mi.rcWork
        return r.left, r.top, r.right, r.bottom
    return primary_work_area()


def virtual_screen():
    left, top = user32.GetSystemMetrics(76), user32.GetSystemMetrics(77)
    return left, top, left + user32.GetSystemMetrics(78), top + user32.GetSystemMetrics(79)


user32.ToUnicodeEx.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_ubyte),
                               wintypes.LPWSTR, ctypes.c_int, wintypes.UINT, wintypes.HKL]
user32.GetKeyboardLayout.argtypes = [wintypes.DWORD]
user32.GetKeyboardLayout.restype = wintypes.HKL
user32.GetKeyboardState.argtypes = [ctypes.POINTER(ctypes.c_ubyte)]
user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]


def real_key_char(vk):
    """Идэвхтэй гарын байрлалаар (монгол гэх мэт) товчны жинхэнэ Unicode тэмдэгт."""
    state = (ctypes.c_ubyte * 256)()
    user32.GetKeyboardState(state)
    buf = ctypes.create_unicode_buffer(8)
    # flag 4: гарын dead-key төлөвийг өөрчлөхгүй
    n = user32.ToUnicodeEx(vk, user32.MapVirtualKeyW(vk, 0), state, buf, 8, 4, user32.GetKeyboardLayout(0))
    return buf.value[:n] if n > 0 else ""


def fix_unicode_entry(entry):
    """Tk Windows дээр ү, ө зэрэг cp1251-д байхгүй үсгийг '?' болгодог алдааг тойрч гарна."""
    def on_key(ev):
        if ev.state & 0x4 or ev.state & 0x20000:  # Ctrl / Alt хослолд хөндөхгүй
            return None
        ch = real_key_char(ev.keycode)
        if len(ch) == 1 and ord(ch) > 127 and ch != ev.char:
            try:
                entry.delete("sel.first", "sel.last")
            except tk.TclError:
                pass
            entry.insert("insert", ch)
            return "break"
        return None

    entry.bind("<KeyPress>", on_key, add="+")


def idle_seconds():
    lii = LASTINPUTINFO()
    lii.cbSize = ctypes.sizeof(LASTINPUTINFO)
    if not user32.GetLastInputInfo(ctypes.byref(lii)):
        return 0.0
    return ((kernel32.GetTickCount() - lii.dwTime) & 0xFFFFFFFF) / 1000.0


def _window_pid(hwnd):
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def foreground_app():
    """Идэвхтэй цонхны процессын нэр (жишээ: 'chrome.exe'). Цонхны гарчгийг уншдаггүй."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    h = kernel32.OpenProcess(0x1000, False, _window_pid(hwnd))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(520)
        size = wintypes.DWORD(520)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
            return os.path.basename(buf.value).lower()
    finally:
        kernel32.CloseHandle(h)
    return None


def perch_window():
    """Тэжээвэр суух боломжтой идэвхтэй цонхны хүрээ. 'own' = өөрийн цонх (өмнөхийг хадгална)."""
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    if _window_pid(hwnd) == OWN_PID:
        return "own"
    if user32.IsZoomed(hwnd) or user32.IsIconic(hwnd) or not user32.IsWindowVisible(hwnd):
        return None
    cls = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(hwnd, cls, 64)
    if cls.value in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
        return None
    r = wintypes.RECT()
    if dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:  # EXTENDED_FRAME_BOUNDS
        user32.GetWindowRect(hwnd, ctypes.byref(r))
    if r.right - r.left < 200:
        return None
    return r.left, r.top, r.right, r.bottom


def _frame_rect(hwnd):
    r = wintypes.RECT()
    if dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:  # EXTENDED_FRAME_BOUNDS
        user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def _hideable(hwnd):
    """Ард нь нуугдаж болох энгийн цонх уу (харагддаг, жижигрүүлээгүй, бүтэн дэлгэц биш, өөрийнх биш)."""
    if (not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd) or user32.IsZoomed(hwnd)
            or _window_pid(hwnd) == OWN_PID or user32.GetWindowLongW(hwnd, -20) & 0x80):  # WS_EX_TOOLWINDOW
        return False
    cloaked = wintypes.DWORD()  # өөр виртуал ширээний / нуугдмал UWP цонх
    if dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), ctypes.sizeof(cloaked)) == 0 and cloaked.value:
        return False
    cls = ctypes.create_unicode_buffer(64)
    user32.GetClassNameW(hwnd, cls, 64)
    return cls.value not in ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd")


def hiding_windows():
    """Нээлттэй цонхнуудын хүрээ: [(hwnd, зүүн, дээд, баруун, доод)]. Гарчгийг уншдаггүй, зөвхөн байрлал."""
    found = []

    def visit(hwnd, _lparam):
        try:
            if _hideable(hwnd):
                rect = _frame_rect(hwnd)
                if rect[2] - rect[0] >= 200 and rect[3] - rect[1] >= 120:
                    found.append((hwnd,) + rect)
        except Exception:
            pass
        return True

    user32.EnumWindows(_ENUM_PROC(visit), 0)
    return found


def window_at(x, y):
    """(x, y) цэг дээр хамгийн дээр байгаа цонхны үндсэн hwnd."""
    return user32.GetAncestor(user32.WindowFromPoint(wintypes.POINT(int(x), int(y))), 2)  # GA_ROOT


def system_scale():
    try:
        return max(1.0, user32.GetDpiForSystem() / 96.0)
    except Exception:
        return 1.0


def is_window(hwnd):
    return bool(user32.IsWindow(hwnd))


# ---------------------------------------------------------------- Гар/хулгана ----
_MODIFIER_VK = (0x10, 0x11, 0x12, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5)
_prev_keys = [False] * 256


def new_key_presses():
    """Сүүлийн дуудлагаас хойш шинээр дарагдсан товчны тоо: (бүгд, modifier-гүй). Ямар товч гэдгийг хадгалдаггүй."""
    downs = typed = 0
    for vk in range(0x08, 0xFF):
        down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
        if down and not _prev_keys[vk]:
            downs += 1
            if vk not in _MODIFIER_VK:
                typed += 1
        _prev_keys[vk] = down
    return downs, typed


def left_button_down():
    return bool(user32.GetAsyncKeyState(0x01) & 0x8000)


# ------------------------------------------------------------- Тунгалаг цонх ----
TRANSP = "#ff00ff"


def set_transparent(win):
    """TRANSP өнгийг тунгалаг болгоно (bg=TRANSP-ийг дуудагч өөрөө тохируулна)."""
    win.attributes("-transparentcolor", TRANSP)


_u32 = ctypes.windll.user32
_u32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
_u32.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]


def click_through(win):
    """Цонх хулганы товшилтыг нэвтрүүлдэг болгоно. Амжилттай бол True."""
    try:
        win.update_idletasks()
        hwnd = int(win.wm_frame(), 16)
        style = _u32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
        _u32.SetWindowLongW(hwnd, -20, style | 0x80000 | 0x20 | 0x80)  # LAYERED|TRANSPARENT|TOOLWINDOW
        return bool(_u32.GetWindowLongW(hwnd, -20) & 0x20)
    except Exception:
        return False


# ------------------------------------------------------------------ Дуу ----
HAS_SOUND = winsound is not None


def play_tones(seq):
    """[(давтамж, мс), ...] — давтамж 0 бол чимээгүй завсар. Дуудсан thread-ийг блоклоно."""
    for freq, dur in seq:
        if freq:
            winsound.Beep(freq, dur)
        else:
            time.sleep(dur / 1000)


def play_loop(path):
    winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP)


def stop_loop():
    winsound.PlaySound(None, winsound.SND_PURGE)


def speak_command():
    """Текстийг stdin-ээр авч уншдаг TTS команд."""
    return ["powershell", "-NoProfile", "-NonInteractive", "-Command",
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate = 1; "
            "$s.Speak([Console]::In.ReadToEnd())"]


# -------------------------------------------------------- Файл / процесс ----
DATA_BASE = os.environ.get("APPDATA", os.path.expanduser("~"))
UI_FONT = "Segoe UI"
EMOJI_FONT = "Segoe UI Emoji"
SCRIPT_LAUNCHER = "pythonw.exe"
CREATE_NO_WINDOW = 0x08000000


def open_path(path):
    os.startfile(path)


def popen_hidden(cmd, **kw):
    return subprocess.Popen(cmd, creationflags=CREATE_NO_WINDOW, **kw)


_mutex = None


def single_instance(_data_dir):
    """Өөр TamaPet ажиллаж байвал False."""
    global _mutex
    _mutex = kernel32.CreateMutexW(None, False, "TamaPet_single_instance_mutex")
    return kernel32.GetLastError() != 183  # ERROR_ALREADY_EXISTS


AUTOSTART_FILE = os.path.join(os.environ.get("APPDATA", ""),
                              r"Microsoft\Windows\Start Menu\Programs\Startup", "TamaPet.vbs")


def autostart_enabled():
    return os.path.exists(AUTOSTART_FILE)


def set_autostart(on, cmd):
    if on:
        quoted = " ".join(f'""{part}""' for part in cmd)
        with open(AUTOSTART_FILE, "w", encoding="utf-16") as fh:
            fh.write(f'CreateObject("WScript.Shell").Run "{quoted}", 0, False\r\n')
    elif os.path.exists(AUTOSTART_FILE):
        os.remove(AUTOSTART_FILE)


def hide_dock_icon():
    """macOS-д л хэрэгтэй (Dock-ийн дүрс нуух); Windows-д юу ч хийхгүй."""
    return False
