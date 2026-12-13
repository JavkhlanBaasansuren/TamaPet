# -*- coding: utf-8 -*-
"""
TamaPet бүтээх (PyInstaller өөр OS-д зориулж бүтээж чаддаггүй — Mac хувилбарыг Mac дээр бүтээнэ):
Windows:
  python build_exe.py            -> dist/TamaPet/TamaPet.exe (хавтас; антивирус нэг удаа шалгаад хурдан асна)
  python build_exe.py --onefile  -> dist/TamaPet.exe (ганц файл; асах бүрд %TEMP%-д задарч, антивирус дахин шалгана)
macOS:
  python3 build_exe.py           -> dist/TamaPet.app + dist/TamaPet-mac.zip (Dock-д харагдахгүй, цэс нь баруун товчинд)
  1. Бөнжгөрийн sprite-аас tamapet.ico (16/32/48/64 px) / tamapet.icns (128/256/512 px) үүсгэнэ
  2. PyInstaller-ээр exe / app болгоно
Шаардлага: pip install pyinstaller
"""
import os
import plistlib
import struct
import subprocess
import sys
import zlib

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


def _png_image(size):
    scale = size // 16
    raw = bytearray()
    for y in range(size):
        raw.append(0)  # filter: none
        row = SPRITE[y // scale]
        for x in range(size):
            ch = row[x // scale]
            if ch == ".":
                raw += b"\x00\x00\x00\x00"
            else:
                c = COLORS[ch]
                raw += bytes((int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16), 255))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def make_icns(path):
    """ICNS: PNG агуулсан ic07/ic08/ic09 (128/256/512 px) элементүүд."""
    body = b""
    for kind, size in ((b"ic07", 128), (b"ic08", 256), (b"ic09", 512)):
        png = _png_image(size)
        body += kind + struct.pack(">I", len(png) + 8) + png
    with open(path, "wb") as fh:
        fh.write(b"icns" + struct.pack(">I", len(body) + 8) + body)


def main_mac():
    icns = os.path.join(HERE, "tamapet.icns")
    make_icns(icns)
    print("icon:", icns)
    dist = os.path.join(HERE, "dist")
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
           "--name", "TamaPet", "--icon", icns, "--osx-bundle-identifier", "com.tamapet.pet",
           "--distpath", dist, "--workpath", os.path.join(HERE, "build"),
           "--specpath", os.path.join(HERE, "build"),
           os.path.join(HERE, "tamapet.py")]
    print(" ".join(cmd))
    subprocess.check_call(cmd, cwd=HERE)
    app = os.path.join(dist, "TamaPet.app")
    info = os.path.join(app, "Contents", "Info.plist")
    with open(info, "rb") as fh:
        pl = plistlib.load(fh)
    pl["LSUIElement"] = True  # ширээний тэжээвэр: Dock-д дүрс, дээд цэс гаргахгүй
    pl["NSHighResolutionCapable"] = True
    with open(info, "wb") as fh:
        plistlib.dump(pl, fh)
    # Info.plist өөрчлөгдсөн тул ad-hoc гарын үсгийг шинэчилнэ (Apple Silicon дээр гарын үсэггүй app асахгүй)
    subprocess.call(["codesign", "--force", "--deep", "--sign", "-", app])
    zip_path = os.path.join(dist, "TamaPet-mac.zip")
    if os.path.exists(zip_path):
        os.remove(zip_path)
    subprocess.check_call(["ditto", "-c", "-k", "--keepParent", app, zip_path])
    print("\nБэлэн:", app, "\nТараах:", zip_path)


def main():
    if sys.platform == "darwin":
        return main_mac()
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
    # Гаралтыг файл руу чиглүүлэхэд Windows cp1252 ашигладаг тул кирилл текст хэвлэхэд UnicodeEncodeError гардаг
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    main()
