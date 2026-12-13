# -*- coding: utf-8 -*-
"""
TamaPet нэмэлтүүд: малгай/дагалдах хэрэгсэл, дэлгүүр, амжилт, цаг агаар,
цас, эрвээхэй, хоолойгоор унших (TTS), өдрийн тэмдэглэл, өөрийн зурсан дүр.
(Бэлэн дүрүүд characters.py-д.)
"""
import ctypes
import json
import math
import os
import random
import subprocess
import time
import tkinter as tk
import urllib.request

CREATE_NO_WINDOW = 0x08000000
TRANSP = "#ff00ff"

EXTRA_HATS = {
    "cap": ({2: ".....RRRRRR.....", 3: "....RRRRRRRR....", 4: "....RRRRRRRRRRR."}, {"R": "#2f6fd6"}),
    "bow": ({2: "..........PP.PP.", 3: "...........PPP..", 4: "..........PP.PP."}, {"P": "#ff5fa2"}),
    "flower": ({1: "......P.P.......", 2: ".......Y........", 3: "......P.P......."},
               {"P": "#ff8fc7", "Y": "#ffd166"}),
}
EXTRA_HAT_LABELS = {"cap": "Бейсболк", "bow": "Бантан", "flower": "Цэцэг"}

# Дагалдах хэрэгсэл (16x16 дээрх давхарга)
SCARF = ({12: "...RRRRRRRRRR...", 13: "...........RR..."}, {"R": "#e63946"})

EXTRA_GLYPHS = {
    "cup": (["W...W", "WBBBW", "WBBBW", ".WWW."], {"W": "#e8eef5", "B": "#4aa3ff"}),
    "umbrella": (["...UUU...", ".UUUUUUU.", "UUUUUUUUU", "....H....", "....H....", "....HH..."],
                 {"U": "#7b5cff", "H": "#5c4a2a"}),
    "coin": ([".YY.", "YOOY", "YOOY", ".YY."], {"Y": "#f2c14e", "O": "#ffe08a"}),
    "star": (["..Y..", "YYYYY", ".YYY.", "Y...Y"], {"Y": "#ffd166"}),
}

EXTRA_THEMES = {
    "алтан": ("#f2c14e", "#7a5a12", "#f08a6c"),
    "хар": ("#3a3a46", "#111118", "#c86b8a"),
}

# ---------------------------------------------------------- Дэлгүүр ----
SHOP = [
    ("hat:cap", "Бейсболк", 30), ("hat:bow", "Бантан", 30), ("hat:flower", "Цэцэг", 40),
    ("hat:party", "Баярын малгай", 50), ("hat:santa", "Санта малгай", 60),
    ("hat:naadam", "Наадмын малгай", 60), ("hat:crown", "Титэм", 120),
    ("theme:хар", "Хар өнгө", 80), ("theme:алтан", "Алтан өнгө", 100),
]  # дүрүүдийн үнэ characters.py-д, "Дүр сонгох..." цонхноос авна

# ------------------------------------------------------------ Амжилт ----
# (id, нэр, тоолуур, босго, шагнал зоос)
ACHIEVEMENTS = [
    ("pet_1", "Анхны илбэлт", "pets", 1, 10),
    ("pet_100", "Илбэлтийн мастер", "pets", 100, 30),
    ("feed_10", "Сайн асрагч", "feeds", 10, 20),
    ("todo_10", "Ажилсаг", "todos", 10, 30),
    ("kick_50", "Хөлбөмбөгчин", "kicks", 50, 30),
    ("chat_20", "Яриа хөөрөөтэй", "chats", 20, 20),
    ("water_20", "Усан хүн", "water", 20, 20),
    ("eyes_20", "Хурц нүд", "eyes", 20, 20),
    ("streak_7", "7 хоног хамт", "streak", 7, 50),
    ("butterfly_5", "Эрвээхэй анчин", "butterflies", 5, 20),
    ("journal_7", "Тэмдэглэлч", "journal", 7, 30),
]

# ---------------------------------------------------------- Цаг агаар ----
def weather_kind(code):
    if code == 0:
        return "clear", "цэлмэг"
    if code in (1, 2, 3):
        return "cloudy", "үүлэрхэг"
    if code in (45, 48):
        return "fog", "манантай"
    if code in (71, 73, 75, 77, 85, 86):
        return "snow", "цастай"
    if code >= 95:
        return "storm", "аянгатай"
    if 51 <= code <= 82:
        return "rain", "бороотой"
    return "cloudy", "үүлэрхэг"


def fetch_weather(lat, lon):
    url = ("https://api.open-meteo.com/v1/forecast"
           f"?latitude={float(lat):.2f}&longitude={float(lon):.2f}"
           "&current=temperature_2m,weather_code,wind_speed_10m&daily=temperature_2m_max,temperature_2m_min"
           "&wind_speed_unit=ms&timezone=auto&forecast_days=1")
    req = urllib.request.Request(url, headers={"User-Agent": "TamaPet"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        d = json.loads(resp.read().decode("utf-8"))
    cur = d["current"]
    kind, desc = weather_kind(int(cur["weather_code"]))
    daily = d.get("daily", {})
    return {"temp": float(cur["temperature_2m"]), "kind": kind, "desc": desc,
            "wind": float(cur.get("wind_speed_10m") or 0.0),
            "tmax": (daily.get("temperature_2m_max") or [None])[0],
            "tmin": (daily.get("temperature_2m_min") or [None])[0], "t": time.time()}


# ------------------------------------------------------- Хоолой (TTS) ----
_TRANSLIT = {"а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "ye", "ё": "yo", "ж": "j", "з": "z",
             "и": "i", "й": "i", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "ө": "u", "п": "p",
             "р": "r", "с": "s", "т": "t", "у": "u", "ү": "u", "ф": "f", "х": "kh", "ц": "ts", "ч": "ch",
             "ш": "sh", "щ": "sh", "ъ": "", "ы": "ii", "ь": "i", "э": "e", "ю": "yu", "я": "ya"}


def translit(text):
    out = []
    for ch in text:
        lo = ch.lower()
        if lo in _TRANSLIT:
            t = _TRANSLIT[lo]
            out.append(t.capitalize() if ch != lo and t else t)
        elif ord(ch) < 128:
            out.append(ch)
        else:
            out.append(" ")
    return "".join(out)


_speaker = None


def speak(text):
    """Windows-ийн хоолойгоор уншина. Монгол хоолой байхгүй тул латинаар хөрвүүлж уншина."""
    global _speaker
    if _speaker and _speaker.poll() is None:
        _speaker.kill()
    t = translit(text)[:500]
    if not t.strip():
        return
    cmd = ["powershell", "-NoProfile", "-NonInteractive", "-Command",
           "Add-Type -AssemblyName System.Speech; "
           "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate = 1; "
           "$s.Speak([Console]::In.ReadToEnd())"]
    try:
        _speaker = subprocess.Popen(cmd, stdin=subprocess.PIPE, creationflags=CREATE_NO_WINDOW)
        _speaker.stdin.write(t.encode("ascii", "ignore"))
        _speaker.stdin.close()
    except Exception:
        _speaker = None


# ----------------------------------------------------------- Тэмдэглэл ----
def journal_path(data_dir, when=None):
    return os.path.join(data_dir, "journal", time.strftime("%Y-%m", time.localtime(when)) + ".md")


def journal_append(data_dir, text):
    path = journal_path(data_dir)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(f"\n## {time.strftime('%Y-%m-%d %H:%M')}\n\n{text.strip()}\n")
    return path


# ------------------------------------------------- Өөрийн зурсан дүр ----
def _pixel_grid(img):
    """16x16 зураг -> 16 мөр өнгөний жагсаалт (None=тунгалаг)."""
    grid = []
    for y in range(16):
        row = []
        for x in range(16):
            if img.transparency_get(x, y):
                row.append(None)
            else:
                r, g, b = img.get(x, y)[:3]
                row.append(f"#{r:02x}{g:02x}{b:02x}")
        grid.append(row)
    return grid


def _shrink_photo(src, target):
    """Тунгалаг хэсэггүй том зургийг (фото) target px болтол дундажлаж жижгэрүүлээд дугуй хүрээнд оруулна.
    tk-ийн subsample нь пиксель алгасдаг тул шууд хэрэглэвэл бүдүүн ширхэгтэй болдог."""
    k = max(1, max(src.width(), src.height()) // (target * 3))
    pre = src.subsample(k) if k > 1 else src  # дундажлах ажлыг багасгах урьдчилсан алхам
    pw, ph = pre.width(), pre.height()
    split = pre.tk.splitlist
    px = [[(int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)) for c in split(row)]
          for row in split(pre.tk.call(pre.name, "data"))]
    scale = target / max(pw, ph)
    tw, th = max(1, round(pw * scale)), max(1, round(ph * scale))
    out = tk.PhotoImage(width=tw, height=th)
    lines = []
    for ty in range(th):
        y0 = ty * ph // th
        y1 = max(y0 + 1, (ty + 1) * ph // th)
        line = []
        for tx in range(tw):
            x0 = tx * pw // tw
            x1 = max(x0 + 1, (tx + 1) * pw // tw)
            r = g = b = 0
            for yy in range(y0, y1):
                for p in px[yy][x0:x1]:
                    r += p[0]
                    g += p[1]
                    b += p[2]
            n = (y1 - y0) * (x1 - x0)
            col = f"#{r // n:02x}{g // n:02x}{b // n:02x}"
            line.append("#ff01ff" if col == TRANSP else col)  # цонхны тунгалаг өнгөтэй давхцахгүй
        lines.append("{" + " ".join(line) + "}")
    out.put(" ".join(lines))
    cx, cy, rad2 = (tw - 1) / 2, (th - 1) / 2, (min(tw, th) / 2) ** 2
    for y in range(th):
        for x in range(tw):
            if (x - cx) ** 2 + (y - cy) ** 2 > rad2:
                out.transparency_set(x, y, True)
    return out


def _fit_image(src, target):
    """Дурын хэмжээтэй зургийг дүрийн биеийн хэмжээнд (target px) тааруулна."""
    w, h = src.width(), src.height()
    big = max(w, h)
    if big <= target:  # жижиг пиксель зураг: бүхэл тоогоор томруулна (ирмэг нь тод үлдэнэ)
        z = target // big
        return src.zoom(z) if z > 1 else src
    corners = ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))
    if any(src.transparency_get(x, y) for x, y in corners):  # тунгалаг дэвсгэртэй: хэлбэрийг нь хадгална
        return src.subsample(-(-big // target))
    return _shrink_photo(src, target)


def load_custom_skins(skins_dir, S=5):
    """skins/*.png, *.gif -> {нэр: {"grid": 16 мөр өнгө} | {"img": PhotoImage}}.
    16x16 бол пиксель дүр (grid), өөр хэмжээтэй бол биеийн хэмжээнд тааруулсан зураг (img)."""
    skins = {}
    if not os.path.isdir(skins_dir):
        return skins
    for fn in sorted(os.listdir(skins_dir)):
        if not fn.lower().endswith((".png", ".gif")):
            continue
        try:
            img = tk.PhotoImage(file=os.path.join(skins_dir, fn))
            if img.width() == 16 and img.height() == 16:
                skin = {"grid": _pixel_grid(img)}
            else:
                skin = {"img": _fit_image(img, 14 * S)}
            skins[os.path.splitext(fn)[0]] = skin
        except Exception:
            continue
    return skins


# ----------------------------------------------------------------- Цас ----
_u32 = ctypes.windll.user32
_u32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
_u32.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]


class Snow:
    """Ширээн дээр цас бууна. Цонх хулганы товшилтыг нэвтрүүлдэг (click-through)."""

    def __init__(self, root, area, count=70):
        left, top, right, bottom = area
        self.left, self.top = left, top
        self.w, self.h = right - left, bottom - top
        self.prints = []  # [(canvas id, үүссэн цаг)] — цасан дээрх мөр, аажмаар арилна
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.config(bg=TRANSP)
        self.win.attributes("-transparentcolor", TRANSP)
        self.win.geometry(f"{self.w}x{self.h}+{left}+{top}")
        self.c = tk.Canvas(self.win, width=self.w, height=self.h, bg=TRANSP, highlightthickness=0)
        self.c.pack()
        self.flakes = []
        for _ in range(count):
            s = random.choice([2, 3, 3, 4])
            x, y = random.uniform(0, self.w), random.uniform(0, self.h)
            fid = self.c.create_rectangle(x, y, x + s, y + s, fill="#ffffff", outline="#dfe9f5")
            self.flakes.append([fid, y, random.uniform(0.6, 1.4) * s / 2, random.uniform(0, 6.28)])
        self.win.update_idletasks()
        self.ok = self._click_through()
        if not self.ok:  # товшилт нэвтрүүлж чадахгүй бол дэлгэц хаахгүйн тулд шууд устгана
            self.destroy()

    def _click_through(self):
        try:
            hwnd = int(self.win.wm_frame(), 16)
            style = _u32.GetWindowLongW(hwnd, -20)  # GWL_EXSTYLE
            _u32.SetWindowLongW(hwnd, -20, style | 0x80000 | 0x20 | 0x80)  # LAYERED|TRANSPARENT|TOOLWINDOW
            return bool(_u32.GetWindowLongW(hwnd, -20) & 0x20)
        except Exception:
            return False

    def footprint(self, x, y, size):
        """Дэлгэцийн (x, y) цэгт жижиг мөр үлдээнэ."""
        cx, cy = x - self.left, y - self.top
        if not (0 <= cx <= self.w and 0 <= cy <= self.h):
            return
        fid = self.c.create_oval(cx, cy - size / 2, cx + size * 1.4, cy + size / 2, fill="#9fb3c8", outline="")
        self.prints.append((fid, time.time()))

    def step(self, frame):
        if self.prints and frame % 10 == 0:
            now, keep = time.time(), []
            for fid, t in self.prints:
                age = now - t
                if age > 9:
                    self.c.delete(fid)
                    continue
                if age > 3:  # бүдгэрнэ
                    self.c.itemconfig(fid, fill="#c7d4e2" if age < 6 else "#e3ebf3")
                keep.append((fid, t))
            self.prints = keep
        for f in self.flakes:
            fid, y, speed, ph = f
            dx = math.sin(frame / 25.0 + ph) * 0.6
            ny = y + speed
            if ny > self.h:
                self.c.move(fid, dx, -self.h)
                ny -= self.h
            else:
                self.c.move(fid, dx, speed)
            f[1] = ny

    def destroy(self):
        try:
            self.win.destroy()
        except Exception:
            pass


# ------------------------------------------------------------ Эрвээхэй ----
BUTTERFLY_FRAMES = (["W.....W", "WW.K.WW", "WWWKWWW", "WW.K.WW", "W.....W"],
                    ["...K...", "..WKW..", "..WKW..", "..WKW..", "...K..."])


class Butterfly:
    def __init__(self, root, S, area):
        self.gp = max(2, S * 3 // 5)
        self.w, self.h = 7 * self.gp, 5 * self.gp
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.config(bg=TRANSP)
        self.win.attributes("-transparentcolor", TRANSP)
        self.c = tk.Canvas(self.win, width=self.w, height=self.h, bg=TRANSP, highlightthickness=0)
        self.c.pack()
        self.color = random.choice(["#ff9f1c", "#ff6fa8", "#7bd389", "#5ad1e8", "#c77dff"])
        left, top, right, bottom = area
        self.dir = random.choice([-1, 1])
        self.x = float(left - self.w if self.dir > 0 else right)
        self.base_y = bottom - random.uniform(140, 280)
        self.y = self.base_y
        self.area = area
        self.started = time.time()
        self.drawn = None

    def step(self, frame, pet_cx, pet_y):
        self.x += self.dir * 1.7
        if abs(self.x + self.w / 2 - pet_cx) < 70 and self.base_y > pet_y - 120:
            self.base_y -= 2.5  # тэжээвэр ойртвол дээшээ зугтана
        if random.random() < 0.006:
            self.dir *= -1
        self.y = self.base_y + math.sin(frame / 10.0) * 22
        fr = (frame // 3) % 2
        if fr != self.drawn:
            self.drawn = fr
            self.c.delete("all")
            g = self.gp
            for r, row in enumerate(BUTTERFLY_FRAMES[fr]):
                for cc, ch in enumerate(row):
                    if ch != ".":
                        fill = "#2b2b2b" if ch == "K" else self.color
                        self.c.create_rectangle(cc * g, r * g, (cc + 1) * g, (r + 1) * g, fill=fill, outline="")
        self.win.geometry(f"{self.w}x{self.h}+{int(self.x)}+{int(self.y)}")

    def gone(self):
        left, _, right, _ = self.area
        return time.time() - self.started > 35 or self.x < left - 60 or self.x > right + 60

    def destroy(self):
        try:
            self.win.destroy()
        except Exception:
            pass
