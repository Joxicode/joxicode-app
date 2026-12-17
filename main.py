import asyncio
import os
from datetime import datetime, timezone

import flet as ft
from dotenv import load_dotenv
from supabase import create_client

from logo import (BLUE, CYAN, NAME, NAVY, WHITE, gradient, hero,
                  logo_control, logo_with_brand)

load_dotenv()
MUTED, BG, RED, GREEN = "#64748B", "#F4F7FB", "#B42318", "#126B45"
I = ft.Icons


def env(key, default=""):
    return os.getenv(key, default).strip()


def money(value):
    try:
        return f"₦{float(value):,.2f}"
    except (TypeError, ValueError):
        return f"₦{value}"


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
    state = {"user": None, "profile": {}, "admin": False}

    # ---------- components ----------
    def toast(message, error=False):
        page.show_dialog(ft.SnackBar(ft.Text(message, color=WHITE),
                                     bgcolor=RED if error else GREEN))

    def text(value, size=14, color=NAVY, bold=False):
        return ft.Text(str(value), size=size, color=color,
                       weight=ft.FontWeight.BOLD if bold else None)

    def field(label, icon=None, password=False, lines=1):
        return ft.TextField(
            label=label, prefix_icon=icon, password=password,
            can_reveal_password=password, multiline=lines > 1, min_lines=lines,
            border_radius=14, filled=True, bgcolor=WHITE, border_color="#D8E1EC")

    def dropdown(label, values):
        return ft.Dropdown(label=label, border_radius=14, options=[
            ft.DropdownOption(key=v, text=v) for v in values])

    def button(label, action, primary=True, icon=None):
        return ft.Button(
            content=text(label, color=WHITE if primary else NAVY, bold=True),
            icon=icon, on_click=lambda e: action(),
            style=ft.ButtonStyle(bgcolor=BLUE if primary else "#E8F0FC",
                                 icon_color=WHITE if primary else NAVY,
                                 shape=ft.RoundedRectangleBorder(radius=14), padding=16))

    def column(controls, **kw):
        return ft.Column(controls, spacing=12,
                         horizontal_alignment=ft.CrossAxisAlignment.STRETCH, **kw)

    def card(*controls):
        return ft.Container(column(list(controls), tight=True), padding=18,
                            bgcolor=WHITE, border_radius=20,
                            border=ft.Border.all(1, "#E6ECF3"))

    def header(title, subtitle=""):
        rows = [text(title, 23, bold=True)]
        if subtitle:
            rows.append(text(subtitle, 13, MUTED))
        return ft.Column(rows, spacing=4)

    def stat(icon, label, value):
        return ft.Container(card(ft.Icon(icon, color=BLUE), text(value, 24, bold=True),
                                 text(label, 12, MUTED)), col=6)

    def records(items, render, empty):
        return [render(x) for x in items] or [card(text(empty, color=MUTED))]

    # ---------- data ----------
    def uid():
        return getattr(state["user"], "id", None)

    def fetch(table, mine=False, status=None):
        try:
            query = sb.table(table).select("*")
            if mine:
                query = query.eq("user_id", uid())
            if status:
                query = query.eq("status", status)
            return query.order("created_at", desc=True).limit(100).execute().data or []
        except Exception as exc:
            print(f"Fetch error ({table}):", exc)
            toast("Could not load some records. Please try again.", True)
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
            await asyncio.sleep(0.05)
            control.opacity, control.offset = 1, ft.Offset(0, 0)
            control.update()

        page.run_task(play)

    def screen(control, bg=BG):
        page.controls.clear()
        page.navigation_bar = None
        page.bgcolor = bg
        page.add(control)

    def brand_screen(*controls):
        box = ft.Container(
            expand=True, gradient=gradient(), alignment=ft.Alignment.CENTER,
            content=ft.Column(list(controls), tight=True, spacing=22,
                              horizontal_alignment=ft.CrossAxisAlignment.CENTER))
        screen(box, NAVY)
        reveal(box.content)

    def shell(controls, tab=0):
        admin = state["admin"]
        if admin:
            tabs = [(I.DASHBOARD, "Home", show_admin), (I.PAYMENTS, "Payments", show_admin_payments),
                    (I.FORUM, "Support", show_admin_tickets), (I.TUNE, "Operations", show_operations),
                    (I.PERSON, "Account", show_account)]
        else:
            tabs = [(I.HOME, "Home", show_home),
                    (I.SCHOOL, "Lessons", lambda: show_catalog("joxicode_lessons")),
                    (I.MENU_BOOK, "Ebooks", lambda: show_catalog("joxicode_ebooks")),
                    (I.WORK, "Projects", show_projects), (I.PERSON, "Account", show_account)]
        unread = 0 if admin else len([n for n in fetch("joxicode_notifications", True)
                                      if not n.get("is_read")])
        due = len(reminders())

        def icon(glyph, tip, action, count=0):
            return ft.IconButton(icon=glyph, tooltip=tip, icon_color=WHITE,
                                 badge=str(count) if count else None,
                                 on_click=lambda e: action())

        p = state["profile"]
        top = ft.Container(
            gradient=gradient(), padding=14,
            border_radius=ft.BorderRadius.only(bottom_left=24, bottom_right=24),
            content=ft.Row(spacing=4, controls=[
                logo_control(40),
                ft.Column(expand=True, spacing=0, controls=[
                    ft.Text(f"Hi, {p.get('username') or 'there'}", color=WHITE, size=16,
                            max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
                    text("Admin" if admin else "Member", 11, CYAN)]),
                icon(I.NOTIFICATIONS_OUTLINED, "Notifications", show_notifications, unread),
                icon(I.ALARM, "Reminders", show_reminders, due),
                icon(I.SUPPORT_AGENT, "Support",
                     show_admin_tickets if admin else show_support),
            ]))
        body = ft.Container(column(controls, scroll=ft.ScrollMode.AUTO),
                            expand=True, padding=16)
        screen(ft.SafeArea(expand=True, content=ft.Column([top, body], spacing=0)))
        page.navigation_bar = ft.NavigationBar(
            selected_index=tab, bgcolor=WHITE, indicator_color="#D6E8FF",
            destinations=[ft.NavigationBarDestination(icon=g, label=n) for g, n, _ in tabs],
            on_change=lambda e: tabs[e.control.selected_index][2]())
        page.update()
        reveal(body)

    # ---------- authentication ----------
    def show_auth(signup=False):
        full = field("Full name", I.BADGE_OUTLINED)
        user = field("Username", I.PERSON_OUTLINE)
        email = field("Email address", I.MAIL_OUTLINE)
        password = field("Password", I.LOCK_OUTLINE, password=True)

        def submit():
            if not sb:
                return toast("Set SUPABASE_URL and SUPABASE_ANON_KEY.", True)
            needed = [email, password] + ([full, user] if signup else [])
            if not all(f.value for f in needed):
                return toast("Fill in all the fields.", True)
            if signup and len(password.value) < 8:
                return toast("Use at least 8 characters for your password.", True)
            creds = {"email": email.value.strip(), "password": password.value}
            try:
                if signup:
                    creds["options"] = {"data": {"username": user.value.strip(),
                                                 "full_name": full.value.strip()}}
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
            gradient=gradient(), padding=24,
            border_radius=ft.BorderRadius.only(bottom_left=36, bottom_right=36),
            content=ft.Column(horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                logo_control(62), hero(280),
                text("Learn. Build. Monetize.", 22, WHITE, True)]))
        form = card(
            header("Create your account" if signup else "Welcome back",
                   "Join Joxicode" if signup else "Sign in to continue"),
            *([full, user] if signup else []), email, password,
            button("Create account" if signup else "Login", submit),
            ft.TextButton("I already have an account" if signup else "Create an account",
                          on_click=lambda e: show_auth(not signup)))
        page_body = column([top, ft.Container(form, padding=16)],
                           scroll=ft.ScrollMode.AUTO, expand=True)
        screen(ft.SafeArea(expand=True, content=page_body))
        reveal(page_body)

    def load_profile():
        user = state["user"]
        try:
            result = (sb.table("joxicode_profiles").select("*")
                      .eq("id", user.id).maybe_single().execute())
            data = result.data if result else None
            if not data:
                meta = user.user_metadata or {}
                data = {"id": user.id, "role": "user",
                        "username": meta.get("username") or user.email.split("@")[0],
                        "full_name": meta.get("full_name", "")}
                sb.table("joxicode_profiles").upsert(data).execute()
            if not data.get("is_active", True):
                logout()
                return toast("This account is disabled. Contact Joxicode support.", True)
            state.update(profile=data, admin=data.get("role") == "admin")
            go_home()
        except Exception as exc:
            show_auth()
            toast(f"Could not load profile: {exc}", True)

    def logout():
        try:
            sb.auth.sign_out()
        except Exception as exc:
            print("Logout error:", exc)
        state.update(user=None, profile={}, admin=False)
        show_auth()

    def go_home():
        show_admin() if state["admin"] else show_home()
        if not state["admin"] and reminders():
            toast("You have unfinished items. Tap the alarm icon.")

    # ---------- client ----------
    def item_card(x, table=None):
        rows = [text(x.get("title", "Untitled"), 17, bold=True),
                text(x.get("description", ""), 13, MUTED),
                text(money(x.get("price", 0)), 16, BLUE, True)]
        if table:
            rows.append(button("Choose and pay", lambda: purchase(table[9:-1], x.get("title"), x.get("price") or 0)))
        return card(*rows)

    def request_card(x):
        return card(text(x.get("project_type"), bold=True),
                    text(x.get("details", ""), 13, MUTED),
                    text(f"Status: {x.get('status')}", 13, BLUE))

    def show_home():
        mine = fetch("joxicode_orders", True)
        shell([ft.Container(gradient=gradient(), border_radius=22, padding=18, content=column(
                   [hero(240), text("Pick up where you left off", 19, WHITE, True)])),
               *reminder_cards()[:3],
               header("My learning and purchases"),
               *records([o for o in mine if o["status"] != "unpaid"], lambda o: card(
                   text(o["title"], bold=True),
                   text("Access confirmed" if o["status"] == "paid" else "Awaiting verification", 13, BLUE)),
                   "Choose a lesson, ebook or project to get started.")])

    def show_catalog(table):
        lessons = table == "joxicode_lessons"
        shell([header("Lessons" if lessons else "Ebooks"),
               *records(fetch(table), lambda x: item_card(x, table),
                        "Nothing published yet. Check back soon.")],
              1 if lessons else 2)

    def purchase(kind, title, price):
        try:
            found = [o for o in fetch("joxicode_orders", True, "unpaid") if o["title"] == title]
            order = found[0] if found else sb.table("joxicode_orders").insert(
                {"user_id": uid(), "kind": kind, "title": title, "price": price}).execute().data[0]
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
                sb.table("joxicode_payment_submissions").insert({
                    "user_id": uid(), "amount": value, "purpose": order["title"],
                    "reference": ref.value.strip(), "status": "pending",
                    "order_id": order["id"]}).execute()
                sb.table("joxicode_orders").update({"status": "submitted"}).eq("id", order["id"]).execute()
            except Exception as exc:
                return toast(f"Could not submit: {exc}", True)
            show_home()
            toast("Payment sent for verification.")

        shell([header("Pay for " + order["title"], "Transfer first, then send the details."),
               card(text(env("PAYMENT_BANK_NAME", "Your Bank"), bold=True),
                    text(env("PAYMENT_ACCOUNT_NAME", NAME)),
                    ft.Text(env("PAYMENT_ACCOUNT_NUMBER", "Account number not set"),
                            size=24, color=BLUE, selectable=True),
                    text("Never share your PIN, password or OTP.", 12, RED)),
               card(amount, ref, button("I have paid", submit))])

    def show_quote():
        kind = dropdown("Project type", [
            "Desktop application", "Web application", "Mobile application",
            "AI application / automation", "Website / ecommerce", "Other"])
        budget, timeline = field("Budget (optional)"), field("Timeline (optional)")
        details = field("Describe your project", lines=4)

        def submit():
            if not kind.value or not details.value:
                return toast("Choose a type and describe your project.", True)
            insert("joxicode_project_requests", {
                "user_id": uid(), "project_type": kind.value, "budget": budget.value,
                "timeline": timeline.value, "details": details.value,
                "status": "submitted"}, "Project request submitted.", show_home)

        shell([header("Request a quote"),
               card(kind, budget, timeline, details, button("Submit request", submit))], 3)

    def show_support():
        message = field("How can we help?", lines=3)

        def send():
            if not message.value:
                return toast("Type your message.", True)
            insert("joxicode_support_tickets", {"user_id": uid(), "subject": "Support",
                   "message": message.value, "status": "open"}, "Message sent.", show_support)

        shell([header("Support"), card(message, button("Send", send, icon=I.SEND)),
               *[card(text(t.get("message")), text(t.get("reply") or "Awaiting reply", 13, BLUE))
                 for t in fetch("joxicode_support_tickets", True)]])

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

        history = [] if admin else [header("Payment history"), *records(
            fetch("joxicode_payment_submissions", True), lambda x: card(
                text(money(x.get("amount")), bold=True),
                text(f"{x.get('purpose')}: {x.get('status')}", 13, MUTED)), "No payments yet.")]
        shell([header("Account", getattr(state["user"], "email", "")),
               card(full, user, password, button("Save changes", save)),
               *history, button("Logout", logout, False, I.LOGOUT)], 4)

    # ---------- shared ----------
    def show_notifications():
        items = fetch("joxicode_notifications", True)
        if any(not n.get("is_read") for n in items):
            try:
                sb.table("joxicode_notifications").update({"is_read": True}).eq("user_id", uid()).execute()
            except Exception as exc:
                print("Mark read error:", exc)
        shell([header("Notifications"), *records(items, lambda n: card(
            text(n.get("title"), bold=True), text(n.get("message"), 13, MUTED),
            text(str(n.get("created_at"))[:10], 11, MUTED)), "No notifications yet.")])

    def show_reminders():
        shell([header("Reminders"), *(reminder_cards() or
               [card(text("Nothing is waiting for you.", color=MUTED))])])

    # ---------- admin ----------
    def show_admin():
        tables = [(I.PEOPLE, "Users", "profiles"), (I.PAYMENTS, "Payments", "payment_submissions"),
                  (I.WORK, "Projects", "project_requests"), (I.FORUM, "Messages", "support_tickets")]
        shell([header("Control centre", "What needs your attention."),
               ft.ResponsiveRow([stat(g, n, len(fetch("joxicode_" + t))) for g, n, t in tables]),
               *reminder_cards()])

    def publish(table, label):
        title, price = field(f"{label} title"), field("Price (₦)")
        category = field("Category / level (optional)")
        description = field("Description", lines=3)

        def save():
            value = parse_amount(price.value)
            if not title.value or not description.value or value is None or value < 0:
                return toast("Enter a title, valid price and description.", True)
            data = {"title": title.value.strip(), "price": value,
                    "description": description.value.strip(),
                    "category": (category.value or "").strip(),
                    "created_by": uid(), "is_published": True}
            if table == "joxicode_lessons":
                data["level"] = data["category"] or "All levels"
            insert(table, data, f"{label} published.",
                   lambda: notify([], f"New {label.lower()}", data["title"]))

        shell([header(f"Publish {label.lower()}"),
               card(title, price, category, description, button("Publish", save))], 3)

    def broadcast(to=None):
        title, message = field("Title"), field("Message", lines=3)
        who = dropdown("Send to", ["All users"])
        who.options += [ft.DropdownOption(key=u["id"], text=u.get("username"))
                        for u in fetch("joxicode_profiles") if u.get("role") != "admin"]
        who.value = to or "All users"

        def send():
            if not title.value or not message.value:
                return toast("Enter a title and message.", True)
            notify([] if who.value == "All users" else [who.value], title.value, message.value)
            show_operations()

        shell([header("Notice or reminder"), card(who, title, message, button("Send", send))], 3)

    def verify(item):
        try:
            done = (sb.table("joxicode_payment_submissions").update({
                "status": "verified", "reviewed_by": uid(),
                "reviewed_at": datetime.now(timezone.utc).isoformat()})
                .eq("id", item["id"]).eq("status", "pending").execute())
        except Exception as exc:
            return toast(f"Could not verify: {exc}", True)
        if not done.data:
            return toast("Payment was not changed. Refresh and check it.", True)
        if item.get("order_id"):
            try:
                sb.table("joxicode_orders").update({"status": "paid"}).eq("id", item["order_id"]).execute()
            except Exception as exc:
                toast(f"Order not updated: {exc}", True)
        show_admin_payments()
        insert("joxicode_notifications", {
            "user_id": item["user_id"], "title": "Payment verified",
            "message": f"Your payment of {money(item.get('amount'))} has been verified."},
            "Payment verified.")

    def show_admin_payments():
        def render(x):
            pending = x.get("status") == "pending"
            return card(
                text(money(x.get("amount")), 18, bold=True),
                text(f"{x.get('purpose')}, reference {x.get('reference')}", 13, MUTED),
                button("Mark verified", lambda: verify(x)) if pending
                else text(x.get("status"), color=GREEN))

        shell([header("Payments", "Check your bank before verifying."),
               *records(fetch("joxicode_payment_submissions"), render, "No payments yet.")], 1)

    def show_admin_projects():
        shell([header("Project requests"), *records(
            fetch("joxicode_project_requests"), lambda x: card(request_card(x), button(
                "Send update", lambda: broadcast(x["user_id"]), False)), "No requests yet.")], 3)

    def show_admin_tickets():
        def render(t):
            reply = field("Reply", lines=2)
            reply.value = t.get("reply") or ""

            def send():
                try:
                    sb.table("joxicode_support_tickets").update({"reply": reply.value}).eq("id", t["id"]).execute()
                except Exception as exc:
                    return toast(f"Could not reply: {exc}", True)
                notify([t["user_id"]], "Support reply", reply.value)

            return card(text(t.get("message")), reply, button("Send reply", send, False))
        shell([header("Support inbox"), *records(
            fetch("joxicode_support_tickets"), render, "No messages yet.")], 2)

    def show_admin_users():
        shell([header("Users"), *records(
            fetch("joxicode_profiles"),
            lambda x: card(text(x.get("username"), bold=True),
                           text(x.get("full_name", ""), 13, MUTED),
                           text(x.get("role"), 12, BLUE)),
            "No users yet.")], 3)

    def reminders():
        """(text, button label, action) for everything left halfway."""
        if state["admin"]:
            checks = [("joxicode_payment_submissions", "pending", "payment(s) to verify", show_admin_payments),
                      ("joxicode_project_requests", "submitted", "project(s) to review", show_admin_projects)]
            out = [(f"{n} {label}", "Open", go) for t, st, label, go in checks
                   if (n := len(fetch(t, status=st)))]
            n = len([t for t in fetch("joxicode_support_tickets") if not t.get("reply")])
            return out + ([(f"{n} unanswered message(s)", "Open", show_admin_tickets)] if n else [])
        return [(f"You chose {o['title']} but haven't paid yet.", "Continue",
                 lambda o=o: show_payment(o)) for o in fetch("joxicode_orders", True, "unpaid")]

    def reminder_cards():
        return [card(text(msg, bold=True), button(label, go)) for msg, label, go in reminders()]

    def show_projects():
        def render(x):
            return card(request_card(x), button("Pay deposit", lambda: purchase(
                "project", f"{x.get('project_type')} deposit", 0), False))
        shell([header("Projects"), button("Request a quote", show_quote, icon=I.ADD),
               *records(fetch("joxicode_project_requests", True), render, "No projects yet.")], 3)

    def show_operations():
        unpaid = fetch("joxicode_orders", status="unpaid")
        shell([header("Operations"),
               button("Add lesson", lambda: publish("joxicode_lessons", "Lesson"), icon=I.SCHOOL),
               button("Add ebook", lambda: publish("joxicode_ebooks", "Ebook"), icon=I.MENU_BOOK),
               button("Project requests", show_admin_projects, icon=I.WORK),
               button("Send notice or reminder", broadcast, False, I.CAMPAIGN),
               button("Users", show_admin_users, False, I.PEOPLE),
               header("Stopped before paying"),
               *records(unpaid, lambda o: card(text(o["title"], bold=True), button(
                   "Send reminder", lambda: notify([o["user_id"]], "Reminder",
                   f"Complete your payment for {o['title']}."), False)), "No one right now.")], 3)

    def notify(ids, title, message):
        ids = ids or [u["id"] for u in fetch("joxicode_profiles") if u.get("role") != "admin"]
        if ids:
            insert("joxicode_notifications",
                   [{"user_id": i, "title": title, "message": message} for i in ids], "Sent to users.")

    # ---------- startup ----------
    async def start():
        brand_screen(logo_control(128))  # startup screen
        await asyncio.sleep(1.4)
        brand_screen(hero(320), logo_with_brand(72),  # splash screen
                     ft.ProgressBar(width=180, color=CYAN))
        await asyncio.sleep(2)
        show_auth()

    page.run_task(start)


if __name__ == "__main__":
    ft.run(main)
