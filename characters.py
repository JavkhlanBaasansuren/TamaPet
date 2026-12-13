# -*- coding: utf-8 -*-
"""
TamaPet-ийн дүрүүд. Дүр бүр өөрийн дүрс, төрөлх өнгө, үг хэллэг, дуу, жижиг зантай.

Дүрс: 14 мөр (0-13), мөр бүр 16 эсвэл 20 тэмдэгт. 20 бол хоёр талдаа 2 баганын зайтай
(сүүл, чих, далавч гаргахад). Нүүр бүх дүрд нэг байранд: нүд 7-8-р мөр (3-4, 11-12-р багана),
хацар 9-р мөр, ам 10-11-р мөр (6-9-р багана). Ингэснээр малгай, чихэвч, улайлт бүх дүрд таарна.

Үсэг: '.'=тунгалаг  B=бие  D=хүрээ  P=хацар (энэ 3 нь өнгөний сэдвээр солигдоно)
      W=цагаан  K=хар  A=алт  R=хэл  — бусад үсгийг дүр өөрийн "pal"-д тодорхойлно.
"""

PLAIN = ".DBBBBBBBBBBBBD."
EMPTY = "." * 16

# gallery-ийн урьдчилж харах зурагт (tamapet.py-ийн анхдагчтай ижил)
EYES_OPEN = (".DBWWBBBBBBWWBD.", ".DBWKBBBBBBWKBD.")
MOUTH_SMILE = (".DBBBBKBBKBBBBD.", ".DBBBBBKKBBBBBD.")
FEET_STAND = ("....DD....DD....", "...DDD....DDD...")

# "dot" нүд: цагаан биетэй дүрд нүдний цагаан харагдахгүй тул хар нүд + гялбаа
DOT_EYES = {1: ("...KW......KW...", "...KK......KK..."), -1: ("...WK......WK...", "...KK......KK...")}

BEAK = {"smile": ("......OOOO......", ".......OO......."), "open": ("......OOOO......", "......OKKO......"),
        "flat": ("......OOOO......", EMPTY), "o": (".......OO.......", ".......OO.......")}
FROG_MOUTH = {"smile": ("...K........K...", "....KKKKKKKK...."), "open": ("....KKKKKKKK....", "....KRRRRRRK...."),
              "flat": (EMPTY, "....KKKKKKKK...."), "o": (".......KK.......", ".......KK.......")}

_GHOST_A = (".DBBBDBBBBDBBBD.", "..DDD.DDDD.DDD..")
_GHOST_B = (".DBDBBBDDBBBDBD.", "..D.DDD..DDD.D..")
_CLOUD_F = (EMPTY, EMPTY)
_SNOW_F = (".DBBBBBBBBBBBBBBBBD.", "..DDDDDDDDDDDDDDDD..")

# Түлхүүрүүд: label, price (0=үнэгүй), rows, pal, hello, phrases (илбэхэд), idle (сул үед)
# Заавал биш: flip (сүүл нь явах чиглэлийн ард), floats (хөвнө), eyes="dot", eye_ink, eye_open_map,
#             mouth, feet, feet_ch, cheeks, hop / speed (үржвэр), sound [(Гц, мс)]
CHARACTERS = {
    "blob": {
        "label": "Бөнжгөр", "price": 0,
        "rows": [".......AAA......", "........D.......", "........D.......", ".....DDDDDD.....",
                 "...DDBBBBBBDD...", "..DBBBBBBBBBBD..", PLAIN, PLAIN, PLAIN, PLAIN, PLAIN, PLAIN,
                 "..DBBBBBBBBBBD..", "...DDDDDDDDDD..."],
        "pal": {"B": "#3fb8a8", "D": "#1d5550", "P": "#f49ac1"},
        "hello": "Би бол анхны Бөнжгөр!",
        "phrases": ["Хи хи!", "Пюү!", "Ммм~"],
        "idle": ["Ла ла ла~", "Антен минь дохио барьж байна..."],
    },
    "cat": {
        "label": "Муур", "price": 0, "flip": True,
        "rows": ["....................",
                 "....DD........DD....",
                 "...DEBD......DBED...",
                 "...DBBBDDDDDDBBBD...",
                 "...DBBBSBSSBSBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBBBBBBBBBD.D.",
                 "...DBBBBBNNBBBBBDDSD",
                 "...DBBBBLLLLBBBBDDBD",
                 "...DBBBBLLLLBBBBDDBD",
                 "....DBBBBBBBBBBDBBBD",
                 ".....DDDDDDDDDDDDDD."],
        "pal": {"B": "#f4a259", "D": "#6b3f1d", "P": "#ff9fb2", "S": "#d97b2e", "E": "#ffc2cf",
                "L": "#fff3e0", "N": "#e8718d"},
        "hello": "Мяу~ Одоо би муур!",
        "phrases": ["Мяу!", "Пуррр...", "Мяу мяу~", "Дахиад илээч, мяу"],
        "idle": ["Мяу...", "(сарвуугаа долоов)", "Загас байна уу?"],
        "sound": [(1500, 60), (1250, 90)],
    },
    "dog": {
        "label": "Нохой", "price": 0,
        "rows": ["....................",
                 "....................",
                 ".....DDDDDDDDDD.....",
                 ".DDDDBBBBBBBBBBDDDD.",
                 "DEEDBBBBBBBBBBBBDEED",
                 "DEEDBBBBBBBBBBBBDEED",
                 "DEEDEEEBBBBBBBBBDEED",
                 "DEEDEEEEBBBBBBBBDEED",
                 "DEEDEEEEBBBBBBBBDEED",
                 ".DDDBEEBBNNBBBBBDDD.",
                 "...DBBBLLLLLLBBBD...",
                 "...DBBBLLLLLLBBBD...",
                 "....DBBBBBBBBBBD....",
                 ".....DDDDDDDDDD....."],
        "pal": {"B": "#dba86a", "D": "#5c3a1e", "P": "#f7a1b5", "E": "#8b5a2b", "L": "#fbe9d0", "N": "#2b1b10"},
        "hello": "Хав хав! Одоо би нохой!",
        "phrases": ["Хав!", "Хав хав!", "Сүүлээ шарвалзуулж байна!", "Дахиад илээч!"],
        "idle": ["Хав?", "Бөмбөг шидээч!", "Яс үнэртээд байна..."],
        "sound": [(700, 60), (900, 70)],
    },
    "bunny": {
        "label": "Туулай", "price": 0, "eyes": "dot", "hop": 1.3,
        "rows": ["...DD......DD...",
                 "..DEED....DEED..",
                 "..DEED....DEED..",
                 "..DEED....DEED..",
                 "..DBBDDDDDDBBD..",
                 "..DBBBBBBBBBBD..",
                 PLAIN, PLAIN, PLAIN,
                 ".DBBBBBNNBBBBBD.",
                 PLAIN, PLAIN,
                 "..DBBBBBBBBBBD..",
                 "...DDDDDDDDDD..."],
        "pal": {"B": "#f7f3ee", "D": "#8a7f78", "P": "#ffb3c7", "E": "#ffb3c7", "N": "#f08aa5"},
        "hello": "Хоп хоп! Одоо би туулай!",
        "phrases": ["Хоп хоп!", "Лууван байна уу?", "Сэвсгэр үү?", "Хи хи"],
        "idle": ["(хамраа хөдөлгөв)", "Лууван...", "Хоп!"],
        "sound": [(1700, 40), (2000, 50)],
    },
    "chick": {
        "label": "Дэгдээхэй", "price": 0, "eyes": "dot", "mouth": BEAK, "feet_ch": "O",
        "rows": [EMPTY,
                 "........DD......",
                 ".......DD.......",
                 ".....DDDDDD.....",
                 "...DDBBBBBBDD...",
                 "..DBBBBBBBBBBD..",
                 PLAIN, PLAIN, PLAIN, PLAIN,
                 ".DSSBBBBBBBBSSD.",
                 ".DBSSBBBBBBSSBD.",
                 "..DBBBBBBBBBBD..",
                 "...DDDDDDDDDD..."],
        "pal": {"B": "#ffd84d", "D": "#a07a12", "P": "#ff9f7a", "S": "#f2b92e", "O": "#ff8c1a"},
        "hello": "Жив жив! Одоо би дэгдээхэй!",
        "phrases": ["Жив!", "Жив жив~", "Пи пи!"],
        "idle": ["Жив?", "Будаа байна уу?"],
        "sound": [(2200, 35), (2500, 35), (2200, 35)],
    },
    "bear": {
        "label": "Баавгай", "price": 0,
        "rows": [EMPTY,
                 "..DDD......DDD..",
                 ".DBEBD....DBEBD.",
                 ".DBBBDDDDDDBBBD.",
                 "..DBBBBBBBBBBD..",
                 PLAIN, PLAIN, PLAIN, PLAIN,
                 ".DBBBLLNNLLBBBD.",
                 ".DBBLLLLLLLLBBD.",
                 ".DBBBLLLLLLBBBD.",
                 "..DBBBBBBBBBBD..",
                 "...DDDDDDDDDD..."],
        "pal": {"B": "#b5763a", "D": "#4a2c12", "P": "#e89a9a", "E": "#e2b07a", "L": "#f0d2a8", "N": "#3a2210"},
        "hello": "Ррр... тоглосон юм аа. Одоо би баавгай!",
        "phrases": ["Тэврүүлмээр байна", "Ммм, зөгийн бал~", "Ррр (эелдэгээр)"],
        "idle": ["Зөгийн бал идмээр...", "Ичээндээ ормоор байна..."],
        "sound": [(520, 80), (620, 90)],
    },
    "frog": {
        "label": "Мэлхий", "price": 0, "mouth": FROG_MOUTH, "hop": 1.4,
        "rows": [EMPTY, EMPTY, EMPTY, EMPTY,
                 "..DDDD....DDDD..",
                 ".DBBBBD..DBBBBD.",
                 ".DBBBBDDDDBBBBD.",
                 PLAIN, PLAIN, PLAIN,
                 ".DBLLLLLLLLLLBD.",
                 ".DBLLLLLLLLLLBD.",
                 "..DLLLLLLLLLLD..",
                 "...DDDDDDDDDD..."],
        "pal": {"B": "#6cc24a", "D": "#2e5d1e", "P": "#ff9fb2", "L": "#d8f2a6"},
        "hello": "Вааг! Одоо би мэлхий!",
        "phrases": ["Вааг!", "Вааг вааг~", "Рибит!"],
        "idle": ["Ялаа харагдав уу?", "Вааг..."],
        "sound": [(420, 70), (560, 60)],
    },
    "sheep": {
        "label": "Хонь", "price": 0, "feet_ch": "X",
        "rows": ["....................",
                 "......DD.DD.DD......",
                 ".....DBBDBBDBBD.....",
                 "....DBBBBBBBBBBD....",
                 "...DBBBBBBBBBBBBD...",
                 "DDDDBBFFFFFFFFBBDDDD",
                 "DEEDBFFFFFFFFFFBDEED",
                 ".DDDBFFFFFFFFFFBDDD.",
                 "...DBFFFFFFFFFFBD...",
                 "...DBFFFFFFFFFFBD...",
                 "...DBBFFFFFFFFBBD...",
                 "...DBBBFFFFFFBBBD...",
                 "....DBBBBBBBBBBD....",
                 ".....DDDDDDDDDD....."],
        "pal": {"B": "#fbf7ef", "D": "#9c8f86", "P": "#ff9fb2", "F": "#f3d9bf", "E": "#e8b9a0", "X": "#4a4039"},
        "hello": "Мээ~ Одоо би хонь!",
        "phrases": ["Мээ!", "Мээ мээ~", "Ноос минь зөөлөн үү?"],
        "idle": ["Мээ...", "Өвс идмээр..."],
        "sound": [(900, 50), (800, 50), (900, 50), (800, 70)],
    },
    "penguin": {
        "label": "Оцон шувуу", "price": 0, "eyes": "dot", "mouth": BEAK, "feet_ch": "O", "speed": 0.85,
        "rows": ["....................",
                 "....................",
                 ".......DDDDDD.......",
                 ".....DDBBBBBBDD.....",
                 "....DBBBBBBBBBBD....",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBLLLBBLLLBBD...",
                 "...DBLLLLLLLLLLBD...",
                 "...DBLLLLLLLLLLBD...",
                 "...DBLLLLLLLLLLBD...",
                 "..DDBBLLLLLLLLBBDD..",
                 ".DBDBBLLLLLLLLBBDBD.",
                 ".DD.DBBLLLLLLBBD.DD.",
                 ".....DDDDDDDDDD....."],
        "pal": {"B": "#33466b", "D": "#141b2b", "P": "#ff9fb2", "L": "#ffffff", "O": "#ff9f1c"},
        "hello": "Кваак! Одоо би оцон шувуу. Сэрүүхэн байна уу?",
        "phrases": ["Кваак!", "Гулсаж тоглох уу?", "Хүйтэн гар, гоё!"],
        "idle": ["Загас...", "Мөс хаана байна?"],
        "sound": [(1000, 60), (850, 80)],
    },
    "fox": {
        "label": "Үнэг", "price": 0, "flip": True, "speed": 1.15,
        "rows": ["...DD..........DD...",
                 "...DLD........DLD...",
                 "...DLBD......DBLD...",
                 "...DBBBDDDDDDBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DLBBBBBBBBBBLD.D.",
                 "...DLLLBBNNBBLLLDDLD",
                 "...DLLLLLLLLLLLLDDBD",
                 "...DBLLLLLLLLLLBDDBD",
                 "....DBBLLLLLLBBDBBBD",
                 ".....DDDDDDDDDDDDDD."],
        "pal": {"B": "#ef7d3b", "D": "#6e2f10", "P": "#ffa3a3", "L": "#fff4e6", "N": "#2b1b10"},
        "hello": "Яп яп! Одоо би үнэг. Зальтай гэдэг нь худлаа шүү!",
        "phrases": ["Яп яп!", "Сүүл минь гоё юу?", "Хи хи!"],
        "idle": ["(сэмхэн харав)", "Юу нуугаад байна?"],
        "sound": [(1300, 50), (1600, 60)],
    },
    "panda": {
        "label": "Панда", "price": 0, "eye_ink": "W",
        "rows": [EMPTY,
                 "..XXX......XXX..",
                 ".XXXXX....XXXXX.",
                 ".XXXDDDDDDDDXXX.",
                 "..DDBBBBBBBBDD..",
                 PLAIN,
                 ".DBXXXBBBBXXXBD.",
                 ".DXXXXBBBBXXXXD.",
                 ".DXXXXBBBBXXXXD.",
                 ".DBBBBBNNBBBBBD.",
                 PLAIN,
                 ".DXXBBBBBBBBXXD.",
                 "..DXBBBBBBBBXD..",
                 "...DDDDDDDDDD..."],
        "pal": {"B": "#f8f8f5", "D": "#3a3a42", "P": "#ffb3c7", "X": "#2a2a2e", "N": "#2a2a2e"},
        "hello": "Сайн уу... одоо би панда. Хулс байна уу?",
        "phrases": ["Ммм~", "Хулс өгөөч", "Өнхөрмөөр байна"],
        "idle": ["Хулс...", "Жаахан хэвтье..."],
        "sound": [(600, 70), (750, 80)],
    },
    "irves": {
        "label": "Ирвэс", "price": 0, "flip": True,
        "rows": ["....................",
                 "....DDD......DDD....",
                 "...DBSBD....DBSBD...",
                 "...DBBBDDDDDDBBBD...",
                 "...DBBSBBBBBBSBBD...",
                 "...DBBBBBSSBBBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBBBBBBBBBD.D.",
                 "...DBBBBBNNBBBBBDDSD",
                 "...DSBBBLLLLBBBSDDBD",
                 "...DBBBBLLLLBBBBDDSD",
                 "....DBSBBBBBBSBDBBBD",
                 ".....DDDDDDDDDDDDDD."],
        "pal": {"B": "#dfe3e8", "D": "#4b5563", "P": "#ffb3c7", "S": "#7b8494", "L": "#ffffff", "N": "#e8718d"},
        "hello": "Одоо би ирвэс, уулын эзэн!",
        "phrases": ["Пуррр...", "Сүүл минь урт уу?", "Мяу... гэхээр болох уу?"],
        "idle": ["Уул санагдаж байна...", "(сунайв)"],
        "sound": [(1100, 70), (950, 100)],
    },
    "yak": {
        "label": "Сарлаг", "price": 0, "eye_ink": "L",
        "rows": ["....................",
                 ".H................H.",
                 ".HH..DDDDDDDDDD..HH.",
                 "..HHDBBBBBBBBBBDHH..",
                 "...DBBBBBBBBBBBBD...",
                 "...DSSBSSBSSBSSBD...",
                 "...DBSSBSSBSSBSSD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBLLNNLLBBBD...",
                 "...DBBLLLLLLLLBBD...",
                 "...DBBBLLLLLLBBBD...",
                 "....DBBBBBBBBBBD....",
                 ".....DDDDDDDDDD....."],
        "pal": {"B": "#6a5240", "D": "#2a1f17", "P": "#e89a9a", "S": "#4a382b", "L": "#e9d8c0",
                "H": "#efe6d4", "N": "#2a1f17"},
        "hello": "Мөө! Одоо би сарлаг. Үс минь дулаахан шүү.",
        "phrases": ["Мөө!", "Мөө мөө~", "Үс минь дулаахан шүү"],
        "idle": ["Мөө...", "Уулын өвс амттай шүү"],
        "sound": [(330, 120), (300, 160)],
    },
    "snowman": {
        "label": "Цасан хүн", "price": 0, "eyes": "dot", "flip": True, "speed": 0.9,
        "feet": {"stand": _SNOW_F},
        "rows": ["....................",
                 "....................",
                 ".......DDDDDD.......",
                 ".....DDBBBBBBDD.....",
                 "....DBBBBBBBBBBD....",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBOOOBBBBBD...",
                 "T..DBBBBBBBBBBBBD..T",
                 ".T..DBBBBBBBBBBD..T.",
                 "..T.DDDDDDDDDDDD.T..",
                 "..DDBBBBBBKKBBBBDD.."],
        "pal": {"B": "#ffffff", "D": "#8fa3bf", "P": "#ffb3c7", "O": "#ff8c1a", "T": "#6b4a2b"},
        "hello": "Одоо би цасан хүн. Битгий халаагаарай!",
        "phrases": ["Брр~ гоё!", "Лууван хамар минь гоё юу?", "Хүйтэн үү?"],
        "idle": ["Цас ороосой...", "Хайлчих вий..."],
        "sound": [(1400, 50), (1750, 70)],
    },
    "cloud": {
        "label": "Үүл", "price": 0, "eyes": "dot", "floats": True,
        "feet": {"stand": _CLOUD_F},
        "rows": ["....................",
                 "........DDDD........",
                 "....DDDDBBBBDD......",
                 "...DBBBBBBBBBBDDD...",
                 "..DBBBBBBBBBBBBBBD..",
                 ".DBBBBBBBBBBBBBBBBD.",
                 "DBBBBBBBBBBBBBBBBBBD",
                 "DBBBBBBBBBBBBBBBBBBD",
                 "DBBBBBBBBBBBBBBBBBBD",
                 "DBBBBBBBBBBBBBBBBBBD",
                 ".DBBBBBBBBBBBBBBBBD.",
                 ".DBBBBBBBBBBBBBBBBD.",
                 "..DBBBDBBBBBBDBBBD..",
                 "...DDD.DDDDDD.DDD..."],
        "pal": {"B": "#eef4ff", "D": "#7f93b8", "P": "#ffb3c7"},
        "hello": "Одоо би үүл. Хөвөөд л явж байна~",
        "phrases": ["Пүүф!", "Зөөлөн үү?", "Хөвж байна~"],
        "idle": ["Салхи хаашаа вэ?", "Бороо оруулах уу? Тоглосон юм аа"],
        "sound": [(1250, 90), (1500, 110)],
    },
    "ghost": {
        "label": "Сүнс", "price": 0, "eyes": "dot", "floats": True,
        "feet": {"stand": _GHOST_A, "walkA": _GHOST_A, "walkB": _GHOST_B, "sit": _GHOST_A},
        "rows": [EMPTY, EMPTY,
                 ".....DDDDDD.....",
                 "...DDBBBBBBDD...",
                 "..DBBBBBBBBBBD..",
                 PLAIN, PLAIN, PLAIN, PLAIN, PLAIN, PLAIN, PLAIN, PLAIN, PLAIN],
        "pal": {"B": "#f4f6ff", "D": "#8f97c2", "P": "#c9b6ff"},
        "hello": "Бүү! ...Айсан уу? Одоо би сүнс.",
        "phrases": ["Бүү!", "Хи хи хи~", "Би аймаар биш ээ"],
        "idle": ["Бүүү...", "(хана нэвтлэх гэж оролдов)"],
        "sound": [(1800, 80), (1350, 140)],
    },
    "robot": {
        "label": "Робот", "price": 0, "eye_open_map": {"W": "C", "K": "W"}, "eye_ink": "C",
        "rows": [".......YY.......",
                 ".......DD.......",
                 ".DDDDDDDDDDDDDD.",
                 PLAIN, PLAIN, PLAIN,
                 "CDBSSSSSSSSSSBDC",
                 "CDBSSSSSSSSSSBDC",
                 ".DBSSSSSSSSSSBD.",
                 ".DBSSSSSSSSSSBD.",
                 PLAIN, PLAIN, PLAIN,
                 ".DDDDDDDDDDDDDD."],
        "pal": {"B": "#b9c4d0", "D": "#3c4654", "P": "#ff6f91", "S": "#273142", "C": "#4dd9ff", "Y": "#ffd166"},
        "hello": "БИП. Одоо би робот. Систем хэвийн.",
        "phrases": ["БИП БҮҮП!", "Илбэлт хүлээн авлаа.", "Баяр +1"],
        "idle": ["...тооцоолж байна...", "Бип?", "Цэнэг: хэвийн."],
        "sound": [(1760, 40), (0, 30), (2093, 40), (0, 30), (2637, 60)],
    },
    "dragon": {
        "label": "Луу", "price": 0,
        "rows": [".....A........A.....",
                 ".....AA......AA.....",
                 "......AD....DA......",
                 ".......DDDDDD.......",
                 ".....DDBBBBBBDD.....",
                 "....DBBBBBBBBBBD....",
                 "...DBBBBBBBBBBBBD...",
                 "...DBBBBBBBBBBBBD...",
                 ".D.DBBBBBBBBBBBBD.D.",
                 "DSDDBBBBBBBBBBBBDDSD",
                 "DSSDBBBLLLLLLBBBDSSD",
                 ".DDDBBLLLLLLLLBBDDD.",
                 "....DBBLLLLLLBBD....",
                 ".....DDDDDDDDDD....."],
        "pal": {"B": "#58b368", "D": "#1f5a2c", "P": "#ff9f7a", "L": "#e6f5b0", "S": "#ff8c42"},
        "hello": "Ррраа! Одоо би луу. Бүү ай, гал гаргахгүй ээ.",
        "phrases": ["Ррр~", "Далавч минь гоё юу?", "Утаа гарчихлаа, уучлаарай"],
        "idle": ["(жижиг утаа үлээв)", "Эрдэнэс хаана байна?"],
        "sound": [(440, 70), (660, 70), (880, 90)],
    },
}

ORDER = list(CHARACTERS)
BY_LABEL = {c["label"].lower(): k for k, c in CHARACTERS.items()}
NATURAL = "төрөлх"  # өнгөний сэдэв: дүрийн өөрийн өнгө


def get(key):
    return CHARACTERS.get(key) or CHARACTERS["blob"]


def find(word):
    """'муур' / 'cat' -> түлхүүр, олдохгүй бол None."""
    w = word.strip().lower()
    return w if w in CHARACTERS else BY_LABEL.get(w)


def _pad(row, width):
    m = (width - len(row)) // 2
    return "." * m + row + "." * m


def _feet_rows(ch, ft, feet):
    own = ch.get("feet")
    if own:
        return own.get(feet) or own["stand"]
    fc = ch.get("feet_ch")
    return (ft[0].replace("D", fc), ft[1].replace("D", fc)) if fc else ft


def _eye_feats(ch, e, look):
    if look and ch.get("eyes") == "dot":
        return [(r, c, x) for r, row in zip((7, 8), DOT_EYES[look]) for c, x in enumerate(row) if x != "."]
    feats = [(r, c, x) for r, row in zip((7, 8), e) for c, x in enumerate(row) if x != PLAIN[c]]
    if any(x == "W" for _, _, x in feats):  # нээлттэй / хагас аньсан нүд
        emap = ch.get("eye_open_map") or {}
        return [(r, c, emap.get(x, x)) for r, c, x in feats]
    ink = ch.get("eye_ink")  # аньсан, инээсэн нүдний зураас бараан дэвсгэр дээр харагдахын тулд
    return [(r, c, ink if ink and x == "K" else x) for r, c, x in feats]


def _mouth_feats(ch, m, mouth):
    own = ch.get("mouth")
    if own:
        rows = own.get(mouth) or own["smile"]
        return [(r, c, x) for r, row in zip((10, 11), rows) for c, x in enumerate(row) if x != "."]
    return [(r, c, x) for r, row in zip((10, 11), m) for c, x in enumerate(row) if x != PLAIN[c]]


def compose(ch, e, look, m, mouth, ft, feet, facing):
    """Дүрийн биен дээр нүд, хацар, ам, хөлийг давхарлаж бүтэн sprite гаргана.

    ch: дүрийн тодорхойлолт;  e: нүдний 2 мөр (16 тэмдэгт);  look: нээлттэй нүд бол ±1, бусад бол 0
    m: амны 2 мөр;  mouth: амны нэр;  ft: анхдагч хөлийн 2 мөр;  feet: хөлийн нэр;  facing: ±1
    Буцаах: (16 мөр — тэмдэгтийн жагсаалт, зүүн талын нэмэлт баганын тоо)
    """
    rows = list(ch["rows"]) + list(_feet_rows(ch, ft, feet))
    width = max(len(r) for r in rows)
    margin = (width - 16) // 2
    grid = [list(_pad(r, width)) for r in rows]
    if ch.get("flip") and facing > 0:  # сүүл, хамар нь явах чиглэлээ дагана
        for g in grid:
            g.reverse()
    feats = _eye_feats(ch, e, look)
    if ch.get("cheeks", True):
        feats += [(9, 3, "P"), (9, 12, "P")]
    feats += _mouth_feats(ch, m, mouth)
    for r, c, x in feats:
        grid[r][c + margin] = x
    return grid, margin


def preview(key, look=1, feet="stand", facing=-1):
    """Цуглуулгын цонхонд харуулах энгийн зогсоо."""
    return compose(get(key), EYES_OPEN, look, MOUTH_SMILE, "smile", FEET_STAND, feet, facing)


def palette(key, theme=None):
    """Дүрийн өнгөний толь. theme=(бие, хүрээ, хацар) өгвөл тэр 3-ыг дарна."""
    pal = {"W": "#ffffff", "K": "#1a1a1a", "A": "#ffd166", "R": "#e2574c"}
    pal.update(get(key)["pal"])
    if theme:
        pal["B"], pal["D"], pal["P"] = theme
    return pal
