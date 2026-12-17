"""Joxicode branding: colours, logo and artwork. No asset files needed."""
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
