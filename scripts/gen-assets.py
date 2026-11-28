#!/usr/bin/env python3
"""Генератор графіки MiniWin 7: xfwm4-тема MiniAero, орб «Пуск», логотипи Calamares.
Автор: Мартинів Д., DMM_Studio Pro, Львів, Україна, 2026. Залежність: Pillow (лише для генерації)."""
from __future__ import annotations
import os
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
INC = os.path.join(ROOT, "config", "includes.chroot")
TH = os.path.join(INC, "usr/share/themes/MiniAero/xfwm4")
SH = os.path.join(INC, "usr/share/miniwin7")
CAL = os.path.join(INC, "etc/calamares/branding/miniwin7")
for d in (TH, SH, CAL):
    os.makedirs(d, exist_ok=True)

TH_H, BORDER = 28, 4
RGB = tuple[int, int, int]


def lerp(a: RGB, b: RGB, t: float) -> RGB:
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))  # type: ignore[return-value]


def save_xpm(img: Image.Image, path: str) -> None:
    """Записує RGBA-зображення як XPM (альфа<128 => None)."""
    img = img.convert("RGBA")
    w, h = img.size
    colors: dict[str, str] = {}
    rows: list[str] = []
    alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    codes: list[str] = [a + b for a in alphabet for b in alphabet]
    px = img.load()
    for y in range(h):
        row = []
        for x in range(w):
            r, g, b, a = px[x, y]
            key = "None" if a < 128 else f"#{r:02X}{g:02X}{b:02X}"
            if key not in colors:
                colors[key] = codes[len(colors)]
            row.append(colors[key])
        rows.append("".join(row))
    with open(path, "w", encoding="ascii") as f:
        f.write("/* XPM */\nstatic char * img_xpm[] = {\n")
        f.write(f'"{w} {h} {len(colors)} 2",\n')
        for k, c in colors.items():
            f.write(f'"{c} c {k}",\n')
        for i, r in enumerate(rows):
            f.write(f'"{r}"' + (",\n" if i < len(rows) - 1 else "\n"))
        f.write("};\n")


def title_gradient(active: bool, w: int) -> Image.Image:
    top, mid, bot = ((150, 196, 240), (60, 120, 190), (30, 80, 150)) if active else ((185, 200, 215), (150, 165, 182), (130, 146, 164))
    im = Image.new("RGBA", (w, TH_H))
    d = ImageDraw.Draw(im)
    for y in range(TH_H):
        t = y / (TH_H - 1)
        c = lerp(top, mid, t / 0.5) if t < 0.5 else lerp(mid, bot, (t - 0.5) / 0.5)
        d.line([(0, y), (w, y)], fill=c + (255,))
    d.line([(0, 0), (w, 0)], fill=(255, 255, 255, 200))
    return im


def frame_color(active: bool) -> RGB:
    return (30, 80, 150) if active else (130, 146, 164)


def make_frame(active: bool) -> None:
    s = "active" if active else "inactive"
    fc = frame_color(active)
    for i, w in enumerate((6, 1, 1, 1, 6), start=1):
        im = title_gradient(active, w)
        if i == 1:
            ImageDraw.Draw(im).rectangle([0, 0, 0, TH_H], fill=fc + (255,))
        if i == 5:
            ImageDraw.Draw(im).rectangle([w - 1, 0, w - 1, TH_H], fill=fc + (255,))
        save_xpm(im, f"{TH}/title-{i}-{s}.xpm")
    save_xpm(Image.new("RGBA", (BORDER, 1), fc + (255,)), f"{TH}/left-{s}.xpm")
    save_xpm(Image.new("RGBA", (BORDER, 1), fc + (255,)), f"{TH}/right-{s}.xpm")
    save_xpm(Image.new("RGBA", (1, BORDER), fc + (255,)), f"{TH}/bottom-{s}.xpm")
    tl = title_gradient(active, BORDER + 2).resize((BORDER + 2, TH_H))
    save_xpm(tl, f"{TH}/top-left-{s}.xpm")
    save_xpm(tl.transpose(Image.FLIP_LEFT_RIGHT), f"{TH}/top-right-{s}.xpm")
    save_xpm(Image.new("RGBA", (BORDER + 2, BORDER), fc + (255,)), f"{TH}/bottom-left-{s}.xpm")
    save_xpm(Image.new("RGBA", (BORDER + 2, BORDER), fc + (255,)), f"{TH}/bottom-right-{s}.xpm")


def glyph(d: ImageDraw.ImageDraw, kind: str, w: int, h: int, toggled: bool = False) -> None:
    cx, cy = w // 2, h // 2
    wh = (255, 255, 255, 255)
    if kind == "close":
        d.line([(cx - 4, cy - 3), (cx + 4, cy + 3)], fill=wh, width=2)
        d.line([(cx - 4, cy + 3), (cx + 4, cy - 3)], fill=wh, width=2)
    elif kind == "hide":
        d.rectangle([cx - 4, cy + 2, cx + 3, cy + 3], fill=wh)
    elif kind == "maximize":
        if toggled:
            d.rectangle([cx - 2, cy - 4, cx + 4, cy + 2], outline=wh)
            d.rectangle([cx - 4, cy - 2, cx + 2, cy + 4], outline=wh, fill=(60, 120, 190, 255))
        else:
            d.rectangle([cx - 4, cy - 4, cx + 4, cy + 3], outline=wh, width=1)
            d.line([(cx - 4, cy - 3), (cx + 4, cy - 3)], fill=wh, width=1)
    elif kind in ("shade", "stick", "menu"):
        d.polygon([(cx - 3, cy - 1), (cx + 3, cy - 1), (cx, cy + 3)], fill=wh)


def button(kind: str, state: str, active: bool, toggled: bool = False) -> Image.Image:
    w, h = 28, 20
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if kind == "close":
        base = {"prelight": ((240, 130, 110), (200, 40, 30)), "pressed": ((170, 40, 30), (120, 20, 15))}.get(state, ((225, 120, 100), (180, 50, 40)))
    else:
        base = {"prelight": ((170, 215, 250), (60, 130, 210)), "pressed": ((40, 90, 160), (30, 70, 130))}.get(state, ((120, 170, 225), (50, 100, 170)))
    if not active:
        base = (lerp(base[0], (170, 180, 190), .6), lerp(base[1], (140, 150, 165), .6))
    for y in range(h):
        d.line([(1, y), (w - 2, y)], fill=lerp(base[0], base[1], y / (h - 1)) + (255,))
    d.rectangle([0, 0, w - 1, h - 1], outline=(20, 50, 100, 255))
    d.line([(1, 1), (w - 2, 1)], fill=(255, 255, 255, 150))
    glyph(d, kind, w, h, toggled)
    return im


def make_buttons() -> None:
    for active in (True, False):
        s = "active" if active else "inactive"
        for kind in ("close", "hide", "maximize", "shade", "stick", "menu"):
            for st in ("active", "inactive", "prelight", "pressed"):
                st_eff = st
                a = active if st in ("active", "inactive") else True
                if st == "active" and not active:
                    continue
                if st == "inactive" and active:
                    continue
                im = button(kind, st_eff, a)
                save_xpm(im, f"{TH}/{kind}-{st_eff}.xpm")
                if kind in ("maximize", "shade", "stick"):
                    save_xpm(button(kind, st_eff, a, True), f"{TH}/{kind}-toggled-{st_eff}.xpm")
    # prelight/pressed для toggled
    for kind in ("maximize", "shade", "stick"):
        for st in ("prelight", "pressed"):
            save_xpm(button(kind, st, True, True), f"{TH}/{kind}-toggled-{st}.xpm")


def make_themerc() -> None:
    with open(f"{TH}/themerc", "w", encoding="utf-8") as f:
        f.write(
            "# MiniAero — xfwm4 theme. © 2026 Мартинів Д., DMM_Studio Pro, Львів, Україна\n"
            "active_text_color=#FFFFFF\ninactive_text_color=#E8EEF5\n"
            "active_text_shadow_color=#0A2A55\ninactive_text_shadow_color=#4A5A70\n"
            "active_text_shadow_offset=1\ninactive_text_shadow_offset=1\n"
            "title_vertical_offset_active=2\ntitle_vertical_offset_inactive=2\n"
            "button_offset=6\nbutton_spacing=2\nshadow_delta_height=2\nshadow_delta_width=0\n"
            "shadow_delta_x=0\nshadow_delta_y=-2\nshadow_opacity=55\n"
            "full_width_title=true\ntitle_shadow_active=frame\ntitle_shadow_inactive=frame\n"
            "show_app_icon=true\n"
        )


def make_orb() -> None:
    """Власний орб «Пуск» (оригінальний дизайн, без логотипів Microsoft)."""
    n = 256
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for r in range(120, 0, -1):
        t = r / 120
        c = lerp((120, 200, 255), (10, 60, 140), t ** 0.8)
        d.ellipse([128 - r, 128 - r, 128 + r, 128 + r], fill=c + (255,))
    d.ellipse([8, 8, 248, 248], outline=(230, 245, 255, 255), width=6)
    gloss = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(gloss).ellipse([40, 14, 216, 130], fill=(255, 255, 255, 110))
    im = Image.alpha_composite(im, gloss.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(im)
    # логотип: чотири ромби
    for dx, dy, col in ((-34, 0, (255, 255, 255)), (34, 0, (255, 255, 255)), (0, -34, (200, 235, 255)), (0, 34, (200, 235, 255))):
        d.polygon([(128 + dx, 128 + dy - 28), (128 + dx + 28, 128 + dy), (128 + dx, 128 + dy + 28), (128 + dx - 28, 128 + dy)], fill=col + (235,))
    im.resize((48, 48), Image.LANCZOS).save(f"{SH}/start-orb.png")
    im.save(f"{SH}/start-orb-256.png")
    im.resize((128, 128), Image.LANCZOS).save(f"{CAL}/logo.png")
    im.resize((64, 64), Image.LANCZOS).save(f"{CAL}/icon.png")


def make_welcome() -> None:
    im = Image.new("RGBA", (640, 220), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, 639, 219], 16, fill=(18, 52, 90, 255))
    im.save(f"{CAL}/welcome.png")


if __name__ == "__main__":
    for a in (True, False):
        make_frame(a)
    make_buttons()
    make_themerc()
    make_orb()
    make_welcome()
    print("assets generated")
