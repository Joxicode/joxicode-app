
import os
import asyncio
from datetime import datetime, timezone

import flet as ft
from dotenv import load_dotenv
from supabase import create_client

from logo import logo_control

load_dotenv()

# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

APP_NAME = "Joxicode Technologies"
TAGLINE = "Turning Ideas into Digital Solutions"

NAVY = "#071426"
BLUE = "#1677FF"
CYAN = "#35C5F4"
WHITE = "#FFFFFF"
MUTED = "#9AA9BC"
BG = "#F4F7FB"
DARK = "#101B2D"
RED = "#B42318"
GREEN = "#126B45"

def env_value(name, default=""):
    return os.getenv(name, default).strip()


BANK_NAME = env_value("PAYMENT_BANK_NAME", "Your Bank")
ACCOUNT_NAME = env_value(
    "PAYMENT_ACCOUNT_NAME",
    "Joxicode Technologies"
)
ACCOUNT_NUMBER = env_value(
    "PAYMENT_ACCOUNT_NUMBER",
    "Set account number in Render environment"
)


# ============================================================
# SUPABASE CONNECTION
# ============================================================

def supabase_client():
    url = env_value("SUPABASE_URL")
    key = env_value("SUPABASE_ANON_KEY")

    if not url or not key:
        print("Supabase configuration is incomplete.")
        return None

    try:
        return create_client(url, key)

    except Exception as exc:
        print("Supabase connection error:", exc)
        return None


def money(value):
    try:
        return f"₦{float(value):,.2f}"
    except (ValueError, TypeError):
        return f"₦{value}"


# ============================================================
# MAIN APPLICATION
# ============================================================

def main(page: ft.Page):

    sb = supabase_client()

    state = {
        "user": None,
        "profile": None,
        "is_admin": False,
    }

    # --------------------------------------------------------
    # PAGE CONFIGURATION
    # --------------------------------------------------------

    page.title = APP_NAME
    page.theme_mode = ft.ThemeMode.LIGHT

    page.theme = ft.Theme(
        color_scheme_seed=BLUE,
        use_material3=True,
    )

    page.bgcolor = BG
    page.padding = 0
    page.scroll = ft.ScrollMode.AUTO

    # ========================================================
    # NOTIFICATIONS
    # ========================================================

    def toast(message, error=False):

        snack = ft.SnackBar(
            content=ft.Text(
                str(message),
                color=WHITE,
            ),
            bgcolor=RED if error else GREEN,
            duration=3500,
        )

        try:
            # Correct notification API for modern Flet.
            page.open(snack)

        except Exception as exc:
            print("Notification error:", exc)

            # Compatibility fallback.
            try:
                snack.open = True

                if snack not in page.overlay:
                    page.overlay.append(snack)

                page.update()

            except Exception as fallback_error:
                print("Notification fallback error:", fallback_error)
                print(message)

    # ========================================================
    # REUSABLE UI COMPONENTS
    # ========================================================

    def field(label, password=False, hint=None):

        return ft.TextField(
            label=label,
            password=password,
            can_reveal_password=password,
            hint_text=hint,
            border_radius=12,
            filled=True,
            bgcolor=WHITE,
            border_color="#D8E1EC",
            focused_border_color=BLUE,
        )

    def dropdown(label, values):

        return ft.Dropdown(
            label=label,
            options=[
                ft.DropdownOption(
                    key=value,
                    text=value,
                )
                for value in values
            ],
            border_radius=12,
        )

    def button(label, handler, primary=True):

        return ft.Button(
            content=ft.Text(
                label,
                weight=ft.FontWeight.W_600,
            ),
            on_click=handler,
            style=ft.ButtonStyle(
                bgcolor=BLUE if primary else WHITE,
                color=WHITE if primary else NAVY,
                side=(
                    None
                    if primary
                    else ft.BorderSide(1, "#D8E1EC")
                ),
                shape=ft.RoundedRectangleBorder(radius=12),
                padding=15,
            ),
            expand=True,
        )

    def text_button(label, handler, color=BLUE):

        return ft.TextButton(
            content=ft.Text(label),
            on_click=handler,
            style=ft.ButtonStyle(color=color),
        )

    def card(content, padding=18):

        return ft.Container(
            content=content,
            padding=padding,
            bgcolor=WHITE,
            border_radius=18,
            border=ft.Border.all(1, "#E6ECF3"),
        )

    def header(title, subtitle=""):

        return ft.Column(
            controls=[
                ft.Text(
                    title,
                    size=25,
                    weight=ft.FontWeight.BOLD,
                    color=NAVY,
                ),

                (
                    ft.Text(
                        subtitle,
                        size=13,
                        color=MUTED,
                    )
                    if subtitle
                    else ft.Container()
                ),
            ],
            spacing=4,
        )

    # ========================================================
    # APPLICATION SHELL
    # ========================================================

    def shell(content, title=""):

        page.controls.clear()
        page.bgcolor = BG

        page.add(
            ft.Container(
                content=ft.Column(
                    controls=[

                        # JOXICODE HEADER
                        ft.Container(
                            content=ft.Row(
                                controls=[
                                    logo_control(38),

                                    ft.Column(
                                        controls=[
                                            ft.Text(
                                                "JOXICODE",
                                                color=WHITE,
                                                weight=ft.FontWeight.BOLD,
                                                size=16,
                                            ),

                                            ft.Text(
                                                "TECHNOLOGIES",
                                                color="#AFC8E8",
                                                size=9,
                                                weight=ft.FontWeight.BOLD,
                                            ),
                                        ],
                                        spacing=0,
                                    ),

                                    ft.Container(expand=True),

                                    ft.Text(
                                        title,
                                        color="#D9E8FA",
                                        size=12,
                                    ),
                                ],
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),

                            padding=ft.Padding.symmetric(
                                horizontal=18,
                                vertical=14,
                            ),

                            bgcolor=NAVY,
                        ),

                        ft.Container(
                            content=content,
                            padding=18,
                            expand=True,
                        ),
                    ],
                    spacing=0,
                    scroll=ft.ScrollMode.AUTO,
                ),
                expand=True,
                bgcolor=BG,
            )
        )

        page.update()

    # ========================================================
    # BACKEND VALIDATION
    # ========================================================

    def require_backend():

        if not sb:

            toast(
                "Connect Supabase using SUPABASE_URL and "
                "SUPABASE_ANON_KEY in Render environment variables.",
                True,
            )

            return False

        return True

    def current_user_id():

        user = state.get("user")

        return getattr(user, "id", None) if user else None

    # ========================================================
    # JOXICODE SPLASH SCREEN
    # ========================================================

    def show_splash():

        page.bgcolor = NAVY
        page.controls.clear()

        page.add(
            ft.Container(
                content=ft.Column(
                    controls=[

                        # YOUR CUSTOM JOXICODE LOGO
                        logo_control(112),

                        ft.Text(
                            "JOXICODE TECHNOLOGIES",
                            size=23,
                            color=WHITE,
                            weight=ft.FontWeight.BOLD,
                        ),

                        ft.Text(
                            TAGLINE,
                            size=12,
                            color="#AFC8E8",
                        ),

                        ft.ProgressRing(
                            color=CYAN,
                            width=28,
                            height=28,
                            stroke_width=3,
                        ),
                    ],

                    alignment=ft.MainAxisAlignment.CENTER,

                    horizontal_alignment=(
                        ft.CrossAxisAlignment.CENTER
                    ),

                    spacing=16,
                ),

                alignment=ft.Alignment.CENTER,
                expand=True,
                bgcolor=NAVY,
            )
        )

        page.update()

    # ========================================================
    # AUTHENTICATION
    # ========================================================

    def show_auth():

        page.bgcolor = BG

        email = field("Email address")
        password = field("Password", True)
        username = field("Username")
        full_name = field("Full name")

        tab = {"value": "login"}

        def switch(mode):

            tab["value"] = mode
            render_auth()

        # ----------------------------------------------------
        # LOGIN
        # ----------------------------------------------------

        def login(_):

            if not require_backend():
                return

            if not email.value or not password.value:

                toast(
                    "Enter your email and password.",
                    True,
                )

                return

            try:

                result = sb.auth.sign_in_with_password({
                    "email": email.value.strip(),
                    "password": password.value,
                })

                state["user"] = result.user

                load_profile()

            except Exception as exc:

                toast(
                    f"Login failed: {exc}",
                    True,
                )

        # ----------------------------------------------------
        # SIGNUP
        # ----------------------------------------------------

        def signup(_):

            if not require_backend():
                return

            if not all([
                email.value,
                password.value,
                username.value,
                full_name.value,
            ]):

                toast(
                    "Complete all signup fields.",
                    True,
                )

                return

            if len(password.value) < 8:

                toast(
                    "Use a password of at least 8 characters.",
                    True,
                )

                return

            try:

                result = sb.auth.sign_up({

                    "email": email.value.strip(),

                    "password": password.value,

                    "options": {
                        "data": {
                            "username": username.value.strip(),
                            "full_name": full_name.value.strip(),
                        }
                    },

                })

                if result.user and result.session:

                    state["user"] = result.user

                    load_profile()

                    toast(
                        "Your Joxicode account has been created."
                    )

                    return

                if result.user:

                    toast(
                        "Account created. Check your email to confirm "
                        "it, then sign in."
                    )

                    switch("login")

                else:

                    toast(
                        "Signup did not return a user. Please try again.",
                        True,
                    )

            except Exception as exc:

                toast(
                    f"Signup failed: {exc}",
                    True,
                )

        # ----------------------------------------------------
        # AUTHENTICATION INTERFACE
        # ----------------------------------------------------

        def render_auth():

            page.controls.clear()

            is_signup = tab["value"] == "signup"

            page.add(
                ft.Container(
                    content=ft.Column(
                        controls=[

                            ft.Container(height=24),

                            logo_control(74),

                            ft.Text(
                                "JOXICODE",
                                size=25,
                                weight=ft.FontWeight.BOLD,
                                color=NAVY,
                            ),

                            ft.Text(
                                TAGLINE,
                                size=12,
                                color=MUTED,
                            ),

                            ft.Container(height=8),

                            card(
                                ft.Column(
                                    controls=[

                                        ft.Text(
                                            (
                                                "Create your account"
                                                if is_signup
                                                else "Welcome back"
                                            ),
                                            size=22,
                                            weight=ft.FontWeight.BOLD,
                                            color=NAVY,
                                        ),

                                        ft.Text(
                                            "Learn. Build. Grow with Joxicode.",
                                            color=MUTED,
                                            size=13,
                                        ),

                                        ft.Row(
                                            controls=[

                                                text_button(
                                                    "Login",
                                                    lambda e: switch("login"),
                                                    BLUE if not is_signup else MUTED,
                                                ),

                                                text_button(
                                                    "Sign up",
                                                    lambda e: switch("signup"),
                                                    BLUE if is_signup else MUTED,
                                                ),
                                            ]
                                        ),

                                        (
                                            full_name
                                            if is_signup
                                            else ft.Container()
                                        ),

                                        (
                                            username
                                            if is_signup
                                            else ft.Container()
                                        ),

                                        email,

                                        password,

                                        button(
                                            (
                                                "Create account"
                                                if is_signup
                                                else "Login"
                                            ),
                                            signup if is_signup else login,
                                        ),

                                        ft.Text(
                                            "Your password is securely managed "
                                            "by Supabase Authentication.",
                                            size=11,
                                            color=MUTED,
                                            text_align=ft.TextAlign.CENTER,
                                        ),
                                    ],

                                    spacing=12,
                                ),

                                padding=20,
                            ),

                            ft.Text(
                                "© 2026 Joxicode Technologies",
                                size=11,
                                color=MUTED,
                            ),
                        ],

                        horizontal_alignment=(
                            ft.CrossAxisAlignment.CENTER
                        ),

                        spacing=12,
                        scroll=ft.ScrollMode.AUTO,
                    ),

                    padding=20,
                    alignment=ft.Alignment.CENTER,
                    expand=True,
                )
            )

            page.update()

        render_auth()

    # ========================================================
    # LOAD USER PROFILE
    # ========================================================

    def load_profile():

        user = state["user"]

        if not user:

            show_auth()
            return

        if not require_backend():

            show_auth()
            return

        try:

            result = (
                sb.table("joxicode_profiles")
                .select("*")
                .eq("id", user.id)
                .maybe_single()
                .execute()
            )

            data = result.data

            if not data:

                metadata = (
                    getattr(user, "user_metadata", None) or {}
                )

                email_address = (
                    getattr(user, "email", "") or ""
                )

                data = {
                    "id": user.id,

                    "username": metadata.get(
                        "username",
                        email_address.split("@")[0],
                    ),

                    "full_name": metadata.get(
                        "full_name",
                        "",
                    ),

                    "role": "user",
                }

                sb.table(
                    "joxicode_profiles"
                ).upsert(data).execute()

            state["profile"] = data

            if not data.get("is_active", True):

                sb.auth.sign_out()

                state.update({
                    "user": None,
                    "profile": None,
                    "is_admin": False,
                })

                toast(
                    "This account is currently disabled. "
                    "Contact Joxicode support.",
                    True,
                )

                show_auth()
                return

            state["is_admin"] = (
                data.get("role") == "admin"
            )

            show_dashboard()

        except Exception as exc:

            toast(
                f"Could not load profile: {exc}",
                True,
            )

            show_auth()

    # ========================================================
    # LOGOUT
    # ========================================================

    def logout(_=None):

        try:

            if sb:
                sb.auth.sign_out()

        except Exception as exc:

            print("Logout error:", exc)

        state.update({
            "user": None,
            "profile": None,
            "is_admin": False,
        })

        show_auth()

    # ========================================================
    # DATABASE FETCH
    # ========================================================

    def fetch(table, limit=50):

        if not sb:
            return []

        try:

            result = (
                sb.table(table)
                .select("*")
                .order("created_at", desc=True)
                .limit(limit)
                .execute()
            )

            return result.data or []

        except Exception as exc:

            print(
                f"Fetch error ({table}):",
                exc,
            )

            return []

    # ========================================================
    # ADMIN STATISTICS COMPONENT
    # ========================================================

    def admin_stat(label, value):

        return ft.Container(
            content=ft.Column(
                controls=[

                    ft.Text(
                        str(value),
                        size=22,
                        weight=ft.FontWeight.BOLD,
                        color=NAVY,
                    ),

                    ft.Text(
                        label,
                        size=11,
                        color=MUTED,
                    ),
                ],
                spacing=2,
            ),

            bgcolor=WHITE,
            border_radius=14,
            padding=14,
            border=ft.Border.all(1, "#E6ECF3"),
            expand=True,
        )

    # ========================================================
    # USER DASHBOARD
    # ========================================================

    def show_dashboard():

        profile = state["profile"] or {}

        if state["is_admin"]:

            show_admin()
            return

        display_name = (
            profile.get("full_name")
            or profile.get("username")
            or "Learner"
        )

        lessons = fetch("joxicode_lessons")
        ebooks = fetch("joxicode_ebooks")
        notices = fetch("joxicode_notifications")

        my_requests = []

        try:

            my_requests = (
                sb.table("joxicode_project_requests")
                .select("*")
                .eq("user_id", current_user_id())
                .order("created_at", desc=True)
                .execute()
                .data or []
            )

        except Exception as exc:

            print(
                "Project request fetch error:",
                exc,
            )

        # ----------------------------------------------------
        # DASHBOARD SECTIONS
        # ----------------------------------------------------

        def section(
            title,
            subtitle,
            items,
            empty,
            action=None,
        ):

            rows = [

                ft.Text(
                    title,
                    size=18,
                    weight=ft.FontWeight.BOLD,
                    color=NAVY,
                ),

                ft.Text(
                    subtitle,
                    size=12,
                    color=MUTED,
                ),
            ]

            if not items:

                rows.append(
                    ft.Text(
                        empty,
                        color=MUTED,
                        size=13,
                    )
                )

            for item in items[:5]:

                rows.append(
                    ft.Container(
                        content=ft.Column(
                            controls=[

                                ft.Text(
                                    item.get("title", "Untitled"),
                                    weight=ft.FontWeight.BOLD,
                                    color=NAVY,
                                ),

                                ft.Text(
                                    item.get(
                                        "description",
                                        item.get("details", ""),
                                    ),
                                    size=12,
                                    color=MUTED,
                                ),

                                ft.Text(
                                    (
                                        money(item.get("price", 0))
                                        if item.get("price") is not None
                                        else item.get("category", "")
                                    ),
                                    color=BLUE,
                                    weight=ft.FontWeight.BOLD,
                                ),
                            ],
                            spacing=4,
                        ),

                        padding=12,

                        border=ft.Border.only(
                            bottom=ft.BorderSide(
                                1,
                                "#E8EDF4",
                            )
                        ),
                    )
                )

            if action:

                rows.append(
                    button(
                        action[0],
                        action[1],
                        primary=False,
                    )
                )

            return card(
                ft.Column(
                    controls=rows,
                    spacing=9,
                )
            )

        # ----------------------------------------------------
        # DASHBOARD ACTIONS
        # ----------------------------------------------------

        def quote(_):
            show_quote_form()

        def support(_):
            show_support()

        def payments(_):
            show_payment()

        def open_lessons(_):
            show_catalog(
                "joxicode_lessons",
                "Lessons",
            )

        def open_ebooks(_):
            show_catalog(
                "joxicode_ebooks",
                "Ebooks",
            )

        def notifications(_):
            show_notifications()

        # ----------------------------------------------------
        # DASHBOARD CONTENT
        # ----------------------------------------------------

        content = ft.Column(
            controls=[

                header(
                    f"Hello, {display_name}",
                    "Your learning and project workspace.",
                ),

                ft.Row(
                    controls=[
                        admin_stat("Lessons", len(lessons)),
                        admin_stat("Ebooks", len(ebooks)),
                    ],
                    spacing=10,
                ),

                section(
                    "Featured lessons",
                    "Courses and practical training",
                    lessons,
                    "New lessons will appear here.",
                    ("View all lessons", open_lessons),
                ),

                section(
                    "Ebooks & guides",
                    "Digital resources available to purchase",
                    ebooks,
                    "Ebooks will appear here.",
                    ("Browse ebooks", open_ebooks),
                ),

                section(
                    "Your project requests",
                    "Track your app and software enquiries",
                    my_requests,
                    "You have not submitted a project request yet.",
                ),

                section(
                    "Latest notifications",
                    "Updates from Joxicode",
                    notices,
                    "No notifications yet.",
                    ("View notifications", notifications),
                ),

                ft.Text(
                    "Quick actions",
                    size=18,
                    weight=ft.FontWeight.BOLD,
                    color=NAVY,
                ),

                ft.Row(
                    controls=[
                        button("Request a quote", quote),
                        button("Make payment", payments, False),
                    ],
                    spacing=10,
                ),

                ft.Row(
                    controls=[
                        button("In-app support", support, False),
                        button("Logout", logout, False),
                    ],
                    spacing=10,
                ),
            ],

            spacing=14,
        )

        shell(
            content,
            "USER DASHBOARD",
        )

    # ========================================================
    # LESSONS AND EBOOKS
    # ========================================================

    def show_catalog(table, title):

        items = fetch(table, 100)

        controls = [

            header(
                title,
                "Explore available Joxicode learning resources.",
            )
        ]

        if not items:

            controls.append(
                card(
                    ft.Text(
                        "No items have been published yet. "
                        "Please check again later.",
                        color=MUTED,
                    )
                )
            )

        for item in items:

            controls.append(
                card(
                    ft.Column(
                        controls=[

                            ft.Text(
                                item.get("title", "Untitled"),
                                size=17,
                                weight=ft.FontWeight.BOLD,
                                color=NAVY,
                            ),

                            ft.Text(
                                item.get("description", ""),
                                color=MUTED,
                                size=13,
                            ),

                            ft.Text(
                                money(item.get("price", 0)),
                                color=BLUE,
                                weight=ft.FontWeight.BOLD,
                            ),

                            ft.Text(
                                (
                                    f"Level: {item.get('level', 'All levels')} "
                                    f"• Type: {item.get('category', 'Digital')}"
                                ),
                                size=11,
                                color=MUTED,
                            ),

                            button(
                                "Request access / purchase",
                                lambda e, x=item: create_purchase_request(
                                    table,
                                    x,
                                ),
                            ),
                        ],
                        spacing=8,
                    )
                )
            )

        controls.append(
            button(
                "Back to dashboard",
                lambda e: show_dashboard(),
                False,
            )
        )

        shell(
            ft.Column(
                controls=controls,
                spacing=12,
            ),
            title.upper(),
        )

    # ========================================================
    # PURCHASE REQUEST
    # ========================================================

    def create_purchase_request(table, item):

        if not require_backend():
            return

        try:

            sb.table(
                "joxicode_support_tickets"
            ).insert({

                "user_id": current_user_id(),

                "subject": (
                    f"Purchase enquiry: {item.get('title')}"
                ),

                "message": (
                    f"I would like to purchase/access "
                    f"{table[:-1]}: {item.get('title')}. "
                    "Please send payment instructions."
                ),

                "status": "open",

            }).execute()

            toast(
                "Purchase enquiry sent. Check notifications or support "
                "for follow-up."
            )

        except Exception as exc:

            toast(
                f"Could not send request: {exc}",
                True,
            )

    # ========================================================
    # PROJECT QUOTATION FORM
    # ========================================================

    def show_quote_form():

        project_type = dropdown(
            "Project type",
            [
                "Desktop application",
                "Web application",
                "Mobile application",
                "AI application / automation",
                "Website / ecommerce",
                "Other",
            ],
        )

        budget = field(
            "Estimated budget (optional)"
        )

        timeline = field(
            "Expected timeline (optional)"
        )

        details = ft.TextField(
            label="Describe your project and requirements",
            multiline=True,
            min_lines=4,
            max_lines=7,
            border_radius=12,
        )

        def submit(_):

            if not details.value or not project_type.value:

                toast(
                    "Choose a project type and describe what you need.",
                    True,
                )

                return

            try:

                sb.table(
                    "joxicode_project_requests"
                ).insert({

                    "user_id": current_user_id(),

                    "project_type": project_type.value,

                    "budget": budget.value,

                    "timeline": timeline.value,

                    "details": details.value,

                    "status": "submitted",

                }).execute()

                toast(
                    "Project request submitted successfully."
                )

                show_dashboard()

            except Exception as exc:

                toast(
                    f"Could not submit request: {exc}",
                    True,
                )

        shell(
            ft.Column(
                controls=[

                    header(
                        "Request a project quote",
                        "Tell us what you want to build. "
                        "Our team will review and respond.",
                    ),

                    card(
                        ft.Column(
                            controls=[
                                project_type,
                                budget,
                                timeline,
                                details,

                                button(
                                    "Submit project request",
                                    submit,
                                ),

                                button(
                                    "Back",
                                    lambda e: show_dashboard(),
                                    False,
                                ),
                            ],
                            spacing=12,
                        )
                    ),
                ],
                spacing=14,
            ),
            "PROJECT QUOTE",
        )

    # ========================================================
    # DIRECT BANK TRANSFER PAYMENTS
    # ========================================================

    def show_payment():

        reference = field(
            "Payment reference / transfer narration"
        )

        amount = field(
            "Amount transferred (₦)"
        )

        purpose = dropdown(
            "Payment purpose",
            [
                "Course / lesson",
                "Ebook",
                "Project deposit",
                "Other",
            ],
        )

        note = ft.TextField(
            label="Additional note (optional)",
            multiline=True,
            min_lines=2,
            border_radius=12,
        )

        def submit(_):

            if not all([
                reference.value,
                amount.value,
                purpose.value,
            ]):

                toast(
                    "Complete the payment details.",
                    True,
                )

                return

            try:

                payment_amount = float(
                    amount.value.replace(",", "").strip()
                )

                if payment_amount <= 0:

                    toast(
                        "Enter an amount greater than zero.",
                        True,
                    )

                    return

                sb.table(
                    "joxicode_payment_submissions"
                ).insert({

                    "user_id": current_user_id(),

                    "amount": payment_amount,

                    "purpose": purpose.value,

                    "reference": reference.value.strip(),

                    "note": note.value,

                    "status": "pending",

                }).execute()

                toast(
                    "Payment submitted for admin verification."
                )

                show_dashboard()

            except ValueError:

                toast(
                    "Enter a valid amount.",
                    True,
                )

            except Exception as exc:

                toast(
                    f"Payment submission failed: {exc}",
                    True,
                )

        shell(
            ft.Column(
                controls=[

                    header(
                        "Direct bank transfer",
                        "Transfer first, then submit the transaction details. "
                        "Access is activated after admin verification.",
                    ),

                    card(
                        ft.Column(
                            controls=[

                                ft.Text(
                                    "Transfer to",
                                    weight=ft.FontWeight.BOLD,
                                    color=NAVY,
                                ),

                                ft.Text(
                                    f"Bank: {BANK_NAME}\n"
                                    f"Account name: {ACCOUNT_NAME}\n"
                                    f"Account number: {ACCOUNT_NUMBER}",
                                    color=DARK,
                                ),

                                ft.Text(
                                    "Do not share your banking PIN, "
                                    "password or OTP.",
                                    color=RED,
                                    size=12,
                                ),
                            ],
                            spacing=8,
                        )
                    ),

                    card(
                        ft.Column(
                            controls=[
                                purpose,
                                amount,
                                reference,
                                note,

                                button(
                                    "Submit for verification",
                                    submit,
                                ),

                                button(
                                    "Back",
                                    lambda e: show_dashboard(),
                                    False,
                                ),
                            ],
                            spacing=12,
                        )
                    ),
                ],
                spacing=14,
            ),
            "PAYMENTS",
        )

    # ========================================================
    # CUSTOMER SUPPORT
    # ========================================================

    def show_support():

        subject = field("Subject")

        message = ft.TextField(
            label="How can we help?",
            multiline=True,
            min_lines=4,
            max_lines=7,
            border_radius=12,
        )

        def submit(_):

            if not subject.value or not message.value:

                toast(
                    "Enter a subject and message.",
                    True,
                )

                return

            try:

                sb.table(
                    "joxicode_support_tickets"
                ).insert({

                    "user_id": current_user_id(),

                    "subject": subject.value,

                    "message": message.value,

                    "status": "open",

                }).execute()

                toast("Support message sent.")

                show_dashboard()

            except Exception as exc:

                toast(
                    f"Support message failed: {exc}",
                    True,
                )

        shell(
            ft.Column(
                controls=[

                    header(
                        "In-app support",
                        "Send a message to the Joxicode support team.",
                    ),

                    card(
                        ft.Column(
                            controls=[
                                subject,
                                message,

                                button(
                                    "Send message",
                                    submit,
                                ),

                                button(
                                    "Back",
                                    lambda e: show_dashboard(),
                                    False,
                                ),
                            ],
                            spacing=12,
                        )
                    ),
                ],
                spacing=14,
            ),
            "SUPPORT",
        )

    # ========================================================
    # NOTIFICATIONS
    # ========================================================

    def show_notifications():

        items = fetch(
            "joxicode_notifications",
            100,
        )

        rows = [

            header(
                "Notifications",
                "Important updates and account messages.",
            )
        ]

        if not items:

            rows.append(
                card(
                    ft.Text(
                        "You have no notifications.",
                        color=MUTED,
                    )
                )
            )

        for notification in items:

            rows.append(
                card(
                    ft.Column(
                        controls=[

                            ft.Text(
                                notification.get("title", "Update"),
                                weight=ft.FontWeight.BOLD,
                                color=NAVY,
                            ),

                            ft.Text(
                                notification.get("message", ""),
                                color=MUTED,
                                size=13,
                            ),

                            ft.Text(
                                str(
                                    notification.get("created_at", "")
                                )[:16],
                                size=10,
                                color=MUTED,
                            ),
                        ],
                        spacing=5,
                    )
                )
            )

        rows.append(
            button(
                "Back",
                lambda e: show_dashboard(),
                False,
            )
        )

        shell(
            ft.Column(
                controls=rows,
                spacing=12,
            ),
            "NOTIFICATIONS",
        )

    # ========================================================
    # ADMIN DASHBOARD
    # ========================================================

    def show_admin():

        users = fetch("joxicode_profiles", 100)
        lessons = fetch("joxicode_lessons", 100)
        ebooks = fetch("joxicode_ebooks", 100)
        payments = fetch("joxicode_payment_submissions", 100)
        projects = fetch("joxicode_project_requests", 100)
        tickets = fetch("joxicode_support_tickets", 100)

        # ----------------------------------------------------
        # PUBLISH CONTENT
        # ----------------------------------------------------

        def create_content(table, label):

            title = field(f"{label} title")
            price = field("Price (₦)")

            description = ft.TextField(
                label="Description",
                multiline=True,
                min_lines=3,
                border_radius=12,
            )

            category = field(
                "Category / level (optional)"
            )

            def save(_):

                if not title.value or not price.value or not description.value:

                    toast(
                        "Complete title, price and description.",
                        True,
                    )

                    return

                try:

                    content_price = float(
                        price.value.replace(",", "").strip()
                    )

                    if content_price < 0:

                        toast(
                            "Price cannot be negative.",
                            True,
                        )

                        return

                    payload = {

                        "title": title.value.strip(),

                        "price": content_price,

                        "description": description.value.strip(),

                        "category": (
                            category.value or ""
                        ).strip(),

                        "created_by": current_user_id(),

                        "is_published": True,
                    }

                    if table == "joxicode_lessons":

                        payload["level"] = (
                            category.value or "All levels"
                        ).strip()

                    sb.table(table).insert(
                        payload
                    ).execute()

                    toast(
                        f"{label} published."
                    )

                    show_admin()

                except ValueError:

                    toast(
                        "Enter a valid price.",
                        True,
                    )

                except Exception as exc:

                    toast(
                        f"Could not publish: {exc}",
                        True,
                    )

            shell(
                ft.Column(
                    controls=[

                        header(f"Publish {label}"),

                        card(
                            ft.Column(
                                controls=[
                                    title,
                                    price,
                                    category,
                                    description,

                                    button(
                                        "Publish",
                                        save,
                                    ),

                                    button(
                                        "Cancel",
                                        lambda e: show_admin(),
                                        False,
                                    ),
                                ],
                                spacing=12,
                            )
                        ),
                    ],
                    spacing=12,
                ),
                "ADMIN CONTENT",
            )

        # ----------------------------------------------------
        # PAYMENT VERIFICATION
        # ----------------------------------------------------

        def review_payment(item):

            if item.get("status") != "pending":

                toast(
                    "This payment is no longer pending.",
                    True,
                )

                return

            try:

                updated = (
                    sb.table("joxicode_payment_submissions")
                    .update({

                        "status": "verified",

                        "reviewed_at": datetime.now(
                            timezone.utc
                        ).isoformat(),

                        "reviewed_by": current_user_id(),

                    })
                    .eq("id", item["id"])
                    .eq("status", "pending")
                    .execute()
                )

                if not updated.data:

                    toast(
                        "Payment was not changed. Refresh and check its status.",
                        True,
                    )

                    show_admin()
                    return

                sb.table(
                    "joxicode_notifications"
                ).insert({

                    "user_id": item["user_id"],

                    "title": "Payment verified",

                    "message": (
                        f"Your payment of "
                        f"{money(item.get('amount', 0))} "
                        "has been verified."
                    ),

                }).execute()

                toast(
                    "Payment marked verified."
                )

                show_admin()

            except Exception as exc:

                toast(
                    f"Could not verify payment: {exc}",
                    True,
                )

        # ----------------------------------------------------
        # ADMIN RECORD LISTS
        # ----------------------------------------------------

        def admin_list(title, items, kind):

            rows = [
                header(title)
            ]

            if not items:

                rows.append(
                    card(
                        ft.Text(
                            "No records found.",
                            color=MUTED,
                        )
                    )
                )

            for item in items[:30]:

                if kind == "payment":

                    body = (
                        f"{money(item.get('amount', 0))} "
                        f"• {item.get('purpose')} "
                        f"• {item.get('status')}"
                    )

                    action = (

                        button(
                            "Mark verified",
                            lambda e, x=item: review_payment(x),
                            False,
                        )

                        if item.get("status") == "pending"

                        else ft.Text(
                            "Reviewed",
                            color=GREEN,
                        )
                    )

                elif kind == "project":

                    body = (
                        f"{item.get('project_type')} "
                        f"• {item.get('status')}\n"
                        f"{item.get('details', '')}"
                    )

                    action = ft.Text(
                        f"User ID: {item.get('user_id')}",
                        size=10,
                        color=MUTED,
                    )

                elif kind == "ticket":

                    body = (
                        f"{item.get('subject')} "
                        f"• {item.get('status')}\n"
                        f"{item.get('message', '')}"
                    )

                    action = ft.Text(
                        f"User ID: {item.get('user_id')}",
                        size=10,
                        color=MUTED,
                    )

                else:

                    body = (
                        f"{item.get('username')} "
                        f"• {item.get('full_name')} "
                        f"• {item.get('role')}"
                    )

                    action = ft.Text(
                        f"ID: {item.get('id')}",
                        size=10,
                        color=MUTED,
                    )

                rows.append(
                    card(
                        ft.Column(
                            controls=[
                                ft.Text(
                                    body,
                                    color=NAVY,
                                ),

                                action,
                            ],
                            spacing=6,
                        )
                    )
                )

            rows.append(
                button(
                    "Back to admin dashboard",
                    lambda e: show_admin(),
                    False,
                )
            )

            shell(
                ft.Column(
                    controls=rows,
                    spacing=12,
                ),
                title.upper(),
            )

        # ----------------------------------------------------
        # BROADCAST NOTIFICATIONS
        # ----------------------------------------------------

        def broadcast(_):

            notification_title = field(
                "Notification title"
            )

            message = ft.TextField(
                label="Message to all users",
                multiline=True,
                min_lines=3,
                border_radius=12,
            )

            def send(_):

                if not notification_title.value or not message.value:

                    toast(
                        "Enter a title and message.",
                        True,
                    )

                    return

                try:

                    all_profiles = (
                        sb.table("joxicode_profiles")
                        .select("id")
                        .execute()
                        .data or []
                    )

                    payload = [

                        {
                            "user_id": user_row["id"],

                            "title": notification_title.value,

                            "message": message.value,
                        }

                        for user_row in all_profiles
                    ]

                    if payload:

                        sb.table(
                            "joxicode_notifications"
                        ).insert(payload).execute()

                    toast(
                        "Notification sent to users."
                    )

                    show_admin()

                except Exception as exc:

                    toast(
                        f"Broadcast failed: {exc}",
                        True,
                    )

            shell(
                ft.Column(
                    controls=[

                        header("Broadcast notification"),

                        card(
                            ft.Column(
                                controls=[
                                    notification_title,
                                    message,

                                    button(
                                        "Send to all users",
                                        send,
                                    ),

                                    button(
                                        "Cancel",
                                        lambda e: show_admin(),
                                        False,
                                    ),
                                ],
                                spacing=12,
                            )
                        ),
                    ]
                ),
                "ADMIN",
            )

        # ----------------------------------------------------
        # ADMIN INTERFACE
        # ----------------------------------------------------

        content = ft.Column(
            controls=[

                header(
                    "Admin control centre",
                    "Manage learning content, customers, projects, "
                    "payments and support.",
                ),

                ft.GridView(
                    expand=False,
                    runs_count=2,
                    max_extent=220,
                    child_aspect_ratio=2.1,
                    spacing=10,
                    run_spacing=10,

                    controls=[

                        admin_stat("Users", len(users)),
                        admin_stat("Lessons", len(lessons)),
                        admin_stat("Ebooks", len(ebooks)),
                        admin_stat("Payments", len(payments)),
                        admin_stat("Projects", len(projects)),
                        admin_stat("Support", len(tickets)),
                    ],
                ),

                ft.Text(
                    "Content management",
                    size=18,
                    weight=ft.FontWeight.BOLD,
                    color=NAVY,
                ),

                ft.Row(
                    controls=[

                        button(
                            "Add lesson",
                            lambda e: create_content(
                                "joxicode_lessons",
                                "Lesson",
                            ),
                        ),

                        button(
                            "Add ebook",
                            lambda e: create_content(
                                "joxicode_ebooks",
                                "Ebook",
                            ),
                            False,
                        ),
                    ],
                    spacing=10,
                ),

                ft.Text(
                    "Operations",
                    size=18,
                    weight=ft.FontWeight.BOLD,
                    color=NAVY,
                ),

                button(
                    "Review payments",
                    lambda e: admin_list(
                        "Payment submissions",
                        payments,
                        "payment",
                    ),
                    False,
                ),

                button(
                    "Project quote requests",
                    lambda e: admin_list(
                        "Project requests",
                        projects,
                        "project",
                    ),
                    False,
                ),

                button(
                    "Support inbox",
                    lambda e: admin_list(
                        "Support tickets",
                        tickets,
                        "ticket",
                    ),
                    False,
                ),

                button(
                    "Manage users",
                    lambda e: admin_list(
                        "User accounts",
                        users,
                        "user",
                    ),
                    False,
                ),

                button(
                    "Broadcast notification",
                    broadcast,
                    False,
                ),

                button(
                    "Logout",
                    logout,
                    False,
                ),
            ],
            spacing=13,
        )

        shell(
            content,
            "ADMIN DASHBOARD",
        )

    # ========================================================
    # APPLICATION STARTUP
    # ========================================================

    async def start():

        show_splash()

        await asyncio.sleep(1.5)

        # Restore existing Supabase session.

        try:

            if sb:

                current_user = getattr(
                    sb.auth,
                    "current_user",
                    None,
                )

                if current_user:

                    state["user"] = current_user

                    load_profile()
                    return

        except Exception as exc:

            print(
                "Session restore notice:",
                exc,
            )

        show_auth()

    # Start application.

    page.run_task(start)


# ============================================================
# APPLICATION ENTRY POINT
# ============================================================

if __name__ == "__main__":
    ft.run(main)
