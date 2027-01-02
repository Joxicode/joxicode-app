import asyncio
import inspect
import json
import mimetypes
import os
import sys
import urllib.parse
import uuid
from datetime import datetime, timezone

import flet as ft
from dotenv import load_dotenv
from supabase import create_client

from logo import (
    BLUE,
    CYAN,
    NAME,
    NAVY,
    WHITE,
    gradient,
    logo_control,
)

load_dotenv()

import logo

logo.TAGLINE = "Learn. Build. Earn."


def hero(width=280):
    """A laptop with the Joxicode logo on its screen."""
    return ft.Column(
        spacing=6, tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Container(
                width=width * 0.8, height=width * 0.5, bgcolor="#101B30", border_radius=14,
                border=ft.Border.all(3, CYAN), alignment=ft.Alignment.CENTER,
                content=logo_control(int(width * 0.32))),
            ft.Container(width=width, height=10, bgcolor=BLUE, border_radius=6)])

MUTED, BG, RED, GREEN = "#64748B", "#F4F7FB", "#B42318", "#126B45"
I = ft.Icons
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
ROOT_SCREENS = {"show_varsity", "show_network", "show_projects", "show_home", "show_services", "show_account",
                "show_admin", "show_admin_payments", "show_finance", "show_operations", "show_admin_history"}

def env(key, default=""):
    return os.getenv(key, default).strip()


NET_CACHE = {}  # shared job list, refreshed every 6 hours


def clean_ai(value):
    """Remove markdown symbols so AI text reads cleanly."""
    import re

    value = re.sub(r"\*\*|__|`", "", str(value or ""))
    value = re.sub(r"(?m)^\s*#{1,6}\s*", "", value)
    return re.sub(r"(?m)^(\s*)\*\s+", r"\1• ", value).strip()


def ai_ask(prompt):
    """One call to OpenRouter's free models."""
    import httpx

    r = httpx.post("https://openrouter.ai/api/v1/chat/completions", timeout=90,
                   headers={"Authorization": f"Bearer {env('OPENROUTER_API_KEY')}"},
                   json={"model": "openrouter/free", "messages": [{"role": "user", "content": prompt}]})
    r.raise_for_status()
    return clean_ai(r.json()["choices"][0]["message"].get("content"))


def keywords(query):
    try:
        found = ai_ask("Give 1 to 3 plain English search keywords for this request. "
                       f"Reply with the keywords only, no punctuation: {query}")
        return found if 0 < len(found) <= 60 else query
    except Exception as exc:
        print("AI keywords:", exc)
        return query


def search_jobs(query):
    """Remote jobs from Remotive. Each result links back to Remotive."""
    import time

    import httpx

    if time.time() - NET_CACHE.get("time", 0) > 21600:
        r = httpx.get("https://remotive.com/api/remote-jobs", timeout=60, follow_redirects=True)
        r.raise_for_status()
        NET_CACHE.update(time=time.time(), jobs=r.json()["jobs"])
    words = keywords(query).lower().split()

    def score(j):
        blob = f"{j.get('title')} {j.get('category')} {' '.join(j.get('tags') or [])}".lower()
        return sum(w in blob for w in words)

    best = sorted((j for j in NET_CACHE["jobs"] if score(j)), key=score, reverse=True)[:8]
    return [(j.get("title"), f"{j.get('company_name')} | {j.get('candidate_required_location')} | via Remotive",
             j.get("url")) for j in best]


NEWS_FEEDS = [("TechCrunch", "https://techcrunch.com/category/artificial-intelligence/feed/"),
              ("BBC Technology", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
              ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml")]


def news_words(query):
    """Drop filler words and spell out AI, because very short words are rejected."""
    skip = {"current", "latest", "trending", "today", "news", "the", "and", "for", "about", "update", "updates"}
    words = ["artificial intelligence" if w == "ai" else w for w in query.lower().split()]
    return [w for w in words if len(w) > 2 and w not in skip]


def feed_news(words):
    """Backup source: publisher headlines, best matches first."""
    import xml.etree.ElementTree as ET

    import httpx

    if "artificial intelligence" in words:
        words = words + ["ai"]
    found = []
    for source, url in NEWS_FEEDS:
        try:
            r = httpx.get(url, timeout=20, follow_redirects=True, headers={"User-Agent": "Joxicode/1.0"})
            r.raise_for_status()
            for item in ET.fromstring(r.content).findall(".//item")[:30]:
                title = item.findtext("title") or ""
                blob = f" {title} {item.findtext('description') or ''} ".lower()
                score = sum(f" {w} " in blob for w in words) + (source == "TechCrunch" and "ai" in words)
                if score or not words:
                    date = (item.findtext("pubDate") or "")[:16]
                    found.append((score, title, f"{source} | {date}", item.findtext("link")))
        except Exception as exc:
            print("Feed:", source, exc)
    if not found and words:
        return feed_news([])  # nothing matched: show the latest headlines instead
    found.sort(key=lambda row: row[0], reverse=True)
    return [row[1:] for row in found[:8]]


def search_news(query):
    """GDELT first; publisher feeds if it is busy or finds nothing."""
    import httpx

    words = news_words(query)
    if words:
        try:
            r = httpx.get("https://api.gdeltproject.org/api/v2/doc/doc", timeout=20, params={
                "query": " ".join(f'"{w}"' if " " in w else w for w in words) + " sourcelang:english",
                "mode": "artlist", "format": "json", "maxrecords": 8, "sort": "datedesc", "timespan": "7d"})
            r.raise_for_status()
            found = [(a.get("title"), f"{a.get('domain')} | {a.get('seendate', '')[:8]}", a.get("url"))
                     for a in r.json().get("articles", [])]
            if found:
                return found
        except Exception as exc:
            print("GDELT:", exc)
    return feed_news(words)


def search_communities(query):
    """AI suggestions. Links are web searches, so no invented addresses are shown."""
    reply = ai_ask("List up to 8 real, well known online or worldwide communities for: "
                   f"{query}. Only JSON: [{{\"name\":\"\",\"about\":\"\",\"platform\":\"\"}}]")
    items = json.loads(reply[reply.index("["): reply.rindex("]") + 1])
    return [(c["name"], f"{c.get('platform', '')} | {c.get('about', '')}",
             "https://www.google.com/search?q=" + urllib.parse.quote(f"{c['name']} {c.get('platform', '')} join"))
            for c in items[:8]]


PROVIDERS = {  # links are built here, so the AI cannot invent addresses
    "youtube": "https://www.youtube.com/results?search_query=",
    "coursera": "https://www.coursera.org/search?query=",
    "edx": "https://www.edx.org/search?q=",
    "microsoft learn": "https://learn.microsoft.com/en-us/search/?terms=",
    "freecodecamp": "https://www.freecodecamp.org/news/search/?query=",
    "class central": "https://www.classcentral.com/search?q=",
}


def course_link(provider, title):
    base = PROVIDERS.get(str(provider).lower().strip())
    if base:
        return base + urllib.parse.quote(str(title))
    return "https://www.google.com/search?q=" + urllib.parse.quote(f"{title} {provider}")


def learning_plan(topic, level):
    reply = ai_ask(
        f"Make a learning plan for a {level} who wants to learn: {topic}. Only JSON with keys "
        '"roadmap" (5 to 7 objects: step, goal, practice), "courses" (up to 6 free courses: title, provider) '
        'and "certificates" (up to 4: title, provider, cost as Free, Paid or Check). '
        f"Providers must be from: {', '.join(PROVIDERS)}, or the official certifying body. No links.")
    return json.loads(reply[reply.index("{"): reply.rindex("}") + 1])


def wordmark(size=22):
    """Joxi in white, code in blue."""
    return ft.Text(size=size, weight=ft.FontWeight.BOLD, spans=[
        ft.TextSpan("Joxi", style=ft.TextStyle(color=WHITE)),
        ft.TextSpan("code", style=ft.TextStyle(color="#3B9BFF"))])


def money(value):
    try:
        return f"₦{float(value):,.2f}"
    except (TypeError, ValueError):
        return f"₦{value}"


def short(value):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return str(value)
    return f"₦{v / 1e6:,.2f}M" if abs(v) >= 1e6 else f"₦{v:,.0f}"


def parse_amount(text):
    try:
        return float((text or "").replace(",", "").strip())
    except ValueError:
        return None


def main(page: ft.Page):
    page.title, page.bgcolor, page.padding = NAME, BG, 0
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(color_scheme_seed=BLUE, use_material3=True)

    sb = None
    try:
        if env("SUPABASE_URL") and env("SUPABASE_ANON_KEY"):
            sb = create_client(env("SUPABASE_URL"), env("SUPABASE_ANON_KEY"))
    except Exception as exc:
        print("Supabase connection error:", exc)

    picker = ft.FilePicker()
    page.services.append(picker)
    screens = {}
    state = {"user": None, "profile": {}, "admin": False}
    # campaign code from a tracking link such as https://yourapp/?ref=5
    query = urllib.parse.urlparse(page.route or "").query
    state["ref"] = urllib.parse.parse_qs(query).get("ref", [""])[0][:40]

    # ---------- stay signed in and reopen the last screen ----------
    prefs = ft.SharedPreferences()  # kept in this browser
    KEEP = ROOT_SCREENS | {"show_course", "show_session", "show_certificate"}
    page.on_connect = lambda e: page.update()  # redraw when the browser reconnects

    async def remember(name, args):
        try:
            session = sb.auth.get_session()
            if not session or not state["user"]:
                return
            await prefs.set("joxi_refresh", session.refresh_token)
            if name in KEEP:
                await prefs.set("joxi_last", json.dumps([uid(), name, list(args)]))
        except Exception as exc:
            print("Could not remember screen:", exc)

    async def forget():
        try:
            await prefs.remove("joxi_refresh")
            await prefs.remove("joxi_last")
        except Exception as exc:
            print("Could not clear saved login:", exc)

    async def resume():
        """Sign back in and return to the last screen. False means show the login page."""
        try:
            token = await prefs.get("joxi_refresh")
            if not sb or not token:
                return False
            last = await prefs.get("joxi_last")
            result = await asyncio.to_thread(sb.auth.refresh_session, token)
            state["user"] = result.user
            load_profile(False)
            if not state["profile"]:
                return True
            if last:
                owner, name, args = json.loads(last)
                admin_screen = name.startswith("show_admin") or name in ("show_operations", "show_finance")
                if owner == uid() and name in KEEP and (state["admin"] or not admin_screen):
                    screens[name](*args)
                    return True
            go_home()
            return True
        except Exception as exc:
            print("Could not resume:", exc)
            return False

    # ---------- components ----------
    def toast(message, error=False):
        page.show_dialog(
            ft.SnackBar(
                ft.Text(message, color=WHITE),
                bgcolor=RED if error else GREEN,
            )
        )

    def text(value, size=14, color=NAVY, bold=False):
        return ft.Text(
            str(value),
            size=size,
            color=color,
            weight=ft.FontWeight.BOLD if bold else None,
        )

    def field(label, icon=None, password=False, lines=1):
        return ft.TextField(
            label=label,
            prefix_icon=icon,
            password=password,
            can_reveal_password=password,
            multiline=lines > 1,
            min_lines=lines,
            border_radius=14,
            filled=True,
            bgcolor=WHITE,
            border_color="#D8E1EC",
            focused_border_color=BLUE,
            focused_border_width=2,
        )

    def dropdown(label, values):
        return ft.Dropdown(
            label=label,
            border_radius=14,
            options=[ft.DropdownOption(key=v, text=v) for v in values],
        )

    def button(label, action, primary=True, icon=None):
        return ft.Button(
            content=text(label, color=WHITE if primary else NAVY, bold=True),
            icon=icon,
            on_click=lambda e: action(),
            style=ft.ButtonStyle(
                bgcolor=BLUE if primary else "#E8F0FC",
                icon_color=WHITE if primary else NAVY,
                shape=ft.RoundedRectangleBorder(radius=14),
                padding=ft.Padding.symmetric(horizontal=18, vertical=16),
                elevation=0,
            ),
        )

    def column(controls, **kw):
        return ft.Column(
            controls,
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            **kw,
        )

    def card(*controls):
        return ft.Container(
            column(list(controls), tight=True), padding=18, bgcolor=WHITE, border_radius=18,
            border=ft.Border.all(1, "#E3EAF4"),
            shadow=ft.BoxShadow(blur_radius=18, color="#12071427", offset=ft.Offset(0, 6)))

    def nav_card(icon, title, about, go):
        """A whole card that opens a section."""
        box = card(ft.Row(spacing=14, controls=[
            ft.Container(ft.Icon(icon, color=BLUE, size=26), width=50, height=50, border_radius=14,
                         bgcolor="#E8F0FC", alignment=ft.Alignment.CENTER),
            ft.Column(expand=True, spacing=2, controls=[text(title, 16, bold=True), text(about, 12, MUTED)]),
            ft.Icon(I.CHEVRON_RIGHT, color=MUTED)]))
        box.ink, box.on_click = True, lambda e: go()
        return box

    def copyright_line(color=MUTED):
        return ft.Container(
            padding=ft.Padding.only(top=8, bottom=16), alignment=ft.Alignment.CENTER,
            content=ft.Text(f"\u00a9 {datetime.now().year} Joxicode Technologies. All rights reserved.",
                            size=11, color=color, text_align=ft.TextAlign.CENTER))

    def header(title, subtitle=""):
        rows = [text(title, 22, bold=True)]
        if subtitle:
            rows.append(text(subtitle, 13, MUTED))
        return ft.Row(spacing=10, vertical_alignment=ft.CrossAxisAlignment.START, controls=[
            ft.Container(width=4, height=28, bgcolor=BLUE, border_radius=2),
            ft.Column(rows, spacing=3, expand=True)])

    def stat(icon, label, value):
        return ft.Container(col=6, content=card(
            ft.Container(ft.Icon(icon, color=WHITE, size=22), width=42, height=42, border_radius=12,
                         gradient=gradient(), alignment=ft.Alignment.CENTER),
            ft.Text(str(value), size=26, weight=ft.FontWeight.BOLD, color=NAVY, no_wrap=True),
            text(label, 12, MUTED)))

    def records(items, render, empty):
        return [render(x) for x in items] or [card(
            ft.Icon(I.INBOX_OUTLINED, color="#9AA9BF", size=36),
            ft.Text(empty, color=MUTED, size=13, text_align=ft.TextAlign.CENTER))]

    # ---------- data ----------
    def members():
        return [u for u in fetch("joxicode_profiles") if u.get("app_member")]

    def uid():
        return getattr(state["user"], "id", None)

    def fetch(table, mine=False, status=None):
        if not sb:
            return []
        try:
            query = sb.table(table).select("*")
            if mine:
                query = query.eq("user_id", uid())
            if status:
                query = query.eq("status", status)
            found = query.order("created_at", desc=True).limit(100).execute().data or []
            for row in found:  # older records still say "Offline class"
                for k in ("title", "purpose"):
                    if str(row.get(k) or "").startswith("Offline class:"):
                        row[k] = "Live class:" + row[k][14:]
            return found
        except Exception as exc:
            print(f"Fetch error ({table}):", exc)
            toast(f"Could not load {table}: {str(exc)[:90]}", True)
            return []

    def insert(table, payload, success, then=None):
        try:
            sb.table(table).insert(payload).execute()
        except Exception as exc:
            toast(f"Could not save: {exc}", True)
            return
        toast(success)
        if then:
            then()

    # ---------- screens and navigation ----------
    def reveal(control):
        control.opacity, control.offset = 0, ft.Offset(0, 0.04)
        control.animate_opacity = 350
        control.animate_offset = ft.Animation(350, ft.AnimationCurve.EASE_OUT)

        async def play():
            try:
                await asyncio.sleep(0.05)
                control.opacity, control.offset = 1, ft.Offset(0, 0)
                control.update()
            except Exception:
                pass  # the visitor left or reloaded; nothing to animate

        try:
            page.run_task(play)
        except Exception:
            pass

    def screen(control, bg=BG):
        page.controls.clear()
        page.navigation_bar = None
        page.bgcolor = bg
        page.add(control)

    def brand_screen(*controls):
        middle = ft.Column(list(controls), tight=True, spacing=16,
                           horizontal_alignment=ft.CrossAxisAlignment.CENTER)
        box = ft.Container(
            expand=True, gradient=gradient(),
            content=ft.SafeArea(expand=True, content=ft.Column(
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[ft.Container(middle, expand=True, alignment=ft.Alignment.CENTER),
                          copyright_line("#AFC8E8")])))
        screen(box, NAVY)
        reveal(middle)

    def nav(name, *args):
        target = screens.get(name)
        if target:
            target(*args)
        else:
            toast(f"Screen '{name}' is not available yet.", True)

    def go_back():
        hist = state.get("history", [])
        if len(hist) < 2:
            return
        hist.pop()
        name, args = hist[-1]
        state["back"] = True
        try:
            nav(name, *args)
        finally:
            state.pop("back", None)

    def shell(controls, tab=0):
        admin = state["admin"]
        if admin:
            tabs = [(I.DASHBOARD, "Dashboard", show_admin), (I.TUNE, "Operation", show_operations),
                    (I.HISTORY, "History", lambda: nav("show_admin_history")),
                    (I.ACCOUNT_BALANCE, "Finance", show_finance), (I.PERSON, "Account", show_account)]
        else:
            tabs = [(I.DASHBOARD, "Dashboard", show_home),
                    (I.SCHOOL, "Varsity", lambda: nav("show_varsity")),
                    (I.GROUPS, "Network", lambda: nav("show_network")),
                    (I.WORK, "Project", show_projects), (I.PERSON, "Account", show_account)]

        cached = state.get("badges")
        fresh = sys._getframe(1).f_code.co_name in ("show_notifications", "show_home", "show_admin")
        if not cached or fresh or cached[0] != uid() or datetime.now().timestamp() - cached[1] > 30:
            unread = 0 if admin else len(
                [n for n in fetch("joxicode_notifications", True) if not n.get("is_read")])
            cached = state["badges"] = (uid(), datetime.now().timestamp(), unread, len(reminders()))
        unread, due = cached[2], cached[3]

        def icon(glyph, tip, action, count=0):
            return ft.IconButton(
                icon=glyph,
                tooltip=tip,
                icon_color=WHITE,
                badge=str(count) if count else None,
                on_click=lambda e: action(),
            )

        p = state["profile"]
        top = ft.Container(
            gradient=gradient(),
            padding=14,
            border_radius=ft.BorderRadius.only(bottom_left=24, bottom_right=24),
            content=ft.Row(
                spacing=4,
                controls=[
                    logo_control(40),
                    ft.Column(
                        expand=True,
                        spacing=0,
                        controls=[
                            ft.Row(spacing=8, controls=[
                                wordmark(19),
                                *([ft.Container(ft.Text("Admin", size=10, color=NAVY, weight=ft.FontWeight.BOLD),
                                                bgcolor=CYAN, border_radius=8,
                                                padding=ft.Padding.symmetric(horizontal=8, vertical=2))]
                                  if admin else [])]),
                            ft.Text(f"Hi \U0001F44B, {p.get('username') or 'there'}",
                                    color="#AFC8E8", size=12, max_lines=1,
                                    overflow=ft.TextOverflow.ELLIPSIS),
                        ],
                    ),
                    icon(I.NOTIFICATIONS_OUTLINED, "Notifications", show_notifications, unread),
                    icon(I.ALARM, "Reminders", show_reminders, due),
                    icon(
                        I.SUPPORT_AGENT,
                        "Support",
                        show_admin_tickets if admin else show_support,
                    ),
                ],
            ),
        )

        caller = sys._getframe(1)
        name, hist = caller.f_code.co_name, state.setdefault("history", [])
        if name in screens:  # remember this screen so Back can reopen it exactly
            code = caller.f_code
            entry = (
                name,
                tuple(caller.f_locals[v] for v in code.co_varnames[: code.co_argcount]),
            )
            if state.pop("back", False):
                pass
            elif name in ROOT_SCREENS:
                hist[:] = [entry]
            elif not (hist and hist[-1] == entry):
                hist.append(entry)

        if state["user"]:
            code = caller.f_code
            page.run_task(remember, name,
                          [caller.f_locals.get(v) for v in code.co_varnames[: code.co_argcount]])

        places = {"show_home": 0, "show_admin": 0, "show_notifications": 0, "show_reminders": 0,
                  "show_admin_tickets": 1, "show_history": 2, "show_admin_payments": 2,
                  "show_payment": 2, "show_reward": 3, "show_admin_reward": 1,
                  "show_finance": 3, "show_feedback": 4, "show_history_section": 2, "show_purchases": 0, "show_finance_section": 3,
                  "show_admin_history": 2, "show_records": 2, "add_entry": 3,
                  "show_account": 4, "show_legal": 4, "show_support": 4}
        tab = places.get(name, 1)
        if not admin:  # user menu: Dashboard, Varsity, Network, Project, Account
            if name in ("show_network", "show_network_ai"):
                tab = 2
            elif name in ("show_projects", "show_project_ai", "show_accept", "show_quote"):
                tab = 3
            elif name in ("show_account", "show_legal", "show_feedback", "show_support"):
                tab = 4
            elif name in ("show_varsity", "show_course", "show_session", "show_certificate"):
                tab = 1
            else:
                tab = 0
            if name in ("show_varsity", "show_network", "show_projects"):
                controls = [*controls[:1], button("Refer and earn", lambda: nav("show_reward"), False,
                                                  I.CARD_GIFTCARD), *controls[1:]]

        if len(hist) > 1:
            controls = [ft.Row([ft.TextButton(
                content=ft.Row([ft.Icon(I.ARROW_BACK, color=BLUE, size=18),
                                text("Back", 14, BLUE, True)], tight=True),
                on_click=lambda e: go_back())])] + list(controls)

        body = ft.Container(
            column(controls, scroll=ft.ScrollMode.AUTO),
            expand=True,
            padding=16,
        )
        screen(ft.SafeArea(expand=True, content=ft.Column([top, body], spacing=0)))
        page.navigation_bar = ft.NavigationBar(
            selected_index=tab,
            bgcolor=WHITE,
            indicator_color="#D6E8FF",
            destinations=[
                ft.NavigationBarDestination(icon=g, label=n) for g, n, _ in tabs
            ],
            on_change=lambda e: tabs[e.control.selected_index][2](),
        )
        page.update()
        reveal(body)

    # ---------- authentication ----------
    def show_auth(signup=False):
        full = field("Full name", I.BADGE_OUTLINED)
        user = field("Username", I.PERSON_OUTLINE)
        email = field("Email address", I.MAIL_OUTLINE)
        password = field("Password", I.LOCK_OUTLINE, password=True)

        invite = field("Referral code (optional)", I.CARD_GIFTCARD)

        agree = ft.Checkbox()
        repeat = field("Confirm password", I.LOCK_OUTLINE, password=True)

        def read(name):
            page.show_dialog(ft.AlertDialog(
                title=ft.Text(name),
                content=ft.Column([ft.Text(LEGAL[name])], scroll=ft.ScrollMode.AUTO, tight=True),
                actions=[ft.TextButton("Close", on_click=lambda e: page.pop_dialog())]))

        def link(label, name):
            return ft.TextSpan(label, on_click=lambda e: read(name),
                               style=ft.TextStyle(color=BLUE, weight=ft.FontWeight.BOLD,
                                                  decoration=ft.TextDecoration.UNDERLINE))

        # the text takes the remaining width, so it wraps instead of being cut off
        consent = [ft.Row(
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[agree, ft.Text(expand=True, size=14, color=NAVY, spans=[
                ft.TextSpan("I agree to the "), link("Terms of Use", "Terms of Use"),
                ft.TextSpan(" and "), link("Privacy Policy", "Privacy Policy")])])]

        def submit():
            if not sb:
                return toast("Set SUPABASE_URL and SUPABASE_ANON_KEY.", True)
            needed = [email, password] + ([full, user] if signup else [])
            if not all(f.value for f in needed):
                return toast("Fill in all the fields.", True)
            if signup and len(password.value) < 8:
                return toast("Use at least 8 characters for your password.", True)
            if signup and repeat.value != password.value:
                return toast("The two passwords do not match.", True)
            if signup and not agree.value:
                return toast("Tick the box to accept the Terms and Privacy Policy.", True)
            creds = {"email": email.value.strip(), "password": password.value}
            try:
                if signup:
                    creds["options"] = {
                        "data": {
                            "username": user.value.strip(),
                            "full_name": full.value.strip(),
                            "ref": state["ref"],
                            "accepted_terms": datetime.now(timezone.utc).isoformat(),
                            "code": (invite.value or "").strip(),
                        }
                    }
                    result = sb.auth.sign_up(creds)
                    if not result.session:
                        show_auth()
                        return toast("Check your email to confirm, then sign in.")
                else:
                    result = sb.auth.sign_in_with_password(creds)
                state["user"] = result.user
                load_profile()
            except Exception as exc:
                toast(f"{'Signup' if signup else 'Login'} failed: {exc}", True)

        top = ft.Container(
            gradient=gradient(), padding=ft.Padding.symmetric(horizontal=20, vertical=26),
            border_radius=ft.BorderRadius.only(bottom_left=36, bottom_right=36),
            content=ft.Column(
                spacing=8, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[hero(190 if signup else 240), wordmark(30),
                          text("Learn. Build. Earn.", 14, CYAN)]))
        form = card(
            header(
                "Create your account" if signup else "Welcome back",
                "Join Joxicode" if signup else "Sign in to continue",
            ),
            *([full, user, invite] if signup else []),
            email,
            password,
            *([repeat, *consent] if signup else []),
            button("Create account" if signup else "Login", submit),
            *([] if signup else [ft.TextButton("Forgot password? Contact us on WhatsApp", url=wa(
                "Hello Joxicode, I forgot my password. My account email is: "))]),
            ft.TextButton(
                "I already have an account" if signup else "Create an account",
                on_click=lambda e: show_auth(not signup),
            ),
        )
        page_body = column(
            [top, ft.Container(form, padding=16), copyright_line()],
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )
        screen(ft.SafeArea(expand=True, content=page_body))
        reveal(page_body)

    def show_forgot():
        email = field("Email address", I.MAIL_OUTLINE)
        code = field("Code from your email", I.PIN)
        password = field("New password (8 or more characters)", I.LOCK_OUTLINE, password=True)

        def send():
            if not sb or not (email.value or "").strip():
                return toast("Type your email address.", True)
            try:
                sb.auth.reset_password_for_email(email.value.strip())
            except Exception as exc:
                return toast(f"Could not send: {exc}", True)
            toast("If that email has an account, a code is on its way.")

        def reset():
            if not sb or not email.value or not code.value or len(password.value or "") < 8:
                return toast("Enter your email, the code and a new password.", True)
            try:
                sb.auth.verify_otp({"email": email.value.strip(), "token": code.value.strip(),
                                    "type": "recovery"})
                sb.auth.update_user({"password": password.value})
                sb.auth.sign_out()
            except Exception as exc:
                return toast(f"Could not reset: {exc}", True)
            show_auth()
            toast("Password changed. Sign in with the new one.")

        screen(ft.SafeArea(expand=True, content=ft.Container(column([
            card(header("Reset password", "Get a code by email, then choose a new password."),
                 email, button("Send code", send), code, password,
                 button("Change password", reset),
                 ft.TextButton("Back to login", on_click=lambda e: show_auth()))],
            scroll=ft.ScrollMode.AUTO), padding=16, expand=True)))

    def load_profile(home=True):
        user = state["user"]
        try:
            result = (
                sb.table("joxicode_profiles")
                .select("*")
                .eq("id", user.id)
                .maybe_single()
                .execute()
            )
            data = result.data if result else None
            if not data:
                meta = user.user_metadata or {}
                data = {
                    "id": user.id,
                    "role": "user",
                    "username": meta.get("username") or user.email.split("@")[0],
                    "full_name": meta.get("full_name", ""),
                }
                sb.table("joxicode_profiles").upsert(data).execute()
            if not data.get("app_member"):
                try:
                    sb.table("joxicode_profiles").update({"app_member": True}).eq(
                        "id", user.id
                    ).execute()
                except Exception as exc:
                    print("Member mark error:", exc)
            if not data.get("is_active", True):
                logout()
                return toast(
                    "This account is disabled. Contact Joxicode support.", True
                )
            state.update(profile=data, admin=data.get("role") == "admin")
            try:
                sb.rpc("joxicode_seen").execute()
            except Exception as exc:
                print("Last login:", exc)
            code = (user.user_metadata or {}).get("code")
            if code:
                try:
                    sb.rpc("joxicode_use_code", {"p_code": code}).execute()
                except Exception as exc:
                    print("Referral code:", exc)
            if home:
                go_home()
        except Exception as exc:
            show_auth()
            toast(f"Could not load profile: {exc}", True)

    def logout():
        try:
            sb.auth.sign_out()
        except Exception as exc:
            print("Logout error:", exc)
        page.run_task(forget)
        state.update(user=None, profile={}, admin=False)
        show_auth()

    def go_home():
        show_admin() if state["admin"] else show_home()

    # ---------- client ----------
    def stamp_pdf(data, owner):
        """Put the buyer's name on every page, faintly across it and in the footer."""
        from io import BytesIO
        from pypdf import PdfReader, PdfWriter
        from reportlab.pdfgen import canvas

        owner = owner.encode("latin-1", "replace").decode("latin-1")
        writer = PdfWriter()
        for page_ in PdfReader(BytesIO(data)).pages:
            w, h = float(page_.mediabox.width), float(page_.mediabox.height)
            buf = BytesIO()
            c = canvas.Canvas(buf, pagesize=(w, h))
            c.saveState()
            c.setFillColorRGB(0.45, 0.45, 0.45)
            c.setFillAlpha(0.16)
            c.setFont("Helvetica-Bold", max(14, w / 22))
            c.translate(w / 2, h / 2)
            c.rotate(45)
            c.drawCentredString(0, 0, owner)
            c.restoreState()
            c.setFillAlpha(0.65)
            c.setFont("Helvetica", 8)
            c.drawCentredString(w / 2, 14, f"Licensed to {owner}. Sharing is not allowed.")
            c.save()
            buf.seek(0)
            page_.merge_page(PdfReader(buf).pages[0])
            writer.add_page(page_)
        out = BytesIO()
        writer.write(out)
        return out.getvalue()

    async def prepare_pdf(x):
        try:
            store = sb.storage.from_("joxicode-files")
            data = await asyncio.to_thread(store.download, x["file_url"])
            p = state["profile"]
            owner = (
                f"{p.get('full_name') or p.get('username')} "
                f"({getattr(state['user'], 'email', '')})"
            )
            stamped = await asyncio.to_thread(stamp_pdf, data, owner)
            path = f"stamped/{uid()}/{x['id']}.pdf"
            await asyncio.to_thread(
                store.upload,
                path,
                stamped,
                {"content-type": "application/pdf", "upsert": "true"},
            )
            made = store.create_signed_url(path, 3600, {"download": True})
            state.setdefault("pdf_links", {})[x["id"]] = (
                made.get("signedURL") or made.get("signedUrl")
            )
        except Exception as exc:
            return toast(f"Could not prepare the PDF: {str(exc)[:100]}", True)
        show_catalog("joxicode_ebooks")

    def pdf_link(file):
        """A private PDF becomes a download link that works for one hour."""
        if not file or file.startswith("http"):
            return file
        try:
            made = sb.storage.from_("joxicode-files").create_signed_url(
                file, 3600, {"download": True}
            )
            return made.get("signedURL") or made.get("signedUrl")
        except Exception as exc:
            print("PDF link error:", exc)
            return None

    def item_card(x, table=None):
        lesson, title, price = (
            table == "joxicode_lessons",
            x.get("title"),
            x.get("price") or 0,
        )
        paid = state.get("paid", set())
        access = price == 0 or title in paid
        rows = (
            [
                ft.Image(
                    src=x["cover_url"],
                    height=160,
                    fit=ft.BoxFit.COVER,
                    border_radius=12,
                )
            ]
            if x.get("cover_url")
            else []
        )
        rows += [
            text(title, 17, bold=True),
            text(x.get("description", ""), 13, MUTED),
            text("Free demo" if price == 0 else money(price), 16, BLUE, True),
        ]
        kind = table[9:-1] if table else ""
        if lesson:
            rows.append(
                button("Open lesson", lambda: show_lesson(x))
                if access
                else button(
                    f"Learn online {money(price)}",
                    lambda: purchase(kind, title, price, str(x["id"])),
                )
            )
            off, off_title = x.get("offline_price"), f"Live class: {title}"
            if off:
                rows.append(
                    ft.Column(
                        [
                            text("Live class confirmed", 13, GREEN, True),
                            text(
                                x.get("live_details") or "Schedule coming soon.",
                                13,
                                MUTED,
                            ),
                        ],
                        spacing=4,
                    )
                    if off_title in paid
                    else button(
                        f"Join live classes {money(off)}",
                        lambda: purchase("offline", off_title, off, str(x["id"])),
                        False,
                    )
                )
        elif table:
            if access:
                file, ready = x.get("file_url"), state.get("pdf_links", {}).get(x["id"])
                if ready:
                    rows.append(link_button("Download your copy", ready, I.DOWNLOAD))
                elif file and file.startswith("http"):
                    rows.append(link_button("Download PDF", file, I.DOWNLOAD))
                elif file:
                    rows += [
                        button(
                            "Prepare my PDF",
                            lambda: (
                                toast("Preparing your copy, please wait..."),
                                page.run_task(prepare_pdf, x),
                            ),
                            icon=I.DOWNLOAD,
                        ),
                        text(
                            "Your copy is stamped with your name and email. Sharing it is not allowed.",
                            11,
                            MUTED,
                        ),
                    ]
                else:
                    rows.append(
                        text("Your PDF is being prepared. Check back soon.", 13, MUTED)
                    )
            else:
                rows.append(
                    button(
                        f"Choose and pay {money(price)}",
                        lambda: purchase(kind, title, price, str(x["id"])),
                    )
                )
        return card(*rows)

    def request_card(x):
        return card(
            text(x.get("project_type"), bold=True),
            text(clean_ai(x.get("details")), 13, MUTED),
            text(f"Status: {x.get('status')}", 13, BLUE),
        )

    def section(title, subtitle=""):
        return ft.Container(padding=ft.Padding.only(top=10), content=ft.Column(
            [text(title, 19, bold=True), *([text(subtitle, 12, MUTED)] if subtitle else [])], spacing=2))

    def tile(icon, label, go, col=4):
        return ft.Container(
            col=col, height=96, padding=8, bgcolor=WHITE, border_radius=18, ink=True,
            border=ft.Border.all(1, "#E6ECF3"), on_click=lambda e: go(),
            content=ft.Column(
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=8,
                controls=[ft.Icon(icon, color=BLUE, size=30), text(label, 13, bold=True)]))

    def figure(label, value, color):
        return ft.Container(card(text(value, 19, color, True), text(label, 12, MUTED)), col=6)

    def purchase_card(o):
        done, kind = o["status"] == "paid", o["kind"]
        if not done:
            label, go = "View status", lambda: nav("show_history")
        elif kind in ("lesson", "offline") and o.get("item_id"):
            label, go = "Open course", lambda: show_learn(o["item_id"], o["title"])
        elif kind == "varsity":
            label, go = "Open Varsity", lambda: nav("show_varsity")
        elif kind == "network":
            label, go = "Open Network", lambda: nav("show_network")
        elif kind == "project":
            label, go = "Open project", show_projects
        else:
            label, go = "View details", lambda: nav("show_history")
        return card(
            ft.Row([ft.Icon(I.CHECK_CIRCLE if done else I.SCHEDULE, color=GREEN if done else "#B7791F"),
                    ft.Text(o["title"], expand=True, color=NAVY, weight=ft.FontWeight.BOLD)]),
            text("Access confirmed" if done else "Awaiting verification", 12, GREEN if done else MUTED),
            button(label, go, False))

    def show_purchases():
        mine = [o for o in fetch("joxicode_orders", True) if o["status"] != "unpaid" and o["kind"] != "ebook"]
        shell([header("Learning and purchases", f"{len(mine)} items"),
               *records(mine, purchase_card, "Nothing yet. Start with Varsity.")])

    def show_home():
        mine = [o for o in fetch("joxicode_orders", True) if o["status"] != "unpaid" and o["kind"] != "ebook"]
        active = sum(o["status"] == "paid" for o in mine)
        earned = rows("joxicode_rewards", referrer=uid())
        invited = rows("joxicode_referrals", referrer=uid())
        due = sum(float(r["amount"]) for r in earned if r["status"] == "due")
        paid = sum(float(r["amount"]) for r in earned if r["status"] == "paid")
        code, base = uid()[:8], env("APP_URL")
        invite = f"Join me on Joxicode: {base}/?ref={code}" if base else f"Join Joxicode and use my code {code}"

        pending = reminder_cards()[:3]
        shell([
            section("Quick actions"),
            ft.ResponsiveRow(spacing=10, run_spacing=10, controls=[
                tile(I.SCHOOL, "Varsity", lambda: nav("show_varsity")),
                tile(I.GROUPS, "Network", lambda: nav("show_network")),
                tile(I.WORK, "Project", show_projects)]),
            *promo_cards(),
            *([section("Needs your attention"), *pending] if pending else []),
            section("History", f"{active} active | {len(mine) - active} awaiting"),
            *records(mine[:3], purchase_card, "Nothing yet. Start with the Varsity."),
            button("View all history", lambda: nav("show_history"), False, I.HISTORY),
            section("Your rewards", "Earn cash when people you invite pay for a service."),
            ft.ResponsiveRow(spacing=10, run_spacing=10, controls=[
                figure("Waiting to be paid", money(due), BLUE),
                figure("Paid to you", money(paid), GREEN)]),
            button("Refer and earn", lambda: nav("show_reward"), icon=I.CARD_GIFTCARD),
        ])

    def show_catalog(table):
        lessons = table == "joxicode_lessons"
        state["paid"] = {o["title"] for o in fetch("joxicode_orders", True, "paid")}
        shell(
            [
                header(
                    "Lessons" if lessons else "Ebooks",
                    "Learn online or join a live class."
                    if lessons
                    else "Read on your phone.",
                ),
                *records(
                    fetch(table), lambda x: item_card(x, table), "Nothing published yet."
                ),
            ],
            1 if lessons else 2,
        )

    def purchase(kind, title, price, item_id=None):
        try:
            mine = [o for o in fetch("joxicode_orders", True) if o["title"] == title]
            if mine and mine[0]["status"] != "unpaid":
                return toast("You already paid for this or it is awaiting verification.")
            order = (
                mine[0]
                if mine
                else sb.table("joxicode_orders")
                .insert(
                    {
                        "user_id": uid(),
                        "kind": kind,
                        "title": title,
                        "price": price,
                        "item_id": item_id,
                    }
                )
                .execute()
                .data[0]
            )
        except Exception as exc:
            return toast(f"Could not start: {exc}", True)
        show_payment(order)

    def show_payment(order):
        amount = field("Amount transferred (₦)", I.PAYMENTS)
        amount.value = str(order.get("price") or "")
        ref = field("Transfer reference / narration", I.TAG)

        def submit():
            value = parse_amount(amount.value)
            if not ref.value or not value or value <= 0:
                return toast("Enter a valid amount and reference.", True)
            try:
                sb.table("joxicode_payment_submissions").insert(
                    {
                        "user_id": uid(),
                        "amount": value,
                        "purpose": order["title"],
                        "reference": ref.value.strip(),
                        "status": "pending",
                        "order_id": order["id"],
                    }
                ).execute()
                sb.table("joxicode_orders").update({"status": "submitted"}).eq(
                    "id", order["id"]
                ).execute()
            except Exception as exc:
                return toast(f"Could not submit: {exc}", True)
            show_home()
            toast("Payment sent for verification.")

        shell(
            [
                header(
                    "Pay for " + order["title"],
                    "Transfer first, then send the details.",
                ),
                card(
                    text(env("PAYMENT_BANK_NAME", "Your Bank"), bold=True),
                    text(env("PAYMENT_ACCOUNT_NAME", NAME)),
                    ft.Text(
                        env("PAYMENT_ACCOUNT_NUMBER", "Account number not set"),
                        size=24,
                        color=BLUE,
                        selectable=True,
                    ),
                    text("Never share your PIN, password or OTP.", 12, RED),
                ),
                card(amount, ref, button("I have paid", submit)),
            ]
        )

    def show_quote(preset=None, brief=""):
        kind = dropdown(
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
        budget, timeline = field("Budget (optional)"), field("Timeline (optional)")
        details = field("Describe your project", lines=4)
        kind.value, details.value = preset, brief

        def submit():
            if not kind.value or not details.value:
                return toast("Choose a type and describe your project.", True)
            insert(
                "joxicode_project_requests",
                {
                    "user_id": uid(),
                    "project_type": kind.value,
                    "budget": budget.value,
                    "timeline": timeline.value,
                    "details": details.value,
                    "status": "submitted",
                },
                "Project request submitted.",
                show_home,
            )

        shell(
            [
                header("Request a project"),
                card(kind, budget, timeline, details, button("Submit request", submit)),
            ],
            3,
        )

    def show_support():
        message = field("How can we help?", lines=3)

        def send():
            if not message.value:
                return toast("Type your message.", True)
            insert(
                "joxicode_support_tickets",
                {
                    "user_id": uid(),
                    "subject": "Support",
                    "message": message.value,
                    "status": "open",
                },
                "Message sent.",
                lambda: (notify_admins("New support message", message.value[:150]), show_support()),
            )

        shell(
            [
                header("Support"),
                card(message, button("Send", send, icon=I.SEND)),
                *[
                    card(
                        text(t.get("message")),
                        text(t.get("reply") or "Awaiting reply", 13, BLUE),
                    )
                    for t in fetch("joxicode_support_tickets", True)
                ],
            ]
        )

    def show_account():
        p, admin = state["profile"], state["admin"]
        full, user = field("Full name"), field("Username")
        full.value, user.value = p.get("full_name"), p.get("username")
        password = field("New password", password=True)

        def save():
            data = {"full_name": full.value.strip(), "username": user.value.strip()}
            try:
                if password.value:
                    sb.auth.update_user({"password": password.value})
                sb.table("joxicode_profiles").update(data).eq("id", uid()).execute()
            except Exception as exc:
                return toast(f"Could not save: {exc}", True)
            p.update(data)
            show_account()
            toast("Account updated.")

        history = (
            []
            if admin
            else [
                header("Payment history"),
                *records(
                    fetch("joxicode_payment_submissions", True),
                    lambda x: card(
                        text(money(x.get("amount")), bold=True),
                        text(f"{x.get('purpose')}: {x.get('status')}", 13, MUTED),
                    ),
                    "No payments yet.",
                ),
            ]
        )
        shell(
            [
                header("Account", getattr(state["user"], "email", "")),
                card(full, user, password, button("Save changes", save)),
                *([] if admin else [
                    header("More"),
                    button("Help and support", show_support, False, I.HELP),
                    button("Send app feedback", show_feedback, False, I.FEEDBACK),
                    link_button("Share the app", "https://wa.me/?text=" + urllib.parse.quote(
                        f"Join me on Joxicode {env('APP_URL')}"), I.SHARE)]),
                header("Legal and information"),
                *[button(name, lambda name=name: show_legal(name), False, I.DESCRIPTION) for name in LEGAL],
                button("Logout", logout, False, I.LOGOUT),
            ],
            4,
        )

    # ---------- shared ----------
    def show_notifications():
        items = fetch("joxicode_notifications", True)
        if any(not n.get("is_read") for n in items):
            try:
                sb.table("joxicode_notifications").update({"is_read": True}).eq(
                    "user_id", uid()
                ).execute()
            except Exception as exc:
                print("Mark read error:", exc)
        shell(
            [
                header("Notifications"),
                *records(
                    items,
                    lambda n: card(
                        text(n.get("title"), bold=True),
                        text(n.get("message"), 13, MUTED),
                        text(str(n.get("created_at"))[:10], 11, MUTED),
                    ),
                    "No notifications yet.",
                ),
            ]
        )

    def show_reminders():
        shell(
            [
                header("Reminders"),
                *(
                    reminder_cards()
                    or [card(text("Nothing is waiting for you.", color=MUTED))]
                ),
            ]
        )

    # ---------- admin ----------
    def show_admin():
        tables = [
            (I.PEOPLE, "Users", "profiles"),
            (I.PAYMENTS, "Payment", "payment_submissions"),
            (I.WORK, "Projects", "project_requests"),
            (I.FORUM, "Messages", "support_tickets"),
        ]
        shell(
            [
                header("Control centre", "What needs your attention."),
                ft.ResponsiveRow(
                    [
                        stat(
                            g,
                            n,
                            len(
                                members()
                                if t == "profiles"
                                else fetch("joxicode_" + t)
                            ),
                        )
                        for g, n, t in tables
                    ]
                ),
                *reminder_cards(),
            ]
        )

    def publish(table, label):
        lesson = table == "joxicode_lessons"
        title, price = field(f"{label} title"), field("Price (₦)")
        category, description = (
            field("Category / level (optional)"),
            field("Description", lines=3),
        )
        offline, outline = (
            field("Live class price (₦, optional)"),
            field("Lesson sessions, one per line", lines=5),
        )
        media, media_row = media_field(
            "Cover image link", ["png", "jpg", "jpeg", "webp"]
        )
        live = field(
            "Live class details for live class students (days, time, venue or meeting link)",
            lines=3,
        )
        attach, attach_row = media_field(
            "Ebook PDF (kept private)", ["pdf"], private=True
        )

        def save():
            value, off = parse_amount(price.value), parse_amount(offline.value)
            if not title.value or not description.value or value is None or value < 0:
                return toast("Enter a title, valid price and description.", True)
            data = {
                "title": title.value.strip(),
                "price": value,
                "category": (category.value or "").strip(),
                "description": description.value.strip(),
                "created_by": uid(),
                "is_published": True,
            }
            if lesson:
                data.update(
                    level=data["category"] or "All levels",
                    offline_price=off,
                    content=outline.value,
                    cover_url=media.value or None,
                    live_details=live.value or None,
                )
            else:
                data.update(
                    cover_url=media.value or None, file_url=attach.value or None
                )
            insert(
                table,
                data,
                f"{label} added.",
                lambda: notify([], f"New {label.lower()}", data["title"]),
            )

        extra = (
            [offline, live, outline, media_row]
            if lesson
            else [media_row, attach_row]
        )
        shell(
            [
                header(f"Add {label.lower()}"),
                card(
                    title,
                    price,
                    category,
                    description,
                    *extra,
                    button("Publish", save),
                ),
            ],
            3,
        )

    def broadcast(to=None):
        title, message = field("Title"), field("Message", lines=3)
        who = dropdown("Send to", ["All users"])
        who.options += [
            ft.DropdownOption(key=u["id"], text=u.get("username"))
            for u in members()
            if u.get("role") != "admin"
        ]
        who.value = to or "All users"

        def send():
            if not title.value or not message.value:
                return toast("Enter a title and message.", True)
            notify(
                [] if who.value == "All users" else [who.value],
                title.value,
                message.value,
            )
            show_operations()

        shell(
            [
                header("Notice or reminder"),
                card(who, title, message, button("Send", send)),
            ],
            3,
        )

    def verify(item):
        try:
            done = (
                sb.table("joxicode_payment_submissions")
                .update(
                    {
                        "status": "verified",
                        "reviewed_by": uid(),
                        "reviewed_at": datetime.now(timezone.utc).isoformat(),
                    }
                )
                .eq("id", item["id"])
                .eq("status", "pending")
                .execute()
            )
        except Exception as exc:
            return toast(f"Could not verify: {exc}", True)
        if not done.data:
            return toast("Payment was not changed. Refresh and check it.", True)
        if item.get("order_id"):
            try:
                sb.table("joxicode_orders").update({"status": "paid"}).eq(
                    "id", item["order_id"]
                ).execute()
            except Exception as exc:
                toast(f"Order not updated: {exc}", True)
        try:
            order = rows("joxicode_orders", id=item.get("order_id")) if item.get("order_id") else []
            title = order[0]["title"] if order else ""
            if title.startswith("Project deposit #"):
                for x in rows("joxicode_project_requests", user_id=item["user_id"]):
                    if str(x["id"])[:8] == title.split("#")[1] and x["status"] == "accepted":
                        sb.table("joxicode_project_requests").update(
                            {"status": "in_progress"}).eq("id", x["id"]).execute()
                        notify([item["user_id"]], "Project activated", "Deposit received. Work has started.")
        except Exception as exc:
            toast(f"Project not activated: {str(exc)[:90]}", True)
        show_admin_payments()
        insert(
            "joxicode_notifications",
            {
                "user_id": item["user_id"],
                "title": "Payment verified",
                "message": f"Your payment of {money(item.get('amount'))} has been verified.",
            },
            "Payment verified.",
        )

    def show_admin_payments():
        def render(x):
            pending = x.get("status") == "pending"
            return card(
                text(money(x.get("amount")), 18, bold=True),
                text(f"{x.get('purpose')}, reference {x.get('reference')}", 13, MUTED),
                button("Mark verified", lambda: verify(x))
                if pending
                else text(x.get("status"), color=GREEN),
            )

        shell(
            [
                header("Payment", "Check your bank before verifying."),
                *records(
                    fetch("joxicode_payment_submissions"), render, "No payments yet."
                ),
            ],
            1,
        )

    def show_admin_projects():
        state["senders"] = sender_directory()
        shell(
            [
                header("Project requests", "Quote, track and hand over."),
                *records(
                    fetch("joxicode_project_requests"),
                    lambda x: project_card(x, True),
                    "No requests yet.",
                ),
            ],
            3,
        )

    def show_admin_tickets():
        def render(t):
            reply = field("Write a reply", lines=2)
            sent = text("", 13, BLUE)
            sent.value = f"Sent:\n{t['reply']}" if t.get("reply") else "Not answered yet."

            def send():
                new = (reply.value or "").strip()
                if not new:
                    return toast("Type a reply first.", True)
                thread = f"{t['reply']}\n{new}" if t.get("reply") else new
                try:
                    done = sb.table("joxicode_support_tickets").update(
                        {"reply": thread}).eq("id", t["id"]).execute()
                except Exception as exc:
                    return toast(f"Could not reply: {exc}", True)
                if not done.data:
                    return toast("Reply was not saved. Check your database rules.", True)
                t["reply"] = thread
                sent.value, reply.value = f"Sent:\n{thread}", ""
                page.update()
                notify([t["user_id"]], "Support reply", new)
                toast("Reply sent.")

            return card(text(t.get("message"), bold=True), sent, reply,
                        button("Send reply", send, icon=I.SEND))

        tickets = fetch("joxicode_support_tickets")
        seen = {t["id"] for t in tickets}
        inbox = column(records(tickets, render, "No messages yet."))
        shell([header("Support inbox", "New messages appear here automatically."), inbox], 1)
        here = page.navigation_bar

        async def listen():
            while page.navigation_bar is here:  # stops when the admin leaves
                await asyncio.sleep(5)
                try:
                    fresh = [t for t in await asyncio.to_thread(latest_tickets) if t["id"] not in seen]
                    if fresh and page.navigation_bar is here:
                        if not seen:
                            inbox.controls.clear()
                        seen.update(t["id"] for t in fresh)
                        inbox.controls[:0] = [render(t) for t in fresh]  # typed replies are kept
                        inbox.update()
                        toast("New message received.")
                except Exception as exc:
                    print("Inbox:", exc)

        page.run_task(listen)

    def day(value):
        return str(value)[:16].replace("T", " ") if value else "Never"

    def confirm(label, action):
        """A button that must be tapped twice."""
        armed = []
        btn = ft.Button(content=text(label, bold=True))

        def click(e):
            if armed:
                return action()
            armed.append(True)
            btn.content = text("Tap again to confirm", color=RED, bold=True)
            btn.update()

        btn.on_click = click
        return btn

    def load_users():
        try:
            return sb.rpc("joxicode_admin_users").execute().data or []
        except Exception as exc:
            toast(f"Could not load users: {str(exc)[:90]}", True)
            return []

    def show_admin_users():
        everyone = load_users()
        search = field("Search name, username or email", I.SEARCH)
        show = dropdown("Show", ["All", "Active", "Disabled", "Admins"])
        show.value = "All"
        found = column([])

        def draw(update=True):
            q = (search.value or "").lower()
            keep = {"All": lambda u: True, "Active": lambda u: u["is_active"],
                    "Disabled": lambda u: not u["is_active"],
                    "Admins": lambda u: u["role"] == "admin"}[show.value or "All"]
            match = [u for u in everyone if keep(u) and
                     q in f"{u['full_name']} {u['username']} {u['email']}".lower()]
            found.controls = records(match[:50], lambda u: card(
                text(u["full_name"] or u["username"], 17, bold=True),
                text(f"@{u['username']} | {u['email']}", 13, MUTED),
                text(f"{u['role']} | {'Active' if u['is_active'] else 'Disabled'}", 13,
                     GREEN if u["is_active"] else RED, True),
                text(f"Signed up: {day(u['joined'])}", 12, MUTED),
                text(f"Last login: {day(u['last_login'])}", 12, MUTED),
                button("Manage", lambda u=u: show_user(u), False, I.MANAGE_ACCOUNTS)), "No users found.")
            if update:
                found.update()

        search.on_change = lambda e: draw()
        show.on_select = lambda e: draw()
        draw(False)
        active = sum(u["is_active"] for u in everyone)
        shell([header("Users", f"{len(everyone)} members, {active} active"), search, show, found], 1)

    def show_user(u):
        full, username = field("Full name"), field("Username")
        full.value, username.value = u["full_name"], u["username"]
        message = field("Message to this user", lines=2)

        def change(**data):
            new = {**u, **data}
            try:
                sb.rpc("joxicode_admin_update", {
                    "p_id": u["id"], "p_full": new["full_name"], "p_username": new["username"],
                    "p_role": new["role"], "p_active": new["is_active"]}).execute()
            except Exception as exc:
                return toast(f"Could not update: {str(exc)[:100]}", True)
            u.update(data)
            show_user(u)
            toast("User updated.")

        def send():
            body = (message.value or "").strip()
            if not body:
                return toast("Type a message.", True)
            notify([u["id"]], "Message from Joxicode", body)
            message.value = ""
            message.update()

        orders = rows("joxicode_orders", user_id=u["id"])
        payments = rows("joxicode_payment_submissions", user_id=u["id"])
        projects = rows("joxicode_project_requests", user_id=u["id"])
        invited = rows("joxicode_referrals", referrer=u["id"])
        total = sum(float(x.get("amount") or 0) for x in payments if x["status"] == "verified")
        def reset_password():
            import secrets
            temp = secrets.token_urlsafe(8)
            try:
                sb.rpc("joxicode_admin_set_password", {"p_id": u["id"], "p_password": temp}).execute()
            except Exception as exc:
                return toast(f"Could not reset: {str(exc)[:120]}", True)
            note = (f"Your Joxicode temporary password is: {temp}\n"
                    "Sign in, then change it under Profile.")
            page.show_dialog(ft.AlertDialog(
                title=ft.Text("Temporary password"),
                content=ft.Text(f"{temp}\n\nShown only once. Send it to {u['email']}'s owner only.",
                                selectable=True),
                actions=[ft.TextButton("Send on WhatsApp",
                                       url="https://wa.me/?text=" + urllib.parse.quote(note)),
                         ft.TextButton("Close", on_click=lambda e: page.pop_dialog())]))

        def delete():
            try:
                sb.rpc("joxicode_admin_delete", {"p_id": u["id"]}).execute()
            except Exception as exc:
                return toast(f"Could not delete: {str(exc)[:120]}", True)
            del state["history"][-2:]
            show_admin_users()
            toast("Account deleted.")

        access = [] if u["id"] == uid() else [card(
            text("Account control", 17, bold=True),
            confirm("Disable account" if u["is_active"] else "Enable account",
                    lambda: change(is_active=not u["is_active"])),
            confirm("Remove admin" if u["role"] == "admin" else "Make admin",
                    lambda: change(role="user" if u["role"] == "admin" else "admin")),
            confirm("Set temporary password", reset_password),
            text("Deleting removes the account, purchases and payment history. It cannot be undone.", 12, RED),
            confirm("Delete account", delete))]

        shell([header(u["full_name"] or u["username"], u["email"]),
               card(text(f"Status: {'Active' if u['is_active'] else 'Disabled'} | Role: {u['role']}", bold=True),
                    text(f"Signed up: {day(u['joined'])}"), text(f"Last login: {day(u['last_login'])}"),
                    text(f"Verified payments: {money(total)}"),
                    text(f"Orders {len(orders)} | Projects {len(projects)} | Referrals {len(invited)}")),
               card(text("Details", 17, bold=True), full, username, button("Save details", lambda: change(
                   full_name=(full.value or "").strip(), username=(username.value or "").strip()))),
               card(message, button("Send message", send, icon=I.SEND)),
               *access,
               header("Recent orders"),
               *records(orders[:10], lambda o: card(text(o["title"], bold=True),
                        text(f"{money(o.get('price'))} | {o['status']} | {day(o.get('created_at'))}", 12, MUTED)),
                        "No orders.")], 1)

    def reminders():
        """(text, button label, action) for everything left halfway."""
        if state["admin"]:
            checks = [
                (
                    "joxicode_payment_submissions",
                    "pending",
                    "payment(s) to verify",
                    show_admin_payments,
                ),
                (
                    "joxicode_project_requests",
                    "submitted",
                    "project(s) to review",
                    show_admin_projects,
                ),
            ]
            out = [
                (f"{n} {label}", "Open", go)
                for t, st, label, go in checks
                if (n := len(fetch(t, status=st)))
            ]
            n = len([t for t in fetch("joxicode_support_tickets") if not t.get("reply")])
            return out + (
                [(f"{n} unanswered message(s)", "Open", show_admin_tickets)]
                if n
                else []
            )
        learning = [
            (
                f"Continue learning {r['title']}.",
                "Resume",
                lambda r=r: show_learn(r["item_id"], r["title"]),
            )
            for r in fetch("joxicode_progress", True)
            if not r["finished"]
        ]
        return learning + [
            (
                f"You chose {o['title']} but haven't paid yet.",
                "Continue",
                lambda o=o: show_payment(o),
            )
            for o in fetch("joxicode_orders", True, "unpaid") if o["kind"] != "ebook"
        ]

    def reminder_cards():
        return [
            card(text(msg, bold=True), button(label, go))
            for msg, label, go in reminders()
        ]

    def show_projects():
        def render(x):
            return project_card(x)

        shell(
            [
                header("Project"),
                button("Plan a project with AI", show_project_ai, icon=I.AUTO_AWESOME),
                *records(
                    fetch("joxicode_project_requests", True),
                    render,
                    "No projects yet.",
                ),
                header("Example projects", "Tap one to start a request."),
                *[
                    card(
                        text(n, bold=True),
                        text(d, 13, MUTED),
                        button(
                            "Use this example",
                            lambda d=d: show_project_ai(d),
                            False,
                        ),
                    )
                    for n, k, d in [
                        (
                            "Online store",
                            "Website / ecommerce",
                            "A store with product pages, orders and bank transfer.",
                        ),
                        (
                            "School portal",
                            "Web application",
                            "Student records, results and fee tracking.",
                        ),
                        (
                            "Delivery app",
                            "Mobile application",
                            "Customers book, riders accept, admin tracks.",
                        ),
                        (
                            "Business chatbot",
                            "AI application / automation",
                            "Answers customer questions and records leads.",
                        ),
                        (
                            "Booking system",
                            "Web application",
                            "Clients book appointments and get reminders.",
                        ),
                        (
                            "Inventory and sales tracker",
                            "Web application",
                            "Stock, sales, debts and profit reports.",
                        ),
                        (
                            "Church or NGO website",
                            "Website / ecommerce",
                            "Events, giving, members and announcements.",
                        ),
                    ]
                ],
            ],
            3,
        )

    def menu_cards(items):
        return [nav_card(icon, name, about, go) for icon, name, about, go in items]

    def show_operations():
        shell([header("Operation", "Run your business from here."), *menu_cards([
            (I.SCHOOL, "Varsity", "AI course finder: approvals and subscribers.", show_admin_varsity),
            (I.WORK, "Project", "Requests, AI quotations and progress.", show_admin_projects),
            (I.GROUPS, "Network", "AI search: approvals and subscribers.", lambda: nav("show_network")),
            (I.CARD_GIFTCARD, "Reward", "Referral bonuses to pay.", lambda: nav("show_admin_reward")),
            (I.SUPPORT_AGENT, "Support", "Read and reply to user messages.", show_admin_tickets),
            (I.CAMPAIGN, "Campaign", "Ads, notices and payment reminders.", show_admin_campaign),
            (I.PEOPLE, "Users", "Everyone who has joined.", show_admin_users)])], 1)

    def show_admin_varsity():
        who = {u["id"]: u.get("full_name") or u.get("username") for u in members()}
        pending = [x for x in fetch("joxicode_payment_submissions", status="pending")
                   if str(x.get("purpose", "")).startswith("Varsity")]

        def change(user, days):
            try:
                sb.rpc("joxicode_varsity_set", {"p_user": user, "p_days": days}).execute()
            except Exception as exc:
                return toast(f"Could not update: {str(exc)[:90]}", True)
            show_admin_varsity()
            toast("Updated.")

        shell([header("Varsity", "Confirm money in your bank before approving."),
               header("Payments to approve"),
               *records(pending, lambda x: card(
                   text(who.get(x["user_id"], "Member"), bold=True),
                   text(f"{money(x.get('amount'))} | reference {x.get('reference')}", 13),
                   button("Payment confirmed: give 30 days", lambda x=x: verify(x))), "Nothing to approve."),
               header("Subscribers"),
               *records(rows("joxicode_varsity_members", "expires_at"), lambda m: card(
                   text(who.get(m["user_id"], "Member"), bold=True),
                   text(f"Expires {m['expires_at'][:10]}", 13),
                   button("Add 30 bonus days", lambda m=m: change(m["user_id"], 30), False),
                   button("Remove access", lambda m=m: change(m["user_id"], 0), False)),
                   "No subscribers yet.")], 1)

    def show_admin_campaign():
        def remind(o):
            notify([o["user_id"]], "Reminder", f"Complete your payment for {o['title']}.")

        shell([header("Campaign"),
               button("Ads and promotions", show_ads, icon=I.ADS_CLICK),
               button("Send notice or reminder", broadcast, False, I.CAMPAIGN),
               header("Stopped before paying"),
               *records(fetch("joxicode_orders", status="unpaid"),
                        lambda o: card(text(o["title"], bold=True),
                                       button("Send reminder", lambda o=o: remind(o), False)),
                        "No one right now.")], 1)

    def notify(ids, title, message):
        ids = ids or [u["id"] for u in members() if u.get("role") != "admin"]
        if ids:
            insert(
                "joxicode_notifications",
                [{"user_id": i, "title": title, "message": message} for i in ids],
                "Sent to users.",
            )

    def show_learn(key, title, index=None, tab=1):
        try:
            parts = (
                sb.table("joxicode_sessions")
                .select("*")
                .eq("item_id", key)
                .order("position")
                .execute()
                .data
            )
            if index is None:
                saved = [r for r in fetch("joxicode_progress", True) if r["item_id"] == key]
                index = saved[0]["position"] if saved else 0
            if not parts:
                return toast("No sessions available yet.")
            index = min(index, len(parts) - 1)
            part = parts[index]
            sb.table("joxicode_progress").upsert(
                {
                    "user_id": uid(),
                    "item_id": key,
                    "title": title,
                    "position": index,
                    "finished": False,
                },
                on_conflict="user_id,item_id",
            ).execute()
        except Exception as exc:
            return toast(f"Could not open: {exc}", True)

        def finish():
            try:
                sb.table("joxicode_progress").update({"finished": True}).eq(
                    "user_id", uid()
                ).eq("item_id", key).execute()
            except Exception as exc:
                return toast(f"Could not save: {exc}", True)
            show_home()
            toast("Completed. Well done.")

        rows = [
            text(f"Session {index + 1}: {part['title']}", 18, bold=True),
            text(part.get("body") or "", 15),
        ]
        if part.get("image_url"):
            rows.insert(
                1,
                ft.Image(
                    src=part["image_url"],
                    height=220,
                    fit=ft.BoxFit.COVER,
                    border_radius=14,
                ),
            )
        if index:
            rows.append(
                button(
                    "Previous",
                    lambda: show_learn(key, title, index - 1, tab),
                    False,
                )
            )
        if index + 1 < len(parts):
            rows.append(
                button(
                    "Next session", lambda: show_learn(key, title, index + 1, tab)
                )
            )
        elif len(parts) > 1:
            rows.append(button("Mark complete", finish))
        else:
            rows.append(
                text(
                    "Pay and get verified to unlock the other sessions.", 13, MUTED
                )
            )
        shell([header(title), card(*rows)], tab)

    async def attach(bucket, kind, target, note):
        files = await ft.FilePicker().pick_files(file_type=kind, with_data=True)
        if not files:
            return
        f = files[0]
        if not f.bytes or len(f.bytes) > 20_000_000:
            return toast("Choose a file under 20 MB, or paste a video link.", True)
        ext = f.name.rsplit(".", 1)[-1].lower()
        path = f"{int(datetime.now().timestamp() * 1000)}.{ext}"
        mime = ("video/" if "videos" in bucket else "image/") + {
            "jpg": "jpeg",
            "mov": "quicktime",
        }.get(ext, ext)
        try:
            store = sb.storage.from_(bucket)
            store.upload(path, f.bytes, {"content-type": mime})
            target.value = path if "videos" in bucket else store.get_public_url(path)
        except Exception as exc:
            return toast(f"Upload failed: {exc}", True)
        note.value = f"Attached {f.name}"
        page.update()

    def show_content():
        items = fetch("joxicode_lessons")
        shell(
            [
                header("Lesson sessions", "Add text and a picture to each session."),
                *records(
                    items,
                    lambda x: card(
                        text(x.get("title"), bold=True),
                        button(
                            "Manage sessions",
                            lambda x=x: show_item_sessions(x),
                            False,
                        ),
                    ),
                    "Publish an item first.",
                ),
            ],
            3,
        )

    def show_edit_course(item):
        title, price = field("Course title"), field("Price (₦)")
        live_price = field("Live class price (₦, optional)")
        description = field("Description", lines=3)
        live = field("Live class details (days, time)", lines=2)
        cover, cover_row = media_field("Cover image link", ["png", "jpg", "jpeg", "webp"])
        title.value, description.value = item.get("title"), item.get("description")
        price.value = str(item.get("price") or 0)
        live_price.value = str(item.get("offline_price") or "")
        live.value, cover.value = item.get("live_details"), item.get("cover_url")

        def save():
            key, old = str(item["id"]), item.get("title")
            new_title, value = (title.value or "").strip(), parse_amount(price.value)
            if not new_title or value is None or value < 0:
                return toast("Enter a title and a valid price.", True)
            if any(x["title"] == new_title and str(x["id"]) != key for x in fetch("joxicode_lessons")):
                return toast("Another course already has this title.", True)
            data = {"title": new_title, "price": value, "description": (description.value or "").strip(),
                    "offline_price": parse_amount(live_price.value), "live_details": live.value or None,
                    "cover_url": cover.value or None}
            try:
                done = sb.table("joxicode_lessons").update(data).eq("id", item["id"]).execute()
                if not done.data:
                    return toast("Not saved. Your database is blocking course updates.", True)
                # access is matched by title, so existing orders must follow the new name
                if new_title != old:
                    for kind, before, after in [("lesson", [old], new_title),
                            ("offline", [f"Offline class: {old}", f"Live class: {old}"],
                             f"Live class: {new_title}")]:
                        for name in before:
                            sb.table("joxicode_orders").update({"title": after}).eq(
                                "kind", kind).eq("title", name).execute()
            except Exception as exc:
                return toast(f"Could not save: {exc}", True)
            item.update(data)
            show_item_sessions(item)
            toast("Course updated.")

        shell([header("Edit course", item.get("title")), card(
            title, price, live_price, description, live, cover_row, button("Save course", save))], 3)

    def show_item_sessions(item):
        try:
            parts = (
                sb.table("joxicode_sessions")
                .select("*")
                .eq("item_id", str(item["id"]))
                .order("position")
                .execute()
                .data
                or []
            )
        except Exception as exc:
            toast(f"Could not load sessions: {exc}", True)
            parts = []
        shell(
            [
                header(item.get("title"), "Sessions"),
                button("Edit course details", lambda: show_edit_course(item), False, I.EDIT),
               button("Add session", lambda: edit_session(item), icon=I.ADD),
                *records(
                    parts,
                    lambda p: card(
                        text(f"{p['position']}. {p['title']}", bold=True),
                        text(
                            "Has an image"
                            if p.get("image_url")
                            else "No image yet",
                            12,
                            MUTED,
                        ),
                        button("Edit", lambda p=p: edit_session(item, p), False),
                    ),
                    "No sessions yet.",
                ),
            ],
            3,
        )

    def edit_session(item, part=None):
        part = part or {}
        title, body = field("Session title"), field("Notes", lines=6)
        position = field("Session number (1 to 4)")
        title.value, body.value, position.value = (
            part.get("title"),
            part.get("body"),
            str(part.get("position") or ""),
        )
        image, image_row = media_field(
            "Session image link", ["png", "jpg", "jpeg", "webp"]
        )
        image.value = part.get("image_url")

        def save():
            order = parse_amount(position.value)
            if not title.value or not body.value or not order:
                return toast("Enter a title, notes and order number.", True)
            data = {
                "item_id": str(item["id"]),
                "position": int(order),
                "title": title.value,
                "body": body.value,
                "image_url": image.value or None,
            }
            try:
                if part.get("id"):
                    sb.table("joxicode_sessions").update(data).eq(
                        "id", part["id"]
                    ).execute()
                else:
                    sb.table("joxicode_sessions").insert(data).execute()
            except Exception as exc:
                return toast(f"Could not save: {exc}", True)
            toast("Session saved.")
            show_item_sessions(item)

        shell(
            [
                header(item.get("title"), "Edit session" if part else "New session"),
                card(title, position, body, image_row, button("Save session", save)),
            ],
            3,
        )

    def open_url(url):
        async def go():
            result = page.launch_url(url)
            if asyncio.iscoroutine(result):
                await result

        page.run_task(go)

    def media_field(label, accept, private=False):
        """A link box plus an Upload button that stores the file in Supabase Storage."""
        box = field(label, I.LINK)
        note = text("", 12, MUTED)

        async def upload():
            try:
                options = {"allow_multiple": False, "allowed_extensions": accept,
                           "file_type": ft.FilePickerFileType.CUSTOM}
                try:  # Flet 0.81+ hands the file to the app directly
                    picked = await picker.pick_files(with_data=True, **options)
                except TypeError:
                    picked = await picker.pick_files(**options)
                if not picked:
                    return
                chosen = picked[0]
                safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in chosen.name)
                name = f"{uuid.uuid4().hex[:8]}_{safe}"
                note.value = "Uploading... please wait"
                note.update()
                data = getattr(chosen, "bytes", None)
                if not data:  # older Flet: send the file to the server first
                    done, problem = asyncio.Event(), []

                    def progress(e):
                        if e.error:
                            problem.append(e.error)
                        if e.error or (e.progress or 0) >= 1:
                            done.set()

                    os.makedirs(UPLOAD_DIR, exist_ok=True)
                    picker.on_upload = progress
                    await picker.upload([ft.FilePickerUploadFile(
                        name=chosen.name, upload_url=page.get_upload_url(name, 900))])
                    await asyncio.wait_for(done.wait(), 900)
                    if problem:
                        raise RuntimeError(f"browser upload error: {problem[0]}")
                    path = os.path.join(UPLOAD_DIR, name)
                    with open(path, "rb") as f:
                        data = f.read()
                    os.remove(path)
                if len(data) > 20_000_000:
                    raise ValueError("choose a file under 20 MB")
                bucket = "joxicode-files" if private else "joxicode-media"
                await asyncio.to_thread(sb.storage.from_(bucket).upload, name, data, {
                    "content-type": mimetypes.guess_type(name)[0] or "application/octet-stream"})
                box.value = name if private else sb.storage.from_(bucket).get_public_url(name)
                note.value = "Uploaded. Now tap Save."
            except Exception as exc:
                note.value = f"Upload failed ({exc}). You can paste a link instead."
            page.update()

        return box, column(
            [
                box,
                ft.Row(
                    [button("Upload file", lambda: page.run_task(upload), False, I.UPLOAD_FILE)]
                ),
                note,
            ]
        )

    def show_lesson(x):
        sessions = [
            line.strip()
            for line in (x.get("content") or "").split("\n")
            if line.strip()
        ]
        bar = ft.ProgressBar(value=0, color=BLUE, bgcolor="#D6E8FF")
        done = set()

        def tick(i):
            def handler(e):
                done.add(i) if e.control.value else done.discard(i)
                bar.value = len(done) / max(len(sessions), 1)
                bar.update()

            return handler

        rows = [header(x.get("title"), x.get("level", ""))]
        if (
            f"Live class: {x.get('title')}" in state.get("paid", set())
            and x.get("live_details")
        ):
            rows.append(
                card(
                    text("Your live class", 16, bold=True),
                    text(x["live_details"], 14),
                )
            )
        rows += [text(x.get("description", ""), 13, MUTED), header("Sessions"), bar]
        rows += [
            card(ft.Checkbox(label=f"Session {i}: {t}", on_change=tick(i)))
            for i, t in enumerate(sessions, 1)
        ] or [card(text("Sessions are coming soon.", color=MUTED))]
        shell(
            rows
            + [
                button(
                    "Back to lessons",
                    lambda: show_catalog("joxicode_lessons"),
                    False,
                )
            ],
            1,
        )

    # ---------- ads and promotions ----------
    def promo_cards():
        if not sb:
            return []
        try:
            rows = (
                sb.table("joxicode_campaigns")
                .select("*")
                .eq("active", True)
                .eq("show_in_app", True)
                .order("created_at", desc=True)
                .limit(3)
                .execute()
                .data
                or []
            )
        except Exception:
            return []
        cards = []
        for c in rows:
            parts = []
            if c.get("image_url"):
                parts.append(
                    ft.Image(
                        src=c["image_url"],
                        height=150,
                        fit=ft.BoxFit.COVER,
                        border_radius=14,
                    )
                )
            parts += [
                text(c["name"], 18, WHITE, True),
                text(c.get("message") or "", 14, "#D9E8FA"),
            ]
            if c.get("description"):
                parts.append(text(c["description"], 12, "#AFC8E8"))
            if c.get("video_url"):
                parts.append(link_button("Watch video", c["video_url"], I.PLAY_CIRCLE))
            cards.append(
                ft.Container(
                    column(parts), gradient=gradient(), padding=16, border_radius=22
                )
            )
        return cards

    def show_ads():
        base = env("APP_URL")
        campaigns = fetch("joxicode_campaigns")
        try:
            found = sb.rpc("joxicode_signups").execute().data or []
            tracked = {r["ref"]: r["total"] for r in found}
        except Exception as exc:
            tracked = {}
            toast(f"Could not count sign-ups: {str(exc)[:90]}", True)
        channels = {}
        for c in campaigns:
            total = tracked.get(str(c["id"]), 0) + int(c.get("signups") or 0)
            channels[c["channel"]] = channels.get(c["channel"], 0) + total
        summary = card(text("Sign-ups by channel", 17, bold=True), *[
            text(f"{name}: {total}") for name, total in
            sorted(channels.items(), key=lambda item: -item[1])])

        def render(c):
            by_link = tracked.get(str(c["id"]), 0)
            spent, signups = float(c.get("spent") or 0), int(c.get("signups") or 0) + by_link
            link = (
                f"{base}/?ref={c['id']}"
                if base
                else "Set APP_URL in Render to get tracking links."
            )
            share = " ".join(
                p
                for p in [
                    c.get("message"),
                    link,
                    c.get("video_url") or c.get("image_url"),
                ]
                if p
            )
            q, enc = urllib.parse.quote, urllib.parse.quote(share)
            where = {
                "WhatsApp status": [
                    ("Share on WhatsApp", f"https://wa.me/?text={enc}", I.SHARE)
                ],
                "Facebook": [
                    (
                        "Share on Facebook",
                        f"https://www.facebook.com/sharer/sharer.php?u={q(link)}&quote={q(c.get('message') or '')}",
                        I.SHARE,
                    ),
                    (
                        "Open Facebook Ads Manager",
                        "https://www.facebook.com/adsmanager",
                        I.ADS_CLICK,
                    ),
                ],
                "Instagram": [
                    ("Open Instagram", "https://www.instagram.com/", I.PHOTO_CAMERA)
                ],
                "TikTok": [
                    ("Open TikTok upload", "https://www.tiktok.com/upload", I.VIDEOCAM)
                ],
                "Google": [
                    ("Open Google Ads", "https://ads.google.com/", I.ADS_CLICK)
                ],
            }.get(c["channel"], [])
            if c["channel"] != "WhatsApp status":
                where.append(
                    ("Send on WhatsApp", f"https://wa.me/?text={enc}", I.SHARE)
                )
            shown = bool(c.get("show_in_app") and c.get("active"))
            return card(
                *(
                    [
                        ft.Image(
                            src=c["image_url"],
                            height=140,
                            fit=ft.BoxFit.COVER,
                            border_radius=12,
                        )
                    ]
                    if c.get("image_url")
                    else []
                ),
                text(c["name"], 17, bold=True),
                text(
                    f"{c['channel']} | {'Active' if c.get('active') else 'Paused'}",
                    12,
                    BLUE,
                ),
                text(
                    "Showing as a banner on every user's Home screen."
                    if shown
                    else f"Not shown inside the app. Post it yourself on {c['channel']}.",
                    12,
                    GREEN,
                ),
                text(c.get("description") or "", 13, MUTED),
                text(f"Budget {money(c.get('budget'))}, spent {money(spent)}", 13, MUTED),
                text(
                    f"{signups} sign-ups ({by_link} from the link), cost per sign-up {money(spent / signups) if signups else 'n/a'}",
                    13,
                    MUTED,
                ),
                ft.Text(share, size=12, selectable=True),
                *[link_button(n, u, i) for n, u, i in where],
                button("Update results", lambda: edit_campaign(c), False),
                button(
                    "Pause" if c.get("active") else "Resume",
                    lambda: toggle_campaign(c),
                    False,
                ),
            )

        shell(
            [
                header(
                    "Ads and promotions",
                    "Plan campaigns, track results, show banners in the app.",
                ),
                button("New campaign", new_campaign, icon=I.ADD),
                summary,
                *records(campaigns, render, "No campaigns yet."),
            ],
            3,
        )

    def toggle_campaign(c):
        try:
            sb.table("joxicode_campaigns").update(
                {"active": not c.get("active")}
            ).eq("id", c["id"]).execute()
        except Exception as exc:
            return toast(f"Could not update: {exc}", True)
        show_ads()

    def new_campaign():
        name, message = field("Campaign name"), field("Short ad message", lines=2)
        description = field(
            "Description (what people get, why join)", lines=4
        )
        channel = dropdown(
            "Channel",
            [
                "Facebook",
                "Instagram",
                "WhatsApp status",
                "TikTok",
                "Google",
                "Flyer or offline",
                "In-app only",
            ],
        )
        budget = field("Budget (₦)", I.PAYMENTS)
        image, image_row = media_field(
            "Campaign image link", ["png", "jpg", "jpeg", "webp"]
        )
        video, video_row = media_field(
            "Campaign video link", ["mp4", "mov", "webm"]
        )
        banner = ft.Switch(label="Show as a banner inside the app", value=True)

        def save():
            if not name.value or not channel.value or not message.value:
                return toast("Enter a name, channel and short message.", True)
            insert(
                "joxicode_campaigns",
                {
                    "name": name.value.strip(),
                    "channel": channel.value,
                    "message": message.value.strip(),
                    "description": description.value,
                    "image_url": image.value or None,
                    "video_url": video.value or None,
                    "budget": parse_amount(budget.value) or 0,
                    "show_in_app": banner.value,
                    "active": True,
                    "created_by": uid(),
                },
                "Campaign created.",
                show_ads,
            )

        shell(
            [
                header(
                    "New campaign", "Add a picture or video so it looks inviting."
                ),
                card(
                    name,
                    channel,
                    message,
                    description,
                    image_row,
                    video_row,
                    budget,
                    banner,
                    button("Create campaign", save),
                ),
            ],
            3,
        )

    def edit_campaign(c):
        spent, signups = (
            field("Amount spent so far (₦)"),
            field("Extra sign-ups not from the link"),
        )
        spent.value, signups.value = (
            str(c.get("spent") or 0),
            str(c.get("signups") or 0),
        )

        def save():
            try:
                sb.table("joxicode_campaigns").update(
                    {
                        "spent": parse_amount(spent.value) or 0,
                        "signups": int(parse_amount(signups.value) or 0),
                    }
                ).eq("id", c["id"]).execute()
            except Exception as exc:
                return toast(f"Could not save: {exc}", True)
            show_ads()

        shell(
            [
                header(c["name"], "Update results"),
                card(spent, signups, button("Save", save)),
            ],
            3,
        )

    # ---------- finance ----------
    FIN = {"venture": ("Venture", "Money coming in", I.TRENDING_UP, GREEN),
           "reserve": ("Reserve", "Savings, investments and dividends", I.SAVINGS, BLUE),
           "expense": ("Expense", "Business, personal and giveaways", I.TRENDING_DOWN, RED)}

    def finance_data():
        try:
            data = (sb.table("joxicode_finance").select("*").order("entry_date", desc=True)
                    .limit(1000).execute().data or [])
        except Exception as exc:
            toast(f"Could not load finance: {str(exc)[:90]}", True)
            data = []
        groups = {k: [] for k in FIN}
        for r in data:
            groups["venture" if r["kind"] == "income" else
                   "reserve" if r["kind"] in ("asset", "dividend") else "expense"].append(r)
        return groups

    def finance_total(key, items):
        field_ = "current_value" if key == "reserve" else "amount"
        return sum(float(r.get(field_) or r["amount"] or 0) for r in items)

    def show_finance():
        groups = finance_data()
        totals = {k: finance_total(k, v) for k, v in groups.items()}
        net = totals["venture"] - totals["expense"]
        shell([header("Finance"),
               ft.Container(gradient=gradient(), border_radius=22, padding=20, content=column(
                   [text("Net: venture minus expense", 13, CYAN), text(money(net), 28, WHITE, True)])),
               *[card(ft.Row([ft.Icon(icon, color=color, size=30), text(title, 20, bold=True)]),
                      text(money(totals[key]), 26, color, True),
                      text(f"{about} | {len(groups[key])} entries", 12, MUTED),
                      button(f"Open {title}", lambda key=key: show_finance_section(key)))
                 for key, (title, about, icon, color) in FIN.items()]], 3)

    def show_finance_section(key):
        title, about, icon, color = FIN[key]
        items = finance_data()[key]
        parts = {}
        for r in items:
            name = (r.get("account") if key == "expense" else r.get("category")) or "other"
            parts[name.title()] = parts.get(name.title(), 0) + float(r["amount"] or 0)

        def delete(r):
            try:
                sb.table("joxicode_finance").delete().eq("id", r["id"]).execute()
            except Exception as exc:
                return toast(f"Could not delete: {exc}", True)
            show_finance_section(key)

        def entry(r):
            tag = " / ".join(x for x in [r.get("category"), r.get("party")] if x) or r["kind"].title()
            return card(text(tag, bold=True), text(money(r["amount"]), 18, color, True),
                        text(f"{r['entry_date']} {r.get('note') or ''}", 12, MUTED),
                        confirm("Delete", lambda: delete(r)))

        shell([header(title, about),
               card(text("Total", 13, MUTED), text(money(finance_total(key, items)), 28, color, True),
                    *[text(f"{n}: {money(v)}", 13) for n, v in parts.items()]),
               button(f"Add to {title}", lambda: add_entry(key), icon=I.ADD),
               header("Entries"), *records(items, entry, "Nothing here yet.")], 3)

    # ---------- admin history: view, print, analyze ----------
    AREAS = {  # title: (table, date column, amount column, label columns)
        "Payments": ("joxicode_payment_submissions", "created_at", "amount", ["purpose", "reference"]),
        "Orders": ("joxicode_orders", "created_at", "price", ["title", "kind"]),
        "Projects": ("joxicode_project_requests", "created_at", "quote_amount", ["project_type", "details"]),
        "Finance": ("joxicode_finance", "entry_date", "amount", ["kind", "category", "note"]),
        "Support": ("joxicode_support_tickets", "created_at", None, ["message", "reply"]),
        "Rewards": ("joxicode_rewards", "created_at", "amount", ["status"]),
        "Signups": (None, "joined", None, ["full_name", "email"]),
    }

    def area_rows(area, period):
        table, date, _, _ = AREAS[area]
        data = rows(table, date) if table else load_users()
        now = datetime.now(timezone.utc).isoformat()
        start = {"This month": now[:7], "This year": now[:4]}.get(period, "")
        return [r for r in data if str(r.get(date) or "").startswith(start)]

    def describe(area, r):
        _, date, amount, labels = AREAS[area]
        name = " | ".join(str(r[k]) for k in labels if r.get(k))
        value = money(r[amount]) if amount and r.get(amount) is not None else ""
        return str(r.get(date) or "")[:10], name, value, str(r.get("status") or "")

    def analysis(area, data):
        amount = AREAS[area][2]
        lines = [f"Records: {len(data)}"]
        statuses, months = {}, {}
        for r in data:
            value = float(r.get(amount) or 0) if amount else 0
            key = r.get("status") or (r.get("kind") if area == "Finance" else None)
            if key:
                count, total = statuses.get(key, (0, 0))
                statuses[key] = (count + 1, total + value)
            month = str(r.get(AREAS[area][1]) or "")[:7]
            count, total = months.get(month, (0, 0))
            months[month] = (count + 1, total + value)
        for label, group in (("By status or type", statuses), ("By month", months)):
            if group:
                lines.append(label + ":")
                lines += [f" {k}: {n}" + (f", {money(t)}" if amount else "")
                          for k, (n, t) in sorted(group.items(), reverse=True)]
        return lines

    def report_pdf(area, period, data):
        from io import BytesIO
        from xml.sax.saxutils import escape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

        style = getSampleStyleSheet()

        def para(value, kind="BodyText"):
            clean = str(value).replace("₦", "NGN ").encode("latin-1", "replace").decode("latin-1")
            return Paragraph(escape(clean), style[kind])

        table = [[para(h) for h in ("Date", "Details", "Amount", "Status")]]
        table += [[para(v[:300]) for v in describe(area, r)] for r in data]
        out = BytesIO()
        SimpleDocTemplate(out).build([
            para(f"{NAME}: {area} report ({period})", "Title"),
            *[para(line) for line in analysis(area, data)], Spacer(1, 12),
            Table(table, colWidths=[65, 225, 90, 65], repeatRows=1,
                  style=[("GRID", (0, 0), (-1, -1), 0.5, "#999999"), ("VALIGN", (0, 0), (-1, -1), "TOP")])])
        return out.getvalue()

    def show_admin_history():
        shell([header("History", "View, print or analyze each area."), *[
            card(text(area, 18, bold=True), button("Open", lambda area=area: show_records(area, "All")))
            for area in AREAS]], 2)

    def show_records(area, period):
        data = area_rows(area, period)
        result = column([])
        people = sender_directory()

        def view(r):
            body = "\n".join(f"{k.replace('_', ' ').title()}: {v}" for k, v in r.items()
                             if v not in (None, "") and not k.endswith("id"))
            page.show_dialog(ft.AlertDialog(
                title=ft.Text(area), content=ft.Column([ft.Text(body, selectable=True)],
                                                       scroll=ft.ScrollMode.AUTO, tight=True),
                actions=[ft.TextButton("Close", on_click=lambda e: page.pop_dialog())]))

        def item(r):
            date, name, value, status = describe(area, r)
            actions = [button("View", lambda: view(r), False, I.VISIBILITY)]
            if area == "Payments" and status == "pending":
                if str(r.get("purpose", "")).startswith("Network"):
                    actions.append(button("Approve access", show_net_requests))
                else:
                    actions.append(button("Mark verified", lambda: verify(r)))
            if area == "Support":
                actions.append(button("Reply", show_admin_tickets, False))
            u = people.get(r.get("user_id"), {})
            owner = u.get("full_name") or u.get("username")
            return card(text(name[:90], bold=True), text(f"{date} {value} {status}", 12, MUTED),
                        *([text(f"From: {owner}", 13, BLUE, True)] if owner else []),
                        ft.Row(actions, wrap=True))

        def listing():
            result.controls = records(data, item, "No records.")
            result.update()

        def analyze():
            result.controls = [card(*[text(line) for line in analysis(area, data)])]
            result.update()

        def print_report():
            try:
                store = sb.storage.from_("joxicode-files")
                path = f"stamped/{uid()}/report_{area.lower()}.pdf"
                store.upload(path, report_pdf(area, period, data),
                             {"content-type": "application/pdf", "upsert": "true"})
                made = store.create_signed_url(path, 3600)
                url = made.get("signedURL") or made.get("signedUrl")
            except Exception as exc:
                return toast(f"Could not create the report: {str(exc)[:100]}", True)
            result.controls = [card(text("Report ready. Open it, then print from your phone."),
                                    link_button("Open PDF to print", url, I.PRINT))]
            result.update()

        result.controls = records(data, item, "No records.")
        shell([header(area, f"{period} | up to 200 latest records"),
               ft.Row([button(x, lambda x=x: show_records(area, x), x == period)
                       for x in ("All", "This month", "This year")], wrap=True),
               ft.Row([button("View", listing, False, I.LIST),
                       button("Analyze", analyze, False, I.BAR_CHART),
                       button("Print", print_report, False, I.PRINT)], wrap=True),
               result], 2)

    def add_entry(bucket):
        names = {
            "venture": ["Varsity", "Project", "Network", "Offline deal", "Other"],
            "reserve": ["Savings", "Investment", "Dividend"],
            "expense": ["Business", "Personal", "Giveaway"],
        }
        kind = dropdown(
            {"venture": "Income from", "reserve": "Type", "expense": "Expense type"}[
                bucket
            ],
            names[bucket],
        )
        kind.value = names[bucket][0]
        given = (
            dropdown("Given to (giveaways only)", ["Family", "Charity", "Other"])
            if bucket == "expense"
            else None
        )
        category = (
            field("What for (rent, school fees, client name...)")
            if bucket == "expense"
            else None
        )
        amount = field("Amount (₦)", I.PAYMENTS)
        current = field("Current value (₦, optional)") if bucket == "reserve" else None
        when, note = field("Date (YYYY-MM-DD, optional)"), field("Note", lines=2)

        def save():
            value = parse_amount(amount.value)
            if not value or value <= 0:
                return toast("Enter a valid amount.", True)
            data = {"amount": value, "note": note.value, "created_by": uid()}
            if bucket == "venture":
                data.update(kind="income", account="business", category=kind.value)
            elif bucket == "reserve":
                data.update(
                    kind="dividend" if kind.value == "Dividend" else "asset",
                    account="reserve",
                    category=kind.value,
                    current_value=parse_amount(current.value),
                )
            else:
                if kind.value == "Giveaway" and not given.value:
                    return toast("Choose who it was given to.", True)
                data.update(
                    kind="expense",
                    account=kind.value.lower(),
                    category=category.value,
                    party=given.value if kind.value == "Giveaway" else None,
                )
            if when.value:
                try:
                    datetime.strptime(when.value.strip(), "%Y-%m-%d")
                except ValueError:
                    return toast("Write the date like 2026-12-18.", True)
                data["entry_date"] = when.value.strip()
            insert("joxicode_finance", data, "Saved.",
                   lambda: (state["history"].pop(), show_finance_section(bucket)))

        shell(
            [
                header(
                    {
                        "venture": "Add venture income",
                        "reserve": "Add to reserve",
                        "expense": "Add expense",
                    }[bucket]
                ),
                card(
                    *[
                        c
                        for c in [kind, given, category, amount, current, when, note]
                        if c is not None
                    ],
                    button("Save", save),
                ),
            ],
            3,
        )

    def link_button(label, url, icon=None):
        # a real link button: browsers block links opened from background code
        return ft.Button(
            content=text(label, color=NAVY, bold=True),
            icon=icon,
            url=url,
            style=ft.ButtonStyle(
                bgcolor="#E8F0FC",
                icon_color=NAVY,
                shape=ft.RoundedRectangleBorder(radius=14),
                padding=16,
            ),
        )

    # ---------- project requests: quotation, agreement, progress ----------
    def admin_ids():
        return [u["id"] for u in members() if u.get("role") == "admin"]

    def sender_directory():
        people = {u["id"]: u for u in load_users()}
        for u in members():  # fallback if the users function is unavailable
            people.setdefault(u["id"], u)
        return people

    def project_card(x, admin=False):
        names = {
            "submitted": "Waiting for quotation",
            "quoted": "Quotation sent",
            "accepted": "Agreed",
            "declined": "Declined",
            "in_progress": "In progress",
            "delivered": "Delivered and handed over",
        }
        st, steps = x.get("status"), []
        if st in ("accepted", "in_progress", "delivered"):
            try:
                steps = (
                    sb.table("joxicode_project_updates")
                    .select("*")
                    .eq("project_id", str(x["id"]))
                    .order("created_at", desc=True)
                    .limit(5)
                    .execute()
                    .data
                    or []
                )
            except Exception as exc:
                print("Updates error:", exc)
        rows = [
            text(x.get("project_type"), 17, bold=True),
            text(clean_ai(x.get("details")), 13, MUTED),
            text(names.get(st, st), 13, BLUE, True),
        ]
        if x.get("quote_amount") is not None:
            rows += [
                text(f"Quotation: {money(x['quote_amount'])}", 16, bold=True),
                text(x.get("quote_details") or "", 13, MUTED),
                text(
                    f"Timeline: {x.get('quote_timeline') or 'to be agreed'}",
                    13,
                    MUTED,
                ),
            ]
        if st in ("accepted", "in_progress", "delivered"):
            rows.append(
                ft.ProgressBar(
                    value=(x.get("progress") or 0) / 100,
                    color=BLUE,
                    bgcolor="#D6E8FF",
                )
            )
            rows += [
                text(
                    f"{u.get('percent')}%: {u.get('note')} ({str(u.get('created_at'))[:10]})",
                    12,
                    MUTED,
                )
                for u in steps
            ]
        if admin:
            if st == "submitted":
                rows.append(text("Review fee: paid" if review_paid(x) else "Review fee: not verified", 13, BLUE, True))
                rows.append(button("Create quotation", lambda: show_quotation(x)))
            elif st == "accepted":
                rows.append(
                    button(
                        "Start project",
                        lambda: set_status(
                            x, "in_progress", "Work has started on your project."
                        ),
                    )
                )
            elif st == "in_progress":
                rows += [
                    button("Post progress update", lambda: post_update(x)),
                    button(
                        "Mark delivered and handed over",
                        lambda: set_status(
                            x,
                            "delivered",
                            "Your project is complete and handed over.",
                            100,
                        ),
                        False,
                    ),
                ]
            rows.append(
                button("Message user", lambda: broadcast(x["user_id"]), False)
            )
        else:
            if st == "quoted":
                rows.append(
                    button("Review and accept quotation", lambda: show_accept(x))
                )
            if st == "submitted" and not review_paid(x):
                rows.append(button(f"Pay review fee {money(review_fee())}", lambda: purchase(
                    "project", f"Project review #{str(x['id'])[:8]}", review_fee())))
            if st in ("accepted", "in_progress"):
                share = (parse_amount(env("PROJECT_DEPOSIT_PERCENT")) or 50) / 100
                total = float(x.get("quote_amount") or 0)
                label = "initial deposit" if st == "accepted" else "balance"
                amount = round(total * (share if st == "accepted" else 1 - share))
                rows.append(button(f"Pay {label} {money(amount)}", lambda: purchase(
                    "project", f"Project {'deposit' if label != 'balance' else 'balance'} #{str(x['id'])[:8]}",
                    amount)))
        if admin:
            u = (state.get("senders") or {}).get(x.get("user_id"), {})
            rows.insert(0, ft.Container(
                padding=12, border_radius=12, bgcolor="#F4F7FB",
                content=ft.Column(spacing=3, tight=True, controls=[
                    text(f"From: {u.get('full_name') or u.get('username') or 'Unknown user'}", 15, bold=True),
                    ft.Text(f"@{u.get('username') or '-'} {u.get('email') or ''}", size=12,
                            color=MUTED, selectable=True),
                    text(f"Sent: {str(x.get('created_at'))[:10]}", 12, MUTED)])))
        return card(*rows)

    def set_status(x, status, message, progress=None):
        data = (
            {"status": status}
            if progress is None
            else {"status": status, "progress": progress}
        )
        try:
            sb.table("joxicode_project_requests").update(data).eq(
                "id", x["id"]
            ).execute()
        except Exception as exc:
            return toast(f"Could not update: {exc}", True)
        notify([x["user_id"]], "Project update", message)
        show_admin_projects()

    def show_quotation(x):
        amount, timeline = (
            field("Price (₦)", I.PAYMENTS),
            field("Delivery time (for example 3 weeks)"),
        )
        scope = field("What is included", lines=5)

        async def draft():
            toast("Drafting, please wait...")
            try:
                reply = await asyncio.to_thread(ai_ask, (
                    "Draft a quotation for a small Nigerian software studio. Only JSON with keys "
                    "amount (number in naira), timeline (short text), scope (plain text list of what is "
                    f"included and excluded). Project: {x.get('details')}"))
                q = json.loads(reply[reply.index("{"): reply.rindex("}") + 1])
                items = q.get("scope")
                amount.value = str(q.get("amount") or "")
                timeline.value = str(q.get("timeline") or "")
                scope.value = "\n".join(map(str, items)) if isinstance(items, list) else str(items or "")
                page.update()
            except Exception as exc:
                print("Quote draft:", exc)
                toast("Could not draft. Try again or type it yourself.", True)

        def send():
            value = parse_amount(amount.value)
            if not value or value <= 0 or not scope.value:
                return toast("Enter a price and what is included.", True)
            try:
                sb.table("joxicode_project_requests").update(
                    {
                        "quote_amount": value,
                        "quote_details": scope.value,
                        "quote_timeline": timeline.value,
                        "status": "quoted",
                    }
                ).eq("id", x["id"]).execute()
            except Exception as exc:
                return toast(f"Could not send: {exc}", True)
            notify(
                [x["user_id"]],
                "Your quotation is ready",
                f"{x.get('project_type')}: {money(value)}. Open Projects to review and accept.",
            )
            show_admin_projects()

        shell(
            [
                header("Create quotation", x.get("project_type")),
                card(
                    text(clean_ai(x.get("details")), 13, MUTED),
                    amount,
                    timeline,
                    scope,
                    button("Draft with AI", lambda: page.run_task(draft), False, I.AUTO_AWESOME),
                    button("Send quotation to user", send),
                ),
            ],
            3,
        )

    def show_accept(x):
        agree = ft.Checkbox()
        # the label is a separate expanding text, so it wraps instead of being cut off
        consent = ft.Row(vertical_alignment=ft.CrossAxisAlignment.START, controls=[
            agree, ft.Container(expand=True, padding=ft.Padding.only(top=8), content=ft.Text(
                "I agree to the scope, price and delivery time above and ask Joxicode to proceed.",
                size=14, color=NAVY))])

        def answer(status, message):
            if status == "accepted" and not agree.value:
                return toast("Tick the agreement box first.", True)
            try:
                data = {"status": status}
                if status == "accepted":
                    data["accepted_at"] = datetime.now(timezone.utc).isoformat()
                sb.table("joxicode_project_requests").update(data).eq(
                    "id", x["id"]
                ).execute()
            except Exception as exc:
                return toast(f"Could not save: {exc}", True)
            notify_admins("Quotation " + status, f"{x.get('project_type')}: {message}")
            toast("Your answer has been sent.")
            show_projects()

        shell(
            [
                header("Your quotation", x.get("project_type")),
                card(
                    text(money(x.get("quote_amount")), 24, BLUE, True),
                    text(x.get("quote_details") or "", 14),
                    text(
                        f"Delivery time: {x.get('quote_timeline') or 'to be agreed'}",
                        13,
                        MUTED,
                    ),
                    consent,
                    button(
                        "Accept and proceed",
                        lambda: answer("accepted", "the client accepted."),
                    ),
                    button(
                        "Decline",
                        lambda: answer("declined", "the client declined."),
                        False,
                    ),
                ),
            ],
            3,
        )

    def post_update(x):
        note, percent = (
            field("What has been done", lines=3),
            field("Overall progress (0 to 100)"),
        )

        def save():
            value = parse_amount(percent.value)
            if not note.value or value is None or not 0 <= value <= 100:
                return toast("Enter a note and a percentage from 0 to 100.", True)
            try:
                sb.table("joxicode_project_updates").insert(
                    {
                        "project_id": str(x["id"]),
                        "user_id": x["user_id"],
                        "note": note.value,
                        "percent": int(value),
                    }
                ).execute()
                sb.table("joxicode_project_requests").update(
                    {"progress": int(value)}
                ).eq("id", x["id"]).execute()
            except Exception as exc:
                return toast(f"Could not post: {exc}", True)
            notify([x["user_id"]], "Project progress", f"{int(value)}%: {note.value}")
            show_admin_projects()

        shell(
            [
                header("Progress update", x.get("project_type")),
                card(note, percent, button("Post update", save)),
            ],
            3,
        )

    # ---------- varsity ----------
    SESSIONS = ["Overview", "Project", "Monetization", "Assessment", "Certificate"]

    def course_data(key):
        course = sb.table("joxicode_lessons").select("*").eq("id", key).execute().data
        parts = sb.table("joxicode_sessions").select("*").eq("item_id", str(key)).execute().data or []
        saved = [r for r in fetch("joxicode_progress", True) if r["item_id"] == str(key)]
        paid = {o["title"] for o in fetch("joxicode_orders", True, "paid")}
        return (course[0] if course else None, {p["position"]: p for p in parts},
                bool(saved and saved[0]["finished"]), paid)

    def save_progress(key, title, position, finished):
        sb.table("joxicode_progress").upsert(
            {"user_id": uid(), "item_id": key, "title": title, "position": position,
             "finished": finished}, on_conflict="user_id,item_id").execute()

    def show_course(key):
        x, parts, done, paid = course_data(key)
        if not x:
            return toast("This course is not available.", True)
        title, price = x["title"], x.get("price") or 0
        access = price == 0 or title in paid
        rows = [header(title, x.get("description") or "")]
        for n, name in enumerate(SESSIONS, 1):
            action = ((lambda: show_certificate(key)) if n == 5
                      else (lambda n=n: show_session(key, n)))
            if not access:
                action = lambda: toast("Locked. Unlock the full course to open this session.", True)
            icon = I.LOCK if not access else I.CHECK_CIRCLE if done and n >= 4 else None
            rows.append(button(f"Session {n}: {name}", action, False, icon))
        if not access:
            rows.append(button(f"Get started - {money(price)}",
                               lambda: purchase("lesson", title, price, key)))
        off, live = x.get("offline_price"), f"Live class: {title}"
        if off and live not in paid:
            rows.append(button(f"Join live class - {money(off)}",
                               lambda: purchase("offline", live, off, key), False))
        elif off:
            rows.append(card(text("Your live class", bold=True),
                             text(x.get("live_details") or "Schedule coming soon.")))
            rows += live_cards(key)
        shell(rows, 1)

    def show_session(key, n):
        import random
        x, parts, done, paid = course_data(key)
        part = parts.get(n)
        if not x or not part or not ((x.get("price") or 0) == 0 or x["title"] in paid):
            return toast("Locked or not published yet. Unlock the course first.", True)
        if not done:
            save_progress(key, x["title"], n - 1, False)
        lines = (part.get("body") or "").split("\n")
        # Assessment questions: Question | correct answer | wrong | wrong
        quiz = [[v.strip() for v in l.split("|")] for l in lines if n == 4 and l.count("|") >= 2]
        notes = "\n".join(l for l in lines if not (n == 4 and l.count("|") >= 2))
        rows = [text(f"Session {n}: {SESSIONS[n - 1]}", 18, bold=True), text(notes.strip(), 15)]
        if part.get("image_url"):
            rows.insert(1, ft.Image(src=part["image_url"], height=220, fit=ft.BoxFit.COVER, border_radius=14))
        groups = []
        for question, right, *wrong in quiz:
            options = [right, *wrong]
            random.Random(question).shuffle(options)
            group = ft.RadioGroup(content=ft.Column([ft.Radio(value=o, label=o) for o in options]))
            groups.append((group, right))
            rows += [text(question, 15, bold=True), group]

        def submit():
            if any(not g.value for g, _ in groups):
                return toast("Answer every question.", True)
            score = round(100 * sum(g.value == r for g, r in groups) / len(groups))
            if score < 70:
                return toast(f"You scored {score}%. You need 70%. Review and try again.", True)
            save_progress(key, x["title"], 4, True)
            show_certificate(key)
            toast(f"Passed with {score}%.")

        if groups:
            rows.append(button("Submit assessment", submit))
        elif n == 4:
            rows.append(text("Assessment questions are coming soon.", 13, MUTED))
        else:
            rows.append(button(f"Next: {SESSIONS[n]}", lambda: show_session(key, n + 1)))
        shell([header(x["title"]), card(*rows)], 1)

    def show_learn(key, title, index=None, tab=1):  # replaces the old version above
        show_course(str(key))

    def certificate_pdf(learner, course):
        import io
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfgen import canvas
        from logo import LOGO
        TAGLINE = logo.TAGLINE
        out = io.BytesIO()
        w, h = landscape(A4)
        c = canvas.Canvas(out, pagesize=(w, h))
        c.setStrokeColor(BLUE)
        c.setLineWidth(8)
        c.rect(24, 24, w - 48, h - 48)
        c.drawImage(ImageReader(io.BytesIO(LOGO)), w / 2 - 40, h - 135, 80, 80, mask="auto")
        for value, y, size in [(NAME.upper(), h - 165, 18), (TAGLINE, h - 182, 10),
                ("CERTIFICATE OF COMPLETION", h - 235, 28), ("This certifies that", h - 275, 13),
                (learner, h - 320, 32), ("has successfully completed", h - 355, 13),
                (course, h - 390, 20), (f"Issued {datetime.now():%d %B %Y}", 60, 11)]:
            c.setFillColor(NAVY)
            c.setFont("Helvetica-Bold" if size > 15 else "Helvetica", size)
            c.drawCentredString(w / 2, y, value.encode("latin-1", "replace").decode("latin-1"))
        c.save()
        return out.getvalue()

    def show_certificate(key):
        x, parts, done, paid = course_data(key)
        if not done or not ((x.get("price") or 0) == 0 or x["title"] in paid):
            return toast("Pass the assessment first to unlock your certificate.", True)
        name = field("Your full name", I.BADGE_OUTLINED)
        name.value = state["profile"].get("full_name")
        result = ft.Column()

        def generate():
            if not (name.value or "").strip():
                return toast("Type your full name.", True)
            try:
                store = sb.storage.from_("joxicode-files")
                path = f"stamped/{uid()}/certificate_{key}.pdf"
                store.upload(path, certificate_pdf(name.value.strip(), x["title"]),
                             {"content-type": "application/pdf", "upsert": "true"})
                made = store.create_signed_url(path, 604800, {"download": True})
                url = made.get("signedURL") or made.get("signedUrl")
            except Exception as exc:
                return toast(f"Could not generate: {exc}", True)
            share = urllib.parse.quote(f"My {x['title']} certificate: {url}")
            result.controls = [link_button("Download certificate", url, I.DOWNLOAD),
                               link_button("Share on WhatsApp", f"https://wa.me/?text={share}", I.SHARE)]
            result.update()

        shell([header("Session 5: Certificate", x["title"]),
               card(name, button("Generate", generate), result)], 1)

    # ---------- live video classes ----------
    def room_url(r, name=None):
        # hide invite buttons; show the learner's account name so the host can check it
        url = f"https://meet.jit.si/{r['room']}#config.disableInviteFunctions=true"
        if name:
            label = urllib.parse.quote('"' + name.replace('"', "") + '"')
            url += f"&userInfo.displayName={label}"
        return url

    def my_name():
        p = state["profile"]
        return p.get("full_name") or p.get("username") or "Student"

    def live_rows(key):
        try:
            return (sb.table("joxicode_live").select("*").eq("item_id", key).eq("active", True)
                    .order("id", desc=True).execute().data or [])
        except Exception as exc:
            print("Live error:", exc)
            return []

    def live_cards(key):
        cards = [card(text("LIVE NOW", 12, RED, True), text(r["title"], 16, bold=True),
                      link_button("Join video class", room_url(r, my_name()), I.VIDEOCAM)) for r in live_rows(key)]
        return cards or [text("The join button appears here when your class starts. Reopen this page to check.", 13, MUTED)]

    def show_live_admin():
        shell([header("Live classes", "Choose a course."), *records(
            fetch("joxicode_lessons"), lambda x: button(
                x["title"], lambda x=x: show_live_course(str(x["id"]), x["title"]), False, I.VIDEOCAM),
            "Publish a course first.")], 3)

    def show_live_course(key, title):
        students = {o["user_id"] for o in fetch("joxicode_orders", status="paid")
                    if o["kind"] == "offline" and str(o.get("item_id")) == key}
        names = {u["id"]: u.get("full_name") or u.get("username") or "Student" for u in members()}
        who = dropdown("Student for one to one", [])
        who.options = [ft.DropdownOption(key=i, text=names.get(i, "Student")) for i in students]
        topic = field("Class topic")

        def start_class(student=None):
            try:
                sb.table("joxicode_live").insert({
                    "item_id": key, "title": (topic.value or "").strip() or title,
                    "room": f"joxicode-{uuid.uuid4().hex}", "student_id": student}).execute()
            except Exception as exc:
                return toast(f"Could not start: {exc}", True)
            ids = [student] if student else list(students)
            if ids:  # an empty list would notify every user
                notify(ids, "Live class started", f"Open Varsity, then {title}, to join.")
            show_live_course(key, title)

        def start_private():
            if not who.value:
                return toast("Choose a student first.", True)
            start_class(who.value)

        def end_class(r):
            sb.table("joxicode_live").update({"active": False}).eq("id", r["id"]).execute()
            show_live_course(key, title)

        shell([header("Live class", title), text(f"{len(students)} subscribed student(s)", 13, MUTED),
               card(topic),
               card(text("One to many", 17, bold=True),
                    text("Every verified live-class student can join.", 13, MUTED),
                    button("Start group class", start_class, icon=I.GROUPS)),
               card(text("One to one", 17, bold=True),
                    *([who, button("Start private class", start_private, icon=I.PERSON)] if students else
                      [text("No verified live-class student yet. Verify their live class payment "
                            "under Payment, then return here.", 13, RED)])),
               *[card(text(r["title"], bold=True),
                      text("Sign in to host, then turn on Lobby in Security options.", 12, RED, True),
                      text("Admit only: " + (", ".join(names.get(i, "Student") for i in students
                           if r.get("student_id") in (None, i)) or "no one yet"), 13),
                      link_button("Join as host", room_url(r), I.VIDEOCAM),
                      button("End class", lambda r=r: end_class(r), False)) for r in live_rows(key)]], 3)

    # ---------- network live chat ----------
    def show_chat():
        admin = state["admin"]
        feed = ft.Column(height=380, spacing=8, scroll=ft.ScrollMode.AUTO, auto_scroll=True)
        message = field("Write a message", lines=2)
        kind = dropdown("Post as", ["Chat", "Tip", "Update", "Job"])
        kind.value = "Chat"
        link = field("Link (https://...)", I.LINK)
        seen = {"ids": None}

        def load():
            return (sb.table("joxicode_chat").select("*").order("id", desc=True)
                    .limit(60).execute().data or [])[::-1]

        def remove(m):
            sb.table("joxicode_chat").delete().eq("id", m["id"]).execute()
            draw(load())

        def bubble(m):
            own, news = m["user_id"] == uid(), m["kind"] != "Chat"
            rows = [text(m["author"] if not news else f"{m['kind']} · {m['author']}", 11, BLUE, True),
                    text(m["body"], 14)]
            if m.get("link"):
                rows.append(link_button("Open link", m["link"], I.OPEN_IN_NEW))
            if own or admin:
                rows.append(ft.TextButton("Delete", on_click=lambda e: remove(m)))
            return ft.Container(column(rows, tight=True), padding=12, border_radius=16,
                                bgcolor="#FFF4D6" if news else "#D6E8FF" if own else "#EEF2F7")

        def draw(items):
            ids = [m["id"] for m in items]
            if ids != seen["ids"]:
                seen["ids"] = ids
                feed.controls = [bubble(m) for m in items] or [text("Say hello to the community.", color=MUTED)]
                page.update()

        def send():
            body, url = (message.value or "").strip(), (link.value or "").strip()
            if not body:
                return
            if url and not url.startswith("https://"):
                return toast("The link must start with https://", True)
            try:
                sb.table("joxicode_chat").insert({"user_id": uid(), "body": body[:1000],
                    "kind": kind.value if admin else "Chat", "link": url or None}).execute()
                message.value = link.value = ""
                draw(load())
                page.update()
            except Exception as exc:
                toast(f"Could not send: {exc}", True)

        shell([header("Network", "Live community chat. Be respectful."), card(feed),
               card(*([kind, link] if admin else []), message, button("Send", send, icon=I.SEND))],
              3 if admin else 2)
        here = page.navigation_bar

        async def listen():
            while page.navigation_bar is here:  # stops when the user leaves this screen
                try:
                    draw(await asyncio.to_thread(load))
                except Exception as exc:
                    print("Chat error:", exc)
                await asyncio.sleep(3)

        page.run_task(listen)

    # ---------- paid network ----------
    FEE = parse_amount(env("NETWORK_FEE")) or 1000
    REWARD = parse_amount(env("REFERRAL_REWARD")) or 200

    def rows(table, order="created_at", **match):
        try:
            q = sb.table(table).select("*")
            for k, v in match.items():
                q = q.eq(k, v)
            return q.order(order, desc=True).limit(200).execute().data or []
        except Exception as exc:
            toast(f"Could not load: {str(exc)[:90]}", True)
            return []

    def run(action, ok, then=None):
        try:
            action()
        except Exception as exc:
            return toast(f"Could not do that: {str(exc)[:120]}", True)
        if then:
            then()
        toast(ok)

    def rpc(name, args, ok, then):
        run(lambda: sb.rpc(name, args).execute(), ok, then)

    def names():
        return {p["id"]: p.get("full_name") or p.get("username") or "Member"
                for p in rows("joxicode_profiles")}

    def expiry():
        found = rows("joxicode_network_members", "expires_at", user_id=uid())
        if not found:
            return None
        end = datetime.fromisoformat(found[0]["expires_at"].replace("Z", "+00:00"))
        return end if end > datetime.now(timezone.utc) else None

    def post_card(p, admin=False):
        extra = []
        if p.get("image_url"):
            extra.append(ft.Image(src=p["image_url"], height=160, fit=ft.BoxFit.COVER, border_radius=12))
        if p.get("link"):
            extra.append(link_button("Open link", p["link"], I.OPEN_IN_NEW))
        if admin:
            extra.append(button("Delete", lambda: run(
                lambda: sb.table("joxicode_network_posts").delete().eq("id", p["id"]).execute(),
                "Deleted.", show_network), False))
        return card(text(p["kind"].upper(), 11, "#1D4ED8", True), text(p["title"], 17, bold=True),
                    text(p.get("body") or "", 14), *extra)

    def subscribe():
        def go():
            mine = rows("joxicode_orders", user_id=uid(), kind="network")
            order = next((o for o in mine if o["status"] == "unpaid"), None)
            if any(o["status"] == "submitted" for o in mine):
                return toast("Your payment is waiting for approval.")
            if not order:
                order = sb.table("joxicode_orders").insert({
                    "user_id": uid(), "kind": "network", "price": FEE,
                    "title": f"Network 30 days #{len(mine) + 1}"}).execute().data[0]
            show_payment(order)
        try:
            go()
        except Exception as exc:
            toast(f"Could not start: {str(exc)[:120]}", True)

    def show_network():
        if state["admin"]:
            return admin_home()
        end = expiry()
        content = ([header("Network", f"Active until {end:%d %B %Y}"),
                    button("AI search", show_network_ai, icon=I.AUTO_AWESOME),
                    button("Renew 30 days", subscribe, False)] if end else
                   [header("Network", "AI search for jobs, communities and news."),
                    card(text(f"{money(FEE)} for 30 days", 22, bold=True),
                         button("Subscribe", subscribe, icon=I.STAR))])
        shell(content, 1)

    def admin_home():
        shell([header("Network control"),
               button("Payments to approve", show_net_requests, icon=I.PAYMENTS),
               button("Subscribers", show_net_members, False, I.PEOPLE),
               button("AI search", show_network_ai, False, I.AUTO_AWESOME)], 3)

    def show_net_requests():
        who = names()
        done = {g["order_id"] for g in rows("joxicode_network_grants")}
        pending = [o for o in rows("joxicode_orders", kind="network")
                   if o["status"] in ("submitted", "paid") and str(o["id"]) not in done]
        refs = {p.get("order_id"): p.get("reference") for p in rows("joxicode_payment_submissions")}
        shell([header("Approve access", "Confirm the money is in your bank first."), *records(
            pending, lambda o: card(
                text(who.get(o["user_id"], "Member"), bold=True),
                text(f"{money(o['price'])} | reference {refs.get(o['id'], '-')}", 13),
                button("Payment confirmed: give 30 days", lambda o=o: rpc(
                    "joxicode_approve_network", {"p_order": str(o["id"]), "p_reward": REWARD},
                    "Access given.", show_net_requests))), "Nothing to approve.")], 3)

    def show_net_members():
        who = names()

        def change(user, days):
            rpc("joxicode_set_access", {"p_user": user, "p_days": days}, "Updated.", show_net_members)

        shell([header("Subscribers"), *records(
            rows("joxicode_network_members", "expires_at"), lambda m: card(
                text(who.get(m["user_id"], "Member"), bold=True),
                text(f"Expires {m['expires_at'][:10]}", 13),
                button("Add 30 bonus days", lambda m=m: change(m["user_id"], 30), False),
                button("Remove access", lambda m=m: change(m["user_id"], 0), False)),
            "No subscribers yet.")], 3)

    def show_net_referrals():
        who = names()

        def give(r, how):
            rpc("joxicode_reward", {"p_user": r["user_id"], "p_how": how}, "Recorded.", show_net_referrals)

        def item(r):
            actions = [button("I have paid cash", lambda: give(r, "cash"), False),
                       button("Give 30 bonus days", lambda: give(r, "days"), False)]
            return card(
                text(f"{who.get(r['referrer'], 'Member')} invited {who.get(r['user_id'], 'Member')}", bold=True),
                text(f"{r['status']} {r.get('paid_as') or ''} | {money(r.get('reward') or 0)}", 13),
                *(actions if r["status"] == "earned" else []))

        shell([header("Referrals"), *records(rows("joxicode_referrals"), item, "No referrals yet.")], 3)

    # ---------- services, history, reward, legal ----------
    def wa(message):
        return "https://wa.me/2349060822880?text=" + urllib.parse.quote(message)

    def show_network_ai():
        query = field("What are you looking for?", I.SEARCH)
        results = column([])

        def show(controls):
            results.controls = controls
            results.update()

        def run_search(search):
            words = (query.value or "").strip()[:200]
            if len(words) < 3:
                return toast("Type what you want to find.", True)
            if not env("OPENROUTER_API_KEY"):
                return toast("AI search is not set up yet.", True)

            async def go():
                try:
                    sb.rpc("joxicode_ai_use").execute()  # subscription and daily limit
                except Exception as exc:
                    return show([card(text(getattr(exc, "message", None) or str(exc)[:120], color=RED))])
                try:
                    found = await asyncio.to_thread(search, words)
                except Exception as exc:
                    print("AI search:", exc)
                    return show([card(text("Search is busy. Wait a moment and try again.", color=RED))])
                show([card(text(name, bold=True), text(info, 12, MUTED),
                           *([link_button("Open", url, I.OPEN_IN_NEW)] if url else []))
                      for name, info, url in found] or [card(text("No results. Try other words.", color=MUTED))])

            show([ft.ProgressBar(color=BLUE), text("AI is searching...", 13, MUTED)])
            page.run_task(go)

        shell([header("AI search", "Remote jobs, communities and news."), query,
               ft.Row(spacing=8, controls=[
                   ft.Container(
                       expand=True, height=72, bgcolor=BLUE, border_radius=14, ink=True,
                       on_click=lambda e, search=search: run_search(search),
                       content=ft.Column(
                           spacing=4, alignment=ft.MainAxisAlignment.CENTER,
                           horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                           controls=[ft.Icon(icon, color=WHITE, size=22),
                                     ft.Text(label, size=12, color=WHITE, weight=ft.FontWeight.BOLD,
                                             max_lines=1, no_wrap=True)]))
                   for label, icon, search in [("Jobs", I.WORK, search_jobs),
                                               ("Communities", I.GROUPS, search_communities),
                                               ("News", I.NEWSPAPER, search_news)]]),
               text("Check every result yourself. Never pay anyone to get a job.", 12, MUTED),
               results], 1)

    def show_varsity():
        fee = parse_amount(env("VARSITY_FEE")) or 3000
        end = rows("joxicode_varsity_members", "expires_at", user_id=uid())
        active = state["admin"] or bool(end and datetime.fromisoformat(
            end[0]["expires_at"].replace("Z", "+00:00")) > datetime.now(timezone.utc))

        def subscribe():
            try:
                mine = rows("joxicode_orders", user_id=uid(), kind="varsity")
                if any(o["status"] == "submitted" for o in mine):
                    return toast("Your payment is waiting for approval.")
                order = next((o for o in mine if o["status"] == "unpaid"), None)
                if not order:
                    order = sb.table("joxicode_orders").insert({
                        "user_id": uid(), "kind": "varsity", "price": fee,
                        "title": f"Varsity 30 days #{len(mine) + 1}"}).execute().data[0]
                show_payment(order)
            except Exception as exc:
                toast(f"Could not start: {str(exc)[:100]}", True)

        if not active:
            return shell([header("Varsity", "Learn any tech or digital skill with AI."),
                          card(text(f"{money(fee)} for 30 days", 22, bold=True),
                               text("A roadmap for your level, free courses and certification options."),
                               button("Subscribe", subscribe, icon=I.STAR),
                               text("Access opens after we confirm your payment.", 12, MUTED))], 1)

        topic = field("What do you want to learn?", I.SEARCH)
        level = dropdown("Your level", ["Beginner", "Intermediate", "Advanced"])
        level.value = "Beginner"
        results = column([])

        def show(controls):
            results.controls = controls
            results.update()

        def found(plan):
            def offer(c, extra=""):
                return card(text(c.get("title"), bold=True),
                            text(f"{c.get('provider')} {extra}", 12, MUTED),
                            link_button("Find it", course_link(c.get("provider"), c.get("title")), I.OPEN_IN_NEW))

            return [header("Your roadmap"),
                    *[card(text(f"{n}. {r.get('step')}", 16, bold=True), text(r.get("goal"), 13),
                           text(f"Practice: {r.get('practice')}", 13, BLUE))
                      for n, r in enumerate(plan.get("roadmap", []), 1)],
                    header("Free courses to try"), *[offer(c) for c in plan.get("courses", [])],
                    header("Certification options", "Confirm price and availability on the provider's site."),
                    *[offer(c, f"| {c.get('cost', 'Check')}") for c in plan.get("certificates", [])]]

        def search():
            words = (topic.value or "").strip()[:200]
            if len(words) < 3:
                return toast("Type what you want to learn.", True)
            if not env("OPENROUTER_API_KEY"):
                return toast("AI search is not set up yet.", True)

            async def go():
                try:
                    sb.rpc("joxicode_varsity_use").execute()  # subscription and daily limit
                except Exception as exc:
                    return show([card(text(getattr(exc, "message", None) or str(exc)[:120], color=RED))])
                try:
                    show(found(await asyncio.to_thread(learning_plan, words, level.value)))
                except Exception as exc:
                    print("AI learning:", exc)
                    show([card(text("The AI is busy. Please try again.", color=RED))])

            show([ft.ProgressBar(color=BLUE), text("Building your plan...", 13, MUTED)])
            page.run_task(go)

        topic.on_submit = lambda e: search()
        shell([header("Varsity", "Choose your level, type what you want to learn and press Enter."),
               level, topic, button("Build my plan", search, icon=I.AUTO_AWESOME), results], 1)

    def show_project_ai(idea=""):
        talk = state.setdefault("chat", [])
        feed, status = column([]), column([])
        message = field("Describe your idea, problem or project", lines=2)
        message.value = idea
        busy = []

        def draw():
            feed.controls = [ft.Container(
                ft.Text(t, color=NAVY, selectable=True), padding=12, border_radius=14,
                bgcolor="#D6E8FF" if who == "You" else WHITE) for who, t in talk]

        def ask(prompt, done):
            day = ("chat", uid(), datetime.now().date())
            if busy:
                return
            if not env("OPENROUTER_API_KEY"):
                return toast("The AI assistant is not set up yet.", True)
            if NET_CACHE.get(day, 0) >= 15:
                return toast("Daily chat limit reached. Try again tomorrow.", True)
            NET_CACHE[day] = NET_CACHE.get(day, 0) + 1
            busy.append(True)
            status.controls = [ft.ProgressBar(color=BLUE)]
            status.update()

            async def go():
                try:
                    done(await asyncio.to_thread(ai_ask, prompt))
                except Exception as exc:
                    print("Project AI:", exc)
                    toast("The AI is busy. Please try again.", True)
                finally:
                    busy.clear()
                    status.controls = []
                    page.update()

            page.run_task(go)

        def transcript():
            return "\n".join(f"{who}: {t}" for who, t in talk)[-6000:]

        def send():
            words = (message.value or "").strip()[:1000]
            if not words:
                return toast("Type your message.", True)

            def done(reply):
                if not reply:
                    raise ValueError("empty reply")
                talk.extend([("You", words), ("Assistant", reply)])
                message.value = ""
                draw()

            ask("You are the Joxicode project assistant. Help the client shape a software or digital "
                "project. Reply briefly in plain text, suggest features and ask at most one question. "
                "Never state prices or delivery dates. When the idea is clear, tell them to tap "
                f"Send request.\n{transcript()}\nYou: {words}\nAssistant:", done)

        def submit():
            if not talk:
                return toast("Chat about your project first.", True)

            def done(brief):
                if not brief:
                    raise ValueError("empty brief")
                try:
                    row = sb.table("joxicode_project_requests").insert({
                        "user_id": uid(), "project_type": "AI planned project", "details": brief,
                        "status": "submitted"}).execute().data[0]
                except Exception as exc:
                    return toast(f"Could not send: {str(exc)[:100]}", True)
                talk.clear()
                notify_admins("New project request", brief[:150])
                purchase("project", f"Project review #{str(row['id'])[:8]}", review_fee())

            ask("Write a clear project brief from this chat: goal, users, main features and notes. "
                f"Plain text, under 250 words, only what was discussed.\n{transcript()}", done)

        def restart():
            talk.clear()
            draw()
            page.update()

        draw()
        shell([header("Project assistant", "Chat until the idea is right, then send your request."),
               feed, status, message, button("Send message", send, icon=I.SEND),
               button(f"Send request - review fee {money(review_fee())}", submit, False, I.OUTBOX),
               button("Start over", restart, False),
               text("Your chat is processed by AI providers. Do not type passwords or private details.",
                    12, MUTED)], 1)

    def review_fee():
        return parse_amount(env("PROJECT_REVIEW_FEE")) or 2000

    def notify_admins(title, message):
        try:  # a failed notice must not stop the request
            ids = admin_ids()
            if ids:
                sb.table("joxicode_notifications").insert(
                    [{"user_id": i, "title": title, "message": message} for i in ids]).execute()
        except Exception as exc:
            print("Admin notice:", exc)

    def review_paid(x):
        found = rows("joxicode_orders", title=f"Project review #{str(x['id'])[:8]}")
        return any(o["status"] == "paid" for o in found)

    def send_to_support(message):
        try:
            sb.table("joxicode_support_tickets").insert(
                {"user_id": uid(), "subject": "Support", "message": message, "status": "open"}).execute()
        except Exception as exc:
            return toast(f"Could not send: {str(exc)[:100]}", True)
        notify_admins("New message from a user", message[:150])
        toast("Sent to admin. Replies appear under Support.")

    def show_feedback():
        message = field("Your feedback about the app", lines=4)

        def send():
            body = (message.value or "").strip()
            if not body:
                return toast("Type your feedback.", True)
            send_to_support(f"App feedback: {body}")
            message.value = ""
            message.update()

        shell([header("App feedback"), card(message, button("Send", send, icon=I.SEND)),
               button("See replies", show_support, False, I.SUPPORT_AGENT)], 4)

    def show_services():
        shell([header("Service", "Choose what you need."), *[
            nav_card(icon, title, about, lambda n=n: nav(n)) for icon, title, about, n in [
                (I.SCHOOL, "Varsity", "AI roadmaps, free courses and certification options.", "show_varsity"),
                (I.WORK, "Project", "Request a website, app or system.", "show_projects"),
                (I.GROUPS, "Network", "AI search for jobs, communities and news.", "show_network")]]], 1)

    HISTORY = {"varsity": ("Varsity", I.SCHOOL), "project": ("Project", I.WORK),
               "certificates": ("Certificates", I.WORKSPACE_PREMIUM),
               "network": ("Network", I.GROUPS), "reward": ("Reward", I.CARD_GIFTCARD),
               "pending": ("Pending orders", I.SCHEDULE), "payments": ("Payments", I.PAYMENTS)}

    def history_items(key):
        if key == "certificates":
            return [r for r in fetch("joxicode_progress", True) if r.get("finished")]
        if key == "project":
            return fetch("joxicode_project_requests", True)
        if key == "reward":
            return rows("joxicode_rewards", referrer=uid())
        if key == "payments":
            return fetch("joxicode_payment_submissions", True)
        orders = fetch("joxicode_orders", True)
        if key == "pending":
            return [o for o in orders if o["status"] != "paid" and o["kind"] != "ebook"]
        kinds = ("varsity", "lesson", "offline") if key == "varsity" else ("network",)
        return [o for o in orders if o["status"] == "paid" and o["kind"] in kinds]

    def view_record(title, r):
        body = "\n".join(f"{k.replace('_', ' ').title()}: {v}" for k, v in r.items()
                         if v not in (None, "") and not k.endswith("id") and k != "referrer")
        page.show_dialog(ft.AlertDialog(
            title=ft.Text(title), content=ft.Column([ft.Text(body, selectable=True)],
                                                    scroll=ft.ScrollMode.AUTO, tight=True),
            actions=[ft.TextButton("Close", on_click=lambda e: page.pop_dialog())]))

    def show_history():
        cards = []
        for key, (title, icon) in HISTORY.items():
            count = len(history_items(key))
            cards.append(nav_card(icon, title, f"{count} record{'' if count == 1 else 's'}",
                                  lambda key=key: show_history_section(key)))
        shell([header("History", "Choose a section."), *cards], 2)

    def show_history_section(key):
        title = HISTORY[key][0]

        def cancel(o):
            try:
                done = sb.table("joxicode_orders").delete().eq("id", o["id"]).eq("status", "unpaid").execute()
            except Exception as exc:
                return toast(f"Could not cancel: {str(exc)[:90]}", True)
            if not done.data:
                return toast("Could not cancel. Please contact support.", True)
            show_history_section(key)
            toast("Order cancelled.")

        def item(r):
            actions = [button("View", lambda: view_record(title, r), False, I.VISIBILITY)]
            if key == "certificates":
                name, info = r["title"], "Course completed"
                actions += [button("Get certificate", lambda: show_certificate(r["item_id"])),
                            button("Review course", lambda: show_course(r["item_id"]), False)]
            elif key == "project":
                name, info = r.get("project_type"), str(r.get("status", "")).replace("_", " ")
                if r.get("status") == "quoted":
                    actions.append(button("Review quotation", lambda: show_accept(r)))
                actions.append(button("Open project", show_projects, False))
            elif key == "reward":
                name, info = money(r["amount"]), f"{r.get('service')} | {r['status']}"
                if r["status"] == "due":
                    actions.append(button("Request payout", lambda: send_to_support(
                        f"Payout request: {money(r['amount'])} for {r.get('service')}"), False, I.PAYMENTS))
            elif key == "payments":
                name, info = money(r.get("amount")), f"{r.get('purpose')} | {r.get('status')}"
                actions.append(button("Ask support", lambda: send_to_support(
                    f"Payment question. Reference: {r.get('reference')}"), False, I.CHAT))
            else:
                name, info = r["title"], f"{money(r.get('price'))} | {r['status']}"
                if r["status"] == "unpaid":
                    actions += [button("Complete payment", lambda: show_payment(r)),
                                confirm("Cancel order", lambda: cancel(r))]
                elif r["status"] != "paid":
                    actions.append(button("Contact support", show_support, False))
                elif r.get("kind") == "varsity":
                    actions.append(button("Open Varsity", lambda: nav("show_varsity")))
                elif key == "network":
                    actions.append(button("Open Network", lambda: nav("show_network")))
                elif r.get("item_id"):
                    actions.append(button("Open course", lambda: show_learn(r["item_id"], r["title"])))
            return card(text(name, bold=True),
                        text(f"{info} | {str(r.get('created_at'))[:10]}", 13, MUTED),
                        ft.Row(actions, wrap=True))

        shell([header(title, "History"), *records(history_items(key), item, "Nothing here yet.")], 2)

    def reward_rows():
        try:
            return sb.table("joxicode_rewards").select("*").order("id", desc=True).limit(200).execute().data or []
        except Exception as exc:
            toast(f"Could not load rewards: {str(exc)[:90]}", True)
            return []

    def show_reward():
        mine = [r for r in reward_rows() if r["referrer"] == uid()]
        due = sum(float(r["amount"]) for r in mine if r["status"] == "due")
        paid = sum(float(r["amount"]) for r in mine if r["status"] == "paid")
        code = uid()[:8]
        friend = field("Have a friend's code? (new customers)")

        def use():
            try:
                sb.rpc("joxicode_use_code", {"p_code": friend.value or ""}).execute()
            except Exception as exc:
                return toast(f"Code not saved: {str(exc)[:90]}", True)
            toast("Code saved.")

        invite = f"Join Joxicode {env('APP_URL')} and use my code {code} when you sign up."
        shell([header("Reward", "Earn 10% on Network, Varsity and project review; 5% on project work (max N20,000)."),
               card(text("To be paid", 13, MUTED), text(money(due), 28, BLUE, True),
                    text(f"Already paid: {money(paid)}", 13, MUTED),
                    *([button("Request payout", lambda: send_to_support(
                        f"Payout request. Code {code}, amount {money(due)}"), False, I.PAYMENTS)] if due else [])),
               card(text("Your code", 13, MUTED), ft.Text(code, size=24, selectable=True),
                    link_button("Invite on WhatsApp", "https://wa.me/?text=" + urllib.parse.quote(invite), I.SHARE)),
               card(friend, button("Use code", use, False)),
               *[card(text(money(r["amount"]), bold=True), text(f"{r['status']} | {r['created_at'][:10]}", 13, MUTED))
                 for r in mine]])

    def show_admin_reward():
        who = {u["id"]: u.get("full_name") or u.get("username") or "Member" for u in members()}

        def pay(r):
            try:
                done = sb.table("joxicode_rewards").update({"status": "paid"}).eq("id", r["id"]).eq(
                    "status", "due").execute()
            except Exception as exc:
                return toast(f"Could not save: {exc}", True)
            if done.data:
                notify([r["referrer"]], "Referral reward paid", f"{money(r['amount'])} has been paid to you.")
            show_admin_reward()

        shell([header("Rewards", "Send the cash first, then mark it paid."), *records(
            reward_rows(), lambda r: card(
                text(f"{who.get(r['referrer'], 'Member')}: {money(r['amount'])}", bold=True),
                text(f"Invited {who.get(r['user_id'], 'Member')} | {r['status']}", 13, MUTED),
                *([button("I have paid cash", lambda r=r: pay(r))] if r["status"] == "due" else [])),
            "No rewards yet.")])

    LEGAL = {
        "Privacy Policy": "AI search words are sent to OpenRouter and its model providers, which may log them, and to news sources. Do not type private details. We collect your name, username, email, orders, payment references, project details, "
            "messages and referral records to run your account and services. Our hosting and database "
            "providers process this data for us. We do not sell it. Never send your PIN, password or OTP. "
            "You may ask to see, correct or delete your data through Help and support, subject to records "
            "the law requires us to keep.",
        "Terms of Use": "Give accurate details and keep your password safe. Do not share or resell course "
            "materials, abuse other members or post unlawful content. We may disable accounts that break "
            "these terms. Project work follows the quotation you accept. A certificate confirms course "
            "completion and is not a government accreditation. We do not guarantee jobs or income.",
        "Payments and Refunds": "Pay only to the account shown in the app. Access starts after we confirm "
            "payment. If you paid twice, paid the wrong amount or did not receive the service, contact "
            "support within 7 days for review and any refund due.",
        "Referral Terms": "You earn a cash bonus on verified payments by a new customer: 10% on Network, "
            "Varsity and project review fees, and 5% on project payments up to N20,000 each, when they "
            "used your code. No bonus for referring yourself, unverified or refunded payments, or fraud. "
            "Request payout in the app. We may change the rate for future payments.",
        "About Joxicode": "Joxicode Technologies. Learn. Build. Earn. Contact us on WhatsApp 09060822880.",
    }

    def show_legal(name):
        shell([header(name), card(text(LEGAL[name], 14)), button("Close", go_back, False, I.CLOSE)])

    async def install_reminder():
        """Remind signed-in users to add Joxicode to their phone, at most every 30 minutes."""
        import time

        async def never(e):
            await prefs.set("joxi_no_install", "yes")
            page.pop_dialog()

        while True:
            await asyncio.sleep(60)
            try:
                if not state["user"] or state["admin"]:
                    continue
                if await prefs.get("joxi_no_install"):
                    return
                if time.time() - float(await prefs.get("joxi_install_shown") or 0) < 1800:
                    continue
                await prefs.set("joxi_install_shown", str(time.time()))
                def steps(device, lines):
                    return ft.Container(
                        padding=12, border_radius=14, bgcolor="#F4F7FB",
                        content=ft.Column(spacing=8, tight=True, controls=[
                            text(device, 14, bold=True),
                            *[ft.Row(vertical_alignment=ft.CrossAxisAlignment.START, controls=[
                                ft.Container(ft.Text(str(n), size=12, color=WHITE), width=22, height=22,
                                             bgcolor=BLUE, border_radius=11, alignment=ft.Alignment.CENTER),
                                ft.Text(line, size=13, color=NAVY, expand=True)])
                              for n, line in enumerate(lines, 1)]]))

                banner = ft.Container(
                    gradient=gradient(), border_radius=18, padding=16,
                    content=ft.Column(
                        tight=True, spacing=6, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[logo_control(56), wordmark(24),
                                  text("Learn. Build. Earn.", 13, CYAN)]))
                page.show_dialog(ft.AlertDialog(
                    content=ft.Column(
                        tight=True, spacing=12, width=320, scroll=ft.ScrollMode.AUTO,
                        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
                        controls=[
                            banner,
                            text("Open Joxicode from your home screen, just like an app.", 13, MUTED),
                            steps("Android (use Chrome)", [
                                "Tap the three dots (\u22ee) at the top right.",
                                "Tap Add to Home screen or Install app.",
                                "Tap Install, then find Joxicode on your phone."]),
                            steps("iPhone (use Safari)", [
                                "Tap the Share button.",
                                "Tap Add to Home Screen.",
                                "Tap Add."])]),
                    actions=[*([ft.TextButton("Download app", url=env("APK_URL"))] if env("APK_URL") else []),
                             ft.TextButton("Don't show again", on_click=never),
                             button("Got it", page.pop_dialog)]))
            except Exception as exc:
                print("Install reminder stopped:", exc)
                return

    def latest_tickets():
        return (sb.table("joxicode_support_tickets").select("*")
                .order("created_at", desc=True).limit(10).execute().data or [])

    async def admin_alerts():
        """Tell a signed-in admin when a new user message arrives."""
        known = None
        while True:
            await asyncio.sleep(15)
            try:
                if not state["user"] or not state["admin"]:
                    known = None
                    continue
                ids = {t["id"] for t in await asyncio.to_thread(latest_tickets)}
                if known is not None and ids - known:
                    toast("New user message. Open Operation, then Support.")
                known = ids
            except Exception as exc:
                print("Admin alerts:", exc)

    # ---------- startup ----------
    async def start():
        brand_screen(
            logo_control(110),
            wordmark(36),
            text("Learn. Build. Earn.", 14, CYAN),
            ft.ProgressBar(width=180, color=CYAN),
        )
        try:
            if not await resume():
                show_auth(bool(state["ref"]))
        except Exception as exc:
            print("Visitor disconnected during startup:", exc)

    screens.update({k: v for k, v in locals().items() if inspect.isfunction(v)})

    page.run_task(start)
    page.run_task(admin_alerts)
    page.run_task(install_reminder)


if __name__ == "__main__":
    ft.run(main, upload_dir=UPLOAD_DIR)