# -*- coding: utf-8 -*-
"""
TamaPet.exe бүтээх:
  python build_exe.py            -> dist/TamaPet/TamaPet.exe (хавтас; антивирус нэг удаа шалгаад хурдан асна)
  python build_exe.py --onefile  -> dist/TamaPet.exe (ганц файл; асах бүрд %TEMP%-д задарч, антивирус дахин шалгана)
  1. Бөнжгөрийн sprite-аас tamapet.ico үүсгэнэ (16/32/48/64 px)
  2. PyInstaller-ээр exe болгоно
Шаардлага: pip install pyinstaller
"""
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

SPRITE = [".......AAA......", "........D.......", "........D.......", ".....DDDDDD.....",
          "...DDBBBBBBDD...", "..DBBBBBBBBBBD..", ".DBBBBBBBBBBBBD.", ".DBWWBBBBBBWWBD.",
          ".DBWKBBBBBBWKBD.", ".DBPBBBBBBBBPBD.", ".DBBBBKBBKBBBBD.", ".DBBBBBKKBBBBBD.",
          "..DBBBBBBBBBBD..", "...DDDDDDDDDD...", "....DD....DD....", "...DDD....DDD..."]
COLORS = {"B": "#3fb8a8", "D": "#1d5550", "P": "#f49ac1", "W": "#ffffff", "K": "#1a1a1a", "A": "#ffd166"}


def _bmp_image(size):
    scale = size // 16
    pixels = bytearray()
    for y in range(size - 1, -1, -1):  # BMP: доороос дээш
        row = SPRITE[y // scale]
        for x in range(size):
            ch = row[x // scale]
            if ch == ".":
                pixels += b"\x00\x00\x00\x00"
            else:
                c = COLORS[ch]
                r, g, b = int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)
                pixels += bytes((b, g, r, 255))
    mask_row = ((size + 31) // 32) * 4
    mask = b"\x00" * (mask_row * size)
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, len(pixels) + len(mask), 0, 0, 0, 0)
    return header + bytes(pixels) + mask


def make_icon(path, sizes=(16, 32, 48, 64)):
    images = [_bmp_image(s) for s in sizes]
    out = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    for s, img in zip(sizes, images):
        out += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(img), offset)
        offset += len(img)
    with open(path, "wb") as fh:
        fh.write(out + b"".join(images))


def main():
    ico = os.path.join(HERE, "tamapet.ico")
    make_icon(ico)
    print("icon:", ico)
    onefile = "--onefile" in sys.argv
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
           "--onefile" if onefile else "--onedir", "--windowed",
           "--name", "TamaPet", "--icon", ico,
           "--distpath", os.path.join(HERE, "dist"), "--workpath", os.path.join(HERE, "build"),
           "--specpath", os.path.join(HERE, "build"),
           os.path.join(HERE, "tamapet.py")]
    print(" ".join(cmd))
    subprocess.check_call(cmd, cwd=HERE)
    exe = os.path.join(HERE, "dist", "TamaPet.exe") if onefile else os.path.join(HERE, "dist", "TamaPet", "TamaPet.exe")
    print("\nБэлэн:", exe)


if __name__ == "__main__":
    main()
