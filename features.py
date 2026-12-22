"""Varsity, certificates and Network. Uses main.py's own components."""
import io
import urllib.parse
from datetime import date

import flet as ft

from logo import BLUE, LOGO, NAME, NAVY, TAGLINE, hero

KINDS = ["Connection", "Opportunity", "Job", "Tip", "Update"]


def certificate(learner, course):
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas
    out = io.BytesIO()
    w, h = landscape(A4)
    c = canvas.Canvas(out, pagesize=(w, h))
    c.setStrokeColor(BLUE)
    c.setLineWidth(8)
    c.rect(24, 24, w - 48, h - 48)
    c.drawImage(ImageReader(io.BytesIO(LOGO)), w / 2 - 40, h - 135, 80, 80, mask="auto")
    for value, y, size, font in [
            (NAME.upper(), h - 165, 18, "Helvetica-Bold"), (TAGLINE, h - 182, 10, "Helvetica-Oblique"),
            ("CERTIFICATE OF COMPLETION", h - 235, 28, "Helvetica-Bold"),
            ("This certifies that", h - 275, 13, "Helvetica"), (learner, h - 320, 34, "Times-BoldItalic"),
            ("has completed the course", h - 355, 13, "Helvetica"), (course, h - 390, 20, "Helvetica-Bold"),
            (f"Issued {date.today():%d %B %Y}", 60, 11, "Helvetica")]:
        c.setFillColor(NAVY)
        c.setFont(font, size)
        c.drawCentredString(w / 2, y, value.encode("latin-1", "replace").decode("latin-1"))
    c.save()
    return out.getvalue()


def install(app, sb, state):
    I = ft.Icons
    card, text, button, header = app["card"], app["text"], app["button"], app["header"]
    field, shell, fetch, toast = app["field"], app["shell"], app["fetch"], app["toast"]
    uid, link = app["uid"], app["link_button"]

    def show_varsity():
        rows = [header("Varsity", "Learn, practise and earn your certificate.")]
        for x in fetch("joxicode_lessons"):
            art = ft.Image(src=x["cover_url"], height=160, fit=ft.BoxFit.COVER, border_radius=14) \
                if x.get("cover_url") else hero(280)
            rows.append(card(art, text(x["title"], 18, bold=True), text(x.get("description") or "", 13),
                             button("View course", lambda x=x: show_course(x), icon=I.SCHOOL)))
        shell(rows, 1)

    def show_course(x):
        key, title, price = str(x["id"]), x["title"], x.get("price") or 0
        paid = {o["title"] for o in fetch("joxicode_orders", True, "paid")}
        open_ = price == 0 or title in paid
        parts = sb.table("joxicode_sessions").select("*").eq("item_id", key).order("position").execute().data or []
        rows = [header(title, x.get("description") or "")]
        rows += [button(f"{i + 1}. {p['title']}", lambda i=i: app["show_learn"](key, title, i, 1), False)
                 for i, p in enumerate(parts)]
        if not open_:
            rows.append(button(f"Unlock full course ({app['money_text'](price)})",
                               lambda: app["purchase"]("lesson", title, price, key)))
        off = x.get("offline_price")
        if off and f"Offline class: {title}" not in paid:
            rows.append(button("Join live classes", lambda: app["purchase"]("offline", f"Offline class: {title}", off, key), False))
        elif off:
            rows.append(card(text("Your live class", bold=True), text(x.get("live_details") or "Schedule coming soon.")))
        done = any(r["item_id"] == key and r["finished"] for r in fetch("joxicode_progress", True))
        if open_ and done:
            rows.append(button("Get your certificate", lambda: show_certificate(key, title), icon=I.WORKSPACE_PREMIUM))
        else:
            rows.append(text("Certificate unlocks after you mark the course complete.", 13))
        shell(rows, 1)

    def show_certificate(key, title):
        name = field("Your name as it should appear", I.BADGE_OUTLINED)
        name.value = state["profile"].get("full_name")
        result = ft.Column()

        def generate():
            if not (name.value or "").strip():
                return toast("Type your name.", True)
            try:
                store = sb.storage.from_("joxicode-files")
                path = f"stamped/{uid()}/certificate_{key}.pdf"
                store.upload(path, certificate(name.value.strip(), title),
                             {"content-type": "application/pdf", "upsert": "true"})
                made = store.create_signed_url(path, 604800, {"download": True})
                url = made.get("signedURL") or made.get("signedUrl")
            except Exception as exc:
                return toast(f"Could not generate: {exc}", True)
            share = urllib.parse.quote(f"My {title} certificate from {NAME}: {url}")
            result.controls = [link("Download certificate", url, I.DOWNLOAD),
                               link("Share on WhatsApp", f"https://wa.me/?text={share}", I.SHARE)]
            result.update()

        shell([header("Certificate", title), card(name, button("Generate", generate), result)], 1)

    def show_network():
        admin = state["admin"]

        def change(p, approve):
            query = sb.table("joxicode_posts")
            query = query.update({"status": "approved"}) if approve else query.delete()
            query.eq("id", p["id"]).execute()
            show_network()

        def render(p):
            rows = [text(f"{p['kind']} · {p['author']}", 12, BLUE, True), text(p["title"], 17, bold=True), text(p["body"])]
            if p.get("link"):
                rows.append(link("Connect / open", p["link"], I.OPEN_IN_NEW))
            if p["status"] == "pending":
                rows.append(text("Waiting for approval", 12))
                if admin:
                    rows.append(button("Approve", lambda: change(p, True)))
            if admin or p["user_id"] == uid():
                rows.append(button("Remove", lambda: change(p, False), False))
            return card(*rows)

        shell([header("Network", "Connections, opportunities, jobs and tips."),
               button("Create post", new_post, icon=I.ADD),
               *app["records"](fetch("joxicode_posts"), render, "No posts yet.")], 3 if admin else 2)

    def new_post():
        admin = state["admin"]
        kind = app["dropdown"]("Type", KINDS if admin else KINDS[:2])
        title, body = field("Title"), field("Details", lines=4)
        url = field("Contact or apply link (https://...)", I.LINK)

        def send():
            if not (kind.value and title.value and body.value):
                return toast("Choose a type and fill in title and details.", True)
            if url.value and not url.value.startswith("https://"):
                return toast("The link must start with https://", True)
            app["insert"]("joxicode_posts", {
                "user_id": uid(), "author": NAME if admin else state["profile"].get("username"),
                "kind": kind.value, "title": title.value, "body": body.value, "link": url.value or None,
                "status": "approved" if admin else "pending"},
                "Posted." if admin else "Sent for approval.", show_network)

        shell([header("New post"), card(kind, title, body, url, button("Submit", send))], 3 if admin else 2)

    app["money_text"] = lambda v: f"₦{float(v):,.0f}"
    app.update({f.__name__: f for f in (show_varsity, show_course, show_certificate, show_network, new_post)})
