# -*- coding: utf-8 -*-
"""
Дүрийн цуглуулга: бүх дүрийг зургаар нь харуулж, сонгох эсвэл зоосоор авах цонх.
Дээд хэсэгт дүрүүдийн карт, доод хэсэгт сонгосон дүрийн хөдөлгөөнт урьдчилсан харагдац.
"""
import tkinter as tk

import characters

BG = "#f4f6fb"
CARD = "#ffffff"
CARD_PICK = "#eaf3ff"
TILE = "#e6eefa"  # картын зургийн дэвсгэр: цагаан дүрүүд (үүл, сүнс, цасан хүн) тод харагдана
EDGE = "#dfe3ee"
EDGE_PICK = "#3b82f6"
STAGE = "#dcecff"  # урьдчилсан харагдацын дэвсгэр
COLS = 7


class Gallery:
    def __init__(self, pet, build_sprite):
        self.pet, self.build_sprite = pet, build_sprite
        self.g = max(3, pet.S * 4 // 5)  # картын зургийн нэг пикселийн хэмжээ
        self.pick = pet.species()
        self.frame = 0
        self.cards = {}
        self.thumbs = {}  # tk зураг устахаас сэргийлж хадгална

        w = self.win = tk.Toplevel(pet.root)
        w.title("Дүрийн цуглуулга")
        w.attributes("-topmost", True)
        w.config(bg=BG)
        w.resizable(False, False)
        head = tk.Frame(w, bg=BG)
        head.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(head, text="Дүрээ сонгоорой", bg=BG, fg="#1f2433", font=("Segoe UI", 13, "bold")).pack(side="left")
        self.coin_lbl = tk.Label(head, bg=BG, fg="#9a6b00", font=("Segoe UI", 11, "bold"))
        self.coin_lbl.pack(side="right")
        self.grid_fr = tk.Frame(w, bg=BG)
        self.grid_fr.pack(padx=10)

        det = tk.Frame(w, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        det.pack(fill="x", padx=14, pady=(10, 14))
        S = pet.S
        self.stage = tk.Canvas(det, width=24 * S, height=20 * S, bg=STAGE, highlightthickness=0)
        self.stage.pack(side="left", padx=10, pady=10)
        info = tk.Frame(det, bg=CARD)
        info.pack(side="left", fill="both", expand=True, padx=(4, 12), pady=10)
        self.name_lbl = tk.Label(info, bg=CARD, fg="#1f2433", font=("Segoe UI", 14, "bold"), anchor="w")
        self.name_lbl.pack(fill="x")
        self.hello_lbl = tk.Label(info, bg=CARD, fg="#4b5266", font=("Segoe UI", 10), anchor="w",
                                  justify="left", wraplength=330)
        self.hello_lbl.pack(fill="x", pady=(2, 0))
        self.trait_lbl = tk.Label(info, bg=CARD, fg="#8a90a3", font=("Segoe UI", 9), anchor="w", justify="left")
        self.trait_lbl.pack(fill="x", pady=(2, 8))
        btns = tk.Frame(info, bg=CARD)
        btns.pack(fill="x", side="bottom")
        self.act_btn = tk.Button(btns, font=("Segoe UI", 10, "bold"), padx=14, pady=4, command=self.act)
        self.act_btn.pack(side="left")
        tk.Button(btns, text="Өөрийн зураг нэмэх...", font=("Segoe UI", 9), padx=8, pady=4,
                  command=pet.add_skin).pack(side="right")

        self.build_cards()
        self.refresh()
        w.bind("<Escape>", lambda _e: w.destroy())
        w.update_idletasks()
        left, top, right, bottom = pet.wa
        ww, wh = w.winfo_reqwidth(), w.winfo_reqheight()
        w.geometry(f"+{int(max(left, (left + right - ww) / 2))}+{int(max(top, (top + bottom - wh) / 2))}")
        w.after(200, self.tick)

    # ------------------------------------------------------------ төлөв --
    def alive(self):
        try:
            return bool(self.win.winfo_exists())
        except tk.TclError:
            return False

    def lift(self):
        self.win.deiconify()
        self.win.lift()
        self.refresh()

    def keys(self):
        return list(characters.ORDER) + [f"custom:{n}" for n in self.pet.custom_skins]

    def info(self, key):
        """-> (нэр, үнэ, эзэмшсэн эсэх)"""
        if key.startswith("custom:"):
            return key[7:][:14], 0, True
        ch = characters.CHARACTERS[key]
        return ch["label"], ch["price"], self.pet.owns(f"species:{key}")

    # ------------------------------------------------------------- зураг --
    def paint(self, canvas, key, scale, eyes=("open", 1), feet="stand", facing=-1):
        canvas.delete("all")
        cw, ch = int(canvas["width"]), int(canvas["height"])
        ox, oy = (cw - 16 * scale) // 2, (ch - 16 * scale) // 2

        def px(c, r, fill):
            canvas.create_rectangle(ox + c * scale, oy + r * scale, ox + (c + 1) * scale, oy + (r + 1) * scale,
                                    fill=fill, outline="")

        if key.startswith("custom:"):
            skin = self.pet.custom_skins.get(key[7:])
            if not skin:
                return
            if "img" in skin:
                canvas.create_image(cw // 2, ch // 2, image=self.thumb(key, skin["img"], min(cw, ch)))
            else:
                for r, row in enumerate(skin["grid"]):
                    for c, fill in enumerate(row):
                        if fill:
                            px(c, r, fill)
            return
        rows, margin = self.build_sprite(eyes, "smile", feet, 0, True, key, facing)
        pal = characters.palette(key)
        for r, row in enumerate(rows):
            for c, x in enumerate(row):
                if x != ".":
                    px(c - margin, r, pal[x])

    def thumb(self, key, img, limit):
        """Зураг талбайдаа багтахгүй бол жижгэрүүлсэн хувилбар."""
        k = -(-max(img.width(), img.height()) // limit)
        if k <= 1:
            return img
        if (key, k) not in self.thumbs:
            self.thumbs[(key, k)] = img.subsample(k)
        return self.thumbs[(key, k)]

    # -------------------------------------------------------------- карт --
    def build_cards(self):
        for child in self.grid_fr.winfo_children():
            child.destroy()
        self.cards = {}
        g = self.g
        for i, key in enumerate(self.keys()):
            fr = tk.Frame(self.grid_fr, bg=CARD, highlightthickness=2, highlightbackground=EDGE, cursor="hand2")
            fr.grid(row=i // COLS, column=i % COLS, padx=3, pady=3)
            cv = tk.Canvas(fr, width=21 * g, height=17 * g, bg=TILE, highlightthickness=0)
            cv.pack(padx=3, pady=(3, 0))
            name = tk.Label(fr, text=self.info(key)[0], bg=CARD, fg="#1f2433", font=("Segoe UI", 9, "bold"))
            name.pack()
            status = tk.Label(fr, bg=CARD, font=("Segoe UI", 8))
            status.pack(pady=(0, 3))
            for wid in (fr, cv, name, status):
                wid.bind("<Button-1>", lambda _e, k=key: self.show(k))
                wid.bind("<Double-Button-1>", lambda _e, k=key: (self.show(k), self.act()))
            self.paint(cv, key, g)
            self.cards[key] = (fr, cv, name, status)

    def show(self, key):
        self.pick = key
        self.refresh()

    def refresh(self):
        if not self.alive():
            return
        if set(self.cards) != set(self.keys()):  # өөрийн зураг нэмэгдсэн / хасагдсан
            self.build_cards()
        if self.pick not in self.cards:
            self.pick = self.pet.species()
        coins = self.pet.st.get("coins", 0)
        current = self.pet.species()
        self.coin_lbl.config(text=f"{coins} зоос")
        for key, (fr, cv, name, status) in self.cards.items():
            _, price, owned = self.info(key)
            if key == current:
                status.config(text="✓ Одоогийн дүр", fg="#1d7a46")
            elif owned:
                status.config(text="Эзэмшсэн", fg="#8a90a3")
            else:
                status.config(text=f"{price} зоос", fg="#b7791f" if coins >= price else "#b0b5c3")
            bg = CARD_PICK if key == self.pick else CARD
            fr.config(bg=bg, highlightbackground=EDGE_PICK if key == self.pick else EDGE)
            for wid in (name, status):
                wid.config(bg=bg)
        label, price, owned = self.info(self.pick)
        custom = self.pick.startswith("custom:")
        ch = characters.get(self.pick)
        self.name_lbl.config(text=f"Миний зураг: {label}" if custom else label)
        self.hello_lbl.config(text="Таны нэмсэн зураг. Малгай, сэтгэл хөдлөлийн тэмдгүүд хэвээр гарна."
                              if custom else f"«{ch['hello']}»")
        self.trait_lbl.config(text="" if custom else self.traits(ch))
        if self.pick == current:
            self.act_btn.config(text="✓ Одоогийн дүр", state="disabled")
        elif owned:
            self.act_btn.config(text="Энэ дүр болох", state="normal")
        elif coins >= price:
            self.act_btn.config(text=f"Авах — {price} зоос", state="normal")
        else:
            self.act_btn.config(text=f"Зоос хүрэхгүй ({coins}/{price})", state="disabled")
        self.animate()

    @staticmethod
    def traits(ch):
        t = []
        if ch.get("floats"):
            t.append("хөвж явдаг")
        if ch.get("hop", 1) > 1:
            t.append("өндөр үсэрдэг")
        if ch.get("speed", 1) > 1:
            t.append("хурдан гүйдэг")
        elif ch.get("speed", 1) < 1:
            t.append("алгуур алхдаг")
        if ch.get("flip"):
            t.append("явах зүг рүүгээ эргэдэг")
        say = " / ".join(ch["phrases"][:2])
        return (("Онцлог: " + ", ".join(t) + "\n") if t else "") + f"Хэлдэг үг: {say}"

    def act(self):
        key = self.pick
        _, _, owned = self.info(key)
        if key == self.pet.species():
            return
        if owned:
            self.pet.set_species(key)
            self.pet.save()
        else:
            self.pet.buy(f"species:{key}")  # зоос хүрэхгүй бол тэжээвэр өөрөө хэлнэ
        self.refresh()

    # ----------------------------------------------------------- хөдөлгөөн --
    def animate(self):
        f = self.frame
        eyes = "closed" if f % 14 == 13 else ("open", 1 if (f // 16) % 2 == 0 else -1)
        feet = ("walkA", "stand", "walkB", "stand")[f % 4]
        self.paint(self.stage, self.pick, self.pet.S, eyes, feet, 1 if (f // 16) % 2 == 0 else -1)

    def tick(self):
        if not self.alive():
            return
        self.frame += 1
        self.animate()
        self.win.after(220, self.tick)
