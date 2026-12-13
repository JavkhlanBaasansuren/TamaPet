# -*- coding: utf-8 -*-
"""
TamaPet — ширээний хөдөлгөөнт тэжээвэр, олон дүртэй жижиг туслах (Windows).
Python 3 + tkinter + ctypes. Нэмэлт сан шаардахгүй, бүх зүйл энэ компьютер дээр ажиллана.

Ажиллуулах:  start.bat  (эсвэл: pythonw tamapet.py)
Удирдлага:
  - Чирж зөөнө (цонхны дээд ирмэг дээр тавьж болно), нэг дарвал илбэнэ, давхар дарвал чат нээгдэнэ
  - Баруун товч -> цэс (Дүр сонгох... -> дүрийн цуглуулга)
Нууцлал: гарын товч ДАРАГДСАН ЭСЭХИЙГ л тоолно, ямар товч гэдгийг хадгалдаггүй.
Чатад бичсэн зүйл хаашаа ч илгээгдэхгүй (зөвхөн цаг агаар асаасан бол хотын координат Open-Meteo руу явна).
"""
import ctypes
import json
import os
import queue
import math
import random
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
from collections import deque
from ctypes import wintypes
import tkinter as tk
from tkinter import filedialog

try:
    import winsound
except ImportError:  # pragma: no cover
    winsound = None

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from integrations import HttpApi, load_config, save_config  # noqa: E402
import characters  # noqa: E402
import extras  # noqa: E402
import fun  # noqa: E402
import gallery  # noqa: E402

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
FROZEN = getattr(sys, "frozen", False)  # PyInstaller exe-ээр ажиллаж байгаа эсэх


def launch_command(*extra):
    """Өөрийгөө дахин ажиллуулах команд: exe бол exe-г, скрипт бол pythonw + скриптийг."""
    if FROZEN:
        return [sys.executable, *extra]
    pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return [pyw if os.path.exists(pyw) else sys.executable, os.path.abspath(__file__), *extra]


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


# ----------------------------------------------------------------- Data ----
DATA_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "TamaPet")
STATE_FILE = os.path.join(DATA_DIR, "state.json")
CONFIG_FILE = os.path.join(DATA_DIR, "config.json")
LOG_FILE = os.path.join(DATA_DIR, "error.log")
STARTUP_FILE = os.path.join(os.environ.get("APPDATA", ""),
                            r"Microsoft\Windows\Start Menu\Programs\Startup", "TamaPet.vbs")

DEFAULT_STATE = {
    "name": "Бөнжгөр",
    "theme": characters.NATURAL,  # дүрийн төрөлх өнгө
    "hat": "auto",
    "mode": "free",
    "stats": {"hunger": 80.0, "joy": 80.0, "energy": 90.0},
    "born": None,
    "stage": None,
    "sick": False,
    "neglect_since": None,
    "todos": [],
    "reminders": [],
    "mimic_typing": True,
    "mimic_apps": True,
    "perch": True,
    "sound": True,
    "voice": False,
    "health_water": True,
    "health_eyes": True,
    "species": "blob",
    "coins": 0,
    "owned": [],
    "achievements": [],
    "counters": {},
    "memories": [],
    "personality": None,
    "notes": [],
    "shadow": True,
    "rain_sound": False,
    "focus_until": 0,
    "last_day": None,
    "x": None,
}


def log_error():
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as fh:
            fh.write(time.strftime("%Y-%m-%d %H:%M:%S ") + traceback.format_exc() + "\n")
    except Exception:
        pass


def load_state():
    st = json.loads(json.dumps(DEFAULT_STATE))
    try:
        with open(STATE_FILE, encoding="utf-8") as fh:
            saved = json.load(fh)
        for k, v in saved.items():
            if k == "stats":
                st["stats"].update(v)
            else:
                st[k] = v
    except FileNotFoundError:
        pass
    except Exception:
        log_error()
    if not st["born"]:
        st["born"] = time.time()
    if st.get("personality") not in fun.PERSONALITIES:  # тэжээвэр бүрт нэг удаа санамсаргүй зан
        st["personality"] = random.choice(list(fun.PERSONALITIES))
    return st


def save_state(st):
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        tmp = STATE_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(st, fh, ensure_ascii=False, indent=1)
        for attempt in range(3):  # антивирус/индекслэгч файлыг түр барьсан бол (WinError 5) дахин оролдоно
            try:
                os.replace(tmp, STATE_FILE)
                break
            except PermissionError:
                if attempt == 2:
                    raise
                time.sleep(0.05)
    except Exception:
        log_error()


def mix(c1, c2, t):
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(x + (y - x) * t):02x}" for x, y in zip(a, b))


# --------------------------------------------------------------- Sprite ----
# 16x16 пиксель. '.'=тунгалаг B=бие D=хүрээ W=нүдний цагаан K=хар P=хацар A=антен R=хэл
ANT = {
    0: (".......AAA......", "........D......."),
    1: ("........AAA.....", "........D......."),
    -1: ("......AAA.......", "........D......."),
}
EYES = {
    "closed": (".DBBBBBBBBBBBBD.", ".DBKKBBBBBBKKBD."),
    "happy": (".DBBKBBBBBBKBBD.", ".DBKBKBBBBKBKBD."),
    "wide": (".DBKKBBBBBBKKBD.", ".DBKKBBBBBBKKBD."),
}
EYES_OPEN = {
    1: (".DBWWBBBBBBWWBD.", ".DBWKBBBBBBWKBD."),
    -1: (".DBWWBBBBBBWWBD.", ".DBKWBBBBBBKWBD."),
}
CHEEK = ".DBPBBBBBBBBPBD."
MOUTH = {
    "smile": (".DBBBBKBBKBBBBD.", ".DBBBBBKKBBBBBD."),
    "open": (".DBBBBKKKKBBBBD.", ".DBBBBKRRKBBBBD."),
    "flat": (".DBBBBBBBBBBBBD.", ".DBBBBBKKBBBBBD."),
    "o": (".DBBBBBKKBBBBBD.", ".DBBBBBKKBBBBBD."),
}
FEET = {
    "stand": ("....DD....DD....", "...DDD....DDD..."),
    "walkA": ("...DD......DD...", "..DDD......DDD.."),
    "walkB": (".....DD..DD.....", ".....DDD.DDD...."),
    "sit": ("...DDD....DDD...", "................"),
}
EMPTY = "................"

HATS = {
    "santa": ({0: "..........WW....", 1: ".........RR.....", 2: ".......RRRR.....",
               3: "....RRRRRRRR....", 4: "...WWWWWWWWWW..."}, {"W": "#ffffff", "R": "#d62828"}),
    "naadam": ({0: ".......RR.......", 1: "......YYYY......", 2: ".....KKKKKK.....",
                3: "....KKKKKKKK....", 4: "...YYYYYYYYYY..."},
               {"R": "#d62828", "Y": "#f2c14e", "K": "#2b3a67"}),
    "party": ({0: "........Y.......", 1: ".......PCP......", 2: "......PCPCP.....",
               3: ".....PCPCPCP...."}, {"Y": "#f2c14e", "P": "#ff6fa8", "C": "#5ad1e8"}),
    "crown": ({1: "....Y..Y..Y.....", 2: "....YYYYYYYY....", 3: "....YRYYYYRY...."},
              {"Y": "#f2c14e", "R": "#d62828"}),
}
HAT_LABELS = {"auto": "Автомат (баяраар)", "none": "Малгайгүй", "santa": "Шинэ жил",
              "naadam": "Наадам", "party": "Төрсөн өдөр", "crown": "Титэм"}
HATS.update(extras.EXTRA_HATS)
HATS["tsagaan_sar"] = fun.TSAGAAN_SAR_HAT
HAT_LABELS.update(extras.EXTRA_HAT_LABELS)


def build_sprite(eyes, mouth, feet, ant, antenna=True, species="blob", facing=1):
    """-> (16 мөр, зүүн талын нэмэлт баганын тоо). Бөнжгөрөөс бусад дүрийг characters.compose угсарна."""
    is_open = isinstance(eyes, tuple)
    e = EYES_OPEN[eyes[1]] if is_open else EYES[eyes]
    m = MOUTH[mouth]
    ft = FEET[feet]
    if species != "blob" and species in characters.CHARACTERS:
        return characters.compose(characters.CHARACTERS[species], e, eyes[1] if is_open else 0,
                                  m, mouth, ft, feet, facing)
    a0, a1 = ANT[ant] if antenna else (EMPTY, EMPTY)
    stalk = "........D......." if antenna else EMPTY
    return [a0, a1, stalk, ".....DDDDDD.....", "...DDBBBBBBDD...",
            "..DBBBBBBBBBBD..", ".DBBBBBBBBBBBBD.", e[0], e[1], CHEEK, m[0], m[1],
            "..DBBBBBBBBBBD..", "...DDDDDDDDDD...", ft[0], ft[1]], 0


GLYPHS = {
    "Z": (["ZZZ", "..Z", ".Z.", "Z..", "ZZZ"], {"Z": "#6b7a99"}),
    "heart": ([".H.H.", "HHHHH", "HHHHH", ".HHH.", "..H.."], {"H": "#ff5577"}),
    "note": (["..NNN", "..N.N", "..N.N", "NNN.N", "NN..."], {"N": "#3b3b55"}),
    "apple": (["..L..", ".RRR.", "RRRRR", "RRRRR", ".RRR."], {"L": "#4caf50", "R": "#e53935"}),
    "bang": (["XX", "XX", "XX", "..", "XX"], {"X": "#ff3b30"}),
    "dot": (["OO", "OO"], {"O": "#55607a"}),
    "drop": ([".B.", "BBB", "BBB", ".B."], {"B": "#4aa3ff"}),
    "pill": (["WWRR", "WWRR"], {"W": "#ffffff", "R": "#e53935"}),
}

THEMES = {
    "ногоон": ("#3fb8a8", "#1d5550", "#f49ac1"),
    "цэнхэр": ("#5b9cf0", "#22406b", "#f49ac1"),
    "ягаан": ("#f29cc2", "#7a2f52", "#e2457f"),
    "улбар": ("#f0a35b", "#6b3d16", "#e8737a"),
    "шар": ("#f2d15c", "#6b5a16", "#f08a6c"),
    "нил ягаан": ("#a98bf0", "#43307a", "#f49ac1"),
    "саарал": ("#b8bec7", "#3d434d", "#f49ac1"),
}
FREE_THEMES = set(THEMES)
THEMES.update(extras.EXTRA_THEMES)
GLYPHS.update(extras.EXTRA_GLYPHS)
GLYPHS.update(fun.FUN_GLYPHS)
EYES.update(fun.EYES_EXTRA)
SKINS_DIR = os.path.join(DATA_DIR, "skins")

TRANSP = "#ff00ff"

APP_TALK = [
    (("code.exe", "idea64", "idea.exe", "pycharm", "devenv", "sublime", "notepad++", "eclipse", "cursor"),
     ["Код бичих цаг боллоо!", "Bug барья!", "Би ч бас програмчилж сурмаар байна..."]),
    (("chrome", "msedge", "firefox", "opera", "brave"),
     ["Интернэт... юу хайж байна?", "Сонирхолтой юм олдвол надад хэлээрэй"]),
    (("outlook", "thunderbird"), ["Шуудан шалгая", "Шинэ имэйл ирсэн үү?"]),
    (("teams", "slack", "telegram", "discord", "zoom", "skype", "whatsapp", "viber"),
     ["Чат уу? Мэндчилгээг минь дамжуулаарай", "Хурал уу? Би чимээгүй байя"]),
    (("excel",), ["Тоонууд!", "Томьёогоо зөв бичээрэй"]),
    (("winword",), ["Бичиг баримт уу? Үсгийн алдаа шалгаарай"]),
    (("powerpnt",), ["Илтгэл үү? Амжилт!"]),
    (("windowsterminal", "cmd.exe", "powershell", "wt.exe", "pwsh", "mintty", "bash"),
     ["Терминал! Хакер шиг харагдаж байна", "Хар дэлгэц... болгоомжтой"]),
    (("terminal64", "metatrader", "metaeditor"), ["Арилжаа уу? Амжилт!", "Стоп лоссоо тавиарай"]),
    (("spotify", "vlc", "music"), ["Хөгжим! Бүжиглэе"]),
]
SKIP_APPS = {"python.exe", "pythonw.exe", "explorer.exe", "searchhost.exe",
             "shellexperiencehost.exe", "startmenuexperiencehost.exe", "lockapp.exe"}

PET_PHRASES = ["Хи хи!", "Гижигтэй байна!", "Би чамд хайртай", "Ммм~", "Дахиад!", "Пюү!"]
WEEKDAYS = ["Даваа", "Мягмар", "Лхагва", "Пүрэв", "Баасан", "Бямба", "Ням"]

HELP = ("Богино командууд:\n"
        "  дага / чөлөөтэй / хүлээ / унт / сэр / бүжиглэ / үсэр / тогло / хоол / эм / бөмбөг\n"
        "  зүүн / баруун / төв / наашаа\n"
        "  10 минутын дараа сануул: цай уух  |  15:30-д сануул уулзалт  |  таймер 25\n"
        "  хийх: тайлан бичих  |  жагсаалт  |  дууслаа 1\n"
        "  дүр  |  дүр муур  |  нэр Бөнжгөр  |  өнгө цэнхэр / өнгө төрөлх  |  статус  |  цаг хэд\n"
        "  тэмдэглэл: өнөөдөр ...  |  сана: ...  |  санах ой  |  мартаарай 2  |  амжилт  |  зоос\n"
        "  төвлөр 25 / төвлөр болих  |  сэрүүлэг 7:30  |  тэмдэглэ: ...  |  наалт: ...  |  алим\n"
        "  зан  |  зан тоглоомч  |  гунигла  |  салхи  |  бороо  |  цагаан сар  |  сүүдэр  |  эрвээхэй  |  цас\n"
        "  Хулганыг дээр минь хурдан нааш цааш хөдөлгөвөл гижигдэнэ!\n"
        "Би жижигхэн тэжээвэр болохоор урт өгүүлбэрийг сайн ойлгодоггүй, гэхдээ сонсоод л байна.")

SOUNDS = {
    "happy": [(1200, 45), (1600, 55)],
    "good": [(880, 70), (1175, 70), (1568, 110)],
    "bad": [(520, 130), (390, 200)],
    "alert": [(1000, 90), (0, 60), (1000, 90), (0, 60), (1300, 150)],
}


def play_sound(name, seq=None):
    """seq өгвөл SOUNDS-ийн оронд түүнийг тоглоно (дүр бүрийн өөрийн дуу)."""
    if not winsound:
        return

    def run():
        try:
            for freq, dur in seq or SOUNDS.get(name, []):
                if freq:
                    winsound.Beep(freq, dur)
                else:
                    time.sleep(dur / 1000)
        except Exception:
            pass

    threading.Thread(target=run, daemon=True).start()


# ----------------------------------------------------------------- Ball ----
class Ball:
    """Бөмбөг: чирж шиднэ, тэжээвэр хөөж өшиглөнө."""

    def __init__(self, pet):
        self.pet = pet
        S = pet.S
        self.size = 4 * S
        self.win = tk.Toplevel(pet.root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.config(bg=TRANSP)
        self.win.attributes("-transparentcolor", TRANSP)
        c = tk.Canvas(self.win, width=self.size, height=self.size, bg=TRANSP, highlightthickness=0, cursor="hand2")
        c.pack()
        c.create_oval(1, 1, self.size - 1, self.size - 1, fill="#ff7043", outline="#bf360c", width=2)
        c.create_oval(self.size * 0.25, self.size * 0.2, self.size * 0.45, self.size * 0.4, fill="#ffd0bf", outline="")
        self.x = pet.x + pet.CW + 30
        self.y = pet.y - 80
        self.vx, self.vy = -2.0, 0.0
        self.drag = None
        self.trail = deque(maxlen=5)
        self.started = time.time()
        c.bind("<ButtonPress-1>", self.on_press)
        c.bind("<B1-Motion>", self.on_motion)
        c.bind("<ButtonRelease-1>", self.on_release)

    def on_press(self, e):
        self.drag = (e.x_root - self.x, e.y_root - self.y)
        self.trail.clear()

    def on_motion(self, e):
        if self.drag:
            self.x, self.y = e.x_root - self.drag[0], e.y_root - self.drag[1]
            self.trail.append((time.time(), self.x, self.y))

    def on_release(self, e):
        self.drag = None
        if len(self.trail) >= 2:
            (t0, x0, y0), (t1, x1, y1) = self.trail[0], self.trail[-1]
            dt = max(t1 - t0, 0.01)
            self.vx = max(-40, min(40, (x1 - x0) / dt * 0.04))
            self.vy = max(-40, min(40, (y1 - y0) / dt * 0.04))

    def ground(self):
        wa = monitor_work_area(self.x + self.size / 2, self.y + self.size / 2)
        return wa[3] - self.size

    def step(self):
        if not self.drag:
            g = self.ground()
            vl, vt, vr, vb = virtual_screen()
            self.vy += 1.1 * self.pet.S / 5
            self.x += self.vx
            self.y += self.vy
            if self.y >= g:
                self.y = g
                self.vy = -self.vy * 0.6 if abs(self.vy) > 2.5 else 0.0
                self.vx *= 0.92
            if self.x < vl or self.x > vr - self.size:
                self.x = max(vl, min(vr - self.size, self.x))
                self.vx = -self.vx * 0.8
            if abs(self.vx) < 0.2:
                self.vx = 0.0
        self.win.geometry(f"{self.size}x{self.size}+{int(self.x)}+{int(self.y)}")

    def kick(self, direction):
        S = self.pet.S
        self.vx = direction * random.uniform(7, 14) * S / 5
        self.vy = -random.uniform(8, 14) * S / 5

    def destroy(self):
        try:
            self.win.destroy()
        except Exception:
            pass


# ------------------------------------------------------------------ Pet ----
class Pet:
    def __init__(self):
        self.st = load_state()
        self.cfg = load_config(CONFIG_FILE)
        self.S = int(round(5 * system_scale()))
        S = self.S
        self.CW = self.CH = 24 * S
        self.ox, self.oy = 4 * S, 7 * S

        self.root = tk.Tk()
        self.root.title("TamaPet")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.config(bg=TRANSP)
        self.root.attributes("-transparentcolor", TRANSP)
        self.canvas = tk.Canvas(self.root, width=self.CW, height=self.CH, bg=TRANSP,
                                highlightthickness=0, cursor="hand2")
        self.canvas.pack()

        self.vs = virtual_screen()
        self.wa = primary_work_area()
        x0 = self.st.get("x")
        if x0 is None or not (self.vs[0] <= x0 <= self.vs[2] - self.CW):
            x0 = self.wa[2] - self.CW - 160
        self.x = float(x0)
        self.wa = monitor_work_area(self.x + self.CW / 2, self.wa[3] - 10)
        self.y = float(self.wa[3] - self.CH - 200)  # эхлэхдээ дээрээс унана
        self.vy = 0.0
        self.facing = -1
        self.mode = self.st.get("mode", "free")
        self.act = "idle"
        self.act_until = 0.0
        self.cmd_act = None
        self.sleep_reason = None
        self.target_x = None
        self.target_cmd = False
        self.speed = 2.0
        self.play_dir = 1
        self.frame = 0
        self.blink_until = 0.0
        self.next_blink = time.time() + 3
        self.surprise_until = 0.0
        self.heart_until = 0.0
        self.bang_until = 0.0
        self.pill_until = 0.0
        self.prev_keys = [False] * 256
        self.key_times = deque()
        # бичих анимацийг жинхэнэ товч дарахтай синк хийнэ (зөвхөн тоо/цаг, ямар товч гэдгийг биш)
        self.key_count, self.last_key_at = 0, 0.0
        self.type_bits = deque(maxlen=6)
        self.prev_lmb = False
        self.last_click = 0.0
        self.drag = None
        self.press = None
        self.last_app = None
        self.last_app_talk = 0.0
        self.last_nag = time.time()
        self.work_secs = 0.0
        self.user_idle = 0.0
        self.cursor = cursor_pos()
        self.typing = False
        self.key_rate = 0
        self.last_key = None
        self.last_geom = None
        self.last_tick = time.time()
        self.next_slow = 0.0
        self.next_save = time.time() + 30
        self.next_top = 0.0
        self.perch = None
        self.ball = None
        self.last_kick = 0.0
        self.chat_win = None
        self.chat_text = None
        self.chat_log = []
        self.gallery = None
        # гуниглах: хэрэглэгч компьютер дээрээ байгаа мөртөө удаан тоохгүй бол (илбэх, ярих, хооллох...)
        self.ignored_secs = 0.0
        self.lonely = False
        self.next_sigh = 0.0
        self.hide = None    # гуниглах/гомдох үед нуугдсан газар (pick_hideout-ийн буцаадаг толь)
        self.home_x = None  # нуугдахаас өмнө байсан газар — сэргээд буцаж ирнэ
        self.hide_check = 0.0
        self.journal_until = 0.0  # оройн "ямар өдөр байв?" асуултын хариуг хүлээх хугацаа
        self.flags = {}  # өдөрт нэг удаа хийх зүйлс
        self.main_q = queue.Queue()
        self.bus = queue.Queue()
        # эрүүл мэнд, цаг агаар, тоглоом, цуглуулга
        self.next_water = time.time() + 60 * 60
        self.next_eyes = time.time() + 20 * 60
        self.water_until = 0.0
        self.coin_until = 0.0
        self.weather = None
        self.next_weather = time.time() + 5
        self.snow = None
        self.snow_manual = False
        self.butterfly = None
        self.next_butterfly = time.time() + random.uniform(10, 25) * 60
        self.cursor_play_done = False
        self.custom_skins = {}
        self.last_health = 0.0
        self.started = time.time()
        # 3-р багц: зан, хувирал, гижиг, атаархал, хоол, наалт, сүүдэр, салхи, бороо
        self.pers = fun.PERSONALITIES[self.st["personality"]]
        self.tickle_revs = deque(maxlen=12)
        self.tickle_dx = 0
        self.tickle_cooldown = 0.0
        self.prev_cursor = self.cursor
        self.hover_since = None
        self.click_times = deque(maxlen=80)
        self.last_pet = time.time()
        self.last_pout = 0.0
        self.fall_from = None
        self.land_until = 0.0
        self.blush_until = 0.0
        self.drum_until = 0.0
        self.paper_until = 0.0
        self.next_sleep_talk = time.time() + 60
        self.next_wind = 0.0
        self.peek_x = None
        self.food = None
        self.sticky = []
        self.shadow = None
        self.rain_playing = False
        self.next_print = 0.0

        # яриан бөмбөлөг
        self.bub = tk.Toplevel(self.root)
        self.bub.overrideredirect(True)
        self.bub.attributes("-topmost", True)
        self.bub.withdraw()
        self.bub_lbl = tk.Label(self.bub, text="", bg="#fffdf2", fg="#222", font=("Segoe UI", 10),
                                justify="left", wraplength=300, padx=8, pady=5, bd=1, relief="solid")
        self.bub_lbl.pack()
        self.bub_lbl.bind("<Button-1>", lambda e: self.hide_bubble())
        self.bub_until = 0.0

        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_motion)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        self.canvas.bind("<Double-Button-1>", lambda e: self.open_chat())
        self.canvas.bind("<Button-3>", self.show_menu)

        self.custom_skins = extras.load_custom_skins(SKINS_DIR, S)
        self.http = HttpApi(self.cfg, self.bus, self.http_status)
        self.http.start()
        self.build_menu()

        # унтарсан үед өнгөрсөн сануулгууд
        now = time.time()
        late = [r for r in self.st["reminders"] if r["due"] <= now]
        if late:
            self.st["reminders"] = [r for r in self.st["reminders"] if r["due"] > now]
            self.root.after(1500, lambda: self.alarm(
                "; ".join(r["msg"] for r in late) + " (хоцорсон сануулга)"))

        if self.st.get("shadow", True):
            self.set_shadow(True, announce=False)
        for note in list(self.st.get("notes", [])):
            self.show_sticky(note)
        self.root.lift()
        self.root.after(400, lambda: self.say(
            f"Сайн уу! Би {self.st['name']}. {self.pers['hello']} Давхар дарвал надтай ярилцаж болно."))
        if not self.st.get("gallery_hint"):  # шинэ дүрүүдийг нэг удаа танилцуулна
            self.st["gallery_hint"] = True
            self.root.after(9000, lambda: self.say(
                f"Шинэ дүрүүд ирлээ: муур, нохой, туулай, луу... нийт {len(characters.CHARACTERS)}! "
                "Баруун товч -> 'Дүр сонгох...'", 12000))
        self.root.after(40, self.tick)

    # ------------------------------------------------------------ helpers --
    def ground(self):
        g = self.wa[3] - self.CH + self.S
        if self.st["perch"] and isinstance(self.perch, tuple) and not self.drag and self.hide is None:
            left, top, right, _ = self.perch
            pg = top - self.CH + self.S
            cx = self.x + self.CW / 2
            # зөвхөн дээрээс буусан үед л цонхон дээр сууна
            if left + 4 <= cx <= right - 4 and self.wa[1] < pg < g and self.y <= pg + 2:
                return pg
        return g

    def perched(self):
        return self.ground() < self.wa[3] - self.CH + self.S

    def clamp_x(self, x):
        return max(self.vs[0], min(self.vs[2] - self.CW, x))

    def on_ground(self):
        return self.y >= self.ground() - 0.5

    def age_days(self):
        return (time.time() - self.st["born"]) / 86400.0

    def stage(self):
        d = self.age_days()
        return "baby" if d < 2 else ("child" if d < 10 else "adult")

    def focusing(self):
        return time.time() < self.st.get("focus_until", 0)

    def tsagaan_sar(self):
        if time.time() < getattr(self, "ts_preview_until", 0):
            return 1
        return fun.tsagaan_sar_day(self.cfg)

    def current_hat(self):
        if self.focusing():
            return None  # чихэвч зүүсэн
        if self.tsagaan_sar() is not None and self.st.get("hat", "auto") == "auto":
            return "tsagaan_sar"
        hat = self.st.get("hat", "auto")
        if hat != "auto":
            return None if hat == "none" else hat
        lt = time.localtime()
        md = (lt.tm_mon, lt.tm_mday)
        if md >= (12, 20) or md <= (1, 5):
            return "santa"
        if (7, 10) <= md <= (7, 15):
            return "naadam"
        born = time.localtime(self.st["born"])
        if (born.tm_mon, born.tm_mday) == md and self.age_days() > 300:
            return "party"
        if self.stage() == "adult" and self.st["stats"]["joy"] > 90:
            return "crown"
        return None

    def species(self):
        """Одоогийн дүрийн түлхүүр. Устсан зураг, танихгүй дүр бол Бөнжгөр."""
        sp = self.st.get("species", "blob")
        if sp.startswith("custom:"):
            return sp if sp[7:] in self.custom_skins else "blob"
        return sp if sp in characters.CHARACTERS else "blob"

    def char(self):
        """Одоогийн дүрийн тодорхойлолт (үг хэллэг, дуу, зан). Өөрийн зурагт Бөнжгөрийнх."""
        return characters.get(self.species())

    def colors(self):
        ch = self.char()
        # "төрөлх" сэдэв = дүрийн өөрийн өнгө; бусад сэдэв нь бие/хүрээ/хацрыг л солино
        body, dark, cheek = THEMES.get(self.st["theme"]) or (ch["pal"]["B"], ch["pal"]["D"], ch["pal"]["P"])
        if self.st.get("sick"):
            body, dark = mix(body, "#9cc46b", 0.55), mix(dark, "#4f6b2a", 0.4)
        if getattr(self, "sun_glow", False):  # нар мандах/жаргах үеийн улбар туяа
            body, dark = mix(body, "#ff9e5e", 0.28), mix(dark, "#8a3d1a", 0.2)
        col = characters.palette(self.species(), (body, dark, cheek))
        col["A"] = "#ffb703" if self.stage() == "adult" else "#ffd166"
        return col

    def pick_hideout(self):
        """Нуугдах газар сонгоно: ойрын нээлттэй цонхны хажуу ирмэгийн ард, олдохгүй бол дэлгэцийн ирмэг.
        deep = бараг бүтэн нуугдсан x, out = цухуйх зай, inward = цухуйхдаа харах зүг."""
        S, CW, body = self.S, self.CW, 16 * self.S
        g = self.wa[3] - self.CH + S  # газар дээр зогсох үеийн y
        face_top, face_bot = g + self.oy + 5 * S, g + self.oy + 11 * S
        cx = self.x + CW / 2
        best = None
        try:
            wins = hiding_windows()
        except Exception:
            wins = []
        for hwnd, left, top, right, bottom in wins:
            if top > face_top or bottom < face_bot:  # цонх нүүрийг халхлах өндөрт байх ёстой
                continue
            for edge, side in ((right, 1), (left, -1)):  # side=1: цонхны баруун ирмэгээс цухуйна
                if not self.wa[0] + body <= edge <= self.wa[2] - body:
                    continue  # цухуйх зай дэлгэцэнд багтахгүй
                if window_at(edge - side * 12, (face_top + face_bot) / 2) != hwnd:
                    continue  # тэр ирмэгийг өөр цонх дарсан
                if best is None or abs(edge - cx) < best[0]:
                    best = (abs(edge - cx), hwnd, edge, side, (left, top, right, bottom))
        if best:
            _, hwnd, edge, side, rect = best
            deep = edge - self.ox - body * (0.85 if side > 0 else 0.15)
            return {"deep": deep, "out": side * body * 0.42, "inward": side, "hwnd": hwnd, "rect": rect}
        if cx < (self.vs[0] + self.vs[2]) / 2:
            return {"deep": self.vs[0] - CW * 0.62, "out": CW * 0.24, "inward": 1, "hwnd": None}
        return {"deep": self.vs[2] - CW * 0.38, "out": -CW * 0.24, "inward": -1, "hwnd": None}

    def hide_step(self, now, act):
        """Нуугдах газар руугаа очиж нуугдаад, хааяа цухуйж харна. Тик бүрд дуудна."""
        CW = self.CW
        if self.home_x is None:
            self.home_x = self.clamp_x(self.x)
        h = self.hide
        if h and h["hwnd"] and now >= self.hide_check:  # цонх хөдөлсөн, хаагдсан бол шинэ газар хайна
            self.hide_check = now + 1.0
            hw = h["hwnd"]
            if not user32.IsWindow(hw) or not _hideable(hw) or _frame_rect(hw) != h["rect"]:
                h = None
        if h is None:
            h = self.hide = self.pick_hideout()
            self.last_key = None
        tx = h["deep"] + (h["out"] if int(now) % 9 >= 6 else 0)  # 9 секунд тутмын 3-т нь цухуйна
        d = tx - self.x
        if abs(d) > CW * 0.4:  # нуугдах газар руугаа алхаж байна
            self.act = "walk"
            self.facing = 1 if d > 0 else -1
            self.x += max(-5.0, min(5.0, d)) * self.S / 5
            return
        self.act = act
        self.facing = h["inward"]
        if abs(d) > 1:
            self.x += max(-1.5, min(1.5, d)) * self.S / 5  # аажуухан цухуйж, буцаж нуугдана

    def hide_clip(self):
        """Цонхны ард орсон хэсэг (canvas координат) — зурахгүй орхино. Нуугдаагүй бол None."""
        h = self.hide
        if not h or not h["hwnd"] or self.drag:
            return None
        left, top, right, bottom = h["rect"]
        x0, x1 = max(0, int(left - self.x)), min(self.CW, int(right - self.x))
        y0, y1 = max(0, int(top - self.y)), min(self.CH, int(bottom - self.y))
        return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None

    def unhide(self):
        """Нуугдсан бол өмнө байсан газар руугаа буцаж гарч ирнэ."""
        if self.home_x is not None:
            home, self.home_x, self.hide = self.home_x, None, None
            self.last_key = None
            self.walk_to(home, 3.5, cmd=True)

    def touch(self):
        """Хэрэглэгч тэжээврийг тоолоо. Гуниглаж байсан бол сэргээд True буцаана."""
        self.ignored_secs = 0.0
        if not self.lonely:
            return False
        self.lonely = False
        self.last_key = None
        self.unhide()
        s = self.st["stats"]
        s["joy"] = min(100, s["joy"] + 15)
        self.heart_until = time.time() + 4
        self.hop(1.0)
        self.say(random.choice(["Өө! Чи намайг санасан уу? Баярлалаа!", "Чи ирлээ! Би чамайг хүлээж байсан.",
                                "Яг одоо л гуниглахаа болилоо!"]), 4000)
        self.sound("happy")
        return True

    def cursor_over_me(self):
        cx, cy = self.cursor
        return self.x <= cx <= self.x + self.CW and self.y <= cy <= self.y + self.CH

    def hop(self, power=1.0):
        if self.on_ground():
            self.vy = -11.0 * power * self.char().get("hop", 1.0) * self.S / 5

    def sound(self, name):
        if self.st.get("sound", True):
            play_sound(name, self.char().get("sound") if name == "happy" else None)

    def say(self, text, ms=None):
        if not text:
            return
        ms = ms or max(3000, 55 * len(text) + 1500)
        self.bub_lbl.config(text=text)
        self.bub.deiconify()
        self.bub.lift()
        self.bub_until = time.time() + ms / 1000.0
        self.place_bubble()

    def hide_bubble(self):
        self.bub.withdraw()
        self.bub_until = 0

    def place_bubble(self):
        self.bub.update_idletasks()
        bw, bh = self.bub.winfo_reqwidth(), self.bub.winfo_reqheight()
        bx = int(self.x + self.CW / 2 - bw / 2)
        bx = max(self.vs[0], min(self.vs[2] - bw, bx))
        by = int(self.y + self.oy - bh - 2)
        by = max(self.wa[1], by)
        geom = f"+{bx}+{by}"
        if self.bub.winfo_geometry().split("+", 1)[-1] != geom[1:]:
            self.bub.geometry(geom)

    # thread хооронд: бусад thread-ээс tkinter-т хүрэхдээ үүнийг ашиглана
    def call_soon(self, fn):
        self.main_q.put(fn)

    def drain_queues(self):
        for _ in range(20):
            try:
                fn = self.main_q.get_nowait()
            except queue.Empty:
                break
            try:
                fn()
            except Exception:
                log_error()
        for _ in range(5):
            try:
                evt = self.bus.get_nowait()
            except queue.Empty:
                break
            self.handle_event(evt)

    def handle_event(self, evt):
        kind, text = evt.get("kind"), evt.get("text", "")
        if kind == "good":
            self.start_cmd_act("dance", 4)
            self.heart_until = time.time() + 3
            self.say(text, 8000)
            self.sound("good")
        elif kind == "bad":
            self.start_cmd_act("sad", 4)
            self.bang_until = time.time() + 4
            self.say(text, 12000)
            self.sound("bad")
        elif kind == "alert":
            self.alarm(text)
        else:
            self.say(text)
        self.chat_append("sys", text)

    def http_status(self):
        s = self.st["stats"]
        return {"name": self.st["name"], "act": self.act, "mode": self.mode,
                "stats": {k: round(v) for k, v in dict(s).items()},
                "sick": bool(self.st.get("sick")), "stage": self.stage(),
                "todos": len(self.st["todos"]), "reminders": len(self.st["reminders"]),
                "species": self.species(), "coins": self.st.get("coins", 0), "frozen": bool(FROZEN)}

    # --------------------------------------------------------------- loop --
    def tick(self):
        try:
            now = time.time()
            dt = min(now - self.last_tick, 1.0)
            self.last_tick = now
            self.frame += 1
            self.drain_queues()
            self.poll_input(now)
            if self.frame % 8 == 0:
                self.update_geometry_info()
            if now >= self.next_slow:
                self.next_slow = now + 1.0
                self.slow_tasks(now)
            self.update_stats(dt, now)
            self.think(now)
            self.physics(now)
            if self.ball:
                self.ball.step()
            if self.food:
                self.food_step(now)
            if self.snow:
                self.snow.step(self.frame)
            if self.butterfly:
                self.butterfly.step(self.frame, self.x + self.CW / 2, self.y)
                if self.butterfly.gone():
                    self.butterfly.destroy()
                    self.butterfly = None
            self.render(now)
        except Exception:
            log_error()
        self.root.after(40, self.tick)

    def update_geometry_info(self):
        self.vs = virtual_screen()
        self.wa = monitor_work_area(self.x + self.CW / 2, self.y + self.CH / 2)
        p = perch_window()
        if p != "own":
            self.perch = p

    def poll_input(self, now):
        self.cursor = cursor_pos()
        self.user_idle = idle_seconds()
        for vk in range(0x08, 0xFF):
            down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
            if down and not self.prev_keys[vk]:
                self.key_times.append(now)  # зөвхөн цаг хугацааг хадгална
                if vk >= 0x08 and vk not in (0x10, 0x11, 0x12, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5):
                    self.key_count += 1
                    self.last_key_at = now
                    if self.key_count % 3 == 0:  # дэлгэцнээс жижиг "үсэг" хөвж гарна
                        self.type_bits.append((now, random.randrange(3)))
            self.prev_keys[vk] = down
        while self.key_times and now - self.key_times[0] > 2.0:
            self.key_times.popleft()
        self.key_rate = len(self.key_times)
        self.typing = self.st["mimic_typing"] and self.key_rate >= 2

        self.check_tickle(now)
        lmb = bool(user32.GetAsyncKeyState(0x01) & 0x8000)
        if lmb and not self.prev_lmb and not self.cursor_over_me():
            self.click_times.append(now)  # атаархлын тоолуур (зөвхөн цаг)
        if lmb and not self.prev_lmb and self.drag is None and not self.cursor_over_me():
            # чиний товшилтыг дуурайна: харна, давхар товшвол үсэрнэ
            if self.act != "sleep":
                self.facing = 1 if self.cursor[0] > self.x + self.CW / 2 else -1
                if now - self.last_click < 0.4:
                    self.hop(0.8)
                else:
                    self.surprise_until = now + 0.18
            self.last_click = now
        self.prev_lmb = lmb

    def check_tickle(self, now):
        """Хулганыг тэжээвэр дээр хурдан нааш цааш хөдөлгөвөл гижигдэнэ."""
        cx, cy = self.cursor
        over = self.cursor_over_me() and not self.drag
        dx = cx - self.prev_cursor[0]
        self.prev_cursor = self.cursor
        if not over:
            self.hover_since = None
            self.tickle_dx = 0
            return
        if self.hover_since is None:
            self.hover_since = now
        if abs(dx) >= 3:
            sign = 1 if dx > 0 else -1
            if self.tickle_dx and sign != self.tickle_dx:
                self.tickle_revs.append(now)
            self.tickle_dx = sign
        recent = [t for t in self.tickle_revs if now - t < 1.3]
        if (len(recent) >= 5 and now > self.tickle_cooldown and self.act not in ("sleep", "drag")
                and not self.cmd_act):
            self.tickle_cooldown = now + 5
            self.tickle_revs.clear()
            self.start_cmd_act("tickle", 2.5)
            s = self.st["stats"]
            s["joy"] = min(100, s["joy"] + 6)
            self.bump("tickles")
            self.touch()
            self.blush_until = now + 3
            self.last_pet = now
            if self.st["personality"] == "shy":
                self.say(random.choice(["Хи хи... и-ичмээр юм!", "Б-болиоч... хи хи!"]), 2000)
            else:
                self.say(random.choice(["Хи хи хи! Гижигтэй байна!", "Ха ха! Болиоч!", "Хи хи, дахиад!"]), 2000)
            self.sound("happy")

    def once_per_day(self, key):
        today = time.strftime("%Y-%m-%d")
        if self.flags.get(key) == today:
            return False
        self.flags[key] = today
        return True

    def slow_tasks(self, now):
        lt = time.localtime(now)
        active = self.user_idle < 60
        # сануулга
        due = [r for r in self.st["reminders"] if r["due"] <= now]
        if due:
            self.st["reminders"] = [r for r in self.st["reminders"] if r["due"] > now]
            for r in due:
                if r.get("kind") == "alarm":
                    self.wake_alarm(r["msg"])
                else:
                    self.alarm(r["msg"])
            save_state(self.st)
        quiet = self.focusing()
        self.fun_tasks(now, lt, active, quiet)
        # идэвхтэй апп
        if self.st["mimic_apps"] and not quiet:
            app = foreground_app()
            if app and app != self.last_app and app not in SKIP_APPS:
                self.last_app = app
                if now - self.last_app_talk > 25 and self.act != "sleep" and not self.cmd_act:
                    for keys, phrases in APP_TALK:
                        if any(k in app for k in keys):
                            self.say(random.choice(phrases))
                            self.last_app_talk = now
                            if keys[0] == "spotify":
                                self.start_cmd_act("dance", 5)
                            break
        # ажлын завсарлага
        if active:
            self.work_secs += 1
            if self.act != "sleep" and not quiet:
                self.ignored_secs += 1  # зөвхөн хэрэглэгч байгаа үеийг тоолно: холдоод ирэхэд гомдохгүй
        elif self.user_idle > 300:
            self.work_secs = 0
        if self.work_secs >= 50 * 60:
            self.work_secs = 0
            self.say("50 минут тасралтгүй ажиллалаа. 5 минут завсарлаад сунгалт хийгээрэй!", 12000)
            self.sound("happy")
            self.hop()
        # өдөр / шөнө / баасан
        if active and self.act != "sleep":
            if (lt.tm_hour >= 22 or lt.tm_hour < 5) and self.once_per_day("night"):
                self.say("Орой болж байна... Унтах цаг боллоо. Маргааш үргэлжлүүлье!", 8000)
            if lt.tm_wday == 4 and lt.tm_hour >= 17 and self.once_per_day("friday"):
                self.start_cmd_act("dance", 6)
                self.say("Баасан гараг! Амралт ойртлоо!")
            weather_ready = (self.weather or not self.cfg.get("weather", {}).get("enabled")
                             or now - self.started > 30)
            if 6 <= lt.tm_hour < 11 and weather_ready and self.once_per_day("morning"):
                self.say(self.morning_briefing(lt), 14000)
            if lt.tm_hour == 21 and self.once_per_day("journal_prompt"):
                self.journal_until = now + 3 * 3600  # энэ хооронд чатад бичсэн урт өгүүлбэр тэмдэглэлд орно
                self.say("Өнөөдөр ямар өдөр байв? Давхар дарж надад бичээд өгөөрэй, тэмдэглэлд хадгалъя.", 12000)
        self.daily_login()
        if not quiet:
            self.health_tasks(now, active)
        self.weather_tasks(now)
        if (self.butterfly is None and now >= self.next_butterfly and active and self.mode == "free" and not quiet
                and self.act in ("idle", "walk") and self.st["stats"]["energy"] > 30):
            lo, hi = (10, 25) if self.st["personality"] == "playful" else (20, 45)
            self.next_butterfly = now + random.uniform(lo, hi) * 60
            self.start_butterfly()
        self.check_achievements()
        # өсөлт
        stage = self.stage()
        if self.st.get("stage") != stage:
            if self.st.get("stage") is not None:
                blob = self.species() == "blob"  # антен зөвхөн Бөнжгөрт ургана
                self.say({"child": "Би томорлоо!" + (" Одоо антентай боллоо!" if blob else ""),
                          "adult": "Би насанд хүрлээ!" + (" Антен минь алтан өнгөтэй боллоо." if blob else "")
                          }.get(stage, ""), 8000)
                self.start_cmd_act("dance", 5)
            self.st["stage"] = stage
        # хайхрахгүй бол өвдөнө
        s = self.st["stats"]
        if s["hunger"] <= 0.5 or s["joy"] <= 0.5:
            if not self.st.get("neglect_since"):
                self.st["neglect_since"] = now
            elif not self.st.get("sick") and now - self.st["neglect_since"] > 2 * 3600:
                self.st["sick"] = True
                self.say("Өвдөж байна... Баруун товч -> 'Эм өгөх'", 10000)
        else:
            self.st["neglect_since"] = None
        # гуйлт
        if now - self.last_nag > 600 and self.act != "sleep" and not quiet:
            if self.st.get("sick"):
                self.say("Өвдөж байна... эм өгөөч.")
                self.last_nag = now
            elif s["hunger"] < 25:
                self.say("Өлсөж байна... (баруун товч -> Хооллох)")
                self.last_nag = now
            elif s["joy"] < 25:
                self.say("Уйдаж байна, надтай тоглооч!")
                self.last_nag = now
        # бөмбөг тоглоом 2 минутаас удвал дуусна
        if self.ball and now - self.ball.started > 120:
            self.stop_ball("Ядарлаа, бөмбөг хангалттай!")
        if now >= self.next_save:
            self.next_save = now + 30
            self.st["x"] = int(self.x)
            save_state(self.st)
        if now >= self.next_top:
            self.next_top = now + 10
            self.root.attributes("-topmost", True)
            self.root.lift()

    def update_stats(self, dt, now):
        s = self.st["stats"]
        m = dt / 60.0
        if self.act == "sleep":
            s["energy"] += 3.0 * m
            s["hunger"] -= 0.25 * m
        else:
            s["energy"] -= (0.25 + (0.1 if self.typing else 0) + (0.6 if self.ball else 0)) * m * self.pers["energy"]
            s["hunger"] -= 0.5 * m
            s["joy"] -= (0.35 if not self.ball else -2.0) * m
        for k in s:
            s[k] = max(0.0, min(100.0, s[k]))

    # --------------------------------------------- daily / health / fun --
    def morning_briefing(self, lt):
        parts = [f"Өглөөний мэнд! Өнөөдөр {WEEKDAYS[lt.tm_wday]} гараг."]
        w = self.weather
        if w:
            rng = f" (өдөртөө {w['tmin']:.0f}..{w['tmax']:.0f}°)" if w.get("tmax") is not None else ""
            parts.append(f"{self.cfg.get('weather', {}).get('city', '')}: {w['desc']}, одоо {w['temp']:.0f}°{rng}.")
            if w["kind"] in ("rain", "storm"):
                parts.append("Шүхрээ мартуузай!")
            elif w["temp"] < -15:
                parts.append("Маш хүйтэн байна, дулаан хувцаслаарай!")
        today = [r for r in self.st["reminders"] if time.localtime(r["due"])[:3] == lt[:3]]
        if today:
            parts.append(f"Өнөөдөр {len(today)} сануулга байна.")
        if self.st["todos"]:
            parts.append(f"Хийх ажил: {len(self.st['todos'])}.")
        return " ".join(parts)

    def daily_login(self):
        today = time.strftime("%Y-%m-%d")
        if self.st.get("last_day") == today:
            return
        yesterday = time.strftime("%Y-%m-%d", time.localtime(time.time() - 86400))
        c = self.st.setdefault("counters", {})
        c["streak"] = c.get("streak", 0) + 1 if self.st.get("last_day") == yesterday else 1
        self.st["last_day"] = today
        self.add_coins(3)
        self.root.after(6000, lambda: self.say(f"Өдрийн бэлэг: +3 зоос! (дараалсан {c['streak']} өдөр)"))

    def health_tasks(self, now, active):
        if self.user_idle > 300:  # холдсон бол нүдний цагийг дахин эхлүүлнэ
            self.next_eyes = now + 20 * 60
        if not active or self.act == "sleep" or self.cmd_act or now - self.last_health < 120:
            return
        if self.st.get("health_water", True) and now >= self.next_water:
            self.next_water = now + 60 * 60
            self.last_health = now
            self.water_until = now + 180
            self.say("Ус уух цаг боллоо! Уусныхаа дараа намайг нэг дараарай.", 12000)
            self.sound("happy")
        elif self.st.get("health_eyes", True) and now >= self.next_eyes:
            self.next_eyes = now + 20 * 60
            self.last_health = now
            self.start_cmd_act("rest", 20)
            self.say("20-20-20: дэлгэцээс хараагаа салгаад 20 секунд 6 метрийн цаана хараарай. "
                     "Би ч нүдээ аньж байя.", 20000)

    # ------------------------------------------------------ 3-р багц --
    def fun_tasks(self, now, lt, active, quiet):
        s = self.st["stats"]
        # төвлөрөх горим дууссан
        fu = self.st.get("focus_until", 0)
        if fu and now >= fu:
            self.st["focus_until"] = 0
            self.last_key = None
            mins = self.st.pop("focus_mins", 25)
            self.bump("focus")
            self.add_coins(3)
            self.start_cmd_act("dance", 5)
            self.heart_until = now + 3
            self.say(f"Гайхалтай! {mins} минут төвлөрлөө. Одоо жаахан амраарай. +3 зоос", 12000)
            self.sound("good")
        # нар мандах / жаргах туяа
        wc = self.cfg.get("weather", {})
        sun = fun.sun_times(wc.get("lat", 47.92), wc.get("lon", 106.92), now)
        glow = bool(sun and any(abs(now - t) < 25 * 60 for t in sun))
        if glow != getattr(self, "sun_glow", False):
            self.sun_glow = glow
            self.last_key = None
            if glow and active and not quiet and self.act != "sleep":
                self.say("Нар мандаж байна... ямар гоё!" if now < sun[0] + 3600 else "Нар жаргаж байна... гоё өнгө!")
        # Цагаан сар
        ts = fun.tsagaan_sar_day(self.cfg, now)
        if ts is not None and active and self.act != "sleep" and self.once_per_day("tsagaan_sar"):
            msg = ("Өнөөдөр битүүн! Бууз чимхэх цаг боллоо!" if ts == 0
                   else "Сар шинэдээ сайхан шинэлээрэй! Амар сайн уу?")
            self.say(msg, 10000)
            self.start_cmd_act("dance", 5)
            self.sound("good")
        # унтаж байхдаа бувтнана
        if self.act == "sleep" and now >= self.next_sleep_talk:
            self.next_sleep_talk = now + random.uniform(70, 160)
            if not quiet and random.random() < 0.6:
                self.say(random.choice(fun.SLEEP_TALK), 2500)
        # атаархал: их товшоод удаан илбээгүй бол гомдоно
        if (active and not quiet and not self.cmd_act and self.act not in ("sleep", "drag")
                and now - self.last_pet > 600 and now - self.last_pout > 1800):
            recent = sum(1 for t in self.click_times if now - t < 60)
            if recent >= 30:
                self.last_pout = now
                self.start_cmd_act("pout", 60)  # нуугдах газар руугаа очих, цухуйх хугацаатай
                self.say("Хм! Намайг огт тоохгүй байна...", 4000)
        # гуниглах: удаан тоохгүй бол суугаад нулимс унагана, илбэх/ярих хүртэл сэргэхгүй
        limit = float(self.cfg.get("lonely_minutes", 10)) * 60
        if (not self.lonely and limit > 0 and self.ignored_secs >= limit and active and not quiet
                and self.act not in ("sleep", "drag") and not self.cmd_act and not self.ball):
            self.start_lonely()
        elif self.lonely and active and not quiet and self.act == "lonely" and now >= self.next_sigh:
            self.next_sigh = now + random.uniform(180, 360)
            s["joy"] = max(0, s["joy"] - 3)
            self.say(random.choice(["...(санаа алдав)", "Намайг мартчихсан юм болов уу...", "Ганцаараа уйтгартай байна...",
                                    "Нэг илээд өгөөч..."]), 4000)
        # зан чанар
        if active and not quiet and self.act == "idle" and not self.cmd_act and random.random() < 0.004:
            p = self.st["personality"]
            if p == "lazy":
                self.say(random.choice(fun.YAWNS), 2500)
            elif p == "playful" and s["energy"] > 30:
                self.start_cmd_act("play", 3)
            elif p == "shy" and self.mode == "free" and not self.perched():
                self.start_peek()
        # дүр бүр өөрийн хэлээр хааяа нэг үг хэлнэ (мяу, хав, вааг...)
        elif active and not quiet and self.act == "idle" and not self.cmd_act and random.random() < 0.004:
            self.say(random.choice(self.char()["idle"]), 2500)
        # салхи (цаг агаар асаалттай, 8 м/с-ээс их)
        w = self.weather
        if (w and w.get("wind", 0) >= 8 and active and not quiet and now >= self.next_wind
                and self.act in ("idle", "walk") and not self.cmd_act):
            self.next_wind = now + 25 * 60
            self.start_wind()
        # борооны чимээ
        want_rain = bool(self.st.get("rain_sound") and w and w["kind"] in ("rain", "storm")
                         and not quiet) or getattr(self, "rain_manual", False)
        if want_rain != self.rain_playing:
            self.play_rain(want_rain)

    def wake_alarm(self, msg):
        if self.act == "sleep":
            self.wake()
        self.start_cmd_act("dance", 10)
        self.drum_until = time.time() + 10
        self.say(f"⏰ {msg} Босоорой! Бум бум бум!", 20000)
        self.sound("alert")
        self.root.after(1500, lambda: self.sound("alert"))
        self.root.after(3000, lambda: self.sound("alert"))
        if self.st.get("voice"):
            extras.speak(msg)

    def start_focus(self, mins):
        mins = max(1, min(180, int(mins)))
        self.st["focus_until"] = time.time() + mins * 60
        self.st["focus_mins"] = mins
        self.last_key = None
        if self.act == "sleep":
            self.wake()
        self.hide_bubble()
        return f"🎧 {mins} минут төвлөрье. Би чимээгүй байна. (болиулах: 'төвлөр болих')"

    def stop_focus(self):
        if not self.focusing():
            return "Төвлөрөх горим асаагүй байна."
        self.st["focus_until"] = 0
        self.last_key = None
        return "За, төвлөрөх горимоос гарлаа."

    def start_lonely(self):
        self.lonely = True
        self.next_sigh = time.time() + random.uniform(180, 360)
        self.target_x = None
        self.last_key = None
        self.say(random.choice(["Намайг огт тоохгүй байна... гунигтай байна.", "Чи намайг мартчихсан уу...",
                                "Би энд байгаа шүү дээ... (гуниглав)"]), 6000)
        self.sound("bad")

    def start_wind(self):
        if self.act == "sleep":
            self.wake()
        self.wind_dir = random.choice([-1, 1])
        self.start_cmd_act("wind", 12)
        self.say("Салхи! Үлээлгэчихлээ... зууралдъя!", 3000)

    def start_peek(self):
        """Ичимхий: дэлгэцийн ирмэгт очиж хагас нуугдаад шагайна."""
        left_edge = abs(self.x - self.vs[0]) < abs(self.x - (self.vs[2] - self.CW))
        self.peek_x = self.vs[0] - self.CW * 0.45 if left_edge else self.vs[2] - self.CW * 0.55
        self.start_cmd_act("peek", 18)

    def spawn_food(self):
        if self.food:
            return "Алим аль хэдийн байна. Чирээд над дээр тавиарай!"
        if self.act == "sleep":
            self.wake()
        cx = self.x + self.CW + 20 if self.x + self.CW + 80 < self.vs[2] else self.x - 60
        self.food = fun.Food(self.root, self.S, cx, self.y - 40, monitor_work_area)
        self.root.lift()
        return "Алим! Чирээд над дээр тавиарай, эсвэл газар унагаавал очоод идье."

    def food_step(self, now):
        f = self.food
        f.step()
        if f.drag:
            return
        fx, fy = f.center()
        over = self.x + self.S * 3 <= fx <= self.x + self.CW - self.S * 3 and self.y <= fy <= self.y + self.CH
        if over or now - f.started > 120:
            f.destroy()
            self.food = None
            if over:
                self.touch()
                self.start_cmd_act("eat", 3)  # цадалт finish_cmd_act-д нэмэгдэнэ
                self.bump("hand_feeds")

    def set_shadow(self, on, announce=True):
        self.st["shadow"] = bool(on)
        if on and not self.shadow:
            sh = fun.Shadow(self.root, self.S)
            if sh.ok:
                self.shadow = sh
                self.root.lift()
            elif announce:
                self.say("Сүүдэр гаргаж чадсангүй :(")
        elif not on and self.shadow:
            self.shadow.destroy()
            self.shadow = None

    def update_shadow(self):
        sh = self.shadow
        if not sh:
            return
        ground_feet = self.ground() + self.oy + 16 * self.S
        feet = self.y + self.oy + 16 * self.S
        h = max(0.0, ground_feet - feet)
        if self.drag or h > 500 or self.hide_clip():
            sh.hide()
            return
        base = 0.8 if self.char().get("floats") else 1.0  # хөвдөг дүрийн сүүдэр жижиг
        sh.place(self.x + self.CW / 2, ground_feet - self.S * 0.6, base - h / 260.0)

    def show_sticky(self, note):
        def on_close(sn):
            if sn in self.sticky:
                self.sticky.remove(sn)
            self.st["notes"] = [n for n in self.st.get("notes", []) if n is not sn.note]
            save_state(self.st)

        self.sticky.append(fun.StickyNote(self.root, note, lambda: save_state(self.st), on_close))

    def add_sticky(self, text):
        x = int(max(self.wa[0], min(self.wa[2] - 200, self.x + self.CW / 2 - 90)))
        y = int(max(self.wa[1], self.y - 110 - 30 * (len(self.sticky) % 4)))
        note = {"text": text.strip()[:300], "x": x, "y": y, "t": time.time()}
        self.st.setdefault("notes", []).append(note)
        self.show_sticky(note)
        self.paper_until = time.time() + 2.5
        self.hop(0.6)
        save_state(self.st)
        return "Наалт цаас наалаа! Чирж зөөж, × дарж хаана."

    def play_rain(self, on):
        if not winsound:
            return
        try:
            if on:
                path = fun.make_rain_wav(os.path.join(DATA_DIR, "rain.wav"))
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP)
            else:
                winsound.PlaySound(None, winsound.SND_PURGE)
            self.rain_playing = on
        except Exception:
            log_error()
            self.rain_playing = on

    def weather_tasks(self, now):
        wc = self.cfg.get("weather", {})
        if not wc.get("enabled"):
            if self.snow and not self.snow_manual:
                self.set_snow(False)
            return
        if now < self.next_weather:
            return
        self.next_weather = now + 30 * 60
        lat, lon = wc.get("lat"), wc.get("lon")

        def work():
            try:
                w = extras.fetch_weather(lat, lon)
            except Exception:
                return
            self.call_soon(lambda: self.on_weather(w))

        threading.Thread(target=work, daemon=True, name="tamapet-weather").start()

    def on_weather(self, w):
        old, self.weather = self.weather, w
        self.last_key = None
        if w["kind"] == "snow" and not self.snow:
            self.set_snow(True, manual=False)
        elif w["kind"] != "snow" and self.snow and not self.snow_manual:
            self.set_snow(False)
        if old and old["kind"] != w["kind"] and w["kind"] in ("rain", "snow", "storm"):
            self.say(f"Гадаа {w['desc']} боллоо!")

    def toggle_weather(self, on):
        self.cfg.setdefault("weather", {})["enabled"] = bool(on)
        save_config(CONFIG_FILE, self.cfg)
        if on:
            self.next_weather = 0
            city = self.cfg["weather"].get("city", "")
            self.say(f"Цаг агаар асаалаа ({city}). Хотоо солих бол config.json-д lat/lon-оо засаарай.")
        else:
            self.weather = None
            self.last_key = None
            self.say("Цаг агаар унтраалаа.")

    def set_snow(self, on, manual=True):
        if on and not self.snow:
            s = extras.Snow(self.root, self.wa)
            if not s.ok:
                self.say("Цас оруулж чадсангүй :(")
                return
            self.snow, self.snow_manual = s, manual
            self.root.lift()
        elif not on and self.snow:
            self.snow.destroy()
            self.snow, self.snow_manual = None, False

    def start_butterfly(self):
        if self.butterfly:
            return "Эрвээхэй аль хэдийн нисч байна!"
        if self.act == "sleep":
            self.wake()
        self.butterfly = extras.Butterfly(self.root, self.S, self.wa)
        self.say("Эрвээхэй!", 1500)
        return "Эрвээхэй дуудлаа!"

    def add_coins(self, n, msg=None):
        self.st["coins"] = self.st.get("coins", 0) + n
        self.coin_until = time.time() + 1.5
        if msg:
            self.say(msg)

    def bump(self, key, n=1):
        c = self.st.setdefault("counters", {})
        c[key] = c.get(key, 0) + n

    def check_achievements(self):
        c = self.st.get("counters", {})
        have = self.st.setdefault("achievements", [])
        for aid, name, key, need, reward in extras.ACHIEVEMENTS:
            if aid not in have and c.get(key, 0) >= need:
                have.append(aid)
                self.add_coins(reward)
                self.say(f"Амжилт нээгдлээ: \"{name}\"! +{reward} зоос", 8000)
                self.start_cmd_act("dance", 3)
                self.sound("good")
                return  # нэг удаад нэгийг л зарлана

    def shop_entry(self, item):
        """-> (нэр, үнэ) эсвэл None. Дүрийн үнэ characters.py-д, бусад нь extras.SHOP-д."""
        if item.startswith("species:"):
            ch = characters.CHARACTERS.get(item[8:])
            return (ch["label"] + " дүр", ch["price"]) if ch else None
        return next(((name, price) for i, name, price in extras.SHOP if i == item), None)

    def owns(self, item):
        entry = self.shop_entry(item)
        return not entry or not entry[1] or item in self.st.get("owned", [])

    def buy(self, item):
        entry = self.shop_entry(item)
        if not entry:
            return
        name, price = entry
        bought = not self.owns(item)
        if bought:
            coins = self.st.get("coins", 0)
            if coins < price:
                self.say(f"Зоос хүрэхгүй байна: {coins}/{price}. Ажил дуусгах, тоглох, ус уух зэргээр цуглуулаарай!")
                return
            self.st["coins"] = coins - price
            self.st.setdefault("owned", []).append(item)
            self.say(f"{name} худалдаж авлаа! Үлдэгдэл: {self.st['coins']} зоос")
            self.sound("good")
            self.heart_until = time.time() + 2
        kind, val = item.split(":", 1)
        if kind == "hat":
            self.set_hat(val)
        elif kind == "theme":
            self.set_theme(val)
        elif kind == "species":
            self.set_species(val, announce=not bought)  # авсан үед "худалдаж авлаа" гэсэн үг нь үлдэнэ
        save_state(self.st)
        self.build_menu()

    def set_species(self, sp, announce=True):
        if sp == self.st.get("species"):
            return
        self.st["species"] = sp
        self.st["theme"] = characters.NATURAL  # шинэ дүр өөрийн өнгөөр гарч ирнэ; Төрх -> Өнгө-өөр будаж болно
        self.last_key = None
        if announce:
            if self.act == "sleep":
                self.wake()
            self.heart_until = time.time() + 2
            self.hop(0.9)
            self.say(self.char()["hello"] if not sp.startswith("custom:") else "Шинэ дүр төрх минь таалагдаж байна уу?")
            self.sound("happy")

    def save(self):
        save_state(self.st)

    def open_gallery(self):
        if self.gallery is not None and self.gallery.alive():
            self.gallery.lift()
            return
        self.gallery = gallery.Gallery(self, build_sprite)

    # ------------------------------------------------------------- brain --
    def think(self, now):
        s = self.st["stats"]
        if self.drag:
            return
        if self.act == "sleep":
            if self.sleep_reason == "idle" and self.user_idle < 2:
                self.wake("Буцаад ирлээ! Чамайг хүлээж байсан.")
            elif self.sleep_reason == "tired" and s["energy"] >= 95:
                self.wake("Сайхан унтлаа!")
            return
        if self.cmd_act:
            if now < self.act_until:
                self.do_cmd_act()
                return
            self.finish_cmd_act()
        if self.ball:
            self.chase_ball(now)
            return
        if self.food and not self.food.drag and self.food.on_ground():
            d = self.food.center()[0] - (self.x + self.CW / 2)
            self.facing = 1 if d > 0 else -1
            self.act = "walk"
            step = min(abs(d), 4.0 * self.S / 5)
            self.x = self.clamp_x(self.x + (step if d > 0 else -step))
            return
        if self.butterfly and not self.typing:
            self.chase_butterfly(now)
            return
        if self.user_idle > self.pers["idle_sleep"] and self.on_ground() and not self.focusing():
            self.sleep("idle")
            return
        if s["energy"] < 8:
            self.sleep("tired", "Ядарлаа... жаахан унтъя.")
            return
        cx = self.cursor[0]
        look = 1 if cx > self.x + self.CW / 2 else -1
        slow = 0.5 if self.st.get("sick") else 1.0
        if self.lonely:  # ирмэгийн цаана нуугдаж гуниглана: сэлгүүцэхгүй, бичихийг дуурайхгүй
            self.target_x = None
            self.hide_step(now, "lonely")
            return

        if self.target_x is not None and (self.target_cmd or not self.typing):
            self.act = "walk"
            return
        self.target_x = None
        if self.typing:  # чиний бичихийг дуурайна
            self.act = "type"
            self.facing = look
            return
        if self.focusing():  # чихэвчтэй, нэг газраа толгой дохино
            self.act = "idle"
            self.facing = look
            return
        # хулганаа удаан хөдөлгөхгүй бол курсор руу сэмхэн очиж "барина"
        if self.user_idle < 40:
            self.cursor_play_done = False
        elif (self.user_idle < 170 and not self.cursor_play_done and self.mode == "free"
              and not self.perched() and s["energy"] > 20):
            tx = self.clamp_x(cx - self.CW / 2)
            d = tx - self.x
            if abs(d) > 10:
                self.act = "walk"
                step = min(abs(d), 1.2 * self.S / 5)
                self.x += step if d > 0 else -step
                self.facing = 1 if d > 0 else -1
                return
            self.cursor_play_done = True
            self.hop(1.3)
            self.surprise_until = now + 0.3
            self.say(random.choice(["Курсорыг барьлаа!", "Бариад авлаа!", "Хэхэ, олчихлоо!"]), 2000)
            return
        if self.mode == "follow":
            tx = self.clamp_x(cx - self.CW / 2)
            d = tx - self.x
            if abs(d) > 14:
                self.act = "walk"
                step = min(abs(d), 4.5 * slow * self.S / 5)
                self.x += step if d > 0 else -step
                self.facing = 1 if d > 0 else -1
            else:
                self.act = "idle"
                self.facing = look
            return
        if self.mode == "free" and now >= self.act_until:
            if random.random() < self.pers["hop"]:
                self.hop(0.7)
            if random.random() < self.pers["walk"]:
                if self.perched() and random.random() < 0.8:
                    left, _, right, _ = self.perch
                    lo, hi = left - self.CW / 2 + 10, right - self.CW / 2 - 10
                else:
                    lo, hi = self.wa[0], self.wa[2] - self.CW
                if hi > lo:
                    self.walk_to(random.uniform(lo, hi), 2.0 * slow)
                    return
            self.act_until = now + random.uniform(2, 7)
        self.act = "idle"
        self.facing = look

    def chase_ball(self, now):
        b = self.ball
        bx = b.x + b.size / 2
        cx = self.x + self.CW / 2
        d = bx - cx
        self.facing = 1 if d > 0 else -1
        if abs(d) > self.CW * 0.3:
            self.act = "walk"
            step = min(abs(d), 5.0 * self.S / 5)
            self.x = self.clamp_x(self.x + (step if d > 0 else -step))
        else:
            self.act = "play"
            near_y = b.y + b.size >= self.y + self.CH * 0.4
            if near_y and now - self.last_kick > 0.8:
                self.last_kick = now
                b.kick(self.facing)
                self.hop(0.6)
                self.bump("kicks")
                if self.st["counters"]["kicks"] % 5 == 0:
                    self.add_coins(1)
                if random.random() < 0.3:
                    self.say(random.choice(["Гоол!", "Хоп!", "Барьлаа!", "Шид шид!"]), 1200)

    def chase_butterfly(self, now):
        b = self.butterfly
        d = (b.x + b.w / 2) - (self.x + self.CW / 2)
        self.facing = 1 if d > 0 else -1
        if abs(d) > 20:
            self.act = "walk"
            step = min(abs(d), 3.5 * self.S / 5)
            self.x = self.clamp_x(self.x + (step if d > 0 else -step))
            return
        self.act = "play"
        if self.on_ground() and random.random() < 0.08:
            self.hop(1.3)
            if not getattr(b, "caught", False) and b.y + b.h > self.y - 40 and random.random() < 0.4:
                b.caught = True
                b.base_y -= 90  # тавьж явуулна
                self.bump("butterflies")
                self.add_coins(2)
                self.say("Барьлаа! ...Тавьж явууллаа. Нисээрэй!", 3000)
                self.heart_until = now + 2

    def walk_to(self, x, speed, cmd=False):
        self.target_x = self.clamp_x(x)
        self.speed = speed * self.char().get("speed", 1.0) * self.S / 5
        self.target_cmd = cmd
        self.act = "walk"

    def sleep(self, reason, msg=None):
        self.act = "sleep"
        self.sleep_reason = reason
        self.cmd_act = None
        self.target_x = None
        if msg:
            self.say(msg)

    def wake(self, msg=None):
        self.act = "idle"
        self.sleep_reason = None
        self.act_until = time.time() + 2
        if msg:
            self.say(msg)
        self.hop(0.7)

    def start_cmd_act(self, name, dur):
        if self.act == "sleep":
            self.wake()
        self.cmd_act = name
        self.act = name
        self.act_until = time.time() + dur
        self.target_x = None

    def do_cmd_act(self):
        f = self.frame
        if self.cmd_act == "dance":
            if f % 8 == 0:
                self.facing *= -1
            if f % 24 == 0:
                self.hop(0.6)
        elif self.cmd_act == "play":
            if f % 30 == 0:
                self.play_dir = random.choice([-1, 1])
            self.x = self.clamp_x(self.x + self.play_dir * 3 * self.S / 5)
            self.facing = self.play_dir
            if f % 18 == 0:
                self.hop(0.8)
        elif self.cmd_act == "tickle":  # мушгирна
            self.x = self.clamp_x(self.x + (self.S * 0.6 if f % 4 < 2 else -self.S * 0.6))
            if f % 6 == 0:
                self.facing *= -1
        elif self.cmd_act == "wind":  # салхинд түлхэгдээд дэлгэцийн ирмэгээс зуурна
            d = getattr(self, "wind_dir", 1)
            self.x = self.clamp_x(self.x + d * 2.5 * self.S / 5)
            self.facing = -d
        elif self.cmd_act == "peek" and self.peek_x is not None:
            d = self.peek_x - self.x
            if abs(d) > 2:
                self.act = "walk"
                self.x += max(-2.0, min(2.0, d)) * self.S / 5
                self.facing = 1 if d > 0 else -1
            else:
                self.act = "peek"
                self.facing = 1 if self.x < (self.vs[0] + self.vs[2]) / 2 else -1  # дотогшоо шагайна
        elif self.cmd_act == "pout":  # гомдоод нуугдана, хааяа цухуйж харна
            self.hide_step(time.time(), "pout")

    def finish_cmd_act(self):
        s = self.st["stats"]
        name, self.cmd_act = self.cmd_act, None
        self.act = "idle"
        self.act_until = time.time() + 2
        if name == "eat":
            s["hunger"] = min(100, s["hunger"] + 30)
            s["joy"] = min(100, s["joy"] + 5)
            self.heart_until = time.time() + 2
            self.bump("feeds")
            self.add_coins(1)
            self.say("Амттай байлаа! Баярлалаа")
        elif name == "rest":
            self.bump("eyes")
            self.add_coins(1)
            self.say("Сайн байна! Нүд амарлаа. +1 зоос")
        elif name == "dance":
            s["joy"] = min(100, s["joy"] + 10)
            s["energy"] = max(0, s["energy"] - 3)
        elif name == "play":
            s["joy"] = min(100, s["joy"] + 15)
            s["energy"] = max(0, s["energy"] - 6)
            s["hunger"] = max(0, s["hunger"] - 5)
            self.heart_until = time.time() + 2
            self.say("Хөгжилтэй байлаа!")
        elif name == "peek":
            self.x = self.clamp_x(self.x)
            self.peek_x = None
        elif name == "pout":
            self.unhide()
            self.say("...за, гомдохоо больё.", 2500)
        elif name == "wind":
            self.say("Салхи намдлаа. Фүү!", 2500)
        elif name == "dizzy":
            self.say("Толгой эргэхээ больлоо...", 2000)

    def physics(self, now):
        if self.act == "walk" and self.target_x is not None and not self.drag:
            d = self.target_x - self.x
            if abs(d) <= self.speed:
                self.x = self.target_x
                self.target_x = None
                self.target_cmd = False
                self.act = "idle"
                self.act_until = now + random.uniform(1, 4)
            else:
                self.x += self.speed if d > 0 else -self.speed
                self.facing = 1 if d > 0 else -1
        if self.drag:
            return
        g = self.ground()
        if self.y < g or self.vy != 0:
            self.vy += 1.1 * self.S / 5
            self.y += self.vy
            if self.y >= g:
                if self.vy > 4:
                    self.land_until = now + 0.12  # газардахад хавтгайрна
                self.y = float(g)
                self.vy = 0.0
                if self.fall_from is not None:
                    h, self.fall_from = g - self.fall_from, None
                    if h > 260 and self.act != "sleep":  # өндрөөс унавал толгой эргэнэ
                        self.start_cmd_act("dizzy", 3)
                        self.say(random.choice(["Дүнх! Толгой эргэж байна...", "Ай! Одод харагдаж байна..."]), 2500)
                        self.bump("drops")
        elif self.y > g:
            self.y = float(g)
        if (self.snow and self.act == "walk" and self.on_ground() and not self.perched()
                and now >= self.next_print and not self.char().get("floats")):  # цасан дээр мөр үлдээнэ
            self.next_print = now + 0.22
            fx = self.x + self.ox + (5 if (self.frame // 6) % 2 else 10) * self.S
            self.snow.footprint(fx, self.wa[3] - self.S, self.S)

    # ------------------------------------------------------------ render --
    def render(self, now):
        f, S, ox, oy = self.frame, self.S, self.ox, self.oy
        s = self.st["stats"]
        eyes = ("open", self.facing)
        sad = s["hunger"] < 25 or s["joy"] < 25 or self.st.get("sick")
        mouth = "flat" if sad else "smile"
        feet, ant, bob, laptop = "stand", 0, 0, None
        glyphs = []
        night = time.localtime(now).tm_hour >= 22 or time.localtime(now).tm_hour < 5
        if now < self.blink_until:
            eyes = "closed"
        elif now >= self.next_blink:
            self.blink_until = now + (0.3 if night else 0.14)
            self.next_blink = now + (random.uniform(1, 3) if night else random.uniform(2.5, 6))
        if now < self.surprise_until:
            eyes = "wide"
        a = self.act
        alt4 = (f // 4) % 2
        ov = []  # нүүр/хувцасны давхарга (fun.OVERLAYS)
        side = ox + 15 * S if self.facing > 0 else ox - 3 * S
        if a == "sleep":
            eyes, mouth, feet = "closed", "o", "sit"
            bob = (f // 20) % 2
            ph = (f // 12) % 3
            for i in range(ph + 1):
                glyphs.append(("Z", ox + (11 + i * 2) * S, oy - (i * 2 + 1) * S))
        elif a == "walk":  # 4 фазтай зөөлөн алхаа
            ph = (f // 3) % 4
            feet = ("walkA", "stand", "walkB", "stand")[ph]
            ant = (1, 0, -1, 0)[ph]
            bob = ph % 2
        elif a == "tickle":
            eyes, mouth = "happy", "open"
            feet = "walkA" if (f // 2) % 2 else "walkB"
            ant = 1 if (f // 2) % 2 else -1
            ov.append("blush")
        elif a == "wind":
            eyes, mouth, feet = "half", "o", "walkA"
            ant = 1 if (f // 2) % 2 else -1
            d = getattr(self, "wind_dir", 1)
            for i in range(2):
                wx = ox - (7 - (f + i * 7) % 10) * S if d > 0 else ox + (16 + (f + i * 7) % 10) * S
                glyphs.append(("wind", wx, oy + (3 + i * 6) * S))
        elif a == "peek":
            mouth = "o"
            ov.append("blush")
        elif a == "pout":
            eyes, mouth = ("open", self.facing), "flat"
            ov.append("brow_angry")
            if (f // 15) % 2:
                glyphs.append(("bang", ox + (2 if self.facing > 0 else 13) * S, oy - 3 * S))
        elif a == "dizzy":
            eyes, mouth = "dizzy", "o"
            ang = f / 4.0
            for k in range(2):
                gx = ox + 6 * S + math.cos(ang + k * math.pi) * 6 * S
                gy = oy - 2 * S + math.sin(ang + k * math.pi) * 1.5 * S
                glyphs.append(("star", int(gx), int(gy)))
        elif a == "type":
            # хажуу талаас харагдах laptop: сарвуу бүр жинхэнэ товч дарахад ээлжлэн дарна
            hit = now - self.last_key_at < 0.12
            bits = tuple((min(4, int((now - t) * 8)), k) for t, k in self.type_bits if now - t < 0.6)
            laptop = (self.key_count % 2, hit, bits, self.facing)
            if self.key_rate > 8:
                mouth = "o"  # хурдан бичихэд анхаарал төвлөрүүлнэ
            eyes = ("open", self.facing)
        elif a == "drag":
            eyes, mouth = "wide", "open"
            feet = "walkA" if (f // 2) % 2 else "walkB"
            ant = 1 if (f // 2) % 2 else -1
        elif a == "dance":
            eyes, mouth = "happy", "open"
            feet = "walkA" if (f // 6) % 2 else "walkB"
            ant = 1 if (f // 6) % 2 else -1
            nx = ox + 13 * S if (f // 10) % 2 else ox
            glyphs.append(("note", nx, oy - 2 * S))
        elif a == "play":
            eyes, mouth = "happy", "open"
            feet = "walkA" if alt4 else "walkB"
            ant = 1 if alt4 else -1
        elif a == "eat":
            eyes = "happy"
            mouth = "open" if (f // 5) % 2 else "smile"
            ax = ox + 15 * S if self.facing > 0 else ox - 3 * S
            glyphs.append(("apple", ax, oy + 9 * S))
        elif a == "sad":
            eyes, mouth = "closed", "flat"
            glyphs.append(("drop", ox + 13 * S, oy + (2 + (f // 8) % 2) * S))
        elif a == "lonely":
            eyes, mouth, feet = "half", "flat", "sit"
            ov.append("brow_worry")
            if (f // 25) % 3:  # нулимс хацар даган урсана
                glyphs.append(("drop", ox + 12 * S, oy + (9 + (f // 6) % 3) * S))
        elif a == "rest":
            eyes, mouth = "closed", "smile"
        elif a == "idle" and eyes != "closed" and now >= self.surprise_until:
            lazy = self.st["personality"] == "lazy"
            if s["energy"] < 25 or (lazy and s["energy"] < 50) or night:
                eyes = "half"  # нойрмог
            elif s["joy"] < 35:
                eyes = "half"  # уйдсан
                ov.append("brow_worry")
        focus = self.focusing()
        if focus:
            ov.append("headphones")
            if a == "idle":
                bob = (f // 10) % 2  # хөгжимд толгой дохино
                if (f // 30) % 4 == 0:
                    glyphs.append(("note", ox + (14 if (f // 60) % 2 else -2) * S, oy - S))
        ts = self.tsagaan_sar()
        if ts is not None:
            ov.append("deel")
            if a == "idle" and (f // 80) % 3 == 0:
                glyphs.append(("buuz", side, oy + 9 * S))
        if self.vy < -3 and a != "drag":
            bob = -1  # үсрэхэд сунана
        elif now < self.land_until and a not in ("sleep", "drag"):
            feet, bob = "sit", 1  # газардахад хавтгайрна
        if not self.on_ground() and a != "drag":
            feet = "walkA"
            if a not in ("sleep", "dizzy"):
                eyes = "happy"
        shy_hover = (self.st["personality"] == "shy" and self.hover_since is not None
                     and now - self.hover_since > 1.2)
        if (now < self.blush_until or shy_hover) and "blush" not in ov:
            ov.append("blush")
        if now < self.drum_until:
            glyphs.append(("drum", side, oy + (8 + (f // 3) % 2) * S))
        if now < self.paper_until:
            glyphs.append(("paper", side, oy + 6 * S))
        if now < self.heart_until:
            glyphs.append(("heart", ox + 12 * S, oy - 3 * S - ((f // 5) % 2) * S))
        if now < self.bang_until:
            glyphs.append(("bang", ox + 7 * S, oy - 4 * S))
        if now < self.pill_until:
            glyphs.append(("pill", ox + 15 * S if self.facing > 0 else ox - 3 * S, oy + 10 * S))
        if now < self.water_until:
            glyphs.append(("cup", ox + 15 * S if self.facing > 0 else ox - 3 * S, oy + 9 * S - (f // 10) % 2 * 2))
        if now < self.coin_until:
            glyphs.append(("coin", ox + 2 * S, oy - 3 * S - int((self.coin_until - now) * 4)))
        w = self.weather
        if w and w["kind"] in ("rain", "storm") and a not in ("sleep", "drag"):
            glyphs.append(("umbrella", ox + 3 * S, oy - 6 * max(2, S * 3 // 5)))
        scarf = bool(w and (w["kind"] == "snow" or w["temp"] < -10))
        if w and w["temp"] > 28 and a != "sleep" and (f // 40) % 3 == 0:
            glyphs.append(("drop", ox + 13 * S, oy + 3 * S))

        hat = self.current_hat()
        species = self.species()
        ch = self.char()
        if ch.get("floats") and a != "drag":  # хөвдөг дүр: хормой нь намирч, дээш доош зөөлөн хөвнө
            feet = "walkB" if (f // 8) % 2 else "stand"
            if a in ("idle", "walk") and not focus and self.on_ground() and now >= self.land_until:
                bob = -((f // 14) % 2)
        flip = self.facing if ch.get("flip") else 0  # сүүлтэй дүр явах чиглэлээрээ эргэнэ
        antenna = self.stage() != "baby" and hat is None and not focus  # чихэвчтэй давхцахгүй
        key = (eyes, mouth, feet, ant, bob, laptop, tuple(glyphs), self.st["theme"], hat, antenna,
               bool(self.st.get("sick")), self.stage(), species, scarf, tuple(ov),
               getattr(self, "sun_glow", False), flip, self.hide_clip())
        if key != self.last_key:
            self.last_key = key
            self.draw(eyes, mouth, feet, ant, bob, laptop, glyphs, hat, antenna, species, scarf, ov)
        geom = f"{self.CW}x{self.CH}+{int(self.x)}+{int(self.y)}"
        if geom != self.last_geom:
            self.last_geom = geom
            self.root.geometry(geom)
        self.update_shadow()
        if self.bub_until:
            if now > self.bub_until:
                self.hide_bubble()
            else:
                self.place_bubble()

    def draw(self, eyes, mouth, feet, ant, bob, laptop, glyphs, hat, antenna, species="blob", scarf=False,
             overlays=()):
        c, S, ox = self.canvas, self.S, self.ox
        oy = self.oy + bob * S
        col = self.colors()
        c.delete("all")

        def px(cx, cy, w, h, fill):
            c.create_rectangle(ox + cx * S, oy + cy * S, ox + (cx + w) * S, oy + (cy + h) * S,
                               fill=fill, outline="")

        skin = self.custom_skins[species[7:]] if species.startswith("custom:") else None
        if skin and "img" in skin:
            # дурын хэмжээтэй зураг (фото): биеийн оронд зураг, доор нь алхдаг хөл
            c.create_image(ox + 8 * S, oy + 14 * S, anchor="s", image=skin["img"])
            for r, row in zip((14, 15), FEET[feet]):
                for cc, ch in enumerate(row):
                    if ch != ".":
                        px(cc, r, 1, 1, col[ch])
        elif skin:
            # өөрийн зурсан 16x16 дүр: нүүр хөдөлгөөнгүй, алхахад доод 2 мөр савлана
            shift = (1 if feet == "walkA" else -1) if feet in ("walkA", "walkB") else 0
            for r, row in enumerate(skin["grid"]):
                dx = shift if r >= 14 else 0
                for cc, fill in enumerate(row):
                    if fill:
                        px(cc + dx, r, 1, 1, fill)
            if eyes == "closed":  # нүд анихыг дүрийн 7-8-р мөрөнд энгийнээр харуулна
                px(3, 8, 2, 1, col["K"]); px(11, 8, 2, 1, col["K"])
        else:
            rows, margin = build_sprite(eyes, mouth, feet, ant, antenna, species, self.facing)
            for r, row in enumerate(rows):
                for cc, ch in enumerate(row):
                    if ch != ".":
                        px(cc - margin, r, 1, 1, col[ch])
        for name in overlays:  # хөмсөг, улайлт, чихэвч, дээл
            rows, pal = fun.OVERLAYS[name]
            for r, row in rows.items():
                for cc, ch in enumerate(row):
                    if ch != ".":
                        px(cc, r, 1, 1, pal[ch])
        if scarf:
            rows, pal = extras.SCARF
            for r, row in rows.items():
                for cc, ch in enumerate(row):
                    if ch != ".":
                        px(cc, r, 1, 1, pal[ch])
        if hat in HATS:
            rows, pal = HATS[hat]
            for r, row in rows.items():
                for cc, ch in enumerate(row):
                    if ch != ".":
                        px(cc, r, 1, 1, pal[ch])
        if laptop is not None:  # хажуу талаас харагдах laptop (нүүрийг халхлахгүй)
            paw, hit, bits, facing = laptop
            flip = facing < 0

            def lp(cx, cy, w, h, fill):  # баруун тийш харсан координатаар; зүүн бол толин тусгал
                px(15 - (cx + w - 1) if flip else cx, cy, w, h, fill)

            lp(12, 14, 7, 1, "#5c6470")  # суурь
            lp(12, 13, 6, 1, "#9aa3b1")  # гар (товчлуурууд)
            lp(13, 13, 1, 1, "#c9d1dc"); lp(15, 13, 1, 1, "#c9d1dc")
            lp(18, 7, 1, 7, "#7d8796")  # таг
            lp(17, 8, 1, 5, "#d8f0ff" if hit else "#a9d8ff")  # гэрэлтэх дэлгэц
            for i, cx in enumerate((13, 15)):  # хоёр сарвуу: дарсан нь товчон дээр, нөгөө нь өргөгдсөн
                down = hit and paw == i
                y = 12 if down else 11
                lp(cx, y, 2, 1, col["B"])
                lp(cx, y + 1, 2, 1, col["D"])
            for age, k in bits:  # дэлгэцнээс хөвж гарах жижиг "үсэг"
                lp(16 + k % 2, 6 - age, 1, 1, ("#ffd166", "#ff8fb1", "#7fe3c4")[k])
        gp = max(2, S * 3 // 5)
        for name, gx, gy in glyphs:
            rows, pal = GLYPHS[name]
            for r, row in enumerate(rows):
                for cc, ch in enumerate(row):
                    if ch != ".":
                        c.create_rectangle(gx + cc * gp, gy + r * gp, gx + (cc + 1) * gp,
                                           gy + (r + 1) * gp, fill=pal[ch], outline="")
        clip = self.hide_clip()
        if clip:  # цонхны ард орсон хэсгийг тунгалаг өнгөөр дарна: харагдахгүй, товшилт ч нэвтэрнэ
            c.create_rectangle(*clip, fill=TRANSP, outline="")

    # ------------------------------------------------------------- mouse --
    def on_press(self, e):
        self.press = (e.x_root, e.y_root, self.x, self.y)

    def on_motion(self, e):
        if not self.press:
            return
        sx, sy, wx, wy = self.press
        dx, dy = e.x_root - sx, e.y_root - sy
        if self.drag is None and abs(dx) + abs(dy) > 4:
            self.drag = True
            self.cmd_act = None
            self.sleep_reason = None
            self.target_x = None
            self.act = "drag"
        if self.drag:
            self.x = float(self.clamp_x(wx + dx))
            self.y = float(min(self.wa[3] - self.CH + self.S, max(self.vs[1], wy + dy)))
            self.vy = 0.0

    def on_release(self, e):
        if self.drag:
            self.drag = None
            self.act = "idle"
            self.act_until = time.time() + 2
            self.wa = monitor_work_area(self.x + self.CW / 2, self.y + self.CH / 2)
            self.vy = 0.1  # унана (доор нь цонх байвал дээр нь сууна)
            self.fall_from = self.y  # өндрөөс унавал толгой эргэнэ
            if self.y < self.ground() - 40:
                self.say(random.choice(["Уааа!", "Өндөр байна!", "Буулгаарай!"]), 1500)
        else:
            self.pet_click()
        self.press = None

    def pet_click(self):
        if self.act == "sleep":
            self.wake("Аа? Сэрлээ...")
            return
        if self.touch():
            return
        if time.time() < self.water_until:
            self.water_until = 0
            self.bump("water")
            self.add_coins(1)
            self.heart_until = time.time() + 2
            self.hop(0.8)
            self.say("Сайн байна! Ус уусанд баярлалаа. +1 зоос", 3000)
            return
        if self.act == "rest":
            self.say("Шш... нүдээ амрааж байна. Чи ч бас!", 2000)
            return
        s = self.st["stats"]
        self.last_pet = time.time()
        if self.cmd_act == "pout":  # гомдсоноо мартана
            self.cmd_act = None
            self.act = "idle"
            self.unhide()
            self.heart_until = time.time() + 3
            self.hop(0.8)
            self.say("За за... уучиллаа! Би ч бас чамд хайртай.", 3000)
            return
        self.bump("pets")
        s["joy"] = min(100, s["joy"] + 4)
        self.heart_until = time.time() + 1.5
        self.hop(0.6)
        self.sound("happy")
        if self.st["personality"] == "shy" and random.random() < 0.5:
            phrase = random.choice(fun.SHY_PHRASES)
        else:  # ихэвчлэн дүрийнхээ хэлээр (мяу, хав...), заримдаа нийтлэг үгээр
            phrase = random.choice(self.char()["phrases"] if random.random() < 0.65 else PET_PHRASES)
        if self.st["personality"] == "shy":
            self.blush_until = time.time() + 2
        self.say(f"{phrase}   🕒 {time.strftime('%H:%M')}", 2200)  # дарахад цаг харуулна

    # -------------------------------------------------------------- menu --
    def build_menu(self):
        self.mode_var = tk.StringVar(value=self.mode)
        self.theme_var = tk.StringVar(value=self.st["theme"])
        self.hat_var = tk.StringVar(value=self.st.get("hat", "auto"))
        self.typing_var = tk.BooleanVar(value=self.st["mimic_typing"])
        self.apps_var = tk.BooleanVar(value=self.st["mimic_apps"])
        self.perch_var = tk.BooleanVar(value=self.st["perch"])
        self.sound_var = tk.BooleanVar(value=self.st["sound"])
        self.auto_var = tk.BooleanVar(value=os.path.exists(STARTUP_FILE))
        m = tk.Menu(self.root, tearoff=0)
        m.add_command(label="Ярих / команд бичих...", command=self.open_chat)
        m.add_command(label="Дүр сонгох...", command=self.open_gallery)
        m.add_separator()
        care = tk.Menu(m, tearoff=0)
        for lbl, cmd in (("Хооллох", "хоол"), ("Тоглох", "тогло"), ("Бүжиглэх", "бүжиг"),
                         ("Бөмбөг тоглох", "бөмбөг"), ("Эм өгөх", "эм")):
            care.add_command(label=lbl, command=lambda c=cmd: self.say(self._run_command(c)))
        care.add_command(label="Алим өгөх (чирж тавина)", command=lambda: self.say(self.spawn_food()))
        care.add_command(label="Эрвээхэй дуудах", command=lambda: self.say(self.start_butterfly()))
        care.add_command(label="Унтуулах / Сэрээх", command=self.toggle_sleep)
        m.add_cascade(label="Асрах", menu=care)
        tm_ = tk.Menu(m, tearoff=0)
        tm_.add_command(label="Цаг харах", command=lambda: self.say("🕒 " + time.strftime("%H:%M  (%m/%d)"), 3000))
        if self.focusing():
            left = int((self.st["focus_until"] - time.time()) // 60) + 1
            tm_.add_command(label=f"Төвлөрөхөө болих ({left} мин үлдсэн)",
                            command=lambda: self.say(self.stop_focus()))
        else:
            for mins in (25, 50):
                tm_.add_command(label=f"🎧 Төвлөрөх {mins} мин", command=lambda n=mins: self.say(self.start_focus(n)))
        tm_.add_command(label="⏰ Сэрүүлэг тавих...", command=lambda: self.prefill_chat("сэрүүлэг 7:30"))
        tm_.add_command(label="📌 Наалт цаас...", command=lambda: self.prefill_chat("наалт: "))
        tm_.add_command(label="Хурдан тэмдэглэл...", command=lambda: self.prefill_chat("тэмдэглэ: "))
        m.add_cascade(label="Цаг ба тэмдэглэл", menu=tm_)
        shop = tk.Menu(m, tearoff=0)
        coins = self.st.get("coins", 0)
        for item, name, price in extras.SHOP:
            if item in self.st.get("owned", []):
                shop.add_command(label=f"✓ {name} (өмсөх)", command=lambda i=item: self.buy(i))
            else:
                shop.add_command(label=f"{name} — {price} зоос", command=lambda i=item: self.buy(i),
                                 state="normal" if coins >= price else "disabled")
        m.add_cascade(label=f"Дэлгүүр ({coins} зоос)", menu=shop)
        mm = tk.Menu(m, tearoff=0)
        for val, lbl in (("free", "Чөлөөтэй сэлгүүцэх"), ("follow", "Хулганыг дагах"), ("stay", "Нэг газраа")):
            mm.add_radiobutton(label=lbl, value=val, variable=self.mode_var,
                               command=lambda: self.set_mode(self.mode_var.get()))
        m.add_cascade(label="Горим", menu=mm)
        look = tk.Menu(m, tearoff=0)
        self.species_var = tk.StringVar(value=self.species())
        sm = tk.Menu(look, tearoff=0)
        sm.add_command(label="Дүрийн цуглуулга...", command=self.open_gallery)
        sm.add_separator()
        for sp, ch in characters.CHARACTERS.items():  # эзэмшсэн дүрүүд; бусдыг цуглуулгаас авна
            if self.owns(f"species:{sp}"):
                sm.add_radiobutton(label=ch["label"], value=sp, variable=self.species_var,
                                   command=lambda: self.set_species(self.species_var.get()))
        for name in self.custom_skins:
            sm.add_radiobutton(label=f"Миний зураг: {name[:24]}", value=f"custom:{name}", variable=self.species_var,
                               command=lambda: self.set_species(self.species_var.get()))
        sm.add_separator()
        sm.add_command(label="Өөрийн зураг нэмэх (PNG)...", command=self.add_skin)
        sm.add_command(label="Зургийн хавтас нээх", command=self.open_skins_dir)
        look.add_cascade(label="Дүр", menu=sm)
        tm = tk.Menu(look, tearoff=0)
        tm.add_radiobutton(label="Төрөлх өнгө", value=characters.NATURAL, variable=self.theme_var,
                           command=lambda: self.set_theme(self.theme_var.get()))
        for name in THEMES:
            if name in FREE_THEMES or self.owns(f"theme:{name}"):
                tm.add_radiobutton(label=name, value=name, variable=self.theme_var,
                                   command=lambda: self.set_theme(self.theme_var.get()))
        look.add_cascade(label="Өнгө", menu=tm)
        hm = tk.Menu(look, tearoff=0)
        for val, lbl in HAT_LABELS.items():
            if val in ("auto", "none") or self.owns(f"hat:{val}"):
                hm.add_radiobutton(label=lbl, value=val, variable=self.hat_var,
                                   command=lambda: self.set_hat(self.hat_var.get()))
        hm.add_command(label="(бусдыг дэлгүүрээс)", state="disabled")
        look.add_cascade(label="Малгай", menu=hm)
        self.pers_var = tk.StringVar(value=self.st["personality"])
        pm = tk.Menu(look, tearoff=0)
        for key, p in fun.PERSONALITIES.items():
            pm.add_radiobutton(label=p["label"], value=key, variable=self.pers_var,
                               command=lambda: self.say(self._run_command(
                                   "зан " + fun.PERSONALITIES[self.pers_var.get()]["label"].lower())))
        look.add_cascade(label="Зан чанар", menu=pm)
        look.add_command(label="Нэр солих...", command=self.ask_rename)
        m.add_cascade(label="Төрх", menu=look)
        beh = tk.Menu(m, tearoff=0)
        beh.add_checkbutton(label="Бичихийг дуурайх", variable=self.typing_var,
                            command=lambda: self.st.__setitem__("mimic_typing", self.typing_var.get()))
        beh.add_checkbutton(label="Аппыг тайлбарлах", variable=self.apps_var,
                            command=lambda: self.st.__setitem__("mimic_apps", self.apps_var.get()))
        beh.add_checkbutton(label="Цонхон дээр суух", variable=self.perch_var,
                            command=lambda: self.st.__setitem__("perch", self.perch_var.get()))
        beh.add_checkbutton(label="Дуу", variable=self.sound_var,
                            command=lambda: self.st.__setitem__("sound", self.sound_var.get()))
        self.voice_var = tk.BooleanVar(value=self.st.get("voice", False))
        beh.add_checkbutton(label="Сануулгыг хоолойгоор унших", variable=self.voice_var,
                            command=lambda: self.st.__setitem__("voice", self.voice_var.get()))
        self.snow_var = tk.BooleanVar(value=self.snow is not None)
        beh.add_checkbutton(label="Цас оруулах", variable=self.snow_var,
                            command=lambda: self.set_snow(self.snow_var.get()))
        self.shadow_var = tk.BooleanVar(value=self.shadow is not None)
        beh.add_checkbutton(label="Сүүдэр", variable=self.shadow_var,
                            command=lambda: self.set_shadow(self.shadow_var.get()))
        self.rain_var = tk.BooleanVar(value=self.st.get("rain_sound", False))
        beh.add_checkbutton(label="Борооны чимээ (бороотой үед)", variable=self.rain_var,
                            command=lambda: self.st.__setitem__("rain_sound", self.rain_var.get()))
        m.add_cascade(label="Зан авир", menu=beh)
        health = tk.Menu(m, tearoff=0)
        self.water_var = tk.BooleanVar(value=self.st.get("health_water", True))
        self.eyes_var = tk.BooleanVar(value=self.st.get("health_eyes", True))
        self.weather_var = tk.BooleanVar(value=bool(self.cfg.get("weather", {}).get("enabled")))
        health.add_checkbutton(label="Ус уух сануулга (цаг тутам)", variable=self.water_var,
                               command=lambda: self.st.__setitem__("health_water", self.water_var.get()))
        health.add_checkbutton(label="Нүд амраах 20-20-20", variable=self.eyes_var,
                               command=lambda: self.st.__setitem__("health_eyes", self.eyes_var.get()))
        health.add_checkbutton(label="Цаг агаар (Open-Meteo руу хот илгээнэ)", variable=self.weather_var,
                               command=lambda: self.toggle_weather(self.weather_var.get()))
        m.add_cascade(label="Эрүүл мэнд", menu=health)
        info = tk.Menu(m, tearoff=0)
        info.add_command(label="Статус", command=lambda: self.say(self.status_text(), 8000))
        info.add_command(label="Амжилтууд", command=lambda: self.say(self.achievements_text(), 12000))
        info.add_command(label="Санах ой", command=lambda: self.say(self.memory_text(), 12000))
        info.add_command(label="Тэмдэглэл нээх", command=self.open_journal)
        info.add_command(label="Хурдан тэмдэглэл нээх", command=self.open_notes)
        info.add_command(label="Хийх ажлууд", command=lambda: self.say(self.todo_text(), 8000))
        info.add_command(label="Сануулгууд", command=lambda: self.say(self.reminder_text(), 8000))
        info.add_command(label="Интеграцууд", command=lambda: self.say(self.integration_text(), 12000))
        m.add_cascade(label="Мэдээлэл", menu=info)
        st = tk.Menu(m, tearoff=0)
        st.add_command(label="config.json нээх", command=self.open_config)
        st.add_command(label="Дахин эхлүүлэх (config уншина)", command=self.restart)
        st.add_checkbutton(label="Windows асахад эхлэх", variable=self.auto_var,
                           command=lambda: self.set_autostart(self.auto_var.get()))
        m.add_cascade(label="Тохиргоо", menu=st)
        m.add_separator()
        m.add_command(label="Гарах", command=self.quit)
        self.menu = m

    def show_menu(self, e):
        self.build_menu()  # зоос, эзэмшсэн зүйлс, цасны төлөв шинэчлэгдэнэ
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.menu.grab_release()

    def toggle_sleep(self):
        if self.act == "sleep":
            self.wake("Өглөөний мэнд!")
        else:
            self.sleep("cmd", "Сайхан амраарай... zzz")

    def set_mode(self, mode):
        self.mode = mode
        self.st["mode"] = mode
        self.mode_var.set(mode)
        self.target_x = None
        self.act_until = 0

    def set_theme(self, theme):
        self.st["theme"] = theme
        self.theme_var.set(theme)
        self.last_key = None

    def set_hat(self, hat):
        self.st["hat"] = hat
        self.hat_var.set(hat)
        self.last_key = None

    def ask_rename(self):
        # simpledialog-ийн талбарт монгол үсэг засвар хийх боломжгүй тул чат цонхыг ашиглана
        self.prefill_chat("нэр ")

    def prefill_chat(self, text):
        self.open_chat()
        self.chat_entry.delete(0, "end")
        self.chat_entry.insert(0, text)

    def open_notes(self):
        path = fun.note_path(DATA_DIR)
        if not os.path.exists(path):
            self.say('Тэмдэглэл алга. "тэмдэглэ: ..." гэж бичээрэй.')
            return
        try:
            os.startfile(path)
        except Exception:
            self.say(path)

    def add_skin(self):
        """PNG/GIF зураг сонгуулж skins хавтсанд хуулаад шууд дүр болгоно (дахин эхлүүлэх шаардлагагүй)."""
        path = filedialog.askopenfilename(parent=self.root, title="Дүр болгох зургаа сонгоно уу",
                                          filetypes=[("Зураг (PNG, GIF)", "*.png *.gif")])
        if not path:
            return
        try:
            os.makedirs(SKINS_DIR, exist_ok=True)
            dest = os.path.join(SKINS_DIR, os.path.basename(path))
            if os.path.abspath(path) != os.path.abspath(dest):
                shutil.copyfile(path, dest)
            self.custom_skins = extras.load_custom_skins(SKINS_DIR, self.S)
            name = os.path.splitext(os.path.basename(dest))[0]
            if name not in self.custom_skins:
                self.say("Энэ зургийг уншиж чадсангүй. PNG эсвэл GIF зураг сонгоно уу.")
                return
            self.set_species(f"custom:{name}")
            save_state(self.st)
            if self.gallery is not None and self.gallery.alive():
                self.gallery.refresh()
        except Exception:
            log_error()
            self.say("Зургийг нэмж чадсангүй :(")

    def open_skins_dir(self):
        os.makedirs(SKINS_DIR, exist_ok=True)
        self.say("Энэ хавтсанд PNG зураг хийгээд 'Дахин эхлүүлэх'-ийг дарна уу. "
                 "16x16 бол пиксель дүр, том зураг бол дугуй хүрээтэй дүр болно.", 9000)
        try:
            os.startfile(SKINS_DIR)
        except Exception:
            pass

    def open_journal(self):
        path = extras.journal_path(DATA_DIR)
        if not os.path.exists(path):
            self.say("Энэ сард тэмдэглэл алга. Орой надад өдрөө ярьж өгөөрэй!")
            return
        try:
            os.startfile(path)
        except Exception:
            self.say(path)

    def achievements_text(self):
        have = set(self.st.get("achievements", []))
        c = self.st.get("counters", {})
        lines = []
        for aid, name, key, need, reward in extras.ACHIEVEMENTS:
            mark = "★" if aid in have else "☆"
            lines.append(f"{mark} {name} ({min(c.get(key, 0), need)}/{need}, +{reward})")
        return f"Зоос: {self.st.get('coins', 0)}\n" + "\n".join(lines)

    def memory_text(self):
        mem = self.st.get("memories", [])
        if not mem:
            return 'Санах ой хоосон. "сана: ..." гэж бичвэл санаж авна.'
        return "Би санаж байгаа:\n" + "\n".join(f"  {i + 1}. {m['text']}" for i, m in enumerate(mem))

    def open_config(self):
        try:
            os.startfile(CONFIG_FILE)
        except Exception:
            self.say(CONFIG_FILE)

    def restart(self):
        self.quit()
        subprocess.Popen(launch_command("--restart"), creationflags=0x08000000)

    def set_autostart(self, on):
        try:
            if on:
                quoted = " ".join(f'""{part}""' for part in launch_command())
                with open(STARTUP_FILE, "w", encoding="utf-16") as fh:
                    fh.write(f'CreateObject("WScript.Shell").Run "{quoted}", 0, False\r\n')
                self.say("Windows асахад би хамт асна!")
            elif os.path.exists(STARTUP_FILE):
                os.remove(STARTUP_FILE)
                self.say("За, автоматаар асахгүй.")
        except Exception:
            log_error()
            self.say("Тохируулж чадсангүй :(")

    def quit(self):
        self.st["x"] = int(self.x)
        save_state(self.st)
        try:
            self.http.stop()
            self.set_snow(False)
            if self.butterfly:
                self.butterfly.destroy()
            if self.food:
                self.food.destroy()
            if self.shadow:
                self.shadow.destroy()
            if self.rain_playing:
                self.play_rain(False)
        except Exception:
            pass
        self.root.destroy()

    # -------------------------------------------------------------- ball --
    def start_ball(self):
        if self.ball:
            return "Бөмбөг аль хэдийн байна! Чирээд шидээрэй."
        if self.st["stats"]["energy"] < 15:
            return "Ядарсан байна... эхлээд унтъя."
        if self.act == "sleep":
            self.wake()
        self.cmd_act = None
        self.ball = Ball(self)
        return "Бөмбөг! Чирээд шидээрэй, би хөөнө!"

    def stop_ball(self, msg=None):
        if self.ball:
            self.ball.destroy()
            self.ball = None
            self.heart_until = time.time() + 2
            self.act = "idle"
            if msg:
                self.say(msg)

    # -------------------------------------------------------------- chat --
    def chat_append(self, who, text):
        if who == "me":
            line = ("Та", text, "me")
        elif who == "pet":
            line = (self.st["name"], text, "pet")
        else:
            line = ("•", text, "sys")
        self.chat_log.append(line)
        self.chat_log = self.chat_log[-200:]
        if self.chat_text is not None:
            self._chat_insert(line)

    def _chat_insert(self, line):
        who, text, tag = line
        t = self.chat_text
        t.config(state="normal")
        t.insert("end", f"{who}: ", (tag + "_who",))
        t.insert("end", text + "\n\n", (tag,))
        t.config(state="disabled")
        t.see("end")

    def open_chat(self):
        if self.chat_win is not None and self.chat_win.winfo_exists():
            self.chat_win.deiconify()
            self.chat_win.lift()
            self.chat_entry.focus_force()
            return
        w = tk.Toplevel(self.root)
        self.chat_win = w
        w.title(f"{self.st['name']} — туслах")
        w.attributes("-topmost", True)
        w.minsize(380, 300)
        frame = tk.Frame(w)
        frame.pack(fill="both", expand=True, padx=8, pady=(8, 4))
        txt = tk.Text(frame, wrap="word", font=("Segoe UI", 10), state="disabled", bg="#fbfbfd",
                      relief="flat", padx=8, pady=6, height=16, width=56)
        sb = tk.Scrollbar(frame, command=txt.yview)
        txt.config(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(side="left", fill="both", expand=True)
        txt.tag_config("me_who", foreground="#2b6cb0", font=("Segoe UI", 10, "bold"))
        txt.tag_config("pet_who", foreground="#2f855a", font=("Segoe UI", 10, "bold"))
        txt.tag_config("sys_who", foreground="#999")
        txt.tag_config("sys", foreground="#888", font=("Segoe UI", 9))
        self.chat_text = txt
        bottom = tk.Frame(w)
        bottom.pack(fill="x", padx=8, pady=(0, 8))
        e = tk.Entry(bottom, font=("Segoe UI", 11))
        e.pack(side="left", fill="x", expand=True, ipady=3)
        fix_unicode_entry(e)
        self.chat_entry = e
        hist = []

        def go(_ev=None):
            t = e.get().strip()
            if not t:
                return
            hist.append(t)
            e.delete(0, "end")
            self.handle_input(t)

        def up(_ev=None):
            if hist:
                e.delete(0, "end")
                e.insert(0, hist[-1])

        tk.Button(bottom, text="Илгээх", command=go).pack(side="left", padx=(6, 0))
        tk.Label(w, text='"тусламж" — командууд  |  "дүр" — дүр солих  |  Esc — хаах',
                 fg="#888", font=("Segoe UI", 8)).pack(anchor="w", padx=8, pady=(0, 6))
        e.bind("<Return>", go)
        e.bind("<Up>", up)
        w.bind("<Escape>", lambda _ev: w.destroy())

        def on_close():
            self.chat_text = None
            w.destroy()

        w.protocol("WM_DELETE_WINDOW", on_close)
        w.bind("<Destroy>", lambda ev: setattr(self, "chat_text", None) if ev.widget is w else None)
        for line in self.chat_log:
            self._chat_insert(line)
        if not self.chat_log:
            self.chat_append("pet", "Сайн уу! Богино командаар надтай ярина. 'тусламж' гэж бичээд чадах зүйлсийг минь хараарай.")
        w.update_idletasks()
        ww, wh = w.winfo_reqwidth(), w.winfo_reqheight()
        wx = int(max(self.vs[0], min(self.vs[2] - ww, self.x + self.CW / 2 - ww / 2)))
        wy = int(max(self.wa[1], self.y - wh - 40))
        w.geometry(f"+{wx}+{wy}")
        w.after(50, e.focus_force)

    COMMAND_PREFIX = re.compile(r"^(хийх|todo|ажил|нэр|name|таймер|timer|тэмдэглэл|journal|тэмдэглэ|note"
                                r"|наалт|sticky|сэрүүлэг|alarm|төвлөр|focus|сана|remember|дүр)(\s*[:\-]|\s)")

    def handle_input(self, text):
        t = text.strip().lstrip("?").strip() or text.strip()
        if not t:
            return
        self.chat_append("me", text.strip())
        self.bump("chats")
        self.touch()
        low = t.lower()
        # Богино эсвэл тодорхой түлхүүр үгээр эхэлсэн бол команд. Урт өгүүлбэрт команд хайхгүй:
        # "өнөөдөр хоол идсэнгүй" гэхэд тэжээвэр хооллож эхлэх ёсгүй.
        command_like = (len(t.split()) <= 3 or ("сануул" in low and re.search(r"\d", low))
                        or self.COMMAND_PREFIX.match(low))
        resp = self._run_command(t) if command_like else None
        if resp is None and not command_like and time.time() < self.journal_until:
            resp = self.save_journal(t, "Тэмдэглэлд хадгаллаа! Ярьж өгсөнд баярлалаа.")
            self.journal_until = 0.0
        if resp is None:
            resp = self.small_talk(low)
        save_state(self.st)
        self.chat_append("pet", resp)
        self.say(resp)  # чатын хариуг хоолойгоор уншихгүй, зөвхөн бөмбөлөгт гарна

    def save_journal(self, text, reply):
        extras.journal_append(DATA_DIR, text)
        if self.once_per_day("journal_count"):
            self.bump("journal")
            self.add_coins(2)
        return reply

    def comfort(self):
        """Хэрэглэгчийн дэргэд очиж зүрх гаргана."""
        if self.act == "sleep":
            self.wake()
        self.walk_to(self.cursor[0] - self.CW / 2, 4.0, cmd=True)
        self.heart_until = time.time() + 5

    def small_talk(self, low):
        """Команд биш өгүүлбэрт өгөх энгийн хариу. Ухаалаг туслах биш тул утгыг нь таамаглахгүй,
        зөвхөн сэтгэл санааны цөөн түлхүүр үгийг анзаарна."""
        def has(*words):
            return any(w in low for w in words)

        voice = random.choice(self.char()["phrases"])
        if has("ядар", "гуниг", "уйтгар", "стресс", "залхаж", "уйлмаар", "ганцаард", "санаа зов", "муухай байна",
               "tired", "sad", "stress"):
            self.comfort()
            return random.choice(["Зүгээр дээ... би дэргэд чинь байна.", "Жаахан амраарай. Чи чадна!",
                                  "Наашаа, тэвэрье! Маргааш илүү сайхан өдөр болно."])
        if has("баярлалаа", "thank"):
            self.heart_until = time.time() + 2
            return "Зүгээр ээ!"
        if has("баяр", "амжилт", "гоё", "сайхан", "ура", "хөөх", "happy", "great"):
            self.hop()
            self.heart_until = time.time() + 2
            return random.choice(["Ёстой гоё! Би ч бас баярлаж байна!", f"{voice} Сайхан мэдээ байна!"])
        if has("?", " уу", " үү", " юу", " вэ", " бэ", "яагаад", "хэзээ", "хаана", "хэн "):
            return random.choice([f"{voice} Хмм... би жижигхэн тэжээвэр болохоор үүнийг мэдэхгүй юм.",
                                  "Сайн мэдэхгүй байна... Гэхдээ 'тусламж' гэвэл чадах зүйлсээ хэлж өгье."])
        return random.choice([f"{voice} Сонсож байна!", "Аан, тийм үү? Цааш нь яриач.", "Хмм хмм, ойлголоо.",
                              f"{voice} ('тусламж' гэвэл чадах зүйлсээ хэлнэ)"])

    # ---------------------------------------------------------- commands --
    def _run_command(self, text):
        """Локал богино командууд. Ойлгоогүй бол None буцаана."""
        t = text.strip()
        low = t.lower()
        s = self.st["stats"]
        self.touch()  # цэсээр асрах (хооллох, тоглох...) ч тоосонд орно
        if low in ("гунигла", "гуниглах", "гунигтай"):  # туршиж үзэх
            self.start_lonely()
            return "..."

        def has(*words):
            return any(w in low for w in words)

        def starts(pattern):
            return re.search(r"(^|\s)(" + pattern + ")", low)

        if has("сануул", "remind"):
            return self.cmd_remind(t)
        m = re.match(r"^дүр(?:\s*[:\-]\s*|\s+)?(.*)$", low)  # "дүрс" гэх мэт -> биш
        if m and (not m.group(1) or low[3] in " :-"):
            return self.cmd_species(m.group(1).strip())
        m = re.match(r"^(сэрүүлэг|alarm)\s*(\d{1,2})[:.](\d{2})", low)
        if m:
            hh, mm = int(m.group(2)), int(m.group(3))
            if hh > 23 or mm > 59:
                return "Цаг буруу байна. Жишээ: сэрүүлэг 7:30"
            lt = time.localtime()
            due = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, hh, mm, 0, 0, 0, -1))
            if due <= time.time():
                due += 86400
            self.st["reminders"].append({"due": due, "msg": f"Сэрүүлэг {hh:02d}:{mm:02d}!", "kind": "alarm"})
            self.st["reminders"].sort(key=lambda r: r["due"])
            when = "маргааш" if time.localtime(due).tm_mday != lt.tm_mday else "өнөөдөр"
            return f"⏰ Сэрүүлэг {when} {hh:02d}:{mm:02d}-д тавигдлаа. Хэнгэрэг бэлдлээ!"
        if has("төвлөр", "focus", "таймер", "timer", "pomodoro", "помодоро"):
            if has("болих", "зогс", "stop", "off"):
                return self.stop_focus()
            m = re.search(r"(\d+)", low)
            return self.start_focus(int(m.group(1)) if m else 25)
        m = re.match(r"^(тэмдэглэ|note)\s*[:\-]\s*(.+)$", t, re.I | re.S)
        if m:
            fun.note_append(DATA_DIR, m.group(2))
            self.paper_until = time.time() + 2
            return "Тэмдэглэчихлээ! (цэс -> Мэдээлэл -> Хурдан тэмдэглэл)"
        m = re.match(r"^(наалт|sticky)(?:\s*[:\-]\s*|\s+)(.+)$", t, re.I | re.S)  # "наалтаа" -> биш
        if m:
            return self.add_sticky(m.group(2))
        if has("алим", "apple") or low in ("хоол өг", "хоол өгөх"):
            return self.spawn_food()
        m = re.match(r"^(зан|personality)(\s+.*)?$", low)  # "зангиа" -> биш
        if m:
            want = fun.PERSONALITY_BY_LABEL.get((m.group(2) or "").strip())
            if want:
                self.st["personality"], self.pers = want, fun.PERSONALITIES[want]
                return f"За, одооноос би {self.pers['label'].lower()} болно! {self.pers['hello']}"
            return (f"Миний зан: {self.pers['label']}. Солих бол: "
                    + " / ".join(f"зан {p['label'].lower()}" for p in fun.PERSONALITIES.values()))
        if low in ("салхи", "wind"):
            self.start_wind()
            return "Уууу... салхи!"
        if low in ("бороо", "rain"):
            self.rain_manual = not getattr(self, "rain_manual", False)
            return "Борооны чимээ асаалаа. (дахин 'бороо' гэвэл унтарна)" if self.rain_manual else "Бороо зогслоо."
        if low in ("цагаан сар", "сар шинэ", "битүүн"):
            self.ts_preview_until = time.time() + 60
            self.last_key = None
            return "Сар шинэдээ сайхан шинэлээрэй! (1 минут дээлээ өмсөөд үзүүлье)"
        if low in ("сүүдэр", "shadow"):
            self.set_shadow(not self.shadow)
            return "Сүүдэртэй боллоо." if self.shadow else "Сүүдрээ нууллаа."
        # тусгаарлагч (":" эсвэл зай) заавал: "ажилдаа явлаа" -> ажил нэмэхгүй
        m = re.match(r"^(хийх|todo|ажил)(?:\s*[:\-]\s*|\s+)(.+)$", t, re.I)
        if m:
            self.st["todos"].append(m.group(2).strip())
            return f"Жагсаалтад нэмлээ ({len(self.st['todos'])})."
        m = re.match(r"^(дууслаа|дууссан|done|хийсэн)\s*(\d+)", low)
        if m:
            i = int(m.group(2)) - 1
            if 0 <= i < len(self.st["todos"]):
                item = self.st["todos"].pop(i)
                s["joy"] = min(100, s["joy"] + 8)
                self.heart_until = time.time() + 2
                self.hop()
                self.bump("todos")
                self.add_coins(5)
                return f"Гоё! \"{item}\" дууслаа. +5 зоос"
            return "Ийм дугаартай ажил алга."
        m = re.match(r"^(тэмдэглэл|journal)\s*[:\-]\s*(.+)$", t, re.I | re.S)
        if m:
            return self.save_journal(m.group(2), "Тэмдэглэлд хадгаллаа!")
        m = re.match(r"^(сана|remember)\s*[:\-]\s*(.+)$", t, re.I | re.S)  # "санаа зовлоо" -> биш
        if m:
            mem = self.st.setdefault("memories", [])
            if len(mem) >= 50:
                return "Санах ой дүүрсэн (50). Эхлээд 'мартаарай 1' гэж хуучныг нь арилгаарай."
            mem.append({"text": m.group(2).strip()[:200], "t": time.time()})
            return f"Санаж авлаа! ({len(mem)})"
        m = re.match(r"^(мартаарай|март|forget)\s*(\d+)", low)
        if m:
            mem = self.st.get("memories", [])
            i = int(m.group(2)) - 1
            if 0 <= i < len(mem):
                return f"Мартлаа: {mem.pop(i)['text']}"
            return "Ийм дугаартай зүйл санахгүй байна."
        if has("санах ой", "memory"):
            return self.memory_text()
        if has("амжилт", "achievement"):
            return self.achievements_text()
        if has("зоос", "coin", "дэлгүүр", "shop"):
            return f"Надад {self.st.get('coins', 0)} зоос байна. Дэлгүүр: баруун товч -> Дэлгүүр. Дүрүүд: 'дүр'."
        if has("эрвээхэй", "butterfly"):
            return self.start_butterfly()
        if low in ("цас", "snow", "цас оруул"):
            self.set_snow(not self.snow)
            return "Цас орж байна!" if self.snow else "Цас зогслоо."
        if has("жагсаалт", "ажлууд") or low in ("todo", "list"):
            return self.todo_text()
        m = re.match(r"^(нэр|name)(?:\s*[:\-]\s*|\s+)(.+)$", t, re.I)  # "нэрээ хэлээч" -> солихгүй
        if m:
            self.st["name"] = m.group(2).strip()[:20]
            return f"Одоо намайг {self.st['name']} гэдэг!"
        if has("өнгө", "color"):
            if characters.NATURAL in low:
                self.set_theme(characters.NATURAL)
                return "Төрөлх өнгөндөө орлоо!"
            for name in sorted(THEMES, key=len, reverse=True):  # "нил ягаан"-ыг "ягаан"-аас түрүүлж шалгана
                if name in low:
                    if name not in FREE_THEMES and not self.owns(f"theme:{name}"):
                        return f"{name} өнгийг эхлээд дэлгүүрээс авах хэрэгтэй."
                    self.set_theme(name)
                    return f"{name} өнгөтэй боллоо!"
            return "Өнгө: " + ", ".join([characters.NATURAL] + [n for n in THEMES
                                                              if n in FREE_THEMES or self.owns(f"theme:{n}")])
        if has("тусламж", "help") or low == "?":
            return HELP
        if has("статус", "status", "байдал"):
            return self.status_text()
        if has("цаг хэд", "хэдэн цаг") or low == "time":
            return "Одоо " + time.strftime("%H:%M") + " байна."
        if has("бөмбөг", "ball"):
            if self.ball and has("болих", "хангалттай", "stop"):
                self.stop_ball("За, бөмбөг хангалттай!")
                return "Бөмбөг тоглоом дууслаа."
            return self.start_ball()
        if starts("эм") or has("medicine"):
            if not self.st.get("sick"):
                return "Би эрүүл байна шүү! Эм хэрэггүй."
            self.st["sick"] = False
            self.st["neglect_since"] = None
            s["energy"] = min(100, s["energy"] + 10)
            s["hunger"] = max(s["hunger"], 20)
            s["joy"] = max(s["joy"], 20)
            self.pill_until = time.time() + 2.5
            return "Гашуун байлаа... Гэхдээ эдгэрлээ! Баярлалаа."
        if has("дага", "follow"):
            self.set_mode("follow")
            return "За, чамайг дагана!"
        if has("чөлөө", "free", "сэлгүүц"):
            self.set_mode("free")
            return "Хүссэн газраа явъя!"
        if has("хүлээ", "нэг газар", "stay") or starts("суу"):
            self.set_mode("stay")
            return "За, энд хүлээж байя."
        if starts("сэр") or has("wake"):
            if self.act == "sleep":
                self.wake()
                return "Сэрлээ!"
            return "Би сэрүүн байна шүү!"
        if has("унт", "sleep"):
            self.sleep("cmd")
            return "Сайхан амраарай... zzz"
        if has("бүжиг", "dance"):
            self.start_cmd_act("dance", 6)
            return "Бүжиглэе!"
        if has("үсэр", "jump"):
            if self.act == "sleep":
                self.wake()
            self.hop(1.2)
            return "Хоп!"
        if has("хоол", "feed", "eat") or starts("ид"):
            if s["hunger"] >= 95:
                return "Цадсан байна, баярлалаа!"
            self.start_cmd_act("eat", 3)
            return "Ам-ам-ам..."
        if has("тогло", "play"):
            if s["energy"] < 15:
                return "Ядарсан байна... эхлээд унтъя."
            self.start_cmd_act("play", 5)
            return "Тоглоё!"
        if has("зүүн", "left"):
            self.set_mode("stay")
            self.walk_to(self.wa[0], 3.5, cmd=True)
            return "Зүүн тийш!"
        if has("баруун", "right"):
            self.set_mode("stay")
            self.walk_to(self.wa[2], 3.5, cmd=True)
            return "Баруун тийш!"
        if has("төв", "дунд", "center"):
            self.set_mode("stay")
            self.walk_to((self.wa[0] + self.wa[2]) / 2 - self.CW / 2, 3.5, cmd=True)
            return "Голдоо очлоо!"
        if has("наашаа", "ирээрэй", "come"):
            self.set_mode("stay")
            self.walk_to(self.cursor[0] - self.CW / 2, 4.5, cmd=True)
            return "Ирлээ!"
        if low in ("сайн уу", "сайн байна уу", "hello", "hi", "сн уу"):
            self.hop()
            return f"Сайн уу! Би {self.st['name']}. {random.choice(self.char()['phrases'])}"
        if has("баярлалаа", "thank"):
            self.heart_until = time.time() + 2
            return "Зүгээр ээ!"
        if has("хайртай", "love"):
            self.heart_until = time.time() + 3
            s["joy"] = min(100, s["joy"] + 5)
            return "Би ч бас!"
        return None

    def cmd_species(self, word):
        """'дүр' -> цуглуулга нээнэ; 'дүр муур' -> эзэмшсэн бол шууд солино."""
        if not word:
            self.open_gallery()
            return "Дүрийн цуглуулгыг нээлээ! Хүссэн дүрээ сонгоорой."
        key = characters.find(word)
        if not key:
            return "Ийм дүр алга. Байгаа дүрүүд: " + ", ".join(c["label"].lower() for c in characters.CHARACTERS.values())
        ch = characters.CHARACTERS[key]
        if not self.owns(f"species:{key}"):
            return f"{ch['label']} дүрийг эхлээд авах хэрэгтэй ({ch['price']} зоос). 'дүр' гэж бичээд цуглуулгаа нээгээрэй."
        if key == self.species():
            return f"Би аль хэдийн {ch['label'].lower()} байна шүү дээ!"
        self.set_species(key, announce=False)
        self.heart_until = time.time() + 2
        self.hop(0.9)
        self.sound("happy")
        return ch["hello"]

    def cmd_remind(self, t):
        low = t.lower()
        now = time.time()
        due, span = None, None
        m = re.search(r"(\d+(?:[.,]\d+)?)\s*(сек\w*|мин\w*|цаг\w*|sec\w*|min\w*|hour\w*|hr\w*|[смцhms]\b)", low)
        if m:
            n = float(m.group(1).replace(",", "."))
            u = m.group(2)
            if u[0] in "цh":
                mult = 3600
            elif u[0] in "мm":
                mult = 60
            else:
                mult = 1
            due, span = now + n * mult, m.span()
        else:
            m = re.search(r"(\d{1,2}):(\d{2})", low)
            if m:
                lt = time.localtime(now)
                due = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, int(m.group(1)), int(m.group(2)), 0, 0, 0, -1))
                if due <= now:
                    due += 86400
                span = m.span()
        if due is None:
            return 'Хэзээ? Жишээ: "10 минутын дараа сануул: цай уух" эсвэл "15:30-д сануул уулзалт"'
        msg = t[:span[0]] + " " + t[span[1]:]
        msg = re.sub(r"^\s*-?д\b", " ", msg)  # "15:30-д" -ийн дагавар
        msg = re.sub(r"(дараа|сануул\w*|remind( me)?|\bin\b|\bat\b|\bafter\b)", " ", msg, flags=re.I)
        msg = re.sub(r"\s+", " ", msg).strip(" :,.-")
        msg = msg or "Цаг боллоо!"
        self.add_reminder(due, msg)
        return f"{time.strftime('%H:%M', time.localtime(due))}-д сануулна: {msg}"

    def add_reminder(self, due, msg):
        self.st["reminders"].append({"due": due, "msg": msg})
        self.st["reminders"].sort(key=lambda r: r["due"])

    def alarm(self, msg):
        if self.act == "sleep":
            self.wake()
        self.bang_until = time.time() + 6
        self.say("САНУУЛГА: " + msg, 15000)
        if self.st.get("voice"):
            extras.speak(msg)
        self.hop(1.2)
        self.root.after(700, lambda: self.hop(1.0))
        self.sound("alert")

    def status_text(self):
        s = self.st["stats"]
        days = int(self.age_days())
        stage = {"baby": "нялх", "child": "хүүхэд", "adult": "том"}[self.stage()]
        mode = {"free": "чөлөөтэй", "follow": "дагаж байна", "stay": "хүлээж байна"}.get(self.mode, self.mode)
        return (f"{self.st['name']} ({days} өдөртэй, {stage}{', өвчтэй' if self.st.get('sick') else ''})\n"
                f"Цадалт: {s['hunger']:.0f}%   Баяр: {s['joy']:.0f}%   Энерги: {s['energy']:.0f}%\n"
                f"Дүр: {self.char()['label'] if not self.species().startswith('custom:') else 'миний зураг'}   "
                f"Горим: {mode}   Зан: {self.pers['label']}   Зоос: {self.st.get('coins', 0)}"
                + (f"\n🎧 Төвлөрч байна: {int((self.st['focus_until'] - time.time()) // 60) + 1} мин үлдсэн"
                   if self.focusing() else ""))

    def todo_text(self):
        if not self.st["todos"]:
            return 'Жагсаалт хоосон. "хийх: ..." гэж нэмээрэй.'
        return "Хийх ажлууд:\n" + "\n".join(f"  {i + 1}. {x}" for i, x in enumerate(self.st["todos"]))

    def reminder_text(self):
        if not self.st["reminders"]:
            return "Сануулга алга."
        return "Сануулгууд:\n" + "\n".join(
            f"  {time.strftime('%m/%d %H:%M', time.localtime(r['due']))}  {r['msg']}" for r in self.st["reminders"])

    def integration_text(self):
        h = self.cfg.get("http_api", {})
        return (f"HTTP API: 127.0.0.1:{h.get('port')} (token config.json-д)" if self.http.server
                else "HTTP API: унтраалттай")

    def run(self):
        self.root.mainloop()


def main():
    if sys.platform != "win32":
        print("TamaPet зөвхөн Windows дээр ажиллана.")
        return
    if "--restart" in sys.argv:
        time.sleep(1.5)  # хуучин процесс дуусахыг хүлээнэ
    kernel32.CreateMutexW(None, False, "TamaPet_single_instance_mutex")
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        return
    try:
        Pet().run()
    except Exception:
        log_error()
        raise


if __name__ == "__main__":
    main()
