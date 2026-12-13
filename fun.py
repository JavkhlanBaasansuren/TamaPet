# -*- coding: utf-8 -*-
"""
TamaPet-ийн 3 дахь багц: зан чанар, нүүрний хувирал, Цагаан сар, салхи, борооны чимээ,
нар мандах/жаргах, хоол чирэх, наалт цаас, сүүдэр, хурдан тэмдэглэл.
"""
import ctypes
import math
import os
import random
import struct
import time
import tkinter as tk
import wave

TRANSP = "#ff00ff"

# -------------------------------------------------------------- Зан чанар ----
# walk: сэлгүүцэх магадлал, idle_sleep: хэрэглэгч хэдэн секунд хөдлөхгүй бол унтах,
# energy: энерги буурах үржвэр, hop: сул үед санамсаргүй үсрэх магадлал
PERSONALITIES = {
    "lazy": {"label": "Залхуу", "walk": 0.25, "idle_sleep": 90, "energy": 1.3, "hop": 0.0,
             "hello": "Аах... (эвшээв) Би жаахан залхуу шүү."},
    "playful": {"label": "Тоглоомч", "walk": 0.65, "idle_sleep": 240, "energy": 1.0, "hop": 0.18,
                "hello": "Тоглоё! Тоглоё! Би их тоглоомч!"},
    "shy": {"label": "Ичимхий", "walk": 0.4, "idle_sleep": 180, "energy": 1.0, "hop": 0.0,
            "hello": "Сайн... сайн уу... (ичив)"},
}
PERSONALITY_BY_LABEL = {v["label"].lower(): k for k, v in PERSONALITIES.items()}

SLEEP_TALK = ["...алим...", "...бөмбөг... хэхэ...", "...эрвээхэй... барина...", "...ммм... бууз...",
              "...дахиад нэг минут...", "...zzz... хайртай..."]
SHY_PHRASES = ["Ичмээр юм...", "(улайв)", "Х-хи...", "Т-тийм ээ..."]
YAWNS = ["Аах... (эвшээв)", "Залхуу хүрч байна...", "Жаахан хэвтмээр байна..."]

# --------------------------------------------------------- Нүд, давхарга ----
EYES_EXTRA = {
    "half": (".DBDDBBBBBBDDBD.", ".DBWKBBBBBBWKBD."),   # нойрмог / уйдсан
    "dizzy": (".DBKBKBBBBKBKBD.", ".DBBKBBBBBBKBBD."),  # толгой эргэсэн
}

# {мөр: 16 тэмдэгт}, өнгөний толь. '.' = зурахгүй
OVERLAYS = {
    "brow_angry": ({5: "...K........K...", 6: "....K......K...."}, {"K": "#1a1a1a"}),
    "brow_worry": ({5: "....K......K....", 6: "...K........K..."}, {"K": "#1a1a1a"}),
    "blush": ({9: "..PPP......PPP.."}, {"P": "#ff7aa2"}),
    "headphones": ({2: "....HHHHHHHH....", 3: "...H........H...", 4: "..H..........H..",
                    5: ".H............H.", 6: "CC............CC", 7: "CC............CC",
                    8: "CC............CC"}, {"H": "#2b2d42", "C": "#e63946"}),
    "deel": ({12: "..DTTTTTTTTTTD..", 13: "...YYYYYYYYYY..."}, {"T": "#1f5fbf", "Y": "#f2c14e", "D": "#123a75"}),
}
TSAGAAN_SAR_HAT = ({1: ".......RR.......", 2: "......TTTT......", 3: "....FFFFFFFF....",
                    4: "...FFFFFFFFFF..."}, {"R": "#d62828", "T": "#1f5fbf", "F": "#7a5230"})

FUN_GLYPHS = {
    "buuz": ([".W.W.", "WWWWW", "WWWWW", ".WWW."], {"W": "#f4efe6"}),
    "drum": (["Y...Y", "RRRRR", "YYYYY", "RRRRR"], {"R": "#d62828", "Y": "#f2c14e"}),
    "wind": (["WWWW...", ".......", "..WWWWW"], {"W": "#c9d6e3"}),
    "paper": (["YYYY", "YKKY", "YKKY", "YYYY"], {"Y": "#ffe066", "K": "#9c8a3a"}),
    "spark": (["Y.Y", ".Y.", "Y.Y"], {"Y": "#ffd166"}),
}

# ------------------------------------------------------------ Цагаан сар ----
# Шинийн нэгэн (сар шинийн 1). Жил бүр өөр тул config.json -> "tsagaan_sar"-аар засаж/нэмж болно.
TSAGAAN_SAR = {"2026": "02-18", "2027": "02-07"}


def tsagaan_sar_day(cfg, when=None):
    """Битүүнээс шинийн 3 хүртэл бол 0..4 (0=битүүн), үгүй бол None."""
    lt = time.localtime(when)
    dates = dict(TSAGAAN_SAR)
    dates.update(cfg.get("tsagaan_sar") or {})
    md = dates.get(str(lt.tm_year))
    if not md:
        return None
    try:
        mon, day = (int(x) for x in md.split("-"))
        start = time.mktime((lt.tm_year, mon, day, 0, 0, 0, 0, 0, -1)) - 86400  # битүүн
    except Exception:
        return None
    today = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 12, 0, 0, 0, 0, -1))
    d = int((today - start) // 86400)
    return d if 0 <= d <= 3 else None


# ------------------------------------------------ Нар мандах / жаргах ----
def sun_times(lat, lon, when=None):
    """Нар мандах, жаргах цагийг (локал цагийн секунд) ойролцоогоор тооцно. Сүлжээ шаардахгүй."""
    lt = time.localtime(when)
    n = lt.tm_yday
    decl = math.radians(23.44) * math.sin(2 * math.pi * (284 + n) / 365)
    la = math.radians(lat)
    x = -math.tan(la) * math.tan(decl)
    if not -1 <= x <= 1:
        return None
    half = math.degrees(math.acos(x)) / 15.0  # цаг
    b = 2 * math.pi * (n - 81) / 364
    eot = 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)  # минут
    tz = (lt.tm_gmtoff or 0) / 3600.0
    noon = 12 + (tz * 15 - lon) / 15.0 - eot / 60.0
    midnight = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
    return midnight + (noon - half) * 3600, midnight + (noon + half) * 3600


# -------------------------------------------------------- Борооны чимээ ----
def make_rain_wav(path, seconds=4, rate=22050):
    """Зөөлөн борооны чимээ (шүүсэн шуугиан + дусал) үүсгэнэ. Нэг удаа л бичнэ."""
    if os.path.exists(path):
        return path
    n = seconds * rate
    rnd = random.Random(7)
    out = bytearray()
    lp = 0.0
    drops = []
    fade = rate // 4
    for i in range(n):
        lp += (rnd.uniform(-1, 1) - lp) * 0.08  # бага давтамжтай шуугиан
        v = lp * 0.55
        if rnd.random() < 0.0009:
            drops.append([rnd.uniform(0.15, 0.35), rnd.uniform(1800, 3500)])
        for dr in drops:
            v += dr[0] * math.sin(i * dr[1] / rate * 2 * math.pi)
            dr[0] *= 0.993
        drops = [d for d in drops if d[0] > 0.01]
        g = min(1.0, i / fade, (n - i) / fade)  # давталтын заагийг зөөлрүүлнэ
        out += struct.pack("<h", int(max(-1, min(1, v * g)) * 9000))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(out))
    return path


# -------------------------------------------------------- Хурдан тэмдэглэл ----
def note_path(data_dir):
    return os.path.join(data_dir, "notes.md")


def note_append(data_dir, text):
    path = note_path(data_dir)
    os.makedirs(data_dir, exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(f"- [{time.strftime('%Y-%m-%d %H:%M')}] {text.strip()}\n")
    return path


# ------------------------------------------------------------ туслах ----
_u32 = ctypes.windll.user32
_u32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
_u32.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]


def click_through(win):
    try:
        win.update_idletasks()
        hwnd = int(win.wm_frame(), 16)
        style = _u32.GetWindowLongW(hwnd, -20)
        _u32.SetWindowLongW(hwnd, -20, style | 0x80000 | 0x20 | 0x80)  # LAYERED|TRANSPARENT|TOOLWINDOW
        return bool(_u32.GetWindowLongW(hwnd, -20) & 0x20)
    except Exception:
        return False


def _overlay_window(root):
    w = tk.Toplevel(root)
    w.overrideredirect(True)
    w.attributes("-topmost", True)
    w.config(bg=TRANSP)
    w.attributes("-transparentcolor", TRANSP)
    return w


# ---------------------------------------------------------------- Сүүдэр ----
class Shadow:
    """Тэжээврийн доорх хагас тунгалаг сүүдэр. Товшилтыг нэвтрүүлнэ."""

    def __init__(self, root, S):
        self.S = S
        self.W, self.H = 14 * S, 2 * S
        self.win = _overlay_window(root)
        self.win.attributes("-alpha", 0.35)
        self.c = tk.Canvas(self.win, width=self.W, height=self.H, bg=TRANSP, highlightthickness=0)
        self.c.pack()
        self.oval = self.c.create_oval(0, 0, self.W, self.H, fill="#000000", outline="")
        self.win.geometry(f"{self.W}x{self.H}+-500+-500")
        self.ok = click_through(self.win)
        if not self.ok:
            self.destroy()
        self.last = None
        self.hidden = False

    def place(self, cx, gy, scale):
        scale = max(0.3, min(1.0, scale))
        w, h = self.W * scale, self.H * scale
        key = (int(cx), int(gy), round(scale, 2))
        if key == self.last and not self.hidden:
            return
        self.last = key
        if self.hidden:
            self.win.deiconify()
            self.hidden = False
        x0 = (self.W - w) / 2
        self.c.coords(self.oval, x0, (self.H - h) / 2, x0 + w, (self.H + h) / 2)
        self.win.geometry(f"+{int(cx - self.W / 2)}+{int(gy - self.H / 2)}")

    def hide(self):
        if not self.hidden:
            self.win.withdraw()
            self.hidden = True

    def destroy(self):
        try:
            self.win.destroy()
        except Exception:
            pass


# ----------------------------------------------------------------- Хоол ----
FOOD_ART = (["..L..", ".RRR.", "RRWRR", "RRRRR", ".RRR."], {"L": "#4caf50", "R": "#e53935", "W": "#ff8a80"})


class Food:
    """Чирээд тэжээвэр дээр тавих алим. Газар унавал тэжээвэр очиж идэнэ."""

    def __init__(self, root, S, x, y, area_fn):
        self.g = max(3, S * 4 // 5)
        self.size = 5 * self.g
        self.area_fn = area_fn
        self.win = _overlay_window(root)
        c = tk.Canvas(self.win, width=self.size, height=self.size, bg=TRANSP, highlightthickness=0, cursor="hand2")
        c.pack()
        rows, pal = FOOD_ART
        for r, row in enumerate(rows):
            for cc, ch in enumerate(row):
                if ch != ".":
                    c.create_rectangle(cc * self.g, r * self.g, (cc + 1) * self.g, (r + 1) * self.g,
                                       fill=pal[ch], outline="")
        self.x, self.y, self.vy = float(x), float(y), 0.0
        self.drag = None
        self.dropped = False
        self.started = time.time()
        c.bind("<ButtonPress-1>", self._press)
        c.bind("<B1-Motion>", self._motion)
        c.bind("<ButtonRelease-1>", self._release)
        self.step()

    def _press(self, e):
        self.drag = (e.x_root - self.x, e.y_root - self.y)

    def _motion(self, e):
        if self.drag:
            self.x, self.y = e.x_root - self.drag[0], e.y_root - self.drag[1]
            self.vy = 0.0

    def _release(self, e):
        self.drag = None
        self.dropped = True

    def ground(self):
        return self.area_fn(self.x + self.size / 2, self.y + self.size / 2)[3] - self.size

    def on_ground(self):
        return self.y >= self.ground() - 0.5

    def step(self):
        if not self.drag:
            g = self.ground()
            if self.y < g:
                self.vy += 1.0
                self.y = min(g, self.y + self.vy)
            else:
                self.y, self.vy = g, 0.0
        self.win.geometry(f"{self.size}x{self.size}+{int(self.x)}+{int(self.y)}")

    def center(self):
        return self.x + self.size / 2, self.y + self.size / 2

    def destroy(self):
        try:
            self.win.destroy()
        except Exception:
            pass


# ----------------------------------------------------------- Наалт цаас ----
class StickyNote:
    """Ширээн дээрх шар наалт цаас. Чирж зөөнө, × дарж хаана."""

    def __init__(self, root, note, on_move, on_close):
        self.note = note
        self.on_move, self.on_close = on_move, on_close
        w = tk.Toplevel(root)
        self.win = w
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.config(bg="#e0c341")
        inner = tk.Frame(w, bg="#fff3a8")
        inner.pack(padx=1, pady=1)
        bar = tk.Frame(inner, bg="#ffe066", cursor="fleur")
        bar.pack(fill="x")
        tk.Label(bar, text="📌", bg="#ffe066", font=("Segoe UI Emoji", 8)).pack(side="left", padx=3)
        tk.Label(bar, text=time.strftime("%m/%d %H:%M", time.localtime(note.get("t", time.time()))),
                 bg="#ffe066", fg="#7a6a1a", font=("Segoe UI", 8)).pack(side="left")
        x = tk.Label(bar, text="×", bg="#ffe066", fg="#7a6a1a", font=("Segoe UI", 10, "bold"), cursor="hand2")
        x.pack(side="right", padx=4)
        x.bind("<Button-1>", lambda e: self.close())
        body = tk.Label(inner, text=note["text"], bg="#fff3a8", fg="#3a3200", font=("Segoe UI", 10),
                        justify="left", wraplength=170, padx=8, pady=6, anchor="w")
        body.pack(fill="both")
        for wid in (bar, body):
            wid.bind("<ButtonPress-1>", self._press)
            wid.bind("<B1-Motion>", self._motion)
            wid.bind("<ButtonRelease-1>", self._release)
        w.geometry(f"+{int(note['x'])}+{int(note['y'])}")
        self.drag = None

    def _press(self, e):
        self.drag = (e.x_root - self.win.winfo_x(), e.y_root - self.win.winfo_y())

    def _motion(self, e):
        if self.drag:
            self.win.geometry(f"+{e.x_root - self.drag[0]}+{e.y_root - self.drag[1]}")

    def _release(self, e):
        if self.drag:
            self.drag = None
            self.note["x"], self.note["y"] = self.win.winfo_x(), self.win.winfo_y()
            self.on_move()

    def close(self):
        self.destroy()
        self.on_close(self)

    def destroy(self):
        try:
            self.win.destroy()
        except Exception:
            pass
