"""Put next to logo.py and main.py, then run once: python make_icons.py"""
import io
import json
import os

from PIL import Image

from logo import LOGO, NAME

BG = "#071427"  # dark background behind the logo
logo = Image.open(io.BytesIO(LOGO)).convert("RGBA")
os.makedirs("assets/icons", exist_ok=True)


def icon(path, size, share, background=BG):
    """Centre the logo on a square; share is how much of the square it fills."""
    art = logo.copy()
    scale = size * share / max(art.size)
    art = art.resize((round(art.width * scale), round(art.height * scale)), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), background)
    canvas.alpha_composite(art, ((size - art.width) // 2, (size - art.height) // 2))
    canvas.save(os.path.join("assets", path))


icon("favicon.png", 64, 1.0, (0, 0, 0, 0))
icon("icons/loading-animation.png", 256, 0.8, (0, 0, 0, 0))
icon("icons/apple-touch-icon-192.png", 192, 0.8)
for size in (192, 512):
    icon(f"icons/Icon-{size}.png", size, 0.85)
    icon(f"icons/Icon-maskable-{size}.png", size, 0.65)  # extra margin: Android crops it

manifest = {
    "name": "Joxicode", "short_name": "Joxicode", "id": "/", "start_url": "/", "display": "standalone",
    "description": NAME + ": Learn. Build. Monetize.",
    "background_color": BG, "theme_color": BG,
    "icons": [
        {"src": f"icons/Icon-{kind}{size}.png", "sizes": f"{size}x{size}", "type": "image/png",
         "purpose": "maskable" if kind else "any"}
        for kind in ("", "maskable-") for size in (192, 512)],
}
with open("assets/manifest.json", "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2)
print("Done. Commit the assets folder to GitHub.")
