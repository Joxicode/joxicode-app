
import flet as ft


def logo_control(size: int = 80) -> ft.Container:
    size = max(30, int(size))

    return ft.Container(
        width=size,
        height=size,
        bgcolor="#071426",
        border_radius=size * 0.24,
        border=ft.Border.all(
            max(1, size * 0.018),
            "#1677FF"
        ),
        alignment=ft.Alignment.CENTER,
        content=ft.Stack(
            controls=[
                ft.Container(
                    width=size * 0.68,
                    height=size * 0.68,
                    border=ft.Border.all(
                        max(2, size * 0.055),
                        "#35C5F4"
                    ),
                    border_radius=size * 0.16,
                    rotate=ft.Rotate(angle=0.18),
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Text(
                    "J",
                    size=size * 0.58,
                    weight=ft.FontWeight.BOLD,
                    color="#FFFFFF",
                    text_align=ft.TextAlign.CENTER,
                ),
            ],
            alignment=ft.Alignment.CENTER,
        ),
    )


def logo_with_brand(size: int = 80) -> ft.Column:
    return ft.Column(
        controls=[
            logo_control(size),
            ft.Text(
                "JOXICODE TECHNOLOGIES",
                size=18,
                weight=ft.FontWeight.BOLD,
                color="#FFFFFF",
                text_align=ft.TextAlign.CENTER,
            ),
            ft.Text(
                "Turning Ideas into Digital Solutions",
                size=11,
                color="#35C5F4",
                text_align=ft.TextAlign.CENTER,
            ),
        ],
        spacing=10,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        tight=True,
    )
