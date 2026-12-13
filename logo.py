"""MyWealth logo, boot screen and splash screen - everything about the brand mark lives in this one file.

Use it from main.py:
    from logo import logo, show_startup, prepare_assets

    logo(40)                    -> the logo as a Flet control (top bars, login page, ...)
    show_startup(page)          -> boot screen, then splash screen (blocks, then clears the page)
    prepare_assets(dir, user)   -> writes the browser boot logo / favicon / app icons into `dir`

To change how it looks or how long it lasts, edit the settings just below.
"""
import math
import os
import shutil
import struct
import time
import zlib

import flet as ft

# --------------------------------------------------------------------------------------------------
# Settings (edit these)
# --------------------------------------------------------------------------------------------------
BRAND_NAME = "MyWealth"
TAGLINE = "Venture  ·  Reserve  ·  Expense"
BOOT_TEXT = "Starting MyWealth..."
BOOT_SECONDS = 10      # boot screen: logo + spinner, shown first
SPLASH_SECONDS = 15    # splash screen: animated logo + tagline, shown second

BLUE = "#2563EB"
NAVY = "#10243A"
WHITE = "#FFFFFF"
SOFT = "#F4F7FB"
MUTED = "#718096"
WHITE70 = "#B3FFFFFF"


# --------------------------------------------------------------------------------------------------
# The logo as a Flet control
# --------------------------------------------------------------------------------------------------
def logo(size=48):
    """Blue rounded square with a white wallet icon."""
    return ft.Container(
        content=ft.Icon(ft.Icons.ACCOUNT_BALANCE_WALLET, color=WHITE, size=size * 0.55),
        width=size, height=size, bgcolor=BLUE, border_radius=size * 0.24,
        alignment=ft.Alignment.CENTER,
    )


# --------------------------------------------------------------------------------------------------
# Boot screen -> splash screen
# --------------------------------------------------------------------------------------------------
def _boot_screen():
    return ft.Container(
        content=ft.Column([
            logo(96),
            ft.Container(height=14),
            ft.Text(BRAND_NAME, size=24, weight=ft.FontWeight.BOLD, color=NAVY),
            ft.Container(height=10),
            ft.ProgressRing(width=26, height=26, stroke_width=3, color=BLUE),
            ft.Text(BOOT_TEXT, size=12, color=MUTED),
        ], alignment=ft.MainAxisAlignment.CENTER, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
        bgcolor=SOFT, alignment=ft.Alignment.CENTER, expand=True,
    )


def _splash_screen():
    mark = ft.Container(content=logo(132), scale=0.6, opacity=0, animate_scale=900, animate_opacity=900)
    title = ft.Text(BRAND_NAME, size=32, weight=ft.FontWeight.BOLD, color=WHITE, opacity=0, animate_opacity=1200)
    tagline = ft.Text(TAGLINE, size=13, color=WHITE70, opacity=0, animate_opacity=1500)
    bar = ft.ProgressBar(width=180, color=BLUE, bgcolor="#1F3A5A")
    screen = ft.Container(
        content=ft.Column([mark, ft.Container(height=6), title, tagline, ft.Container(height=26), bar],
                          alignment=ft.MainAxisAlignment.CENTER,
                          horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8),
        bgcolor=NAVY, alignment=ft.Alignment.CENTER, expand=True, opacity=1, animate_opacity=500,
    )
    return screen, (mark, title, tagline)


def show_startup(page, app_background=SOFT):
    """Boot screen for BOOT_SECONDS, then splash screen for SPLASH_SECONDS, then clears the page.

    Call it at the start of main(page). Set a seconds value to 0 to skip that screen.
    """
    page.padding = 0
    page.appbar = None

    if BOOT_SECONDS > 0:
        page.bgcolor = SOFT
        page.controls.clear()
        page.add(_boot_screen())
        page.update()
        time.sleep(BOOT_SECONDS)

    if SPLASH_SECONDS > 0:
        screen, items = _splash_screen()
        page.bgcolor = NAVY
        page.controls.clear()
        page.add(screen)
        page.update()
        time.sleep(0.2)
        items[0].opacity, items[0].scale = 1, 1
        items[1].opacity = 1
        items[2].opacity = 1
        page.update()
        time.sleep(SPLASH_SECONDS)
        screen.opacity = 0
        page.update()
        time.sleep(0.5)

    page.bgcolor = app_background
    page.controls.clear()
    page.update()


# --------------------------------------------------------------------------------------------------
# Browser boot logo, favicon and app icons (PNG files, drawn here - no image upload needed)
# --------------------------------------------------------------------------------------------------
def _rr(px, py, cx, cy, hw, hh, r):
    """Signed distance to a rounded rectangle (<= 0 means inside)."""
    qx = abs(px - cx) - (hw - r)
    qy = abs(py - cy) - (hh - r)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r


def _sample(x, y, maskable):
    """Colour (r, g, b, a) of the logo at normalised position x, y in 0..1."""
    if maskable:                                   # full-bleed square, glyph kept inside the safe zone
        bg = 1.0
        gx, gy = (x - 0.5) / 0.72 + 0.5, (y - 0.5) / 0.72 + 0.5
    else:
        bg = _rr(x, y, 0.5, 0.5, 0.5, 0.5, 0.24)
        gx, gy = x, y
    if (maskable is False) and bg > 0:
        return (0, 0, 0, 0)
    colour = (37, 99, 235, 255)                    # BLUE
    if _rr(gx, gy, 0.50, 0.52, 0.27, 0.21, 0.06) <= 0:      # wallet body
        colour = (255, 255, 255, 255)
        if _rr(gx, gy, 0.65, 0.52, 0.15, 0.075, 0.04) <= 0:  # clasp pocket
            colour = (37, 99, 235, 255)
            if math.hypot(gx - 0.64, gy - 0.52) <= 0.03:     # clasp button
                colour = (255, 255, 255, 255)
    return colour


def _render_png(size, maskable=False, ss=2):
    rows = bytearray()
    for j in range(size):
        rows.append(0)
        for i in range(size):
            r = g = b = a = 0.0
            for sj in range(ss):
                for si in range(ss):
                    cr, cg, cb, ca = _sample((i + (si + 0.5) / ss) / size, (j + (sj + 0.5) / ss) / size, maskable)
                    r += cr * ca; g += cg * ca; b += cb * ca; a += ca
            if a:
                rows += bytes((int(r / a), int(g / a), int(b / a), int(a / (ss * ss))))
            else:
                rows += b"\x00\x00\x00\x00"

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b""))


# file (relative to the assets folder) -> (pixel size, maskable)
_BOOT_FILES = {
    "favicon.png": (48, False),
    "logo.png": (256, False),
    "icons/loading-animation.png": (256, False),     # the image the browser shows while the app boots
    "icons/Icon-192.png": (192, False),
    "icons/Icon-512.png": (512, False),
    "icons/Icon-maskable-192.png": (192, True),
    "icons/Icon-maskable-512.png": (512, True),
    "icons/apple-touch-icon-192.png": (192, False),
}


def prepare_assets(target_dir, user_assets_dir=None):
    """Writes the boot logo/favicon/icons into target_dir and returns it (use it as Flet's assets_dir).

    If you have your own PNGs in `user_assets_dir` (same file names as above), they replace the drawn ones.
    """
    os.makedirs(os.path.join(target_dir, "icons"), exist_ok=True)
    for name, (size, maskable) in _BOOT_FILES.items():
        path = os.path.join(target_dir, name)
        if not os.path.isfile(path):                 # drawn once per deploy, then reused
            with open(path, "wb") as fh:
                fh.write(_render_png(size, maskable, ss=2 if size >= 192 else 4))
    if user_assets_dir and os.path.isdir(user_assets_dir):
        shutil.copytree(user_assets_dir, target_dir, dirs_exist_ok=True)
    return target_dir
