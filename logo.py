
import flet as ft


def logo_control(size: int = 80) -> ft.Container:
    """
    Joxicode Technologies custom brand logo.
    Built entirely with native Flet controls.
    No external image or default Flet logo required.
    Compatible with Flet 1.1.4.
    """

    size = max(30, int(size))

    border_width = max(1, size * 0.018)
    inner_border_width = max(2, size * 0.055)

    return ft.Container(
        width=size,
        height=size,
        bgcolor="#071426",
        border_radius=size * 0.24,
        border=ft.Border.all(
            border_width,
            "#1677FF"
        ),
        alignment=ft.Alignment.CENTER,

        content=ft.Stack(
            controls=[
                # Inner geometric frame
                ft.Container(
                    width=size * 0.68,
                    height=size * 0.68,
                    border=ft.Border.all(
                        inner_border_width,
                        "#35C5F4"
                    ),
                    border_radius=size * 0.16,
                    rotate=ft.Rotate(angle=0.18),
                    alignment=ft.Alignment.CENTER,
                ),

                # Joxicode brand letter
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
    """
    Returns the Joxicode logo with brand name and slogan.
    """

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
