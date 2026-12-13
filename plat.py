# -*- coding: utf-8 -*-
"""Платформын давхаргыг сонгоно: Windows -> winplat.py, macOS -> macplat.py (функцүүдийн нэр ижил)."""
import sys

if sys.platform == "win32":
    from winplat import *  # noqa: F401,F403
    from winplat import _frame_rect, _hideable  # noqa: F401
elif sys.platform == "darwin":
    from macplat import *  # noqa: F401,F403
    from macplat import _frame_rect, _hideable  # noqa: F401
else:
    raise ImportError("TamaPet зөвхөн Windows ба macOS дээр ажиллана.")
