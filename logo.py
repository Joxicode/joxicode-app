"""Joxicode branding: colours, logo and artwork. No asset files needed."""
import struct
import zlib
from pathlib import Path

import flet as ft

NAVY, BLUE, CYAN, WHITE = "#071426", "#1677FF", "#35C5F4", "#FFFFFF"
NAME = "Joxicode Technologies"
TAGLINE = "Turning Ideas into Digital Solutions"

HERO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 200">
<rect x="70" y="30" width="220" height="132" rx="14" fill="#101B2D" stroke="#35C5F4" stroke-width="3"/>
<path d="M45 175h270" stroke="#1677FF" stroke-width="9" stroke-linecap="round"/>
<path d="M128 72l-28 24 28 24M232 72l28 24-28 24M196 64l-32 64" fill="none" stroke="#35C5F4" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>
<rect x="18" y="48" width="76" height="42" rx="10" fill="#fff"/>
<path d="M31 63h50M31 76h32" stroke="#1677FF" stroke-width="5" stroke-linecap="round"/>
<circle cx="307" cy="122" r="28" fill="#1677FF"/>
<path d="M295 122l9 9 16-18" fill="none" stroke="#fff" stroke-width="5"/>
</svg>"""


def gradient():
    return ft.LinearGradient(begin=ft.Alignment(-1, -1), end=ft.Alignment(1, 1),
                             colors=[NAVY, "#0D2F63"])


def hero(width=300):
    return ft.Image(src=HERO_SVG, width=width)


def logo_control(size=80):
    size = max(30, int(size))
    return ft.Container(
        width=size, height=size, bgcolor=NAVY, border_radius=size * 0.24,
        border=ft.Border.all(max(1, size * 0.018), BLUE),
        alignment=ft.Alignment.CENTER,
        content=ft.Stack(alignment=ft.Alignment.CENTER, controls=[
            ft.Container(width=size * 0.68, height=size * 0.68,
                         border=ft.Border.all(max(2, size * 0.055), CYAN),
                         border_radius=size * 0.16, rotate=ft.Rotate(angle=0.18)),
            ft.Text("J", size=size * 0.58, weight=ft.FontWeight.BOLD, color=WHITE),
        ]),
    )


def logo_with_brand(size=80):
    return ft.Column(tight=True, spacing=10,
                     horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
        logo_control(size),
        ft.Text(NAME.upper(), size=18, weight=ft.FontWeight.BOLD, color=WHITE),
        ft.Text(TAGLINE, size=11, color=CYAN),
    ])


# ---- Replaces Flet's loading logo in the browser ----
def _draw_png(size):
    """Draw the J logo as a PNG using only the standard library."""
    def colour(x, y):
        # J: top bar, stem, then the bottom hook
        hook = 0.09 <= ((x - .47) ** 2 + (y - .62) ** 2) ** .5 <= .19 and y >= .62
        if hook or (.56 <= x <= .66 and .25 <= y <= .62) or (.40 <= x <= .66 and .25 <= y <= .34):
            return (255, 255, 255, 255)
        # rounded square with a blue border
        r = .22
        dx, dy = max(r - x, x - (1 - r), 0), max(r - y, y - (1 - r), 0)
        d = (dx * dx + dy * dy) ** .5
        if d > r:
            return (0, 0, 0, 0)
        edge = min(x, y, 1 - x, 1 - y) if not (dx and dy) else r - d
        return (22, 119, 255, 255) if edge < .03 else (7, 20, 38, 255)

    raw = b"".join(
        b"\x00" + bytes(c for i in range(size)
                        for c in colour((i + .5) / size, (j + .5) / size))
        for j in range(size))

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data)))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _write_web_icons():
    assets = Path(__file__).parent / "assets"
    files = {"icons/loading-animation.png": 256, "icons/icon-192.png": 192,
             "icons/apple-touch-icon-192.png": 192, "favicon.png": 64}
    try:
        for name, size in files.items():
            path = assets / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(_draw_png(size))
    except OSError as exc:
        print("Could not write web icons:", exc)


_write_web_icons()
