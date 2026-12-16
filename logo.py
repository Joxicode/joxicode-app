import flet as ft

def logo_control(size=80):
    """Joxicode startup/brand mark drawn in Python; no Flet default logo is used."""
    return ft.Container(
        width=size, height=size, border_radius=size * 0.24,
        bgcolor="#071426",
        border=ft.border.all(max(1, size * 0.018), "#1677FF"),
        alignment=ft.alignment.center,
        content=ft.Stack([
            ft.Container(
                width=size * 0.68, height=size * 0.68,
                border=ft.border.all(max(2, size * 0.055), "#35C5F4"),
                border_radius=size * 0.16,
                rotate=ft.Rotate(angle=0.18),
                alignment=ft.alignment.center
            ),
            ft.Text("J", size=size * 0.58, weight=ft.FontWeight.BOLD, color="#FFFFFF")
        ], alignment=ft.alignment.center)
    )
