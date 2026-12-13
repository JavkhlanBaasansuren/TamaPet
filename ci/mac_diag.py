# -*- coding: utf-8 -*-
"""
macOS CI оношлогоо: тэжээврийг асаагаад цонхны байрлал/төлөвийг хэвлэж, хэд хэдэн дэлгэцийн зураг авна.
  python ci/mac_diag.py <out_dir>
Зургууд:
  1_normal.png      — ердийн байдлаар (тунгалаг)
  2_backdrop.png    — тэжээврийн ард тод дэвсгэр тавьсан
  3_opaque.png      — тунгалаг байдлыг унтраасан (ягаан дэвсгэр)
  4_gallery.png     — дүрийн цуглуулгын цонх (тунгалаг биш)
"""
import json
import os
import subprocess
import sys
import time

OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "out")
os.makedirs(OUT, exist_ok=True)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import tkinter as tk  # noqa: E402

import macplat  # noqa: E402
import tamapet  # noqa: E402

# HTTP API-г унтраана: "Local Network" асуулт HTTP-ээс болж байгаа эсэхийг ялгахын тулд
os.makedirs(tamapet.DATA_DIR, exist_ok=True)
with open(tamapet.CONFIG_FILE, "w", encoding="utf-8") as fh:
    json.dump({"http_api": {"enabled": False, "port": 7777, "token": "ci"}}, fh)

report = {}


def log(k, v):
    report[k] = v
    print(f"{k}: {v}", flush=True)


def shot(name):
    path = os.path.join(OUT, name)
    subprocess.call(["screencapture", "-x", path])
    log("shot", path)


pet = tamapet.Pet()
r = pet.root


def info(tag):
    r.update()
    log(f"{tag}.geometry", r.winfo_geometry())
    log(f"{tag}.root_xy", (r.winfo_rootx(), r.winfo_rooty()))
    log(f"{tag}.size", (r.winfo_width(), r.winfo_height()))
    log(f"{tag}.mapped/viewable", (r.winfo_ismapped(), r.winfo_viewable()))
    log(f"{tag}.state", r.state())
    log(f"{tag}.pet_xy", (round(pet.x), round(pet.y)))
    log(f"{tag}.act", pet.act)
    try:
        log(f"{tag}.attributes", r.attributes())
    except Exception as e:  # noqa: BLE001
        log(f"{tag}.attributes", repr(e))


def safe(fn, nxt=None):
    def run():
        try:
            fn()
        except Exception:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            if nxt:
                r.after(300, nxt)
    return run


def step0():
    shot("0_start.png")  # тэжээврийг асаасны дараах анхны байдал (Local Network асуулт гарсан эсэх)
    log("tk.patchlevel", r.tk.call("info", "patchlevel"))
    log("tk.windowingsystem", r.tk.call("tk", "windowingsystem"))
    log("screen(tk)", (r.winfo_screenwidth(), r.winfo_screenheight()))
    log("macplat._screens", macplat._screens())
    log("pet.vs", pet.vs)
    log("pet.wa", pet.wa)
    log("pet.S/CW/CH", (pet.S, pet.CW, pet.CH))
    info("t5")
    shot("1_normal.png")
    r.after(500, safe(step_backdrop, step_opaque_safe))


def step_backdrop():
    x, y, w, h = r.winfo_rootx(), r.winfo_rooty(), r.winfo_width(), r.winfo_height()
    back = tk.Toplevel(r)
    back.overrideredirect(True)
    back.config(bg="#2a9d8f")
    back.geometry(f"{w + 80}x{h + 80}+{x - 40}+{y - 40}")
    back.update()
    r.lift()
    r.attributes("-topmost", True)
    r.update()

    def done():
        shot("2_backdrop.png")
        back.destroy()
        r.after(300, step_opaque_safe)

    r.after(600, done)


def step_opaque():
    try:
        r.attributes("-transparent", False)
    except Exception as e:  # noqa: BLE001
        log("opaque.err", repr(e))
    r.config(bg="#ff00ff")
    pet.canvas.config(bg="#ff00ff")
    r.update()
    info("opaque")

    def done():
        shot("3_opaque.png")
        r.after(300, step_gallery)

    r.after(600, done)


def step_gallery():
    try:
        pet.open_gallery()
        r.update()
        g = pet.gallery.win
        log("gallery.geometry", g.winfo_geometry())
        log("gallery.mapped/viewable", (g.winfo_ismapped(), g.winfo_viewable()))
    except Exception as e:  # noqa: BLE001
        log("gallery.err", repr(e))

    def done():
        shot("4_gallery.png")
        with open(os.path.join(OUT, "diag.json"), "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2, default=str)
        os._exit(0)

    r.after(1500, done)


def step_opaque_safe():
    safe(step_opaque, step_gallery)()


r.after(5000, safe(step0, safe(step_backdrop, step_opaque_safe)))
r.after(60000, lambda: os._exit(2))  # хамгаалалт
pet.run()
