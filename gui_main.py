"""Grafisches Interface im authentischen Klein Arena-Stil für 'Klein Arena — Dungeon'.

Start:
    python gui_main.py

Features:
- Etagenbasierter Dungeon-Run (Raum 1 -> 6 in fester Reihenfolge bis zum Etagen-Boss)
- Duales HP- + Rüstungs-Balkensystem (Armor absorbiert Schaden & lädt sich mit Schild auf)
- Roguelite-Kartenwahl (1 aus 3 Run-Verstärkungen) nach jedem bezwungenen Raum
- Manuelles Helden-Training im Hub (gesammelte XP gezielt in permanente Stats investieren)
- 1x->3x Pixel-Art-Festungsinsel, schwebendes Klein Arena-HUD, Neon-Sidebar & VFX.
"""

import asyncio
import math
import os
import random
import sys

import pygame

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from engine import (  # noqa: E402
    ACTION_ORDER,
    ACTIONS,
    BUILD_NAMES,
    BUILD_SETS,
    DUNGEON_FLOOR_SEQUENCE,
    MAX_HERO_LEVEL,
    MAX_TOTAL_UPGRADES,
    MAX_UPGRADE_RANK,
    RESPEC_COST,
    SHOP_ITEMS,
    SLOT_NAMES,
    TAVERN_COST,
    XP_UPGRADES,
    DungeonRunSession,
    buy_item_action,
    can_afford_any_upgrade,
    create_dungeon_enemy,
    create_player,
    format_item_bonuses,
    get_arena_rank,
    get_cheapest_upgrade_cost,
    get_consumables_summary,
    get_floor_enemy_sequence,
    get_floor_theme,
    get_owned_equipment_ids,
    get_tavern_cost,
    get_total_invested_xp,
    get_total_upgrades_count,
    get_upgrade_cost,
    has_savegame,
    is_enemy_discovered,
    load_player_silent,
    purchase_xp_upgrade,
    reset_xp_upgrades_action,
    rest_in_tavern_action,
    save_player_silent,
    sell_item_action,
    sync_and_get_stats,
    unequip_slot_action,
    use_or_equip_action,
)
from sfx import SoundEngine  # noqa: E402
from sprites import (  # noqa: E402
    COLORS,
    SpriteBank,
    build_catacombs_battle_stage,
    build_catacombs_hub_scene,
)

WIDTH, HEIGHT = 1120, 640
FPS = 60

BUILD_BADGE_COLORS = {
    "berserk": COLORS["sword_red"],
    "tank": COLORS["shield_blue"],
    "mage": COLORS["magic_magenta"],
    "hybrid": COLORS["gold"],
}

STANCE_META = {
    "sword": {
        "color": COLORS["sword_red"],
        "glow": (255, 138, 142),
        "bg": (38, 15, 22),
        "counter": "Schlägt Magie",
        "beats": "magic",
        "passive_id": "berserk_vamp",
        "passive_tag": "LEBENSRAUB",
        "hotkey": "1",
    },
    "shield": {
        "color": COLORS["shield_blue"],
        "glow": (136, 218, 255),
        "bg": (14, 29, 46),
        "counter": "Blockt Schwert +Rüst.",
        "beats": "sword",
        "passive_id": "tank_thorns",
        "passive_tag": "DORNEN",
        "hotkey": "2",
    },
    "magic": {
        "color": COLORS["magic_magenta"],
        "glow": (250, 156, 248),
        "bg": (34, 15, 44),
        "counter": "Bricht Schild",
        "beats": "shield",
        "passive_id": "mage_pierce",
        "passive_tag": "RÜSTUNGSBRUCH",
        "hotkey": "3",
    },
}

UI_FORGE = {
    "edge": COLORS["outline"],      # #0A090E Pixel-Außenkontur wie bei Held & Gegnern
    "slate_deep": (9, 13, 20),
    "slate_base": (13, 18, 27),
    "slate_mid": (19, 26, 39),
    "slate_hi": (30, 41, 60),
    "slate_rim": (48, 64, 92),
    "gold_hi": (255, 224, 118),
    "gold_mid": (242, 184, 52),
    "gold_lo": (126, 82, 18),
}


# ============================================================================
# SCHRIFTEN & CEL-SHADED DARK-FANTASY UI-ZEICHENHELFER
# ============================================================================

def load_fonts():
    """Kombiniert Consolas Bold & Segoe UI auf dem Desktop; nutzt im Web (emscripten) den integrierten Pygame-Font."""
    is_web = (sys.platform == "emscripten")
    mono_path = None if is_web else pygame.font.match_font(["consolas", "lucidaconsole", "couriernew"], bold=True)
    ui_semi = None if is_web else pygame.font.match_font(["segoeuisemibold", "segoeui", "verdana", "arial"])
    ui_bold = None if is_web else pygame.font.match_font(["segoeuibold", "segoeui", "verdana", "arial"], bold=True)

    if mono_path is None and ui_semi is None:
        return {
            "mono_xs": pygame.font.Font(None, 16),
            "mono_sm": pygame.font.Font(None, 18),
            "mono_md": pygame.font.Font(None, 22),
            "mono_lg": pygame.font.Font(None, 28),
            "mono_xl": pygame.font.Font(None, 36),
            "ui_xxs": pygame.font.Font(None, 15),
            "ui_xs": pygame.font.Font(None, 16),
            "ui_sm": pygame.font.Font(None, 19),
            "ui_md": pygame.font.Font(None, 21),
            "ui_lg": pygame.font.Font(None, 28),
        }

    return {
        "mono_xs": pygame.font.Font(mono_path, 12),
        "mono_sm": pygame.font.Font(mono_path, 14),
        "mono_md": pygame.font.Font(mono_path, 17),
        "mono_lg": pygame.font.Font(mono_path, 22),
        "mono_xl": pygame.font.Font(mono_path, 30),
        "ui_xxs": pygame.font.Font(ui_semi, 12),
        "ui_xs": pygame.font.Font(ui_semi, 13),
        "ui_sm": pygame.font.Font(ui_semi, 15),
        "ui_md": pygame.font.Font(ui_bold, 16),
        "ui_lg": pygame.font.Font(ui_bold, 22),
    }


def draw_text(surf, text, font, color, pos, anchor="topleft", shadow=True, outline=False):
    """Rendert gestochen scharfen Text mit 2px-Schatten oder 4-Wege-#0A090E-Pixelkontur."""
    s = str(text)
    img = font.render(s, True, color)
    rect = img.get_rect(**{anchor: pos})
    if outline:
        out_img = font.render(s, True, UI_FORGE["edge"])
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1), (1, 2)):
            surf.blit(out_img, rect.move(ox, oy))
    elif shadow:
        sh = font.render(s, True, (4, 5, 9))
        surf.blit(sh, rect.move(2, 2))
    surf.blit(img, rect)
    return rect


def fit_text(text, font, max_width):
    """Kürzt überlange Strings sauber, damit niemals Text aus Rahmen ragt."""
    s = str(text)
    if font.size(s)[0] <= max_width:
        return s
    ell = ".."
    while len(s) > 1 and font.size(s + ell)[0] > max_width:
        s = s[:-1]
    return s.rstrip() + ell


def wrap_text(text, font, max_width):
    """Bricht deutsche Beschreibungen sauber auf die gewünschte Breite um."""
    words = str(text).split()
    if not words:
        return [""]
    lines = []
    cur = words[0]
    for w in words[1:]:
        cand = f"{cur} {w}"
        if font.size(cand)[0] <= max_width:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def draw_cyber_panel(
    surf,
    rect,
    bg=None,
    border=None,
    radius=8,
    alpha=244,
    corners=True,
    double_border=False,
    header_h=0,
    header_col=None,
):
    """Zeichnet eine geschmiedete Cel-Shaded Schiefer-Stahl-Karte mit #0A090E-Kontur & Ecknieten."""
    r = pygame.Rect(rect)
    if r.width <= 4 or r.height <= 4:
        return
    bg = bg or COLORS["ui_panel"]
    border = border or COLORS["cyan_dim"]

    # Weicher Tiefenschatten
    sh = pygame.Surface((r.width + 10, r.height + 10), pygame.SRCALPHA)
    pygame.draw.rect(sh, (0, 0, 0, 168), (0, 0, r.width + 10, r.height + 10), border_radius=radius + 3)
    surf.blit(sh, (r.x - 5, r.y - 1))

    # Mehrschichtiger Cel-Shaded Korpus
    box = pygame.Surface((r.width, r.height), pygame.SRCALPHA)
    pygame.draw.rect(box, (*bg, alpha), (0, 0, r.width, r.height), border_radius=radius)

    if header_h > 0 and r.height > header_h + 6:
        hc = header_col or border
        hdr_bg = (
            min(255, int(bg[0] * 0.65 + hc[0] * 0.22) + 8),
            min(255, int(bg[1] * 0.65 + hc[1] * 0.22) + 8),
            min(255, int(bg[2] * 0.65 + hc[2] * 0.22) + 10),
            min(255, alpha),
        )
        pygame.draw.rect(
            box,
            hdr_bg,
            (2, 2, r.width - 4, header_h - 1),
            border_top_left_radius=max(2, radius - 2),
            border_top_right_radius=max(2, radius - 2),
        )
        pygame.draw.line(box, (*hc, 145), (4, header_h), (r.width - 5, header_h), 1)
        pygame.draw.line(box, (4, 6, 10, 200), (4, header_h + 1), (r.width - 5, header_h + 1), 1)
    else:
        sheen_h = max(4, min(20, r.height // 4))
        sheen_col = (min(255, bg[0] + 10), min(255, bg[1] + 13), min(255, bg[2] + 19), min(255, alpha))
        pygame.draw.rect(
            box,
            sheen_col,
            (2, 2, r.width - 4, sheen_h),
            border_top_left_radius=max(2, radius - 2),
            border_top_right_radius=max(2, radius - 2),
        )

    # Dunkle untere Bevel-Kante + oberer Lichtkamm
    lip_h = min(4, max(2, r.height // 14))
    pygame.draw.rect(
        box,
        (5, 7, 12, 185),
        (2, r.height - lip_h - 1, r.width - 4, lip_h),
        border_bottom_left_radius=max(2, radius - 2),
        border_bottom_right_radius=max(2, radius - 2),
    )
    hi_top = tuple(min(255, c + 60) for c in border)
    pygame.draw.line(box, (*hi_top, 125), (radius, 2), (r.width - radius, 2), 1)
    surf.blit(box, r.topleft)

    # Äußere #0A090E-Pixelkontur + Hauptrahmen
    pygame.draw.rect(surf, UI_FORGE["edge"], r.inflate(2, 2), width=2, border_radius=radius + 1)
    pygame.draw.rect(surf, border, r, width=2, border_radius=radius)

    if double_border and r.width > 18 and r.height > 18:
        inner_col = tuple(max(20, int(c * 0.42)) for c in border)
        pygame.draw.rect(surf, inner_col, r.inflate(-8, -8), width=1, border_radius=max(3, radius - 3))

    if corners and r.width >= 36 and r.height >= 28:
        cl = min(12, r.width // 6, r.height // 6)
        hi = tuple(min(255, c + 78) for c in border)
        rivet = (255, 244, 214) if border == COLORS["gold"] else tuple(min(255, c + 115) for c in border)
        for (x0, y0, dx, dy, rx, ry) in (
            (r.left + 2, r.top + 2, cl, cl, r.left + 4, r.top + 4),
            (r.right - 3, r.top + 2, -cl, cl, r.right - 6, r.top + 4),
            (r.left + 2, r.bottom - 3, cl, -cl, r.left + 4, r.bottom - 6),
            (r.right - 3, r.bottom - 3, -cl, -cl, r.right - 6, r.bottom - 6),
        ):
            pygame.draw.line(surf, hi, (x0, y0), (x0 + dx, y0), 2)
            pygame.draw.line(surf, hi, (x0, y0), (x0, y0 + dy), 2)
            if cl >= 8:
                pygame.draw.rect(surf, rivet, (rx, ry, 2, 2))


def draw_checker_box(surf, rect, cell=12, border=None):
    """Zeichnet ein eingelassenes Stein-Stahl-Schachbrett-Podest für Waffen-, Helden- & Gegner-Vorschauen."""
    r = pygame.Rect(rect)
    pygame.draw.rect(surf, UI_FORGE["edge"], r.inflate(2, 2), border_radius=6)
    pygame.draw.rect(surf, COLORS["ui_checker_a"], r, border_radius=5)
    clip_prev = surf.get_clip()
    surf.set_clip(r.inflate(-2, -2))
    for y in range(r.top, r.bottom, cell):
        row_i = (y - r.top) // cell
        for x in range(r.left, r.right, cell):
            col_i = (x - r.left) // cell
            if (row_i + col_i) % 2 == 1:
                pygame.draw.rect(surf, COLORS["ui_checker_b"], (x, y, cell, cell))
    # Eingelassener Innenschatten oben/links + dezente Bodenkante
    pygame.draw.rect(surf, (8, 11, 17), (r.left + 1, r.top + 1, r.width - 2, 3))
    pygame.draw.rect(surf, (8, 11, 17), (r.left + 1, r.top + 1, 3, r.height - 2))
    pygame.draw.line(surf, (38, 50, 70), (r.left + 3, r.bottom - 2), (r.right - 4, r.bottom - 2), 1)
    surf.set_clip(clip_prev)
    pygame.draw.rect(surf, border or COLORS["cyan_dim"], r, width=1, border_radius=5)


def draw_diamond_crest(surf, center, radius, fill, border, icon=None, text=None, font=None, text_col=None):
    """Zeichnet ein geschmiedetes 45°-Rauten-Wappen mit Cel-Shading-Glanz."""
    cx, cy = int(center[0]), int(center[1])
    pts_out = [(cx, cy - radius - 2), (cx + radius + 2, cy), (cx, cy + radius + 2), (cx - radius - 2, cy)]
    pts = [(cx, cy - radius), (cx + radius, cy), (cx, cy + radius), (cx - radius, cy)]
    pts_hi = [(cx, cy - radius + 2), (cx + radius - 2, cy), (cx, cy), (cx - radius + 2, cy)]
    pygame.draw.polygon(surf, UI_FORGE["edge"], pts_out)
    pygame.draw.polygon(surf, fill, pts)
    hi_fill = tuple(min(255, c + 24) for c in fill)
    if radius >= 10:
        pygame.draw.polygon(surf, hi_fill, pts_hi)
    pygame.draw.polygon(surf, border, pts, 2)
    if icon is not None:
        surf.blit(icon, icon.get_rect(center=(cx, cy)))
    elif text is not None and font is not None:
        draw_text(surf, text, font, text_col or COLORS["text_main"], (cx, cy), anchor="center", outline=True)


def draw_keycap(surf, pos, label, font, border=None, fill=None, text_col=None, anchor="topleft"):
    """Zeichnet eine kompakte taktische Tastenkappe (z.B. '1', 'E', 'F5', 'ESC')."""
    s = str(label)
    tw, th = font.size(s)
    w = max(18, tw + 10)
    h = max(16, th + 4)
    r = pygame.Rect(0, 0, w, h)
    setattr(r, anchor, pos)
    b_col = border or COLORS["cyan_mid"]
    f_col = fill or UI_FORGE["slate_mid"]
    pygame.draw.rect(surf, UI_FORGE["edge"], r.move(0, 2), border_radius=4)
    pygame.draw.rect(surf, UI_FORGE["edge"], r.inflate(2, 2), border_radius=4)
    pygame.draw.rect(surf, f_col, r, border_radius=3)
    pygame.draw.line(surf, tuple(min(255, c + 45) for c in f_col), (r.left + 2, r.top + 1), (r.right - 3, r.top + 1), 1)
    pygame.draw.rect(surf, b_col, r, width=1, border_radius=3)
    draw_text(surf, s, font, text_col or COLORS["gold"], r.center, anchor="center", outline=True)
    return r


def draw_neon_button(
    surf,
    rect,
    label,
    font,
    mouse_pos,
    border=None,
    fill=None,
    disabled=False,
    text_col=None,
    active=False,
):
    """Zeichnet einen taktilen 3D-Cel-Shaded Button mit Hover-Lift, Druckzustand & Hotkey-Akzent."""
    r = pygame.Rect(rect)
    hovered = (not disabled) and r.collidepoint(mouse_pos)
    pressed = hovered and bool(pygame.mouse.get_pressed()[0])
    if pressed:
        dr = r.move(0, 1)
    elif hovered:
        dr = r.move(0, -2)
    else:
        dr = r

    if disabled:
        b_col = (54, 62, 76)
        f_col = (14, 18, 25)
        t_col = (98, 108, 124)
        lip_col = (8, 10, 15)
    else:
        b_col = border or COLORS["cyan_neon"]
        f_col = fill or COLORS["ui_card"]
        if active:
            f_col = tuple(min(255, c + 14) for c in f_col)
        if hovered:
            f_col = tuple(min(255, c + 24) for c in f_col)
            b_col = tuple(min(255, c + 46) for c in b_col)
        t_col = text_col or COLORS["text_main"]
        lip_col = tuple(max(10, int(c * 0.36)) for c in b_col)

    # 3D-Sockel + #0A090E-Außenkontur
    pygame.draw.rect(surf, UI_FORGE["edge"], r.move(0, 3).inflate(2, 2), border_radius=8)
    pygame.draw.rect(surf, lip_col, r.move(0, 2), border_radius=7)
    pygame.draw.rect(surf, UI_FORGE["edge"], dr.inflate(2, 2), border_radius=8)
    pygame.draw.rect(surf, f_col, dr, border_radius=7)

    # Obere Cel-Shading-Glanzstufe im Button
    sheen_col = tuple(min(255, c + (18 if not disabled else 5)) for c in f_col)
    pygame.draw.rect(
        surf,
        sheen_col,
        (dr.x + 2, dr.y + 2, max(2, dr.width - 4), max(3, dr.height // 2 - 2)),
        border_top_left_radius=5,
        border_top_right_radius=5,
    )
    pygame.draw.rect(surf, b_col, dr, width=2, border_radius=7)
    if hovered or active:
        spec = (255, 255, 255) if hovered else tuple(min(255, c + 65) for c in b_col)
        pygame.draw.line(surf, spec, (dr.left + 7, dr.top + 2), (dr.right - 7, dr.top + 2), 1)

    s = str(label)
    if (not disabled) and s.endswith("]") and " [" in s:
        base_part, key_part = s.rsplit(" [", 1)
        key_str = f" [{key_part}"
        w1 = font.size(base_part)[0]
        w2 = font.size(key_str)[0]
        sx0 = dr.centerx - (w1 + w2) // 2
        cy0 = dr.centery
        hk_col = COLORS["cyan_glow"] if t_col == COLORS["gold"] else UI_FORGE["gold_hi"]
        draw_text(surf, base_part, font, t_col, (sx0, cy0), anchor="midleft", outline=True)
        draw_text(surf, key_str, font, hk_col, (sx0 + w1, cy0), anchor="midleft", outline=True)
    else:
        draw_text(surf, s, font, t_col, dr.center, anchor="center", outline=not disabled)
    return hovered


def draw_glow_bar(
    surf,
    rect,
    current,
    maximum,
    fill_color,
    font=None,
    label_prefix="",
    custom_label=None,
    trail_value=None,
    preview_gain=0,
    border_col=None,
):
    """Zeichnet eine 3-stufige Cel-Shaded HP-, Rüstungs- oder XP-Leiste mit #0A090E-Zahlenkontur."""
    r = pygame.Rect(rect)
    safe_max = max(1.0, float(maximum))
    ratio = max(0.0, min(1.0, float(current) / safe_max))

    pygame.draw.rect(surf, UI_FORGE["edge"], r.inflate(2, 2), border_radius=6)
    pygame.draw.rect(surf, UI_FORGE["edge"], r, border_radius=5)
    inner = r.inflate(-4, -4)
    pygame.draw.rect(surf, (9, 13, 20), inner, border_radius=4)

    # Optionale Heil-/Auflade-Vorschau (z.B. in der Taverne)
    if preview_gain and float(preview_gain) > 0.25 and ratio < 1.0:
        p_ratio = max(ratio, min(1.0, (float(current) + float(preview_gain)) / safe_max))
        pw = int(round(inner.width * p_ratio))
        if pw > 0:
            pr = pygame.Rect(inner.x, inner.y, max(5, pw), inner.height)
            prev_col = tuple(max(24, int(c * 0.48)) for c in fill_color)
            pygame.draw.rect(surf, prev_col, pr, border_radius=4)
            hi_prev = tuple(min(255, int(c * 0.85)) for c in fill_color)
            pygame.draw.rect(surf, hi_prev, pr, width=1, border_radius=4)

    # Weiße Schadens-Unterlage (Rücklauf-Balken bei HP- & Rüstungsschaden)
    if trail_value is not None and float(trail_value) > float(current) + 0.25:
        t_ratio = max(ratio, min(1.0, float(trail_value) / safe_max))
        tw = int(round(inner.width * t_ratio))
        if tw > 0:
            tr = pygame.Rect(inner.x, inner.y, max(5, tw), inner.height)
            pygame.draw.rect(surf, (242, 247, 255), tr, border_radius=4)
            pygame.draw.rect(
                surf,
                (255, 255, 255),
                (tr.x + 2, tr.y + 1, max(2, tr.width - 4), max(2, tr.height // 3)),
                border_radius=2,
            )

    fw = int(round(inner.width * ratio))
    if fw > 0:
        fr = pygame.Rect(inner.x, inner.y, max(5, fw), inner.height)
        lo = tuple(max(12, int(c * 0.68)) for c in fill_color)
        hi = tuple(min(255, c + 68) for c in fill_color)
        pygame.draw.rect(surf, fill_color, fr, border_radius=4)
        if fr.height >= 10:
            pygame.draw.rect(
                surf,
                lo,
                (fr.x, fr.bottom - max(3, fr.height // 3), fr.width, max(3, fr.height // 3)),
                border_bottom_left_radius=4,
                border_bottom_right_radius=4,
            )
        pygame.draw.rect(
            surf,
            hi,
            (fr.x + 2, fr.y + 1, max(2, fr.width - 4), max(2, fr.height // 3)),
            border_radius=2,
        )
        if 0.02 < ratio < 0.99 and fr.width >= 6:
            spark = tuple(min(255, c + 105) for c in fill_color)
            pygame.draw.line(surf, spark, (fr.right - 2, fr.top + 1), (fr.right - 2, fr.bottom - 2), 2)

    # Dezente 25%-Segmentkerben wie auf geschmiedeten RPG-Balken
    if inner.width >= 132 and inner.height >= 12:
        for q in (1, 2, 3):
            tx = inner.x + (inner.width * q) // 4
            pygame.draw.line(surf, (8, 11, 17), (tx, inner.top), (tx, inner.top + 2), 1)
            pygame.draw.line(surf, (8, 11, 17), (tx, inner.bottom - 2), (tx, inner.bottom - 1), 1)

    pygame.draw.rect(surf, border_col or COLORS["cyan_dim"], r, width=1, border_radius=5)
    if font is not None:
        txt = custom_label if custom_label is not None else f"{label_prefix}{int(round(current))}/{int(round(maximum))}"
        draw_text(surf, txt, font, COLORS["text_main"], r.center, anchor="center", outline=True)


def draw_arrow_polygon(surf, center, direction="right", size=6, color=None):
    """Zeichnet einen gestochen scharfen Pixel-/Polygonpfeil mit #0A090E-Rand (ohne Unicode-Risiko)."""
    cx, cy = int(center[0]), int(center[1])
    col = color or COLORS["cyan_neon"]
    if direction == "right":
        pts = [(cx - size, cy - size), (cx + size, cy), (cx - size, cy + size)]
    elif direction == "left":
        pts = [(cx + size, cy - size), (cx - size, cy), (cx + size, cy + size)]
    elif direction == "down":
        pts = [(cx - size, cy - size // 2), (cx + size, cy - size // 2), (cx, cy + size)]
    else:
        pts = [(cx - size, cy + size // 2), (cx + size, cy + size // 2), (cx, cy - size)]
    pygame.draw.polygon(surf, UI_FORGE["edge"], pts, 0)
    pygame.draw.polygon(surf, UI_FORGE["edge"], pts, 3)
    pygame.draw.polygon(surf, col, pts, 0)


def draw_rps_strip(surf, rect, fonts, sprites, bg_alpha=232):
    """Zeichnet die exakt zentrierte Stärkedreieck-Legende: Schwert > Magie > Schild > Schwert."""
    r = pygame.Rect(rect)
    draw_cyber_panel(surf, r, bg=COLORS["ui_void"], border=COLORS["cyan_dim"], radius=7, alpha=bg_alpha, corners=False)
    chain = [
        ("sword", "Schwert", COLORS["sword_red"]),
        ("magic", "Magie", COLORS["magic_magenta"]),
        ("shield", "Schild", COLORS["shield_blue"]),
    ]
    # Exakte Gesamtbreite dynamisch berechnen für pixelgenaue Zentrierung
    total_w = sum(24 + fonts["mono_xs"].size(lbl)[0] + 26 for _, lbl, _ in chain) + 20
    x = r.centerx - total_w // 2
    cy = r.centery
    for _, (st_k, lbl, col) in enumerate(chain):
        ic = sprites.icons_small[st_k]
        surf.blit(ic, ic.get_rect(midleft=(x, cy)))
        x += 24
        tr = draw_text(surf, lbl, fonts["mono_xs"], col, (x, cy), anchor="midleft", outline=True)
        x = tr.right + 13
        draw_arrow_polygon(surf, (x, cy), "right", size=4, color=COLORS["gold"])
        x += 13
    ic_end = sprites.icons_small["sword"]
    surf.blit(ic_end, ic_end.get_rect(midleft=(x, cy)))


def _scale_col(col, factor, add=0):
    return tuple(max(0, min(255, int(c * factor + add))) for c in col)


SHRINE_METALS = {
    "gold": {
        "base": (136, 100, 48), "hi": (198, 154, 78), "lo": (74, 52, 22),
        "rim": (228, 186, 102), "banner": (110, 80, 36), "glow": (255, 194, 62), "title": (255, 206, 74),
    },
    "hp_green": {
        "base": (50, 102, 78), "hi": (86, 158, 122), "lo": (26, 56, 42),
        "rim": (118, 196, 152), "banner": (40, 82, 62), "glow": (72, 224, 146), "title": (78, 232, 148),
    },
    "shield_blue": {
        "base": (68, 94, 122), "hi": (114, 150, 186), "lo": (36, 52, 70),
        "rim": (150, 190, 224), "banner": (54, 76, 100), "glow": (96, 182, 246), "title": (104, 196, 255),
    },
    "cyan_neon": {
        "base": (58, 98, 114), "hi": (102, 158, 178), "lo": (30, 54, 66),
        "rim": (138, 202, 222), "banner": (46, 80, 94), "glow": (76, 214, 236), "title": (98, 228, 246),
    },
    "sword_red": {
        "base": (126, 54, 58), "hi": (182, 86, 90), "lo": (68, 26, 30),
        "rim": (218, 116, 120), "banner": (102, 42, 46), "glow": (244, 82, 88), "title": (252, 106, 110),
    },
    "magic_magenta": {
        "base": (96, 60, 126), "hi": (148, 102, 186), "lo": (52, 30, 72),
        "rim": (186, 136, 222), "banner": (78, 48, 104), "glow": (214, 96, 240), "title": (228, 122, 248),
    },
}


def draw_tactical_action_slot(surf, rect, accent, bg=None, header_h=0, hovered=False, locked=False, active_flash=False):
    """Notched Klein Arena-Taktikmodul für Kampfaktionen (mit Schulter-Klammern oben & klarer Abgrenzung zu Loot-Karten)."""
    r = pygame.Rect(rect)
    border_c = (242, 82, 96) if locked else ((255, 248, 224) if active_flash else (accent if hovered else (138, 166, 190)))
    inner_rim = _scale_col(accent, 0.55 if locked else (0.95 if (hovered or active_flash) else 0.48), 10)
    fill_top = (22, 12, 16) if locked else ((22, 32, 46) if (hovered or active_flash) else (14, 20, 30))
    fill_bot = (12, 8, 12) if locked else (bg or ((14, 20, 30) if hovered else (8, 12, 18)))

    # Schatten + dunkler Außenkörper
    pygame.draw.rect(surf, UI_FORGE["edge"], r.inflate(4, 4), border_radius=6)
    pygame.draw.rect(surf, fill_bot, r, border_radius=5)
    pygame.draw.rect(surf, fill_top, (r.x + 2, r.y + 2, r.width - 4, r.height // 2 - 2), border_top_left_radius=4, border_top_right_radius=4)

    # Eingelassenes dunkles Mittelfeld
    chamber = r.inflate(-10, -10)
    pygame.draw.rect(surf, (6, 9, 14) if not locked else (12, 7, 10), chamber, border_radius=4)
    pygame.draw.rect(surf, inner_rim, chamber, width=1, border_radius=4)

    # Äußerer Stahl-/Neonrahmen
    pygame.draw.rect(surf, border_c, r, width=2, border_radius=5)

    # Typische Klein Arena-Schulterklammern oben links & oben rechts + Mittel-Senke
    notch_w = max(24, r.width // 3)
    nx0 = r.centerx - notch_w // 2
    nx1 = r.centerx + notch_w // 2
    pygame.draw.line(surf, fill_bot, (nx0 + 2, r.top), (nx1 - 2, r.top), 3)
    notch_pts = [
        (nx0 - 3, r.top + 1),
        (nx0 + 3, r.top + 6),
        (nx1 - 3, r.top + 6),
        (nx1 + 3, r.top + 1),
    ]
    pygame.draw.lines(surf, border_c, False, notch_pts, 2)
    # Kurze helle Schulter-Stege links/rechts oben
    pygame.draw.line(surf, (230, 244, 255) if hovered else border_c, (r.left + 5, r.top + 1), (nx0 - 3, r.top + 1), 2)
    pygame.draw.line(surf, (230, 244, 255) if hovered else border_c, (nx1 + 3, r.top + 1), (r.right - 6, r.top + 1), 2)


def draw_battle_stat_pill(surf, rect, value_text, font, text_col=None, border_col=None, highlight=False):
    """Zweifarbige dunkle Klein Arena-Stat-Kapsel über den Aktionsslots."""
    r = pygame.Rect(rect)
    rim = border_col or ((224, 244, 255) if highlight else (132, 158, 182))
    top_bg = (24, 36, 52) if highlight else (15, 22, 33)
    bot_bg = (14, 22, 34) if highlight else (8, 12, 19)

    pygame.draw.rect(surf, UI_FORGE["edge"], r.inflate(2, 2), border_radius=6)
    pygame.draw.rect(surf, bot_bg, r, border_radius=5)
    pygame.draw.rect(surf, top_bg, (r.x + 1, r.y + 1, r.width - 2, r.height // 2), border_top_left_radius=4, border_top_right_radius=4)
    pygame.draw.rect(surf, rim, r, width=2 if highlight else 1, border_radius=5)
    pygame.draw.line(surf, _scale_col(rim, 1.15), (r.left + 4, r.top + 1), (r.right - 5, r.top + 1), 1)
    draw_text(
        surf,
        str(value_text),
        font,
        text_col or (COLORS["text_main"] if not highlight else (255, 252, 232)),
        r.center,
        anchor="center",
        outline=True,
    )


def draw_stat_legend_badge(surf, rect, kind, highlight=False, font=None):
    """Äußeres Legenden-Icon-Kästchen: Oranger Stern (ATK), Cyan-Stern (DEF) oder '?' (Kampf-Hilfe)."""
    r = pygame.Rect(rect)
    rim = COLORS["cyan_neon"] if highlight else (146, 172, 196)
    top_bg = (24, 38, 54) if highlight else (16, 24, 36)
    bot_bg = (14, 22, 34) if highlight else (9, 13, 20)
    pygame.draw.rect(surf, UI_FORGE["edge"], r.inflate(2, 2), border_radius=6)
    pygame.draw.rect(surf, bot_bg, r, border_radius=5)
    pygame.draw.rect(surf, top_bg, (r.x + 1, r.y + 1, r.width - 2, r.height // 2), border_top_left_radius=4, border_top_right_radius=4)
    pygame.draw.rect(surf, rim, r, width=2 if highlight else 1, border_radius=5)

    cx, cy = r.centerx, r.centery
    if kind == "atk":
        # Oranger Explosions-/Angriffsstern wie in Klein Arena
        c_deep = (196, 78, 24)
        c_main = (255, 144, 48)
        c_core = (255, 234, 168)
        pygame.draw.line(surf, c_main, (cx - 6, cy), (cx + 6, cy), 2)
        pygame.draw.line(surf, c_main, (cx, cy - 6), (cx, cy + 6), 2)
        pygame.draw.line(surf, c_deep, (cx - 5, cy - 5), (cx + 5, cy + 5), 2)
        pygame.draw.line(surf, c_deep, (cx - 5, cy + 5), (cx + 5, cy - 5), 2)
        pygame.draw.rect(surf, c_main, (cx - 3, cy - 3, 7, 7))
        pygame.draw.rect(surf, c_core, (cx - 1, cy - 1, 3, 3))
    elif kind == "def":
        # Türkiser 4-Spitzen-Verteidigungsstern wie in Klein Arena
        c_deep = (28, 136, 168)
        c_main = (66, 226, 244)
        c_core = (224, 255, 255)
        pts_v = [(cx, cy - 7), (cx + 3, cy), (cx, cy + 7), (cx - 3, cy)]
        pts_h = [(cx - 7, cy), (cx, cy - 3), (cx + 7, cy), (cx, cy + 3)]
        pygame.draw.polygon(surf, c_deep, pts_v)
        pygame.draw.polygon(surf, c_deep, pts_h)
        pygame.draw.line(surf, c_main, (cx - 6, cy), (cx + 6, cy), 2)
        pygame.draw.line(surf, c_main, (cx, cy - 6), (cx, cy + 6), 2)
        pygame.draw.rect(surf, c_core, (cx - 2, cy - 2, 4, 4))
    else:
        # Pixelgenaues '?' Symbol wie im Klein Arena-Hilfekästchen
        q_col = (255, 252, 232) if highlight else (232, 240, 250)
        if font is not None:
            draw_text(surf, "?", font, q_col, r.center, anchor="center", outline=True)


def draw_action_charge_pips(surf, x, y, total_w, charges_left, max_charges=3, locked=False, warn=False):
    """3 grüne Ladungs-Segmente unter jedem Aktionsmodul (analog zum Klein Arena-HUD)."""
    gap = 5
    pw = (total_w - gap * (max_charges - 1)) // max_charges
    ph = 7
    for i in range(max_charges):
        pr = pygame.Rect(x + i * (pw + gap), y, pw, ph)
        pygame.draw.rect(surf, UI_FORGE["edge"], pr.inflate(2, 2), border_radius=3)
        if locked:
            pygame.draw.rect(surf, (44, 14, 20), pr, border_radius=2)
            pygame.draw.rect(surf, (158, 48, 62), pr, width=1, border_radius=2)
        elif i < charges_left:
            fill_c = COLORS["gold"] if warn else (56, 214, 128)
            rim_c = (255, 232, 142) if warn else (126, 248, 182)
            pygame.draw.rect(surf, fill_c, pr, border_radius=2)
            pygame.draw.line(surf, rim_c, (pr.left + 2, pr.top + 1), (pr.right - 3, pr.top + 1), 1)
        else:
            pygame.draw.rect(surf, (12, 18, 26), pr, border_radius=2)
            pygame.draw.rect(surf, (64, 84, 104), pr, width=1, border_radius=2)


def draw_loot_shrine_card(surf, rect, palette_key, icon_key, hovered=False):
    """Handwerklich geschmiedete Dark-Fantasy-Beutekarte mit echtem Steinbogen, Zwickeln & Sockel."""
    r = pygame.Rect(rect)
    pal = SHRINE_METALS.get(palette_key, SHRINE_METALS["gold"])
    f_base = _scale_col(pal["base"], 1.12 if hovered else 1.0)
    f_hi = _scale_col(pal["hi"], 1.10 if hovered else 1.0)
    f_lo = pal["lo"]
    f_rim = (255, 246, 218) if hovered else pal["rim"]
    glow_c = (242, 78, 72) if icon_key == "greater_potion" else pal["glow"]

    t = 10
    # 1. Äußerer Metall-/Steinrahmen mit 3D-Gehrungsfasen & Segmentfugen
    pygame.draw.rect(surf, UI_FORGE["edge"], r.inflate(4, 4), border_radius=7)
    pygame.draw.rect(surf, f_base, r, border_radius=5)
    pygame.draw.polygon(surf, f_hi, [(r.left + 2, r.top + 1), (r.right - 3, r.top + 1), (r.right - t, r.top + t), (r.left + t, r.top + t)])
    pygame.draw.polygon(surf, f_hi, [(r.left + 1, r.top + 2), (r.left + t, r.top + t), (r.left + t, r.bottom - t), (r.left + 1, r.bottom - 3)])
    pygame.draw.polygon(surf, f_lo, [(r.left + t, r.bottom - t), (r.right - t, r.bottom - t), (r.right - 3, r.bottom - 2), (r.left + 2, r.bottom - 2)])
    pygame.draw.polygon(surf, f_lo, [(r.right - t, r.top + t), (r.right - 2, r.top + 2), (r.right - 2, r.bottom - 3), (r.right - t, r.bottom - t)])

    inner = r.inflate(-t * 2, -t * 2)
    pygame.draw.rect(surf, UI_FORGE["edge"], inner.inflate(4, 4), border_radius=4)
    pygame.draw.rect(surf, (15, 18, 26), inner, border_radius=3)

    # 2. Oberes Spruchband (Banner mit eingekerbten Pfeil-Enden wie im Referenzbild)
    hb_h = 34
    hb = pygame.Rect(inner.x, inner.y, inner.width, hb_h)
    pygame.draw.rect(surf, _scale_col(f_base, 0.55), hb)
    bx0, bx1 = hb.x + 8, hb.right - 8
    by0, by1, bcy = hb.y + 5, hb.bottom - 4, hb.y + 19
    rib_pts = [
        (bx0, by0), (bx1, by0),
        (bx1 - 7, bcy), (bx1, by1),
        (bx0, by1), (bx0 + 7, bcy),
    ]
    pygame.draw.polygon(surf, UI_FORGE["edge"], [(x, y + 1) for x, y in rib_pts])
    pygame.draw.polygon(surf, pal["banner"], rib_pts)
    pygame.draw.polygon(surf, UI_FORGE["edge"], rib_pts, 3)
    pygame.draw.polygon(surf, f_hi, rib_pts, 1)

    # 3. Massive Steinnische (y = inner.y + hb_h .. inner.y + hb_h + 132) MIT ECHTEN STEINZWICKELN!
    niche = pygame.Rect(inner.x, hb.bottom + 2, inner.width, 130)
    pygame.draw.rect(surf, (8, 10, 15), niche)

    # Atmosphärischer Lichtkegel hinter dem Artefakt (warm wie im Referenzbild)
    draw_additive_light(surf, (niche.centerx, niche.centery + 4), 74, glow_c, intensity=0.58)
    draw_additive_light(surf, (niche.centerx, niche.centery), 42, (255, 240, 200), intensity=0.22)

    # 3D-Trapez-Steinsockel am Boden der Nische + Kontaktschatten
    ped_h = 18
    ped_top_y = niche.bottom - ped_h
    ped_pts = [
        (niche.x + 28, ped_top_y),
        (niche.right - 28, ped_top_y),
        (niche.right - 12, niche.bottom - 4),
        (niche.x + 12, niche.bottom - 4),
    ]
    pygame.draw.polygon(surf, _scale_col(f_base, 0.38, 12), ped_pts)
    pygame.draw.line(surf, _scale_col(f_hi, 0.65), (niche.x + 28, ped_top_y), (niche.right - 28, ped_top_y), 1)
    pygame.draw.rect(surf, _scale_col(f_lo, 0.55), (niche.x + 12, niche.bottom - 5, niche.width - 24, 5))
    # Weicher dunkler Kontaktschatten auf dem Steinsockel
    sh_s = pygame.Surface((92, 14), pygame.SRCALPHA)
    pygame.draw.ellipse(sh_s, (0, 0, 0, 155), (0, 2, 92, 10))
    surf.blit(sh_s, (niche.centerx - 46, ped_top_y - 3))

    # Ausgeschnittene Steinzwickel & Seitenpfeiler auf eigener Alpha-Maske!
    spandrel = pygame.Surface(niche.size, pygame.SRCALPHA)
    spandrel.fill((*_scale_col(f_base, 0.72), 255))
    # Vertikale Steinpfeiler-Fugen links und rechts
    pil_w = 18
    pygame.draw.rect(spandrel, (*_scale_col(f_base, 0.86), 255), (0, 0, pil_w, niche.height))
    pygame.draw.rect(spandrel, (*_scale_col(f_base, 0.86), 255), (niche.width - pil_w, 0, pil_w, niche.height))
    for jy in (38, 76, 108):
        pygame.draw.line(spandrel, (*UI_FORGE["edge"], 220), (0, jy), (pil_w, jy), 2)
        pygame.draw.line(spandrel, (*UI_FORGE["edge"], 220), (niche.width - pil_w, jy), (niche.width, jy), 2)

    # Bogenöffnung ausstanzen (halbrund oben + rechteckig darunter)
    arch_w = niche.width - pil_w * 2
    arch_top = 10
    arch_spring_y = 66
    dome_rect = pygame.Rect(pil_w, arch_top, arch_w, (arch_spring_y - arch_top) * 2)
    pygame.draw.ellipse(spandrel, (0, 0, 0, 0), dome_rect)
    pygame.draw.rect(spandrel, (0, 0, 0, 0), (pil_w, arch_spring_y, arch_w, niche.height - arch_spring_y))

    # Gemeißelter Bogenring (Voussoirs) um die Öffnung + Pfeiler-Kapitelle
    pygame.draw.arc(spandrel, (*UI_FORGE["edge"], 255), dome_rect.inflate(12, 12), 0.0, math.pi, 3)
    pygame.draw.arc(spandrel, (*f_hi, 255), dome_rect.inflate(8, 8), 0.0, math.pi, 5)
    pygame.draw.arc(spandrel, (*UI_FORGE["edge"], 255), dome_rect.inflate(2, 2), 0.0, math.pi, 3)
    pygame.draw.line(spandrel, (*UI_FORGE["edge"], 255), (pil_w, arch_spring_y), (pil_w, niche.height), 2)
    pygame.draw.line(spandrel, (*f_hi, 255), (pil_w - 2, arch_spring_y), (pil_w - 2, niche.height), 1)
    pygame.draw.line(spandrel, (*UI_FORGE["edge"], 255), (niche.width - pil_w, arch_spring_y), (niche.width - pil_w, niche.height), 2)
    pygame.draw.line(spandrel, (*f_lo, 255), (niche.width - pil_w + 2, arch_spring_y), (niche.width - pil_w + 2, niche.height), 1)
    # Kapitell-Simse an den Bogenansätzen
    for kx in (2, niche.width - pil_w - 2):
        cap_r = pygame.Rect(kx, arch_spring_y - 4, pil_w, 7)
        pygame.draw.rect(spandrel, (*UI_FORGE["edge"], 255), cap_r.inflate(2, 2), border_radius=2)
        pygame.draw.rect(spandrel, (*f_hi, 255), cap_r, border_radius=1)

    surf.blit(spandrel, niche.topleft)

    # 4. Massiver Querbalken zwischen Nische und Textfeld
    beam = pygame.Rect(r.left + 3, niche.bottom, r.width - 6, 8)
    pygame.draw.rect(surf, UI_FORGE["edge"], beam.inflate(0, 2))
    pygame.draw.rect(surf, f_base, beam)
    pygame.draw.line(surf, f_hi, (beam.left + 2, beam.top + 1), (beam.right - 3, beam.top + 1), 2)
    pygame.draw.line(surf, f_lo, (beam.left + 2, beam.bottom - 1), (beam.right - 3, beam.bottom - 1), 1)

    # Horizontale Rahmenfugen & 4 Eckbeschläge mit Nieten
    for sy_j in (hb.bottom + 1, niche.bottom + 4):
        pygame.draw.line(surf, UI_FORGE["edge"], (r.left + 1, sy_j), (r.left + t, sy_j), 2)
        pygame.draw.line(surf, UI_FORGE["edge"], (r.right - t, sy_j), (r.right - 2, sy_j), 2)

    cw_b = 14
    for (cx_b, cy_b, dy_b) in (
        (r.left + 1, r.top + 1, 1),
        (r.right - cw_b - 1, r.top + 1, 1),
        (r.left + 1, r.bottom - cw_b - 1, -1),
        (r.right - cw_b - 1, r.bottom - cw_b - 1, -1),
    ):
        br = pygame.Rect(cx_b, cy_b, cw_b, cw_b)
        pygame.draw.rect(surf, UI_FORGE["edge"], br.inflate(2, 2), border_radius=3)
        pygame.draw.rect(surf, f_hi if dy_b > 0 else f_base, br, border_radius=2)
        pygame.draw.rect(surf, f_rim, br, width=1, border_radius=2)
        pygame.draw.rect(surf, UI_FORGE["edge"], (br.centerx - 2, br.centery - 2, 4, 4))
        pygame.draw.rect(surf, f_rim, (br.centerx - 1, br.centery - 1, 2, 2))

    pygame.draw.rect(surf, f_rim, r, width=2 if hovered else 1, border_radius=5)
    return niche, pal
def draw_forged_card(surf, rect, accent, bg=None, header_h=34, hovered=False, locked=False, alpha=250, thick=9, ribbon=True):
    """Detaillierte geschmiedete Dark-Fantasy-Karte mit 3D-Metallrahmen, Eckbeschlägen & Nieten."""
    r = pygame.Rect(rect)
    f_mid = _scale_col(accent, 0.36 if locked else (0.58 if hovered else 0.46), 8)
    f_hi = _scale_col(accent, 0.56 if locked else (1.05 if hovered else 0.85), 18)
    f_lo = _scale_col(accent, 0.22, 4)
    f_rim = _scale_col(accent, 0.72 if locked else (1.15 if hovered else 0.96), 24)
    inner_bg = bg or ((22, 27, 38) if hovered else (16, 20, 29))

    # 1. Dunkler Außenrand + massiver abgeschrägter Rahmen
    pygame.draw.rect(surf, UI_FORGE["edge"], r.inflate(4, 4), border_radius=8)
    pygame.draw.rect(surf, (*f_mid, alpha) if surf.get_flags() & pygame.SRCALPHA else f_mid, r, border_radius=6)

    # 2. Dicke 3D-Metallfase (oben/links hell, unten/rechts tief)
    t = thick
    pygame.draw.polygon(surf, f_hi, [(r.left + 4, r.top + 1), (r.right - 5, r.top + 1), (r.right - t, r.top + t), (r.left + t, r.top + t)])
    pygame.draw.polygon(surf, f_hi, [(r.left + 1, r.top + 4), (r.left + t, r.top + t), (r.left + t, r.bottom - t), (r.left + 1, r.bottom - 5)])
    pygame.draw.polygon(surf, f_lo, [(r.left + t, r.bottom - t), (r.right - t, r.bottom - t), (r.right - 5, r.bottom - 2), (r.left + 4, r.bottom - 2)])
    pygame.draw.polygon(surf, f_lo, [(r.right - t, r.top + t), (r.right - 2, r.top + 4), (r.right - 2, r.bottom - 5), (r.right - t, r.bottom - t)])

    # Rahmen-Segmentkerben (Mitte links/rechts & unten)
    mid_y = r.centery + 12
    for sy in (r.top + header_h + 10, mid_y):
        if r.top + 12 < sy < r.bottom - 12:
            pygame.draw.line(surf, UI_FORGE["edge"], (r.left + 2, sy), (r.left + t - 1, sy), 2)
            pygame.draw.line(surf, UI_FORGE["edge"], (r.right - t + 1, sy), (r.right - 3, sy), 2)

    # 3. Eingelassenes dunkles Innenfeld
    inner = r.inflate(-t * 2, -t * 2)
    pygame.draw.rect(surf, UI_FORGE["edge"], inner.inflate(4, 4), border_radius=5)
    pygame.draw.rect(surf, f_rim, inner.inflate(2, 2), width=1, border_radius=4)
    pygame.draw.rect(surf, inner_bg, inner, border_radius=4)

    # 4. Geschmiedetes Kopf-Banner / Band (falls header_h > 0)
    if header_h > 0:
        hb = pygame.Rect(inner.x + 2, inner.y + 2, inner.width - 4, min(header_h - 4, inner.height))
        h_fill = _scale_col(accent, 0.22 if locked else 0.30, 8)
        h_band = _scale_col(accent, 0.42 if locked else 0.56, 12)
        pygame.draw.rect(surf, h_fill, hb, border_top_left_radius=4, border_top_right_radius=4)
        if ribbon and hb.height >= 24:
            rib = pygame.Rect(hb.x + 8, hb.y + 6, hb.width - 16, max(16, hb.height - 10))
            pygame.draw.rect(surf, UI_FORGE["edge"], rib.inflate(2, 2), border_radius=4)
            pygame.draw.rect(surf, h_band, rib, border_radius=3)
            pygame.draw.line(surf, f_rim, (rib.left + 3, rib.top + 1), (rib.right - 4, rib.top + 1), 1)
            pygame.draw.rect(surf, f_hi, rib, width=1, border_radius=3)
        else:
            pygame.draw.rect(surf, h_band, (hb.x + 2, hb.y + 1, hb.width - 4, 3), border_radius=2)
        pygame.draw.line(surf, UI_FORGE["edge"], (hb.left, hb.bottom + 1), (hb.right, hb.bottom + 1), 2)
        pygame.draw.line(surf, f_hi, (hb.left, hb.bottom + 3), (hb.right, hb.bottom + 3), 1)

    # 5. Vier geschmiedete Eckbeschläge mit Nieten
    cw_b = max(12, t + 4)
    for (cx, cy, dx, dy) in (
        (r.left + 1, r.top + 1, 1, 1),
        (r.right - cw_b - 1, r.top + 1, -1, 1),
        (r.left + 1, r.bottom - cw_b - 1, 1, -1),
        (r.right - cw_b - 1, r.bottom - cw_b - 1, -1, -1),
    ):
        br = pygame.Rect(cx, cy, cw_b, cw_b)
        pygame.draw.rect(surf, UI_FORGE["edge"], br.inflate(2, 2), border_radius=3)
        pygame.draw.rect(surf, f_hi if dy > 0 else f_mid, br, border_radius=2)
        pygame.draw.rect(surf, f_rim, br, width=1, border_radius=2)
        rx = br.centerx
        ry = br.centery
        pygame.draw.rect(surf, UI_FORGE["edge"], (rx - 2, ry - 2, 4, 4))
        pygame.draw.rect(surf, f_rim, (rx - 1, ry - 1, 2, 2))

    pygame.draw.rect(surf, accent if hovered else f_rim, r, width=2 if hovered else 1, border_radius=6)


def draw_card_alcove(surf, rect, accent, time_sec=0.0, seed=0, locked=False):
    """Massive gewölbte Steinnische mit 3D-Steinbogen, Perspektiv-Sockel & Funken."""
    r = pygame.Rect(rect)
    f_mid = _scale_col(accent, 0.34 if locked else 0.50, 10)
    f_hi = _scale_col(accent, 0.50 if locked else 0.88, 16)
    f_lo = _scale_col(accent, 0.20, 4)

    # Äußere Rahmenplatte der Nische
    pygame.draw.rect(surf, UI_FORGE["edge"], r.inflate(4, 4), border_radius=7)
    pygame.draw.rect(surf, f_mid, r, border_radius=6)
    pygame.draw.rect(surf, f_hi, r, width=1, border_radius=6)

    # Dunkle Gewölbe-Kammer im Inneren
    arch_r = r.inflate(-10, -10)
    pygame.draw.rect(surf, UI_FORGE["edge"], arch_r.inflate(2, 2), border_radius=5)
    pygame.draw.rect(surf, (10, 12, 18), arch_r, border_radius=4)

    # Dicker gemeißelter Steinbogen (oberer Rundbogen + Seitenpfeiler)
    dome = pygame.Rect(arch_r.x + 2, arch_r.y + 2, arch_r.width - 4, arch_r.height - 4)
    pygame.draw.ellipse(surf, (16, 20, 30), dome)
    pygame.draw.rect(surf, (16, 20, 30), (dome.x, dome.centery, dome.width, arch_r.bottom - dome.centery - 2))
    # Bogen-Schatten & -Kante (mehrlagig für 3D-Tiefe)
    pygame.draw.arc(surf, f_lo, dome.inflate(4, 4), 0.0, math.pi, 5)
    pygame.draw.arc(surf, f_hi, dome, 0.0, math.pi, 3)
    pygame.draw.arc(surf, UI_FORGE["edge"], dome.inflate(-4, -4), 0.0, math.pi, 2)

    # 3D-Perspektiv-Steinsockel am Boden der Nische
    shelf_h = max(12, r.height // 6)
    shelf = pygame.Rect(arch_r.x + 2, arch_r.bottom - shelf_h, arch_r.width - 4, shelf_h)
    pts_top = [
        (shelf.left + 8, shelf.top),
        (shelf.right - 8, shelf.top),
        (shelf.right, shelf.bottom - 3),
        (shelf.left, shelf.bottom - 3),
    ]
    pygame.draw.polygon(surf, _scale_col(accent, 0.24, 18), pts_top)
    pygame.draw.line(surf, f_hi, (shelf.left + 8, shelf.top), (shelf.right - 8, shelf.top), 1)
    pygame.draw.rect(surf, _scale_col(accent, 0.14, 10), (shelf.left, shelf.bottom - 4, shelf.width, 4))

    if not locked:
        # Kräftiger Lichtkegel in der Nische
        draw_additive_light(surf, (r.centerx, r.centery), max(46, r.height // 2 + 16), accent, intensity=0.52)
        draw_additive_light(surf, (r.centerx, r.centery - 4), max(28, r.height // 3 + 6), (255, 240, 210), intensity=0.18)
        # Funkelnde Pixel-Sterne wie im Dark-Fantasy-Referenzbild
        sparkle_offsets = ((-0.28, -0.22), (0.30, -0.18), (-0.23, 0.14), (0.25, 0.12), (0.04, -0.32))
        for si, (ox_f, oy_f) in enumerate(sparkle_offsets):
            tw = 0.45 + 0.55 * math.sin(time_sec * 3.8 + seed * 1.7 + si * 2.1)
            if tw > 0.50:
                sx = int(r.centerx + ox_f * r.width)
                sy = int(r.centery + oy_f * r.height)
                sc = tuple(min(255, int(c * tw + 115)) for c in accent)
                pygame.draw.rect(surf, sc, (sx, sy, 2, 2))
                if tw > 0.78:
                    pygame.draw.line(surf, sc, (sx - 2, sy), (sx + 3, sy), 1)
                    pygame.draw.line(surf, sc, (sx, sy - 2), (sx, sy + 3), 1)

    pygame.draw.rect(surf, f_hi, r, width=1, border_radius=6)


_LIGHT_CACHE = {}


def draw_additive_light(surf, center, radius, color, intensity=0.55):
    """Weicher radialer additiver Lichtschein (BLEND_RGB_ADD) für Fackeln, Kerzen & Portale."""
    rad = max(8, int(radius))
    q_rad = (rad // 4) * 4
    q_int = round(max(0.05, min(1.0, intensity)), 2)
    key = (q_rad, color, q_int)
    glow = _LIGHT_CACHE.get(key)
    if glow is None:
        d = q_rad * 2
        glow = pygame.Surface((d, d))
        glow.fill((0, 0, 0))
        steps = 28
        for i in range(steps, 0, -1):
            frac = i / steps
            falloff = (1.0 - frac) ** 2.1
            r_step = max(2, int(q_rad * frac))
            c = tuple(min(255, int(ch * falloff * q_int)) for ch in color)
            pygame.draw.circle(glow, c, (q_rad, q_rad), r_step)
        _LIGHT_CACHE[key] = glow
    surf.blit(glow, (int(center[0]) - q_rad, int(center[1]) - q_rad), special_flags=pygame.BLEND_RGB_ADD)


def format_bonuses_for_card(item, font, max_width, max_lines=2):
    """Gibt alle Gegenstandsboni auf 1–2 Zeilen ohne Abschneiden zurück."""
    full = format_item_bonuses(item)
    lines = wrap_text(full, font, max_width)
    if len(lines) <= max_lines:
        return lines
    compact = (
        full.replace("Schwert-", "Schw.")
        .replace("Schild-", "Sch.")
        .replace("Magie-", "Mag.")
        .replace("Max. HP", "HP")
        .replace("Rüstung", "Rüst.")
    )
    lines = wrap_text(compact, font, max_width)
    if len(lines) <= max_lines:
        return lines
    ultra = (
        compact.replace("Schw.", "Sw.")
        .replace("Sch.", "Sd.")
        .replace("Mag.", "Mg.")
        .replace(", ", " • ")
    )
    return wrap_text(ultra, font, max_width)[:max_lines]


def compute_item_comparison(player, item):
    """Berechnet Live-Stat-Deltas gegenüber dem aktuell im selben Slot getragenen Item."""
    slot = item.get("slot")
    if slot == "consumable":
        miss_hp = max(0, player["max_hp"] - player["hp"])
        miss_ar = max(0, player["max_armor"] - player["armor"])
        eff_hp = min(miss_hp, int(item.get("heal", 0)))
        eff_ar = min(miss_ar, int(item.get("armor_restore", 0)))
        chips = [
            (f"+{item.get('heal', 0)} HP (jetzt +{eff_hp})", COLORS["hp_green"]),
            (f"+{item.get('armor_restore', 0)} Rüst. (jetzt +{eff_ar})", COLORS["shield_blue"]),
        ]
        return "Verbrauchsgut", chips, ""

    cur_eq = player["equipment"].get(slot)
    eq_name = cur_eq["name"] if cur_eq else "Leer"
    if cur_eq and cur_eq.get("id") == item.get("id"):
        return eq_name, [("Identisch angelegt", COLORS["cyan_neon"])], ""

    new_b = item.get("bonuses", {})
    old_b = cur_eq.get("bonuses", {}) if cur_eq else {}
    deltas = []
    short_names = {"sword": "Schw.", "shield": "Schild-", "magic": "Magie-"}
    for st in ACTION_ORDER:
        da = int(new_b.get(st, {}).get("atk", 0)) - int(old_b.get(st, {}).get("atk", 0))
        dd = int(new_b.get(st, {}).get("def", 0)) - int(old_b.get(st, {}).get("def", 0))
        if da != 0:
            deltas.append((f"{da:+d} {short_names[st]}ATK", COLORS["hp_green"] if da > 0 else COLORS["sword_red"]))
        if dd != 0:
            deltas.append((f"{dd:+d} {short_names[st]}DEF", COLORS["hp_green"] if dd > 0 else COLORS["sword_red"]))

    dhp = int(item.get("max_hp_bonus", 0)) - (int(cur_eq.get("max_hp_bonus", 0)) if cur_eq else 0)
    dar = int(item.get("max_armor_bonus", 0)) - (int(cur_eq.get("max_armor_bonus", 0)) if cur_eq else 0)
    if dhp != 0:
        deltas.append((f"{dhp:+d} HP", COLORS["hp_green"] if dhp > 0 else COLORS["sword_red"]))
    if dar != 0:
        deltas.append((f"{dar:+d} Rüst.", COLORS["shield_blue"] if dar > 0 else COLORS["sword_red"]))

    # Prüfen, ob das Anlegen einen Set-Bonus (2/3 oder 3/3) aktiviert!
    set_hint = ""
    b_type = item.get("build")
    if b_type in BUILD_SETS:
        cnt_now = sum(1 for s_k, eq_i in player["equipment"].items() if eq_i and eq_i.get("build") == b_type)
        cnt_after = sum(
            1
            for s_k in ("weapon", "armor", "relic")
            if ((item if s_k == slot else player["equipment"].get(s_k)) or {}).get("build") == b_type
        )
        if cnt_after > cnt_now and cnt_after >= 2:
            set_hint = f"Set {BUILD_NAMES[b_type]} ({cnt_after}/3)!"

    if not deltas:
        deltas.append(("±0 Werte", COLORS["text_dim"]))
    return eq_name, deltas, set_hint


def has_affordable_shop_upgrade(player):
    """Prüft, ob im Basar eine freigeschaltete, noch nicht besessene Ausrüstung bezahlbar ist."""
    if not player:
        return False
    owned = get_owned_equipment_ids(player)
    unlocked = int(player.get("unlocked_floor", 1))
    gold = int(player.get("gold", 0))
    for it in SHOP_ITEMS:
        if it.get("slot") == "consumable":
            continue
        if it["id"] in owned:
            continue
        if unlocked >= int(it.get("req_floor", 1)) and gold >= int(it.get("price", 0)):
            return True
    return False


def get_item_icon_key(item):
    """Ordnet jedem Shop-/Beutel-Item sein Pixel-Icon zu."""
    slot = item.get("slot")
    if slot == "weapon":
        if item.get("build") == "mage":
            return "magic"
        if item.get("build") == "tank":
            return "shield"
        return "sword"
    if slot == "armor":
        return "armor"
    if slot == "relic":
        return "relic"
    if item.get("id") == "greater_heal_potion":
        return "greater_potion"
    return "potion"


# ============================================================================
# HAUPT-CONTROLLER DER KLEIN ARENA DUNGEON GUI
# ============================================================================

class KleinArenaGUI:
    """Steuert Hub-Insel, Klein Arena-HUD, Etagen-Runs, Rüstung, Beutekarten & XP-Training."""

    def __init__(self, headless=False):
        if headless:
            os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        else:
            SoundEngine.pre_init()
        pygame.init()
        pygame.display.set_caption("Klein Arena — Dungeon RPG")

        flags = 0 if (headless or sys.platform == "emscripten") else (pygame.SCALED | pygame.RESIZABLE)
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT), flags)
        self.canvas = pygame.Surface((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.fonts = load_fonts()
        self.sprites = SpriteBank()
        self.sfx = SoundEngine(headless=headless)

        self.hub_bg, self.hub_meta = build_catacombs_hub_scene(self.sprites.catacombs, WIDTH, HEIGHT)
        self.battle_bg = build_catacombs_battle_stage(self.sprites.catacombs, WIDTH, HEIGHT)

        # Zustand
        self.running = True
        self.state = "title"  # "title" | "hub" | "battle"
        self.modal = None     # None | "arena" | "shop" | "inventory" | "tavern" | "guide"
        self.show_audio_modal = False
        self.dragging_slider = None
        self.audio_slider_rects = {}
        self.altar_tab = "training"  # "training" | "guide"
        self.selected_start_floor = 1
        self.show_controls_hint = True
        self.player = None
        self.hero_name_input = "Wanderer"
        self.save_exists = has_savegame()
        self.saved_preview = None
        self.retreat_confirm_timer = 0.0
        self.footstep_timer = 0.0
        self.loot_reveal_timer = 1.0
        self.turn_action_timer = 0.0
        self._hovered_key_prev = None
        self._hovered_key_cur = None
        self._refresh_save_preview()

        # Hub-Koordinaten exakt auf der 16x16->3x Katakomben-Map ausgerichtet!
        px0, py0 = self.hub_meta["portal_center"]
        self.hero_pos = [float(px0), float(py0)]
        self.walk_target = None
        self.pending_station_modal = None
        self.hero_facing_left = False
        self.hero_moving = False
        self.walk_anim_timer = 0.0
        self.global_time = 0.0

        self.walk_zones = self.hub_meta["walk_zones"]
        sc = self.hub_meta["station_centers"]
        si = self.hub_meta["station_interact"]

        self.stations = [
            {
                "id": "arena",
                "title": "DUNGEON",
                "sub": "Etagen-Run [1]",
                "pos": sc["arena"],
                "interact_pos": si["arena"],
                "radius": 108,
                "color": COLORS["coral"],
            },
            {
                "id": "shop",
                "title": "BASAR",
                "sub": "Handel [2]",
                "pos": sc["shop"],
                "interact_pos": si["shop"],
                "radius": 104,
                "color": COLORS["cyan_neon"],
            },
            {
                "id": "inventory",
                "title": "AUSRÜSTUNG",
                "sub": "Builds [3]",
                "pos": sc["inventory"],
                "interact_pos": si["inventory"],
                "radius": 98,
                "color": COLORS["magic_magenta"],
            },
            {
                "id": "tavern",
                "title": "TAVERNE",
                "sub": f"Rast ({TAVERN_COST}G) [4]",
                "pos": sc["tavern"],
                "interact_pos": si["tavern"],
                "radius": 96,
                "color": COLORS["gold"],
            },
            {
                "id": "guide",
                "title": "RUNEN-ALTAR",
                "sub": "XP-Training [5]",
                "pos": sc["guide"],
                "interact_pos": si["guide"],
                "radius": 94,
                "color": COLORS["hp_green"],
            },
        ]

        rng = random.Random(99)
        self.ambient_motes = [
            {
                "x": rng.uniform(130, 990),
                "y": rng.uniform(90, 540),
                "vy": rng.uniform(-12, -26),
                "phase": rng.uniform(0, math.tau),
                "size": rng.choice([2, 2, 3, 4]),
                "col": rng.choice([COLORS["cyan_neon"], COLORS["gold"], (255, 168, 86), COLORS["water_bright"]]),
            }
            for _ in range(38)
        ]

        # Menüs
        self.shop_tab = "buy"
        self.shop_filter = "all"
        self.shop_page = 0
        self.sell_page = 0
        self.bag_page = 0

        # Dungeon-Run & Kampf-Animationen
        self.run_session = None
        self.show_enemy_inspect = False
        self.show_potion_picker = False
        self.last_turn_fx = None
        self.clash_banner_timer = 0.0
        self.vfx_slash_timer = 0.0
        self.vfx_slash_type = None
        self.vfx_slash_target = (810, 290)
        self.hero_lunge = 0.0
        self.enemy_lunge = 0.0
        self.hero_flash = 0.0
        self.enemy_flash = 0.0
        self.shake_timer = 0.0
        self.shake_power = 0.0
        self.hit_stop_timer = 0.0

        self.disp_player_hp = 100.0
        self.disp_player_armor = 25.0
        self.disp_enemy_hp = 50.0
        self.disp_enemy_armor = 10.0
        self.bar_disp = {"p_hp": 100.0, "p_ar": 25.0, "e_hp": 50.0, "e_ar": 10.0}
        self.bar_trail = {"p_hp": 100.0, "p_ar": 25.0, "e_hp": 50.0, "e_ar": 10.0}
        self.bar_hold = {"p_hp": 0.0, "p_ar": 0.0, "e_hp": 0.0, "e_ar": 0.0}
        self.bar_prev_target = {"p_hp": 100.0, "p_ar": 25.0, "e_hp": 50.0, "e_ar": 10.0}

        self.floating_texts = []
        self.particles = []
        self.toasts = []
        self.click_areas = []

    # ------------------------------------------------------------------------
    # EFFEKTE & FEEDBACK
    # ------------------------------------------------------------------------

    def push_toast(self, message, color=None):
        self.toasts.append({"text": message, "color": color or COLORS["cyan_neon"], "timer": 3.0})
        if len(self.toasts) > 3:
            self.toasts = self.toasts[-3:]

    def spawn_floating(self, text, pos, color, big=False):
        self.floating_texts.append({
            "text": str(text),
            "x": float(pos[0]),
            "y": float(pos[1]),
            "vy": -54.0 if big else -38.0,
            "timer": 1.25,
            "color": color,
            "big": big,
        })

    def spawn_burst(self, pos, color, count=20):
        for _ in range(count):
            ang = random.uniform(0, math.tau)
            spd = random.uniform(55, 225)
            self.particles.append({
                "x": float(pos[0]),
                "y": float(pos[1]),
                "vx": math.cos(ang) * spd,
                "vy": math.sin(ang) * spd - 36.0,
                "size": random.choice([4, 5, 6, 7]),
                "color": color,
                "timer": random.uniform(0.32, 0.72),
            })

    def trigger_shake(self, power=7.0, duration=0.24):
        self.shake_power = max(self.shake_power, power)
        self.shake_timer = max(self.shake_timer, duration)

    def register_click(self, rect, callback):
        self.click_areas.append((pygame.Rect(rect), callback))

    def register_hover(self, key, is_loot=False):
        """Merkt sich das aktuell überfahrene UI-Element für dezentes Hover-Audio ohne Spam."""
        self._hovered_key_cur = (key, bool(is_loot))

    def _sync_audio_context(self):
        """Steuert adaptiven Musik-Zustand (Hub -> Kampf -> Boss) & räumliche Wasser-Ambience."""
        if self.state == "title":
            self.sfx.set_music_state("title")
            return

        if self.state == "hub":
            self.sfx.set_music_state("hub")
            # Distanz zum Smaragd-Wasserkanal & der Steinbrücke im Osten berechnen
            em_lights = self.hub_meta.get("emerald_lights", [])
            if len(em_lights) >= 2:
                p0 = em_lights[0][0]
                p1 = em_lights[1][0]
                bridge_pt = ((p0[0] + p1[0]) * 0.5 - 36.0, (p0[1] + p1[1]) * 0.5)
                dists = [
                    math.hypot(self.hero_pos[0] - p0[0], self.hero_pos[1] - p0[1]),
                    math.hypot(self.hero_pos[0] - p1[0], self.hero_pos[1] - p1[1]),
                    math.hypot(self.hero_pos[0] - bridge_pt[0], self.hero_pos[1] - bridge_pt[1]),
                ]
                min_d = min(dists)
                # Ab ~520px sanft hörbar, direkt an der Kanalbrücke (<115px) volle Präsenz
                prox = max(0.0, min(1.0, (520.0 - min_d) / 405.0))
                pan_r = max(-0.4, min(0.5, (bridge_pt[0] - self.hero_pos[0]) / 420.0))
                self.sfx.set_water_proximity(prox, pan_right=pan_r)
            return

        if self.state == "battle" and self.run_session:
            ph = self.run_session.phase
            if ph == "combat":
                is_boss = bool(self.run_session.enemy.get("is_boss"))
                self.sfx.set_music_state("boss" if is_boss else "combat")
            elif ph in ("loot", "intermission"):
                # Innerhalb des Runs läuft die Kampfmusik weiter (kein Rückfall auf die ruhige Hub-Musik)
                if self.sfx.music_state not in ("combat", "boss"):
                    self.sfx.set_music_state("combat")
            elif ph == "defeat":
                self.sfx.set_music_state("defeat")

    # ------------------------------------------------------------------------
    # SPIELFLOW & DUNGEON-RUN-AKTIONEN
    # ------------------------------------------------------------------------

    def _sync_display_bars(self):
        if self.player is not None:
            php = float(self.player["hp"])
            par = float(self.player["armor"])
            self.disp_player_hp = php
            self.disp_player_armor = par
            self.bar_disp["p_hp"] = self.bar_trail["p_hp"] = self.bar_prev_target["p_hp"] = php
            self.bar_disp["p_ar"] = self.bar_trail["p_ar"] = self.bar_prev_target["p_ar"] = par
            self.bar_hold["p_hp"] = self.bar_hold["p_ar"] = 0.0
        if self.run_session is not None:
            ehp = float(self.run_session.enemy["hp"])
            ear = float(self.run_session.enemy["armor"])
            self.disp_enemy_hp = ehp
            self.disp_enemy_armor = ear
            self.bar_disp["e_hp"] = self.bar_trail["e_hp"] = self.bar_prev_target["e_hp"] = ehp
            self.bar_disp["e_ar"] = self.bar_trail["e_ar"] = self.bar_prev_target["e_ar"] = ear
            self.bar_hold["e_hp"] = self.bar_hold["e_ar"] = 0.0

    def _get_bar_targets(self):
        targets = {}
        if self.player is not None:
            targets["p_hp"] = float(max(0, self.player["hp"]))
            targets["p_ar"] = float(max(0, self.player["armor"]))
        if self.run_session is not None:
            targets["e_hp"] = float(max(0, self.run_session.enemy["hp"]))
            targets["e_ar"] = float(max(0, self.run_session.enemy["armor"]))
        return targets

    def _notify_bar_targets(self):
        """Aktiviert die weiße Schadens-Unterlage sofort beim Treffer (auch schon im Hit-Stop)."""
        for key, target in self._get_bar_targets().items():
            prev = self.bar_prev_target[key]
            if target < prev - 0.01:
                self.bar_trail[key] = max(self.bar_trail[key], self.bar_disp[key], prev)
                # Sofortiger leichter Rückstoß der Hauptleiste, damit die weiße Schadenszone aufblitzt
                self.bar_disp[key] = self.bar_disp[key] - (self.bar_disp[key] - target) * 0.35
                self.bar_hold[key] = 0.24
            elif target > prev + 0.01:
                self.bar_hold[key] = 0.0
            self.bar_prev_target[key] = target
        self._mirror_disp_bars()

    def _step_recoil_bars(self, dt):
        """Bewegt erst die Hauptleiste weich herunter und zieht danach die weiße Schadens-Unterlage nach."""
        for key, target in self._get_bar_targets().items():
            prev = self.bar_prev_target[key]
            if target < prev - 0.01:
                self.bar_trail[key] = max(self.bar_trail[key], self.bar_disp[key], prev)
                self.bar_disp[key] = self.bar_disp[key] - (self.bar_disp[key] - target) * 0.35
                self.bar_hold[key] = 0.24
            elif target > prev + 0.01:
                self.bar_hold[key] = 0.0
            self.bar_prev_target[key] = target

            disp = self.bar_disp[key]
            disp += (target - disp) * min(1.0, dt * 13.0)
            if abs(target - disp) < 0.12:
                disp = target
            self.bar_disp[key] = disp

            trail = self.bar_trail[key]
            if trail < disp:
                trail = disp
                self.bar_hold[key] = 0.0
            elif trail > target:
                if self.bar_hold[key] > 0.0:
                    self.bar_hold[key] = max(0.0, self.bar_hold[key] - dt)
                else:
                    trail += (target - trail) * min(1.0, dt * 5.0)
                    if abs(trail - target) < 0.18:
                        trail = target
            else:
                trail = target
                self.bar_hold[key] = 0.0
            self.bar_trail[key] = trail
        self._mirror_disp_bars()

    def _mirror_disp_bars(self):
        self.disp_player_hp = self.bar_disp["p_hp"]
        self.disp_player_armor = self.bar_disp["p_ar"]
        self.disp_enemy_hp = self.bar_disp["e_hp"]
        self.disp_enemy_armor = self.bar_disp["e_ar"]

    def toggle_audio_mute(self):
        if not self.sfx.available:
            self.push_toast("Audio nicht verfügbar (Fallback-Modus aktiv)", COLORS["text_dim"])
            return
        muted = self.sfx.toggle_mute()
        if not muted:
            self.sfx.play("ui_click", volume=0.8)
        self.push_toast("Ton: STUMM [M]" if muted else "Ton: AN [M]", COLORS["gold"] if muted else COLORS["cyan_neon"])

    def start_new_game(self):
        self.player = create_player(self.hero_name_input)
        self.selected_start_floor = 1
        self._sync_display_bars()
        px0, py0 = self.hub_meta["portal_center"]
        self.hero_pos = [float(px0), float(py0)]
        self.walk_target = None
        self.modal = None
        self.state = "hub"
        self.push_toast(f"Willkommen im Dungeon, {self.player['name']}!", COLORS["hp_green"])

    def load_existing_game(self):
        loaded, msg = load_player_silent()
        if loaded is None:
            self.push_toast(msg, COLORS["sword_red"])
            return
        self.player = loaded
        self.selected_start_floor = self.player.get("unlocked_floor", 1)
        self._sync_display_bars()
        px0, py0 = self.hub_meta["portal_center"]
        self.hero_pos = [float(px0), float(py0)]
        self.walk_target = None
        self.modal = None
        self.state = "hub"
        self.push_toast(msg, COLORS["hp_green"])

    def open_station_modal(self, station_id, altar_tab=None):
        self.particles.clear()
        self.floating_texts.clear()
        if station_id == "arena" and self.player:
            self.selected_start_floor = max(1, min(self.selected_start_floor, self.player.get("unlocked_floor", 1)))
        if station_id == "guide":
            self.altar_tab = altar_tab or "training"
        self.shop_filter = "all"
        self.shop_page = 0
        self.sell_page = 0
        self.bag_page = 0
        self.modal = station_id

    def start_dungeon_run(self, start_floor=1):
        self.sfx.play("card_click")
        self.run_session = DungeonRunSession(self.player, start_floor=start_floor)
        self._sync_display_bars()
        self.last_turn_fx = None
        self.clash_banner_timer = 0.0
        self.vfx_slash_timer = 0.0
        self.hit_stop_timer = 0.0
        self.turn_action_timer = 0.0
        self.show_enemy_inspect = False
        self.show_potion_picker = False
        self.toasts.clear()
        self.modal = None
        self.state = "battle"

    def handle_battle_move(self, move_key, force=False):
        if not self.run_session or self.run_session.phase != "combat":
            return
        if not force and self.turn_action_timer > 0.0:
            return
        self.show_potion_picker = False
        prev_e_ar = int(self.run_session.enemy.get("armor", 0))
        prev_p_ar = int(self.player.get("armor", 0))
        outcome = self.run_session.play_move(move_key)
        if not outcome:
            return
        if outcome.get("type") == "cooldown":
            self.sfx.play("card_locked")
            self.trigger_shake(power=2.8, duration=0.12)
            self.push_toast(outcome["message"], COLORS["sword_red"])
            return

        self.turn_action_timer = 0.68

        e_shattered = (prev_e_ar > 0 and int(self.run_session.enemy.get("armor", 0)) == 0)
        p_shattered = (prev_p_ar > 0 and int(self.player.get("armor", 0)) == 0)
        self.sfx.play("ui_click", volume=0.52)
        self._apply_turn_visuals(outcome, e_shattered=e_shattered, p_shattered=p_shattered)
        self._notify_bar_targets()
        if self.run_session.phase != "combat":
            # Beim Übergang in Beute-Draft / Niederlage alte Kampfzahlen, Toasts & Hit-Stop leeren
            self.hit_stop_timer = 0.0
            self.retreat_confirm_timer = 0.0
            self.floating_texts.clear()
            self.particles.clear()
            self.toasts.clear()
            if self.run_session.phase == "loot":
                self.loot_reveal_timer = 0.0
                rew = self.run_session.last_room_reward or {}
                if rew.get("boss_cleared"):
                    self.sfx.play_stinger("boss_win")
                    for c_i, sem in enumerate((0, 2, 4)):
                        self.sfx.schedule_sfx(0.08 + c_i * 0.080, f"card_deal_{c_i + 1}", volume=0.88, semitones=sem, randomize=False)
                else:
                    self.sfx.play_stinger("room_win")
                    for c_i, sem in enumerate((0, 2, 4)):
                        self.sfx.schedule_sfx(0.06 + c_i * 0.080, f"card_deal_{c_i + 1}", volume=0.88, semitones=sem, randomize=False)
            elif self.run_session.phase == "defeat":
                self.sfx.clear_scheduled()
                self.sfx.play_stinger("defeat")

    def handle_battle_potion(self, item_id=None, force=False):
        if not self.run_session or self.run_session.phase != "combat":
            return
        if not force and self.turn_action_timer > 0.0:
            return
        consumables = get_consumables_summary(self.player)
        if len(consumables) > 1 and item_id is None and not self.show_potion_picker:
            self.sfx.play("card_click")
            self.show_potion_picker = True
            return
        self.show_potion_picker = False
        outcome = self.run_session.drink_potion(item_id=item_id)
        if not outcome:
            return
        if outcome.get("type") == "error":
            self.sfx.play("card_locked")
            self.push_toast(outcome["message"], COLORS["sword_red"])
            return
        self.turn_action_timer = 0.68
        self.sfx.play("card_click", volume=0.6)
        self._apply_turn_visuals(outcome)
        self._notify_bar_targets()

    def _apply_turn_visuals(self, turn, e_shattered=False, p_shattered=False):
        # Alte Kampfzahlen der Vorrunde entfernen, damit nur der aktuelle Treffer gestochen scharf steht
        self.floating_texts.clear()
        self.last_turn_fx = turn
        self.clash_banner_timer = 2.5
        hero_anchor = (312, 300)
        enemy_anchor = (810, 290)

        if turn["type"] == "potion":
            self.sfx.play("potion_drink", duck=0.20)
            self.spawn_burst(hero_anchor, COLORS["hp_green"], 20)
            if turn["healed_player"] > 0:
                self.spawn_floating(f"+{turn['healed_player']} HP", (hero_anchor[0], hero_anchor[1] - 54), COLORS["hp_green"], big=True)
            if turn["player_armor_gain"] > 0:
                self.spawn_floating(f"+{turn['player_armor_gain']} RÜST", (hero_anchor[0], hero_anchor[1] - 26), COLORS["shield_blue"])
            tot_graze = turn["player_armor_dmg"] + turn["player_hp_dmg"]
            if tot_graze > 0:
                self.sfx.schedule_sfx(0.055, "enemy_hit", volume=0.52, randomize=True)
                self.enemy_lunge = 1.0
                self.hero_flash = 0.18
                col = COLORS["shield_blue"] if turn["player_hp_dmg"] == 0 else COLORS["sword_red"]
                self.spawn_floating(f"-{tot_graze}", (hero_anchor[0] + 44, hero_anchor[1] - 10), col)
            return

        res = turn["outcome"]
        p_col = STANCE_META[turn["player_move"]]["color"]
        e_col = STANCE_META[turn["enemy_move"]]["color"]
        shattered_any = bool(e_shattered or p_shattered)

        if res == "win":
            # Aushol-Whoosh sofort (t=0), Kontakt-Impact + Sub-Bass + Kombo-Pitch exakt im 60ms-Hit-Stop!
            self.sfx.play_combat_exchange(
                stance=turn["player_move"],
                outcome="win",
                combo_streak=turn["streak"],
                armor_shattered=shattered_any,
                hit_stop_delay=0.046,
            )
            self.hero_lunge = 1.0
            self.enemy_flash = 0.24
            self.vfx_slash_timer = 0.42
            self.vfx_slash_type = turn["player_move"]
            self.vfx_slash_target = enemy_anchor
            # 60 ms Hit-Stop im Moment des starken Treffers
            self.hit_stop_timer = 0.060
            self.trigger_shake(power=9.5 if turn["streak"] >= 2 else 6.0, duration=0.25)
            self.spawn_burst(enemy_anchor, p_col, 24)
            y_off = enemy_anchor[1] - 58
            if e_shattered:
                self.spawn_floating("RÜSTUNG GEBROCHEN!", (WIDTH // 2, 246), COLORS["cyan_glow"])
            if turn["enemy_armor_dmg"] > 0:
                self.spawn_floating(f"-{turn['enemy_armor_dmg']} RÜST", (enemy_anchor[0], y_off), COLORS["shield_blue"], big=(turn["enemy_hp_dmg"] == 0))
                y_off += 28
            if turn["enemy_hp_dmg"] > 0:
                self.spawn_floating(
                    f"-{turn['enemy_hp_dmg']} HP",
                    (enemy_anchor[0], y_off),
                    COLORS["gold"] if turn["streak"] >= 2 else COLORS["sword_red"],
                    big=True,
                )
            if turn["player_armor_gain"] > 0:
                self.spawn_floating(f"+{turn['player_armor_gain']} RÜST", (hero_anchor[0], hero_anchor[1] - 52), COLORS["cyan_neon"])
            if turn["healed_player"] > 0:
                self.spawn_floating(f"+{turn['healed_player']} HP", (hero_anchor[0], hero_anchor[1] - 28), COLORS["hp_green"])
            for idx, note in enumerate(turn["notes"]):
                self.spawn_floating(note, (WIDTH // 2, 272 - idx * 24), COLORS["cyan_neon"])

        elif res == "lose":
            has_hs = (turn["player_armor_dmg"] + turn["player_hp_dmg"] >= 8)
            self.sfx.play_combat_exchange(
                stance=turn["enemy_move"],
                outcome="lose",
                combo_streak=0,
                armor_shattered=shattered_any,
                hit_stop_delay=0.046 if has_hs else 0.030,
            )
            self.enemy_lunge = 1.0
            self.hero_flash = 0.25
            self.vfx_slash_timer = 0.42
            self.vfx_slash_type = turn["enemy_move"]
            self.vfx_slash_target = hero_anchor
            if has_hs:
                self.hit_stop_timer = 0.060
            self.trigger_shake(power=7.5, duration=0.26)
            self.spawn_burst(hero_anchor, e_col, 22)
            y_off = hero_anchor[1] - 58
            if p_shattered:
                self.spawn_floating("SCHILD ZERBROCHEN!", (hero_anchor[0], y_off - 28), COLORS["coral"])
            if turn["player_armor_dmg"] > 0:
                self.spawn_floating(f"-{turn['player_armor_dmg']} RÜST", (hero_anchor[0], y_off), COLORS["shield_blue"], big=(turn["player_hp_dmg"] == 0))
                y_off += 28
            if turn["player_hp_dmg"] > 0:
                self.spawn_floating(f"-{turn['player_hp_dmg']} HP", (hero_anchor[0], y_off), COLORS["sword_red"], big=True)
            if turn["enemy_armor_gain"] > 0:
                self.spawn_floating(f"+{turn['enemy_armor_gain']} RÜST", (enemy_anchor[0], enemy_anchor[1] - 48), COLORS["cyan_neon"])

        else:
            self.sfx.play_combat_exchange(
                stance=turn["player_move"],
                outcome="tie",
                combo_streak=0,
                armor_shattered=shattered_any,
                hit_stop_delay=0.032,
            )
            self.hero_lunge = 0.72
            self.enemy_lunge = 0.72
            self.hero_flash = 0.16
            self.enemy_flash = 0.16
            self.vfx_slash_timer = 0.34
            self.vfx_slash_type = turn["player_move"]
            self.vfx_slash_target = (WIDTH // 2, 295)
            self.trigger_shake(power=4.5, duration=0.18)
            self.spawn_burst((WIDTH // 2, 295), COLORS["gold"], 18)
            e_tot = turn["enemy_armor_dmg"] + turn["enemy_hp_dmg"]
            p_tot = turn["player_armor_dmg"] + turn["player_hp_dmg"]
            self.spawn_floating(f"-{e_tot}", (enemy_anchor[0], enemy_anchor[1] - 44), COLORS["gold"])
            self.spawn_floating(f"-{p_tot}", (hero_anchor[0], hero_anchor[1] - 44), COLORS["sword_red"])
            if turn["player_armor_gain"] > 0:
                self.spawn_floating(f"+{turn['player_armor_gain']} RÜST", (hero_anchor[0], hero_anchor[1] - 18), COLORS["cyan_neon"])

        locked_move = turn.get("locked_move")
        if locked_move in ACTIONS:
            self.push_toast(
                f"{ACTIONS[locked_move]['name']} 3x genutzt — für 2 Züge gesperrt!",
                COLORS["gold"],
            )

    def handle_loot_pick(self, idx, force=False):
        if not self.run_session or self.run_session.phase != "loot":
            return
        if not force and self.loot_reveal_timer < 0.72:
            return
        msg = self.run_session.choose_loot_card(idx)
        if msg:
            self.sfx.play("loot_confirm", volume=0.95, randomize=False, duck=0.40)
            self.particles.clear()
            self.push_toast(msg, COLORS["hp_green"])

    def handle_advance_room(self):
        if not self.run_session or self.run_session.phase != "intermission":
            return
        self.sfx.play("card_click")
        self.run_session.advance_to_next_room()
        self._sync_display_bars()
        self.last_turn_fx = None
        self.clash_banner_timer = 0.0
        self.hit_stop_timer = 0.0
        self.show_enemy_inspect = False
        self.show_potion_picker = False

    def _refresh_save_preview(self):
        """Lädt einmalig die kompakte Spielstand-Vorschau für den Titelbildschirm."""
        self.save_exists = has_savegame()
        if not self.save_exists:
            self.saved_preview = None
            return
        loaded, _ = load_player_silent()
        if loaded is not None:
            self._set_save_preview_from_player(loaded)
        else:
            self.saved_preview = None

    def _set_save_preview_from_player(self, p):
        if not p:
            return
        self.save_exists = True
        self.saved_preview = {
            "name": p.get("name", "Wanderer"),
            "level": p.get("level", 1),
            "floor": p.get("unlocked_floor", 1),
            "gold": p.get("gold", 0),
            "rank": get_arena_rank(p.get("wins", 0)),
        }

    def request_battle_retreat(self):
        """Zweistufiger Sicherheits-Rückzug im Kampf, damit kein Run aus Versehen abgebrochen wird."""
        if not self.run_session or self.run_session.phase != "combat":
            return
        if self.retreat_confirm_timer > 0.0:
            self.retreat_confirm_timer = 0.0
            self.sfx.play("card_click")
            self.exit_run_to_hub()
        else:
            self.retreat_confirm_timer = 3.2
            self.sfx.play("card_click", volume=0.7)
            self.push_toast("Rückzug zur Festung? Nochmal [ESC] oder Klick bestätigt!", COLORS["gold"])

    def exit_run_to_hub(self):
        self.retreat_confirm_timer = 0.0
        if self.run_session:
            if self.run_session.phase != "defeat":
                summ = self.run_session.retreat_safely()
                self.push_toast(
                    f"Run beendet: {summ['rooms_cleared']} Räume, +{summ['total_gold']}G, +{summ['total_xp']} XP!",
                    COLORS["hp_green"],
                )
            self.run_session = None
        sync_and_get_stats(self.player)
        self._sync_display_bars()
        self.particles.clear()
        self.floating_texts.clear()
        self.hit_stop_timer = 0.0
        self.state = "hub"
        self.modal = None
        ok, _ = save_player_silent(self.player)
        if ok:
            self._set_save_preview_from_player(self.player)

    # ------------------------------------------------------------------------
    # KOLLISION & UPDATE
    # ------------------------------------------------------------------------

    def _is_walkable(self, x, y):
        return any(z.collidepoint(int(x), int(y)) for z in self.walk_zones)

    def _move_with_slide(self, cur_x, cur_y, nx, ny):
        if self._is_walkable(nx, ny):
            return nx, ny
        if self._is_walkable(nx, cur_y):
            return nx, cur_y
        if self._is_walkable(cur_x, ny):
            return cur_x, ny
        return cur_x, cur_y

    def get_nearby_station(self):
        best = None
        best_dist = 1e9
        for st in self.stations:
            dist = math.hypot(self.hero_pos[0] - st["pos"][0], self.hero_pos[1] - st["pos"][1])
            if dist <= st["radius"] and dist < best_dist:
                best = st
                best_dist = dist
        return best

    def update(self, dt):
        # Audio-Engine läuft in Echtzeit weiter — so zündet der Treffer-Impact millisekundengenau im 60-ms-Hit-Stop!
        self._sync_audio_context()
        self.sfx.update(dt)

        if self.hit_stop_timer > 0.0:
            # 60 ms Hit-Stop: Kampf-Bewegung, Partikel und Balken pausieren kurz am Treffer-Peak
            self.hit_stop_timer = max(0.0, self.hit_stop_timer - dt)
            for t in self.toasts[:]:
                t["timer"] -= dt
                if t["timer"] <= 0:
                    self.toasts.remove(t)
            return

        self.global_time += dt
        if self.turn_action_timer > 0.0:
            self.turn_action_timer = max(0.0, self.turn_action_timer - dt)
        if self.loot_reveal_timer < 1.0:
            self.loot_reveal_timer = min(1.0, self.loot_reveal_timer + dt / 0.62)

        for m in self.ambient_motes:
            m["y"] += m["vy"] * dt
            m["x"] += math.sin(self.global_time * 1.4 + m["phase"]) * 8.0 * dt
            if m["y"] < 90:
                m["y"] = 530
                m["x"] = random.uniform(150, 950)

        for ft in self.floating_texts[:]:
            ft["y"] += ft["vy"] * dt
            ft["vy"] *= 0.94
            ft["timer"] -= dt
            if ft["timer"] <= 0:
                self.floating_texts.remove(ft)

        for p in self.particles[:]:
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["vy"] += 270.0 * dt
            p["timer"] -= dt
            if p["timer"] <= 0:
                self.particles.remove(p)

        for t in self.toasts[:]:
            t["timer"] -= dt
            if t["timer"] <= 0:
                self.toasts.remove(t)

        if self.retreat_confirm_timer > 0:
            self.retreat_confirm_timer = max(0.0, self.retreat_confirm_timer - dt)
        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
        if self.clash_banner_timer > 0:
            self.clash_banner_timer = max(0.0, self.clash_banner_timer - dt)
        if self.vfx_slash_timer > 0:
            self.vfx_slash_timer = max(0.0, self.vfx_slash_timer - dt)

        self.hero_lunge = max(0.0, self.hero_lunge - dt * 4.2)
        self.enemy_lunge = max(0.0, self.enemy_lunge - dt * 4.2)
        self.hero_flash = max(0.0, self.hero_flash - dt)
        self.enemy_flash = max(0.0, self.enemy_flash - dt)

        self._step_recoil_bars(dt)

        self.hero_moving = False
        if self.state == "hub" and self.modal is None:
            keys = pygame.key.get_pressed()
            mx = (1 if (keys[pygame.K_d] or keys[pygame.K_RIGHT]) else 0) - (1 if (keys[pygame.K_a] or keys[pygame.K_LEFT]) else 0)
            my = (1 if (keys[pygame.K_s] or keys[pygame.K_DOWN]) else 0) - (1 if (keys[pygame.K_w] or keys[pygame.K_UP]) else 0)

            speed = 250.0
            moving = False
            if mx != 0 or my != 0:
                self.walk_target = None
                self.pending_station_modal = None
                length = math.hypot(mx, my)
                nx = self.hero_pos[0] + (mx / length) * speed * dt
                ny = self.hero_pos[1] + (my / length) * speed * dt
                if mx < 0:
                    self.hero_facing_left = True
                elif mx > 0:
                    self.hero_facing_left = False
                self.hero_pos[0], self.hero_pos[1] = self._move_with_slide(self.hero_pos[0], self.hero_pos[1], nx, ny)
                moving = True
            elif self.walk_target is not None:
                dx = self.walk_target[0] - self.hero_pos[0]
                dy = self.walk_target[1] - self.hero_pos[1]
                dist = math.hypot(dx, dy)
                if dist <= 12.0:
                    self.walk_target = None
                    if self.pending_station_modal:
                        st_id = self.pending_station_modal
                        self.pending_station_modal = None
                        self.open_station_modal(st_id)
                else:
                    if dx < -2:
                        self.hero_facing_left = True
                    elif dx > 2:
                        self.hero_facing_left = False
                    step = min(dist, (speed * 1.25) * dt)
                    nx = self.hero_pos[0] + (dx / dist) * step
                    ny = self.hero_pos[1] + (dy / dist) * step
                    rx, ry = self._move_with_slide(self.hero_pos[0], self.hero_pos[1], nx, ny)
                    if math.hypot(rx - self.hero_pos[0], ry - self.hero_pos[1]) < 0.5:
                        self.walk_target = None
                        if self.pending_station_modal:
                            st_id = self.pending_station_modal
                            self.pending_station_modal = None
                            self.open_station_modal(st_id)
                    else:
                        self.hero_pos[0], self.hero_pos[1] = rx, ry
                        moving = True

            self.hero_moving = moving
            self.walk_anim_timer += dt * (10.0 if moving else 3.2)
            if moving:
                self.footstep_timer -= dt
                if self.footstep_timer <= 0.0:
                    self.footstep_timer = 0.29
                    self.sfx.play("step_stone", volume=0.46, randomize=True)
            else:
                self.footstep_timer = 0.06

    # ------------------------------------------------------------------------
    # EINGABEN (TASTATUR & MAUS)
    # ------------------------------------------------------------------------

    def handle_event(self, event):
        if event.type == pygame.QUIT:
            if self.player is not None:
                save_player_silent(self.player)
            self.running = False
            return
        if event.type in (pygame.MOUSEBUTTONDOWN, pygame.KEYDOWN):
            self.sfx.unlock_web_audio()

        if event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            pygame.display.toggle_fullscreen()
            return

        if event.type == pygame.KEYDOWN and event.key == pygame.K_F2:
            self.show_audio_modal = not self.show_audio_modal
            self.dragging_slider = None
            self.sfx.play("ui_click", volume=0.7)
            return

        if event.type == pygame.KEYDOWN and event.key == pygame.K_m and self.state != "title":
            self.toggle_audio_mute()
            return

        # Wenn das Audio-Mischpult offen ist, fängt es Slider-Drag, Mausrad & ESC priorisiert ab
        if self.show_audio_modal:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.show_audio_modal = False
                self.dragging_slider = None
                self.sfx.play("ui_click", volume=0.6)
                return
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if self.dragging_slider is not None:
                    self.sfx.save_settings()
                self.dragging_slider = None
                return
            if event.type == pygame.MOUSEMOTION and self.dragging_slider is not None:
                sr = self.audio_slider_rects.get(self.dragging_slider)
                if sr:
                    val = (event.pos[0] - sr.x) / max(1, sr.width)
                    self.sfx.set_bus_volume(self.dragging_slider, val, save=False)
                return
            if event.type == pygame.MOUSEWHEEL:
                mpos = pygame.mouse.get_pos()
                for b_key, sr in self.audio_slider_rects.items():
                    if sr.inflate(24, 14).collidepoint(mpos):
                        cur_v = getattr(self.sfx, f"{b_key}_volume")
                        self.sfx.set_bus_volume(b_key, cur_v + int(event.y) * 0.05, save=True)
                        return
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
                mpos = event.pos
                if event.button == 1:
                    for b_key, sr in self.audio_slider_rects.items():
                        if sr.inflate(10, 10).collidepoint(mpos):
                            self.dragging_slider = b_key
                            val = (mpos[0] - sr.x) / max(1, sr.width)
                            self.sfx.set_bus_volume(b_key, val, save=True)
                            return
                    for rect, cb in reversed(self.click_areas):
                        if rect.collidepoint(mpos):
                            cb()
                            return
                audio_panel = pygame.Rect(WIDTH // 2 - 330, HEIGHT // 2 - 215, 660, 430)
                if not audio_panel.collidepoint(mpos):
                    self.show_audio_modal = False
                    self.dragging_slider = None
                    self.sfx.play("ui_click", volume=0.55)
                return
            return

        if event.type == pygame.MOUSEWHEEL and self.state == "hub" and self.modal is not None:
            step = -int(event.y)
            if step != 0:
                if self.modal == "shop":
                    if self.shop_tab == "buy":
                        self.shop_page = max(0, self.shop_page + step)
                    else:
                        self.sell_page = max(0, self.sell_page + step)
                elif self.modal == "inventory":
                    self.bag_page = max(0, self.bag_page + step)
                elif self.modal == "arena" and self.player:
                    unl = int(self.player.get("unlocked_floor", 1))
                    self.selected_start_floor = max(1, min(unl, self.selected_start_floor - step))
            return

        if self.state == "title":
            self._handle_title_event(event)
        elif self.state == "hub":
            self._handle_hub_event(event)
        elif self.state == "battle":
            self._handle_battle_event(event)

        if event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
            mpos = event.pos
            if event.button == 1:
                for rect, cb in reversed(self.click_areas):
                    if rect.collidepoint(mpos):
                        cb()
                        return

            # Klick außerhalb eines geöffneten Hub-Modals schließt es sauber
            if self.state == "hub" and self.modal is not None:
                modal_panel = pygame.Rect(74, 102, WIDTH - 96, HEIGHT - 114)
                if not modal_panel.collidepoint(mpos) and mpos[1] >= 100:
                    self.modal = None
                    self.sfx.play("card_click", volume=0.5)
                return

            if self.state == "hub" and self.modal is None:
                for st in self.stations:
                    if math.hypot(mpos[0] - st["pos"][0], mpos[1] - st["pos"][1]) <= 64:
                        if event.button == 3 or math.hypot(self.hero_pos[0] - st["pos"][0], self.hero_pos[1] - st["pos"][1]) <= st["radius"] + 22:
                            self.open_station_modal(st["id"])
                        else:
                            self.walk_target = st["interact_pos"]
                            self.pending_station_modal = st["id"]
                        return
                if event.button == 1 and self._is_walkable(mpos[0], mpos[1]):
                    self.walk_target = (float(mpos[0]), float(mpos[1]))
                    self.pending_station_modal = None

    def _handle_title_event(self, event):
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_RETURN:
            self.start_new_game()
        elif event.key == pygame.K_F9 and self.save_exists:
            self.load_existing_game()
        elif event.key == pygame.K_BACKSPACE:
            self.hero_name_input = self.hero_name_input[:-1]
        elif event.key == pygame.K_ESCAPE:
            self.running = False
        else:
            ch = event.unicode
            if ch and ch.isprintable() and len(self.hero_name_input) < 18:
                self.hero_name_input += ch

    def _handle_hub_event(self, event):
        if event.type != pygame.KEYDOWN:
            return
        if event.key == pygame.K_F5 and self.player is not None:
            ok, msg = save_player_silent(self.player)
            if ok:
                self._set_save_preview_from_player(self.player)
            self.push_toast(msg, COLORS["hp_green"] if ok else COLORS["sword_red"])
            return

        # Schnellwahl-Tasten 1..5 funktionieren jederzeit im Hub (erneutes Drücken schließt das aktive Fenster)
        station_keys = {
            pygame.K_1: "arena",
            pygame.K_2: "shop",
            pygame.K_3: "inventory",
            pygame.K_4: "tavern",
            pygame.K_5: "guide",
        }
        if event.key in station_keys:
            target_modal = station_keys[event.key]
            if self.modal == target_modal:
                self.modal = None
            else:
                self.open_station_modal(target_modal, altar_tab="training" if target_modal == "guide" else None)
            self.sfx.play("card_click", volume=0.6)
            return

        if self.modal is not None:
            if event.key == pygame.K_ESCAPE:
                self.modal = None
            elif event.key == pygame.K_TAB:
                if self.modal == "shop":
                    self.shop_tab = "sell" if self.shop_tab == "buy" else "buy"
                    self.sfx.play("card_click", volume=0.55)
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                if self.modal == "shop":
                    if self.shop_tab == "buy":
                        self.shop_page = max(0, self.shop_page - 1)
                    else:
                        self.sell_page = max(0, self.sell_page - 1)
                elif self.modal == "inventory":
                    self.bag_page = max(0, self.bag_page - 1)
                elif self.modal == "arena" and self.player:
                    self.selected_start_floor = max(1, self.selected_start_floor - 1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                if self.modal == "shop":
                    if self.shop_tab == "buy":
                        self.shop_page += 1
                    else:
                        self.sell_page += 1
                elif self.modal == "inventory":
                    self.bag_page += 1
                elif self.modal == "arena" and self.player:
                    self.selected_start_floor = min(int(self.player.get("unlocked_floor", 1)), self.selected_start_floor + 1)
            elif self.modal == "arena" and event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.start_dungeon_run(self.selected_start_floor)
            elif self.modal == "tavern" and event.key in (pygame.K_RETURN, pygame.K_SPACE) and self.player:
                if self.player["hp"] < self.player["max_hp"] or self.player["armor"] < self.player["max_armor"]:
                    ok, msg, healed, _ = rest_in_tavern_action(self.player)
                    self.sfx.play("potion_drink" if ok else "card_locked")
                    self.push_toast(msg, COLORS["hp_green"] if ok else COLORS["gold"])
                    if healed > 0:
                        self.spawn_burst((WIDTH // 2, 290), COLORS["hp_green"], 24)
                        self.spawn_floating(f"+{healed} HP", (WIDTH // 2, 255), COLORS["hp_green"], big=True)
            return

        if event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
            near = self.get_nearby_station()
            if near:
                self.open_station_modal(near["id"])
        elif event.key == pygame.K_ESCAPE:
            self.open_station_modal("guide")

    def _handle_battle_event(self, event):
        if event.type != pygame.KEYDOWN or not self.run_session:
            return

        ph = self.run_session.phase
        if ph == "loot":
            if event.key in (pygame.K_1, pygame.K_2, pygame.K_3):
                self.handle_loot_pick(event.key - pygame.K_1)
            return

        if ph == "intermission":
            if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.handle_advance_room()
            elif event.key == pygame.K_ESCAPE:
                self.exit_run_to_hub()
            return

        if ph == "defeat":
            if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE):
                self.exit_run_to_hub()
            return

        # Aktiver Kampf
        if event.key == pygame.K_1:
            self.retreat_confirm_timer = 0.0
            self.handle_battle_move("sword")
        elif event.key == pygame.K_2:
            self.retreat_confirm_timer = 0.0
            self.handle_battle_move("shield")
        elif event.key == pygame.K_3:
            self.retreat_confirm_timer = 0.0
            self.handle_battle_move("magic")
        elif event.key == pygame.K_4:
            self.retreat_confirm_timer = 0.0
            self.handle_battle_potion()
        elif event.key == pygame.K_ESCAPE:
            if self.show_potion_picker:
                self.show_potion_picker = False
            else:
                self.request_battle_retreat()

    # ------------------------------------------------------------------------
    # HAUPT-RENDERER
    # ------------------------------------------------------------------------

    def render(self):
        self.click_areas.clear()
        self.audio_slider_rects.clear()
        self._hovered_key_cur = None
        mouse_pos = pygame.mouse.get_pos()
        eff_mouse = (-999, -999) if self.show_audio_modal else mouse_pos
        anim_frame = int(self.global_time * 3.4) % 2

        if self.state == "title":
            self._draw_hub_world(eff_mouse, anim_frame, interactive=False)
            self._draw_title_overlay(eff_mouse, anim_frame)
        elif self.state == "hub":
            self._draw_hub_world(eff_mouse, anim_frame, interactive=(self.modal is None))
            if self.modal is not None:
                dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
                dim.fill((3, 5, 10, 182))
                self.canvas.blit(dim, (0, 0))
            self._draw_arena_hud(eff_mouse, anim_frame)
            if self.modal is not None:
                self._draw_active_modal(eff_mouse, anim_frame)
        elif self.state == "battle":
            self._draw_battle_screen(eff_mouse, anim_frame)

        if self.show_audio_modal:
            # Klickflächen der Hintergrund-Screens sperren, während das Audio-Mischpult offen ist
            self.click_areas.clear()
            self._draw_audio_settings_overlay(mouse_pos)

        # Dezentes Glas-/Resonanz-Feedback beim Wechsel auf ein neues interaktives Element
        if self._hovered_key_cur != self._hovered_key_prev:
            if self._hovered_key_cur is not None:
                _, is_loot_h = self._hovered_key_cur
                if is_loot_h:
                    self.sfx.play("loot_hover", volume=0.68, randomize=False)
                else:
                    self.sfx.play("ui_hover", volume=0.38, randomize=True)
            self._hovered_key_prev = self._hovered_key_cur

        for p in self.particles:
            pygame.draw.rect(self.canvas, COLORS["outline"], (int(p["x"]) - 1, int(p["y"]) - 1, p["size"] + 2, p["size"] + 2))
            pygame.draw.rect(self.canvas, p["color"], (int(p["x"]), int(p["y"]), p["size"], p["size"]))

        for ft in self.floating_texts:
            fnt = self.fonts["mono_xl"] if ft["big"] else self.fonts["mono_md"]
            draw_text(self.canvas, ft["text"], fnt, ft["color"], (int(ft["x"]), int(ft["y"])), anchor="center", outline=True)

        # Kollisionsfreie Toast-Banner mit sanftem Fade-Out & farbigem Akzentstreifen
        vis_toasts = self.toasts[-2:] if self.state == "battle" else self.toasts
        for idx, toast in enumerate(vis_toasts):
            fade = min(1.0, max(0.15, toast["timer"] / 0.45))
            tw = min(WIDTH - 80, self.fonts["ui_sm"].size(toast["text"])[0] + 42)
            if self.show_audio_modal:
                tr = pygame.Rect(WIDTH // 2 - tw // 2, 12 + idx * 30, tw, 28)
            elif self.state == "battle":
                if self.run_session and self.run_session.phase != "combat":
                    # Unterhalb von Loot-/Intermission-/Defeat-Karten
                    tr = pygame.Rect(WIDTH // 2 - tw // 2, HEIGHT - 42 - idx * 32, tw, 28)
                else:
                    # Im freien Arena-Bogen über den Köpfen (y=212..268)
                    tr = pygame.Rect(WIDTH // 2 - tw // 2, 212 + idx * 30, tw, 27)
            elif self.state == "hub":
                # Oben mittig unter der Kampfwerte-Leiste & über dem Modal-Rand (y=102)
                tr = pygame.Rect(656 - tw // 2, 56 + idx * 32, tw, 28)
            else:
                tr = pygame.Rect(WIDTH // 2 - tw // 2, HEIGHT - 52 - idx * 34, tw, 30)
            draw_cyber_panel(
                self.canvas,
                tr,
                bg=COLORS["ui_void"],
                border=toast["color"],
                radius=7,
                alpha=int(244 * fade),
                corners=False,
            )
            pygame.draw.rect(self.canvas, toast["color"], (tr.x + 4, tr.y + 5, 4, tr.height - 10), border_radius=2)
            txt_s = fit_text(toast["text"], self.fonts["ui_sm"], tr.width - 24)
            draw_text(self.canvas, txt_s, self.fonts["ui_sm"], toast["color"], (tr.centerx + 3, tr.centery), anchor="center", outline=True)

        ox, oy = 0, 0
        if self.shake_timer > 0:
            ox = int(random.uniform(-self.shake_power, self.shake_power))
            oy = int(random.uniform(-self.shake_power, self.shake_power))
            self.screen.fill(COLORS["abyss"])

        self.screen.blit(self.canvas, (ox, oy))
        pygame.display.flip()

    # ------------------------------------------------------------------------
    # RENDERING: HUB-WELT & SCHWEBENDES KLEIN ARENA-HUD (MIT RÜSTUNG + XP-BUTTON)
    # ------------------------------------------------------------------------

    def _draw_hub_world(self, mouse_pos, anim_frame, interactive=True):
        """Rendert den 16x16->3x Katakomben-Hub mit animierten Props, additivem Licht & Hover-Highlights."""
        self.canvas.blit(self.hub_bg, (0, 0))
        cat = self.sprites.catacombs
        meta = self.hub_meta

        # 1. ANIMIERTE WANDFACKELN (torch_1..torch_4) & KERZEN (candleA/B_01..04)
        torch_idx = int(self.global_time * 8.0) % len(cat.torch_frames)
        candle_idx = int(self.global_time * 6.5) % len(cat.candle_a_frames)

        for i, tpos in enumerate(meta["torches"]):
            t_img = cat.torch_frames[(torch_idx + i) % len(cat.torch_frames)]
            self.canvas.blit(t_img, t_img.get_rect(center=tpos))

        for i, cpos in enumerate(meta["candles_a"]):
            c_img = cat.candle_a_frames[(candle_idx + i) % len(cat.candle_a_frames)]
            self.canvas.blit(c_img, c_img.get_rect(center=cpos))

        for i, cpos in enumerate(meta["candles_b"]):
            c_img = cat.candle_b_frames[(candle_idx + i) % len(cat.candle_b_frames)]
            self.canvas.blit(c_img, c_img.get_rect(center=cpos))

        # 3. WEICHE ADDITIVE LICHTQUELLEN (BLEND_RGB_ADD) AUF BODEN & PROPS (UNTER DEM HELDEN)
        pulse = math.sin(self.global_time * 5.2) * 0.08
        flicker = math.sin(self.global_time * 11.0) * 6.0

        for tpos in meta["torches"]:
            draw_additive_light(self.canvas, (tpos[0], tpos[1] - 6), 92 + flicker, (255, 142, 46), intensity=0.52 + pulse)
        for cpos in meta["candles_a"]:
            draw_additive_light(self.canvas, (cpos[0], cpos[1] - 4), 56 + flicker * 0.5, (255, 184, 78), intensity=0.40)
        for cpos in meta["candles_b"]:
            draw_additive_light(self.canvas, (cpos[0], cpos[1] - 4), 68 + flicker * 0.5, (255, 174, 68), intensity=0.46)

        h_pos, h_rad, _ = meta["warm_hearth"]
        draw_additive_light(self.canvas, h_pos, h_rad + flicker, (255, 118, 36), intensity=0.60 + pulse)

        for l_pos, l_rad, _ in meta["cyan_lights"]:
            draw_additive_light(self.canvas, l_pos, l_rad + flicker * 0.4, (44, 224, 240), intensity=0.48 + pulse)

        for e_pos, e_rad, _ in meta["emerald_lights"]:
            draw_additive_light(self.canvas, e_pos, e_rad, (24, 214, 132), intensity=0.46)

        # Wachen am Dungeon-Eingang
        ax, ay = meta["station_centers"]["arena"]
        self.canvas.blit(self.sprites.guard, self.sprites.guard.get_rect(center=(ax - 118, ay + 48)))
        self.canvas.blit(self.sprites.guard, self.sprites.guard.get_rect(center=(ax + 118, ay + 48)))

        # Maus-Zielmarkierung
        if interactive and self.walk_target is not None:
            rad = 9 + int(abs(math.sin(self.global_time * 6.5)) * 5)
            pygame.draw.circle(self.canvas, COLORS["cyan_neon"], (int(self.walk_target[0]), int(self.walk_target[1])), rad, 2)

        # 4. HELDEN-SPRITE (GESTORCHEN SCHARF ÜBER DEM PORTAL-LICHT)
        equip = self.player["equipment"] if self.player else None
        h_pose = "walk" if self.hero_moving else "idle"
        w_frame = int(self.walk_anim_timer) % 4
        hero_surf = self.sprites.get_hero(equip, scale=2, frame=w_frame, pose=h_pose, flip_x=self.hero_facing_left)
        hx, hy = int(self.hero_pos[0]), int(self.hero_pos[1])
        shadow_s = pygame.Surface((48, 16), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow_s, (0, 0, 0, 145), (0, 0, 48, 16))
        self.canvas.blit(shadow_s, (hx - 24, hy + 16))
        self.canvas.blit(hero_surf, hero_surf.get_rect(midbottom=(hx, hy + 34)))

        # 5. FLIEGENDE STAUBPARTIKEL & FUNKEN (ref_hub.png Atmosphäre)
        for m in self.ambient_motes:
            twinkle = 0.55 + 0.45 * math.sin(self.global_time * 3.8 + m["phase"])
            col = tuple(min(255, int(c * twinkle)) for c in m["col"])
            sz = m.get("size", 3)
            pygame.draw.rect(self.canvas, col, (int(m["x"]), int(m["y"]), sz, sz))

        # 6. INTERAKTIVE ZONEN-HIGHLIGHTS & GESCHMIEDETE STATIONS-PLAKETTEN
        if interactive:
            near_st = self.get_nearby_station()
            hotkey_map = {"arena": "1", "shop": "2", "inventory": "3", "tavern": "4", "guide": "5"}
            for st in self.stations:
                sx, sy = st["pos"]
                is_near = (near_st is not None and near_st["id"] == st["id"])
                hovered = math.hypot(mouse_pos[0] - sx, mouse_pos[1] - sy) <= 74
                active = is_near or hovered
                hk = hotkey_map.get(st["id"], "")

                if active:
                    hl_rad = 86 + int(math.sin(self.global_time * 6.5) * 8)
                    draw_additive_light(self.canvas, (sx, sy), hl_rad, st["color"], intensity=0.58)
                    hl_box = pygame.Rect(sx - 56, sy - 42, 112, 84)
                    cl = 12
                    for (x0, y0, dx, dy) in (
                        (hl_box.left, hl_box.top, cl, cl),
                        (hl_box.right, hl_box.top, -cl, cl),
                        (hl_box.left, hl_box.bottom, cl, -cl),
                        (hl_box.right, hl_box.bottom, -cl, -cl),
                    ):
                        pygame.draw.line(self.canvas, st["color"], (x0, y0), (x0 + dx, y0), 2)
                        pygame.draw.line(self.canvas, st["color"], (x0, y0), (x0, y0 + dy), 2)

                tag_y = sy - 54 if st["id"] != "arena" else sy + 36
                bob = int(math.sin(self.global_time * 5.2) * 3) if active else 0
                lbl_st = f"[E] {st['title']}" if active else st["title"]
                bw = self.fonts["mono_xs"].size(lbl_st)[0] + 34
                bh = 28 if active else 24
                br = pygame.Rect(sx - bw // 2, tag_y + bob - bh // 2, bw, bh)
                border_col = st["color"] if active else COLORS["cyan_dim"]
                draw_cyber_panel(
                    self.canvas,
                    br,
                    bg=COLORS["ui_void"],
                    border=border_col,
                    radius=6,
                    alpha=238,
                    corners=active,
                )
                pygame.draw.rect(self.canvas, st["color"], (br.x + 3, br.y + 4, 4, br.height - 8), border_radius=2)
                draw_text(
                    self.canvas,
                    lbl_st,
                    self.fonts["mono_xs"],
                    st["color"] if active else COLORS["text_main"],
                    (br.centerx + 2, br.centery),
                    anchor="center",
                    outline=True,
                )

    def _draw_arena_hud(self, mouse_pos, anim_frame):
        if not self.player:
            return
        calc = sync_and_get_stats(self.player)
        stats = calc["stats"]
        rank = get_arena_rank(self.player["wins"])
        has_up = can_afford_any_upgrade(self.player)
        shop_deal = has_affordable_shop_upgrade(self.player)

        # 1. OBEN LINKS: Geschmiedete Helden-Kommandokarte (Porträt + HP/Rüstung/XP + Gold/Stufe integriert)
        port_rect = pygame.Rect(14, 10, 62, 80)
        draw_cyber_panel(
            self.canvas,
            port_rect,
            bg=COLORS["ui_panel"],
            border=COLORS["cyan_neon"],
            radius=8,
            corners=True,
            double_border=True,
        )
        inner_port = port_rect.inflate(-10, -14)
        draw_checker_box(self.canvas, inner_port, cell=8, border=COLORS["cyan_dim"])
        mini_hero = self.sprites.get_hero(
            self.player["equipment"],
            scale=1,
            frame=int(self.global_time * 3.5) % 4,
            pose="idle",
            bust=True,
        )
        self.canvas.blit(mini_hero, mini_hero.get_rect(center=inner_port.center))
        self.register_click(port_rect, lambda: self.open_station_modal("inventory"))

        pill = pygame.Rect(82, 10, 298, 80)
        draw_cyber_panel(
            self.canvas,
            pill,
            bg=COLORS["ui_panel"],
            border=COLORS["cyan_mid"],
            radius=8,
            corners=False,
            header_h=19,
            header_col=COLORS["cyan_mid"],
        )
        h_name = fit_text(self.player["name"], self.fonts["mono_sm"], 200)
        draw_text(self.canvas, h_name, self.fonts["mono_sm"], COLORS["text_main"], (pill.x + 10, pill.y + 2), outline=True)

        # Dual-Balken: HP (grün) + Rüstung (blau) mit #0A090E-Zahlenkontur
        draw_glow_bar(
            self.canvas,
            (pill.x + 10, pill.y + 23, 184, 16),
            self.disp_player_hp,
            self.player["max_hp"],
            COLORS["hp_green"],
            font=self.fonts["mono_xs"],
            label_prefix="HP ",
        )
        draw_glow_bar(
            self.canvas,
            (pill.x + 10, pill.y + 42, 184, 16),
            self.disp_player_armor,
            self.player["max_armor"],
            COLORS["shield_blue"],
            font=self.fonts["mono_xs"],
            label_prefix="RÜST ",
        )

        # Gold- & Stufen-Kapseln rechts im Profil-Block
        gold_box = pygame.Rect(pill.x + 200, pill.y + 23, 90, 16)
        lvl_box = pygame.Rect(pill.x + 200, pill.y + 42, 90, 16)
        pygame.draw.rect(self.canvas, UI_FORGE["slate_deep"], gold_box, border_radius=4)
        pygame.draw.rect(self.canvas, COLORS["gold_dark"], gold_box, width=1, border_radius=4)
        coin = self.sprites.icons_small["gold"]
        self.canvas.blit(coin, coin.get_rect(midleft=(gold_box.x + 3, gold_box.centery)))
        draw_text(self.canvas, f"{self.player['gold']}G", self.fonts["mono_xs"], COLORS["gold"], (gold_box.right - 5, gold_box.centery), anchor="midright", outline=True)

        at_lvl_cap = self.player["level"] >= MAX_HERO_LEVEL
        pygame.draw.rect(self.canvas, UI_FORGE["slate_deep"], lvl_box, border_radius=4)
        pygame.draw.rect(self.canvas, COLORS["gold_dark"] if at_lvl_cap else COLORS["cyan_dim"], lvl_box, width=1, border_radius=4)
        lvl_txt = f"ST. {MAX_HERO_LEVEL} MAX" if at_lvl_cap else f"ST. {self.player['level']}/{MAX_HERO_LEVEL}"
        draw_text(self.canvas, lvl_txt, self.fonts["mono_xs"], COLORS["gold"] if at_lvl_cap else COLORS["cyan_glow"], lvl_box.center, anchor="center", outline=True)

        # Integrierter XP-Balken direkt unten in der Profilkarte (ruhig, ohne Blinken)
        xp_rect = pygame.Rect(pill.x + 10, pill.y + 61, pill.width - 18, 14)
        cheapest = get_cheapest_upgrade_cost(self.player)
        if at_lvl_cap or cheapest <= 0:
            draw_glow_bar(
                self.canvas,
                xp_rect,
                1,
                1,
                COLORS["gold"],
                font=self.fonts["mono_xs"],
                custom_label=f"MAX. STUFE {MAX_HERO_LEVEL} • {self.player['xp']} XP",
                border_col=COLORS["gold"],
            )
        else:
            xp_col = COLORS["hp_green"] if has_up else COLORS["cyan_neon"]
            xp_lbl = f"XP {self.player['xp']} • UPGRADE" if has_up else f"XP {self.player['xp']} / {cheapest}"
            draw_glow_bar(
                self.canvas,
                xp_rect,
                min(self.player["xp"], cheapest),
                cheapest,
                xp_col,
                font=self.fonts["mono_xs"],
                custom_label=xp_lbl,
                border_col=COLORS["gold_dark"] if has_up else COLORS["cyan_dim"],
            )
        self.register_click(xp_rect, lambda: self.open_station_modal("guide", altar_tab="training"))

        # 2. OBEN MITTE: Kompakte Live-Kampfwerte- & Archetyp-Leiste (immer im Blick!)
        strip = pygame.Rect(432, 10, 442, 40)
        draw_cyber_panel(self.canvas, strip, bg=COLORS["ui_void"], border=COLORS["cyan_dim"], radius=8, alpha=232, corners=False)
        sx_c = strip.x + 8
        for st in ACTION_ORDER:
            meta = STANCE_META[st]
            cap = pygame.Rect(sx_c, strip.y + 6, 102, 28)
            pygame.draw.rect(self.canvas, meta["bg"], cap, border_radius=5)
            pygame.draw.rect(self.canvas, meta["color"], cap, width=1, border_radius=5)
            self.canvas.blit(self.sprites.icons_small[st], self.sprites.icons_small[st].get_rect(midleft=(cap.x + 5, cap.centery)))
            st_val = f"{stats[st]['atk']}/{stats[st]['def']}"
            draw_text(self.canvas, st_val, self.fonts["mono_xs"], COLORS["text_main"], (cap.right - 7, cap.centery), anchor="midright", outline=True)
            sx_c += 107

        # Aktives Set oder Trank-Vorrat rechts in der Leiste
        build_counts = {}
        for eq_it in self.player["equipment"].values():
            if eq_it and eq_it.get("build") in BUILD_SETS:
                bk = eq_it["build"]
                build_counts[bk] = build_counts.get(bk, 0) + 1
        best_set = max(build_counts.items(), key=lambda kv: kv[1]) if build_counts else (None, 0)
        badge_r = pygame.Rect(sx_c, strip.y + 6, strip.right - sx_c - 8, 28)
        if best_set[0] and best_set[1] >= 2:
            b_col = BUILD_BADGE_COLORS[best_set[0]]
            pygame.draw.rect(self.canvas, UI_FORGE["slate_mid"], badge_r, border_radius=5)
            pygame.draw.rect(self.canvas, b_col, badge_r, width=1, border_radius=5)
            b_short = BUILD_NAMES[best_set[0]][:6].upper()
            draw_text(self.canvas, f"{b_short} {best_set[1]}/3", self.fonts["mono_xs"], b_col, badge_r.center, anchor="center", outline=True)
        else:
            pot_cnt = sum(e["count"] for e in get_consumables_summary(self.player))
            pygame.draw.rect(self.canvas, UI_FORGE["slate_deep"], badge_r, border_radius=5)
            pygame.draw.rect(self.canvas, COLORS["hp_green"] if pot_cnt > 0 else COLORS["cyan_dim"], badge_r, width=1, border_radius=5)
            self.canvas.blit(self.sprites.icons_small["potion"], self.sprites.icons_small["potion"].get_rect(midleft=(badge_r.x + 6, badge_r.centery)))
            draw_text(self.canvas, f"{pot_cnt}x", self.fonts["mono_xs"], COLORS["hp_green"] if pot_cnt > 0 else COLORS["text_dim"], (badge_r.right - 7, badge_r.centery), anchor="midright", outline=True)
        self.register_click(strip, lambda: self.open_station_modal("inventory"))
        if strip.collidepoint(mouse_pos) and self.modal is None:
            tip_w = 170
            tip_r = pygame.Rect(strip.centerx - tip_w // 2, strip.bottom + 6, tip_w, 24)
            draw_cyber_panel(self.canvas, tip_r, bg=COLORS["ui_void"], border=COLORS["cyan_neon"], radius=6, corners=False)
            draw_text(self.canvas, "Ausrüstung [3]", self.fonts["ui_xxs"], COLORS["text_main"], tip_r.center, anchor="center", outline=True)

        # 3. LINKE VERTIKALE DOCK-SIDEBAR MIT SICHTBAREN HOTKEYS [1]..[5] & STATUS-PIPS
        dock_bg = pygame.Rect(11, 100, 54, 272)
        draw_cyber_panel(self.canvas, dock_bg, bg=COLORS["ui_void"], border=COLORS["cyan_dim"], radius=10, alpha=175, corners=False)

        low_hp = self.player["hp"] < self.player["max_hp"] * 0.65
        sidebar_items = [
            ("arena", "1", "Dungeon", COLORS["coral"], False),
            ("shop", "2", "Basar", COLORS["cyan_neon"], shop_deal),
            ("inventory", "3", "Ausrüstung", COLORS["magic_magenta"], False),
            ("tavern", "4", "Taverne", COLORS["gold"], low_hp),
            ("guide", "5", "Runen-Altar", COLORS["hp_green"] if has_up else COLORS["cyan_neon"], has_up),
        ]
        sy = 105
        for key, hk, tooltip, accent, has_pip in sidebar_items:
            s_rect = pygame.Rect(15, sy, 46, 46)
            is_open = (self.modal == key)
            hovered = s_rect.collidepoint(mouse_pos)
            b_col = accent if (is_open or hovered or has_pip) else COLORS["cyan_mid"]
            bg_col = (24, 36, 52) if (is_open or hovered) else COLORS["ui_card"]
            draw_cyber_panel(self.canvas, s_rect, bg=bg_col, border=b_col, radius=8, corners=False)
            if is_open:
                pygame.draw.rect(self.canvas, accent, (s_rect.x - 2, s_rect.y + 8, 4, s_rect.height - 16), border_radius=2)

            ic = self.sprites.sidebar_icons[key]
            self.canvas.blit(ic, ic.get_rect(center=(s_rect.centerx, s_rect.centery - 2)))

            # Dauerhaft sichtbares Hotkey-Abzeichen unten rechts
            hk_r = pygame.Rect(s_rect.right - 15, s_rect.bottom - 15, 14, 14)
            pygame.draw.rect(self.canvas, UI_FORGE["edge"], hk_r.inflate(2, 2), border_radius=3)
            pygame.draw.rect(self.canvas, UI_FORGE["slate_deep"], hk_r, border_radius=3)
            pygame.draw.rect(self.canvas, b_col, hk_r, width=1, border_radius=3)
            draw_text(self.canvas, hk, self.fonts["mono_xs"], COLORS["gold"] if is_open else COLORS["text_main"], hk_r.center, anchor="center", shadow=False)

            if key == "guide" and has_up:
                draw_diamond_crest(self.canvas, (s_rect.right - 2, s_rect.top + 3), 8, fill=(20, 52, 28), border=COLORS["gold"], text="+", font=self.fonts["mono_xs"], text_col=COLORS["gold"])
            elif has_pip:
                pip_c = COLORS["gold"] if key == "shop" else COLORS["coral"]
                pygame.draw.circle(self.canvas, UI_FORGE["edge"], (s_rect.right - 3, s_rect.top + 4), 6)
                pygame.draw.circle(self.canvas, pip_c, (s_rect.right - 3, s_rect.top + 4), 4)

            self.register_click(s_rect, lambda k=key: self.open_station_modal(k))

            if hovered and self.modal is None:
                full_tip = f"{tooltip} [{hk}]"
                tw = self.fonts["ui_xs"].size(full_tip)[0] + 22
                tip_r = pygame.Rect(s_rect.right + 10, s_rect.centery - 14, tw, 28)
                draw_cyber_panel(self.canvas, tip_r, bg=COLORS["ui_void"], border=accent, radius=6, corners=False)
                draw_text(self.canvas, full_tip, self.fonts["ui_xs"], COLORS["text_main"], tip_r.center, anchor="center", outline=True)
            sy += 53

        # 4. OBEN RECHTS: Sticker-Logo + Audio-Mixer [F2] + Schnell-Speichern [F5]
        logo_r = self.sprites.logo_small.get_rect(topright=(WIDTH - 14, 10))
        self.canvas.blit(self.sprites.logo_small, logo_r)

        mix_btn = pygame.Rect(WIDTH - 212, logo_r.bottom + 6, 94, 28)
        if draw_neon_button(
            self.canvas,
            mix_btn,
            "Audio [F2]",
            self.fonts["mono_xs"],
            mouse_pos,
            border=COLORS["gold"],
            fill=(38, 30, 14),
        ):
            self.register_hover("hub_mixer")
        self.register_click(mix_btn, lambda: setattr(self, "show_audio_modal", True))

        save_btn = pygame.Rect(WIDTH - 112, logo_r.bottom + 6, 98, 28)
        if draw_neon_button(self.canvas, save_btn, "Save [F5]", self.fonts["mono_xs"], mouse_pos, border=COLORS["cyan_mid"], fill=COLORS["ui_void"]):
            self.register_hover("hub_save")

        def do_quick_save():
            ok, msg = save_player_silent(self.player)
            if ok:
                self._set_save_preview_from_player(self.player)
            self.sfx.play("ui_click", volume=0.75)
            self.push_toast(msg, COLORS["hp_green"] if ok else COLORS["sword_red"])

        self.register_click(save_btn, do_quick_save)

        # 5. UNTEN LINKS: Kompakte Steuerungs-Pille
        if self.show_controls_hint and self.modal is None:
            ctrl = pygame.Rect(14, HEIGHT - 42, 252, 28)
            draw_cyber_panel(self.canvas, ctrl, bg=COLORS["ui_void"], border=COLORS["cyan_dim"], radius=8, alpha=228, corners=False)
            k1 = draw_keycap(self.canvas, (ctrl.x + 8, ctrl.y + 5), "WASD", self.fonts["mono_xs"], border=COLORS["cyan_mid"])
            k2_x = (k1.right if k1 else ctrl.x + 54) + 12
            k2 = draw_keycap(self.canvas, (k2_x, ctrl.y + 5), "E", self.fonts["mono_xs"], border=COLORS["cyan_neon"])
            draw_text(self.canvas, "Aktion", self.fonts["ui_xxs"], COLORS["text_dim"], ((k2.right if k2 else k2_x + 22) + 5, ctrl.centery), anchor="midleft", outline=True)
            k3_x = ctrl.x + 160
            k3 = draw_keycap(self.canvas, (k3_x, ctrl.y + 5), "1-5", self.fonts["mono_xs"], border=COLORS["gold_dark"])
            draw_text(self.canvas, "Menüs", self.fonts["ui_xxs"], COLORS["text_dim"], ((k3.right if k3 else k3_x + 30) + 5, ctrl.centery), anchor="midleft", outline=True)

            x_btn = pygame.Rect(ctrl.right + 4, ctrl.y + 5, 18, 18)
            draw_text(self.canvas, "x", self.fonts["mono_xs"], COLORS["text_dim"], x_btn.center, anchor="center", outline=True)
            self.register_click(x_btn, lambda: setattr(self, "show_controls_hint", False))

    # ------------------------------------------------------------------------
    # RENDERING: TITELBILDSCHIRM
    # ------------------------------------------------------------------------

    def _draw_title_overlay(self, mouse_pos, anim_frame):
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((4, 6, 11, 184))
        self.canvas.blit(dim, (0, 0))

        logo = self.sprites.logo_large
        logo_rect = logo.get_rect(center=(WIDTH // 2, 118))
        draw_additive_light(self.canvas, logo_rect.center, 150, (56, 214, 240), intensity=0.28)
        self.canvas.blit(logo, logo_rect)

        # Unberührte Helden- & Gegner-Sprites auf dezenten Duell-Sockeln links/rechts vom Logo
        demo_equip = {"weapon": SHOP_ITEMS[0], "armor": SHOP_ITEMS[5], "relic": SHOP_ITEMS[9]}
        hero_ico = self.sprites.get_hero(demo_equip, scale=2, frame=int(self.global_time * 3.5) % 4, pose="idle")
        acolyte_ico = self.sprites.get_enemy("dark_acolyte", scale=2, frame=anim_frame, pose="idle", trim=True)

        h_pos = (logo_rect.left - 44, logo_rect.centery + 54)
        e_pos = (logo_rect.right + 48, logo_rect.centery + 54)
        for sx_p, glow_c in ((h_pos, COLORS["cyan_neon"]), (e_pos, COLORS["magic_magenta"])):
            plinth = pygame.Surface((76, 20), pygame.SRCALPHA)
            pygame.draw.ellipse(plinth, (0, 0, 0, 175), (0, 2, 76, 18))
            pygame.draw.ellipse(plinth, (*glow_c, 90), (6, 4, 64, 12), 2)
            self.canvas.blit(plinth, (sx_p[0] - 38, sx_p[1] - 10))
        self.canvas.blit(hero_ico, hero_ico.get_rect(midbottom=h_pos))
        self.canvas.blit(acolyte_ico, acolyte_ico.get_rect(midbottom=e_pos))

        card = pygame.Rect(WIDTH // 2 - 270, 192, 540, 392)
        draw_cyber_panel(
            self.canvas,
            card,
            bg=COLORS["ui_panel"],
            border=COLORS["cyan_neon"],
            radius=12,
            alpha=246,
            corners=True,
            double_border=True,
            header_h=40,
            header_col=COLORS["cyan_mid"],
        )

        draw_text(self.canvas, "DUNGEON", self.fonts["mono_md"], COLORS["cyan_neon"], (card.centerx, card.y + 20), anchor="center", outline=True)

        inp = pygame.Rect(card.centerx - 175, card.y + 114, 350, 42)
        draw_text(self.canvas, "NAME", self.fonts["mono_xs"], COLORS["text_dim"], (inp.x + 2, card.y + 96), outline=True)
        draw_cyber_panel(self.canvas, inp, bg=COLORS["ui_void"], border=COLORS["cyan_mid"], radius=8, corners=False)
        disp_name = self.hero_name_input if self.hero_name_input else "Name eingeben.."
        n_col = COLORS["gold"] if self.hero_name_input else COLORS["text_dim"]
        n_rect = draw_text(self.canvas, disp_name, self.fonts["mono_lg"], n_col, inp.center, anchor="center", outline=True)
        if int(self.global_time * 2.5) % 2 == 0:
            cur_x = (n_rect.right + 5) if self.hero_name_input else inp.centerx
            pygame.draw.rect(self.canvas, COLORS["cyan_neon"], (cur_x, inp.y + 9, 3, inp.height - 18))

        btn_new = pygame.Rect(card.centerx - 175, card.y + 168, 350, 46)
        draw_neon_button(self.canvas, btn_new, "NEUES SPIEL STARTEN [Enter]", self.fonts["mono_md"], mouse_pos, border=COLORS["hp_green"], fill=(16, 46, 36))
        self.register_click(btn_new, self.start_new_game)

        btn_load = pygame.Rect(card.centerx - 175, card.y + 226, 350, 46)
        lbl_load = "SPIELSTAND LADEN [F9]" if self.save_exists else "KEIN SPIELSTAND VORHANDEN"
        draw_neon_button(
            self.canvas,
            btn_load,
            lbl_load,
            self.fonts["mono_md"],
            mouse_pos,
            border=COLORS["cyan_neon"],
            fill=(14, 34, 48),
            disabled=not self.save_exists,
        )
        if self.save_exists:
            self.register_click(btn_load, self.load_existing_game)

        # Spielstand-Zusammenfassung unter dem Laden-Button
        meta_r = pygame.Rect(card.centerx - 195, card.y + 280, 390, 26)
        if self.save_exists and self.saved_preview:
            sp = self.saved_preview
            draw_cyber_panel(self.canvas, meta_r, bg=COLORS["ui_void"], border=COLORS["cyan_dim"], radius=6, corners=False)
            sp_txt = fit_text(
                f"{sp['name']}  •  St.{sp['level']}  •  Etage {sp['floor']}  •  {sp['gold']}G",
                self.fonts["ui_xs"],
                meta_r.width - 16,
            )
            draw_text(self.canvas, sp_txt, self.fonts["ui_xs"], COLORS["cyan_glow"], meta_r.center, anchor="center", outline=True)

        btn_audio = pygame.Rect(card.centerx - 175, card.y + 322, 168, 36)
        if draw_neon_button(self.canvas, btn_audio, "Audio [F2]", self.fonts["mono_sm"], mouse_pos, border=COLORS["gold"], fill=(38, 30, 14)):
            self.register_hover("title_audio")
        self.register_click(btn_audio, lambda: setattr(self, "show_audio_modal", True))

        btn_quit = pygame.Rect(card.centerx + 7, card.y + 322, 168, 36)
        if draw_neon_button(self.canvas, btn_quit, "Beenden [ESC]", self.fonts["mono_sm"], mouse_pos, border=COLORS["sword_red"], fill=(36, 16, 22)):
            self.register_hover("title_quit")
        self.register_click(btn_quit, lambda: setattr(self, "running", False))

    # ------------------------------------------------------------------------
    # RENDERING: HUB-MODALS (DUNGEON-RUN, BASAR, AUSRÜSTUNG, TAVERNE, XP-ALTAR)
    # ------------------------------------------------------------------------

    def _draw_active_modal(self, mouse_pos, anim_frame):
        modal_accents = {
            "arena": COLORS["coral"],
            "shop": COLORS["cyan_neon"],
            "inventory": COLORS["magic_magenta"],
            "tavern": COLORS["gold"],
            "guide": COLORS["hp_green"] if (self.player and can_afford_any_upgrade(self.player)) else COLORS["cyan_neon"],
        }
        accent = modal_accents.get(self.modal, COLORS["cyan_neon"])

        # Startet bei y=102, damit der obere HUD (HP/Rüstung/XP/Kampfwerte) stets frei sichtbar bleibt!
        panel = pygame.Rect(74, 102, WIDTH - 96, HEIGHT - 114)
        draw_cyber_panel(
            self.canvas,
            panel,
            bg=COLORS["ui_panel"],
            border=accent,
            radius=12,
            alpha=246,
            corners=True,
            double_border=True,
            header_h=46,
            header_col=accent,
        )

        # Stations-Emblem links in der Modal-Kopfzeile
        if self.modal in self.sprites.sidebar_icons:
            ic_box = pygame.Rect(panel.x + 16, panel.y + 9, 28, 28)
            pygame.draw.rect(self.canvas, UI_FORGE["slate_deep"], ic_box, border_radius=6)
            pygame.draw.rect(self.canvas, accent, ic_box, width=1, border_radius=6)
            ic_s = self.sprites.sidebar_icons[self.modal]
            self.canvas.blit(ic_s, ic_s.get_rect(center=ic_box.center))

        close_btn = pygame.Rect(panel.right - 140, panel.y + 8, 124, 30)
        draw_neon_button(self.canvas, close_btn, "Schließen [ESC]", self.fonts["mono_xs"], mouse_pos, border=COLORS["sword_red"], fill=(38, 16, 22))
        self.register_click(close_btn, lambda: setattr(self, "modal", None))

        if self.modal == "arena":
            self._draw_dungeon_launch_modal(panel, mouse_pos, anim_frame)
        elif self.modal == "shop":
            self._draw_shop_modal(panel, mouse_pos)
        elif self.modal == "inventory":
            self._draw_inventory_modal(panel, mouse_pos, anim_frame)
        elif self.modal == "tavern":
            self._draw_tavern_modal(panel, mouse_pos, anim_frame)
        elif self.modal == "guide":
            self._draw_altar_modal(panel, mouse_pos)

    def _draw_dungeon_launch_modal(self, panel, mouse_pos, anim_frame):
        """Etagen-Run-Übersicht — einzigartige Gegner pro Etage; unentdeckte Gegner bleiben als '?' verborgen."""
        unlocked = self.player.get("unlocked_floor", 1)
        self.selected_start_floor = max(1, min(self.selected_start_floor, unlocked))
        theme_name = get_floor_theme(self.selected_start_floor)
        floor_seq = get_floor_enemy_sequence(self.selected_start_floor)

        # Entdeckungs-Fortschritt dieser Etage zählen
        seen_flags = []
        enemies_preview = []
        for idx in range(len(floor_seq)):
            en = create_dungeon_enemy(self.selected_start_floor, idx)
            seen = is_enemy_discovered(self.player, self.selected_start_floor, idx, en["id"])
            enemies_preview.append(en)
            seen_flags.append(seen)
        disc_count = sum(1 for s in seen_flags if s)

        draw_text(
            self.canvas,
            f"DUNGEON — {theme_name.upper()}",
            self.fonts["mono_lg"],
            COLORS["coral"],
            (panel.x + 54, panel.y + 11),
            outline=True,
        )
        disc_pill = pygame.Rect(panel.right - 332, panel.y + 9, 180, 28)
        draw_cyber_panel(self.canvas, disc_pill, bg=COLORS["ui_void"], border=COLORS["gold"] if disc_count == len(floor_seq) else COLORS["cyan_mid"], radius=6, corners=False)
        draw_text(
            self.canvas,
            f"{disc_count}/{len(floor_seq)} ENTDECKT",
            self.fonts["mono_xs"],
            COLORS["gold"] if disc_count == len(floor_seq) else COLORS["cyan_glow"],
            disc_pill.center,
            anchor="center",
            outline=True,
        )

        # Etagen-Auswahl-Leiste + Rekord + Bereitschaft
        top_strip = pygame.Rect(panel.x + 22, panel.y + 56, panel.width - 44, 54)
        draw_cyber_panel(self.canvas, top_strip, bg=COLORS["ui_card"], border=COLORS["cyan_dim"], radius=9, corners=False)

        prev_f = pygame.Rect(top_strip.x + 12, top_strip.y + 10, 42, 34)
        next_f = pygame.Rect(top_strip.x + 206, top_strip.y + 10, 42, 34)
        draw_neon_button(self.canvas, prev_f, "<", self.fonts["mono_md"], mouse_pos, border=COLORS["cyan_neon"], disabled=(self.selected_start_floor <= 1))
        draw_neon_button(self.canvas, next_f, ">", self.fonts["mono_md"], mouse_pos, border=COLORS["cyan_neon"], disabled=(self.selected_start_floor >= unlocked))
        if self.selected_start_floor > 1:
            self.register_click(prev_f, lambda: setattr(self, "selected_start_floor", self.selected_start_floor - 1))
        if self.selected_start_floor < unlocked:
            self.register_click(next_f, lambda: setattr(self, "selected_start_floor", self.selected_start_floor + 1))

        draw_text(self.canvas, f"ETAGE {self.selected_start_floor}", self.fonts["mono_lg"], COLORS["gold"], (top_strip.x + 130, top_strip.centery), anchor="center", outline=True)

        rec_txt = f"REKORD  E{self.player['best_floor']} • R{self.player['best_room']}/{len(floor_seq)}"
        draw_text(self.canvas, rec_txt, self.fonts["mono_sm"], COLORS["cyan_neon"], (top_strip.x + 276, top_strip.centery), anchor="midleft", outline=True)
        stat_txt = f"HP {self.player['hp']}/{self.player['max_hp']}   •   RÜST {self.player['max_armor']}/{self.player['max_armor']}"
        draw_text(self.canvas, stat_txt, self.fonts["mono_sm"], COLORS["hp_green"], (top_strip.right - 16, top_strip.centery), anchor="midright", outline=True)

        # 6-Raum-Fortschrittspfad (3 oben + 3 unten verbunden mit Polygonpfeilen)
        cw, ch = 298, 148
        gx, gy = 26, 16
        sx = panel.centerx - (3 * cw + 2 * gx) // 2
        sy0 = panel.y + 122

        # Verbindungslinie von Raum 3 (oben rechts) zu Raum 4 (unten links)
        r3_bottom = (sx + 2 * (cw + gx) + cw // 2, sy0 + ch)
        r4_top = (sx + cw // 2, sy0 + ch + gy)
        mid_y = sy0 + ch + gy // 2
        pygame.draw.lines(
            self.canvas,
            COLORS["cyan_dim"],
            False,
            [r3_bottom, (r3_bottom[0], mid_y), (r4_top[0], mid_y), r4_top],
            2,
        )
        draw_arrow_polygon(self.canvas, (sx + cw + gx + cw // 2, mid_y), "left", size=5, color=COLORS["cyan_mid"])

        for idx, en in enumerate(enemies_preview):
            seen = seen_flags[idx]
            col_i, row_i = idx % 3, idx // 3
            cr = pygame.Rect(sx + col_i * (cw + gx), sy0 + row_i * (ch + gy), cw, ch)
            if not seen:
                b_col = COLORS["gold_dark"] if en["is_boss"] else COLORS["cyan_dim"]
            else:
                b_col = COLORS["gold"] if en["is_boss"] else (COLORS["cyan_neon"] if idx < 2 else COLORS["magic_magenta"])

            draw_cyber_panel(
                self.canvas,
                cr,
                bg=(12, 16, 24) if not seen else COLORS["ui_card"],
                border=b_col,
                radius=9,
                corners=en["is_boss"],
                header_h=28,
                header_col=b_col,
            )

            badge_txt = "?" if not seen else ("B" if en["is_boss"] else str(idx + 1))
            draw_diamond_crest(self.canvas, (cr.x + 18, cr.y + 14), 13, fill=COLORS["ui_void"], border=b_col, text=badge_txt, font=self.fonts["mono_xs"], text_col=b_col)

            room_tag = "BOSS" if en["is_boss"] else f"RAUM {idx + 1}"
            draw_text(self.canvas, room_tag, self.fonts["mono_xs"], COLORS["gold"] if en["is_boss"] else COLORS["text_main"], (cr.x + 38, cr.y + 7), outline=True)

            # Einheitlicher 2x-Pixelmaßstab für ALLE Gegner (Box fasst den größten Sprite: 47x50 -> 94x100)
            art_box = pygame.Rect(cr.x + 10, cr.y + 34, 104, 106)
            draw_checker_box(self.canvas, art_box, cell=10, border=b_col if seen else COLORS["cyan_dim"])
            if seen:
                e_surf = self.sprites.get_enemy(en["id"], scale=2, frame=anim_frame, trim=True)
                self.canvas.blit(e_surf, e_surf.get_rect(midbottom=(art_box.centerx, art_box.bottom - 3)))
            else:
                m_surf = self.sprites.mystery_icons[(bool(en["is_boss"]), 3)]
                self.canvas.blit(m_surf, m_surf.get_rect(center=art_box.center))

            tx = cr.x + 126
            max_tw = cr.width - 136
            if seen:
                draw_text(self.canvas, fit_text(en["name"], self.fonts["ui_md"], max_tw), self.fonts["ui_md"], COLORS["text_main"], (tx, cr.y + 44), outline=True)
                draw_text(self.canvas, f"HP {en['max_hp']}  •  RÜST {en['max_armor']}", self.fonts["mono_xs"], COLORS["shield_blue"], (tx, cr.y + 76), outline=True)
                t_short = fit_text(en["tendency"].split(" (")[0], self.fonts["ui_xs"], max_tw)
                draw_text(self.canvas, t_short, self.fonts["ui_xs"], COLORS["cyan_glow"], (tx, cr.y + 102))
            else:
                draw_text(self.canvas, "???", self.fonts["ui_md"], COLORS["text_dim"], (tx, cr.y + 52), outline=True)
                draw_text(self.canvas, "Unentdeckt", self.fonts["ui_xs"], COLORS["cyan_mid"], (tx, cr.y + 84))

            if col_i < 2:
                cx_arr = cr.right + gx // 2
                pygame.draw.line(self.canvas, COLORS["cyan_dim"], (cr.right + 3, cr.centery), (cr.right + gx - 3, cr.centery), 2)
                draw_arrow_polygon(self.canvas, (cx_arr, cr.centery), "right", size=5, color=COLORS["gold"] if (idx == 4) else COLORS["cyan_neon"])

        start_btn = pygame.Rect(panel.centerx - 220, panel.bottom - 54, 440, 44)
        draw_neon_button(
            self.canvas,
            start_btn,
            f"ETAGE {self.selected_start_floor} STARTEN [Enter]",
            self.fonts["mono_md"],
            mouse_pos,
            border=COLORS["coral"],
            fill=(54, 18, 24),
        )
        self.register_click(start_btn, lambda f=self.selected_start_floor: self.start_dungeon_run(f))

    def _draw_item_comparison_strip(self, rect, hovered_item, default_hint):
        """Zeichnet eine Live-Vergleichsleiste mit grünen/roten Stat-Deltas beim Überfahren eines Items."""
        draw_cyber_panel(self.canvas, rect, bg=COLORS["ui_void"], border=COLORS["cyan_mid"] if hovered_item else COLORS["cyan_dim"], radius=7, corners=False)
        if hovered_item is None:
            if default_hint:
                draw_text(self.canvas, default_hint, self.fonts["ui_xs"], COLORS["text_dim"], rect.center, anchor="center")
            return

        eq_name, deltas, set_hint = compute_item_comparison(self.player, hovered_item)
        x = rect.x + 12
        cy = rect.centery
        hdr = f"VS. {fit_text(eq_name, self.fonts['mono_xs'], 170)}:"
        hr = draw_text(self.canvas, hdr, self.fonts["mono_xs"], COLORS["gold"], (x, cy), anchor="midleft", outline=True)
        x = hr.right + 10

        for d_txt, d_col in deltas[:6]:
            cw_chip = self.fonts["mono_xs"].size(d_txt)[0] + 12
            if x + cw_chip > rect.right - (140 if set_hint else 12):
                break
            chip_r = pygame.Rect(x, cy - 10, cw_chip, 20)
            pygame.draw.rect(self.canvas, UI_FORGE["slate_mid"], chip_r, border_radius=4)
            pygame.draw.rect(self.canvas, d_col, chip_r, width=1, border_radius=4)
            draw_text(self.canvas, d_txt, self.fonts["mono_xs"], d_col, chip_r.center, anchor="center", outline=True)
            x += cw_chip + 6

        if set_hint:
            sh_txt = fit_text(set_hint, self.fonts["mono_xs"], rect.right - x - 10)
            draw_text(self.canvas, sh_txt, self.fonts["mono_xs"], COLORS["cyan_neon"], (rect.right - 12, cy), anchor="midright", outline=True)

    def _draw_shop_modal(self, panel, mouse_pos):
        """Basar-Fenster mit Tier-Tags, Kategorie-Zählern, Mausrad-Blättern & Live-Stat-Vergleich."""
        draw_text(self.canvas, "BASAR", self.fonts["mono_lg"], COLORS["cyan_neon"], (panel.x + 54, panel.y + 11), outline=True)

        gold_pill = pygame.Rect(panel.right - 302, panel.y + 8, 152, 30)
        draw_cyber_panel(self.canvas, gold_pill, bg=COLORS["ui_void"], border=COLORS["gold"], radius=7, corners=False)
        self.canvas.blit(self.sprites.icons_small["gold"], self.sprites.icons_small["gold"].get_rect(midleft=(gold_pill.x + 10, gold_pill.centery)))
        draw_text(self.canvas, f"{self.player['gold']} GOLD", self.fonts["mono_sm"], COLORS["gold"], (gold_pill.right - 12, gold_pill.centery), anchor="midright", outline=True)

        t_buy = pygame.Rect(panel.x + 22, panel.y + 54, 172, 28)
        t_sell = pygame.Rect(panel.x + 202, panel.y + 54, 188, 28)
        draw_neon_button(
            self.canvas,
            t_buy,
            f"Kaufen ({len(SHOP_ITEMS)})",
            self.fonts["mono_xs"],
            mouse_pos,
            border=COLORS["cyan_neon"] if self.shop_tab == "buy" else COLORS["cyan_dim"],
            fill=(16, 44, 54) if self.shop_tab == "buy" else COLORS["ui_void"],
            active=(self.shop_tab == "buy"),
        )
        draw_neon_button(
            self.canvas,
            t_sell,
            f"Verkaufen ({len(self.player['inventory'])}) [Tab]",
            self.fonts["mono_xs"],
            mouse_pos,
            border=COLORS["gold"] if self.shop_tab == "sell" else COLORS["cyan_dim"],
            fill=(46, 36, 16) if self.shop_tab == "sell" else COLORS["ui_void"],
            active=(self.shop_tab == "sell"),
        )
        self.register_click(t_buy, lambda: setattr(self, "shop_tab", "buy"))
        self.register_click(t_sell, lambda: setattr(self, "shop_tab", "sell"))

        cw, rh, gap_x, gap_y = 482, 112, 16, 9
        grid_x = panel.centerx - (2 * cw + gap_x) // 2
        grid_y = panel.y + 90
        hovered_item = None

        if self.shop_tab == "buy":
            slot_counts = {
                "all": len(SHOP_ITEMS),
                "weapon": sum(1 for it in SHOP_ITEMS if it.get("slot") == "weapon"),
                "armor": sum(1 for it in SHOP_ITEMS if it.get("slot") == "armor"),
                "relic": sum(1 for it in SHOP_ITEMS if it.get("slot") == "relic"),
                "consumable": sum(1 for it in SHOP_ITEMS if it.get("slot") == "consumable"),
            }
            filters = [
                ("all", f"Alle ({slot_counts['all']})"),
                ("weapon", f"Waffen ({slot_counts['weapon']})"),
                ("armor", f"Rüstung ({slot_counts['armor']})"),
                ("relic", f"Relikte ({slot_counts['relic']})"),
                ("consumable", f"Tränke ({slot_counts['consumable']})"),
            ]
            fx = t_sell.right + 16
            for fkey, flbl in filters:
                fw = self.fonts["mono_xs"].size(flbl)[0] + 18
                fr = pygame.Rect(fx, panel.y + 54, fw, 28)
                active_f = (self.shop_filter == fkey)
                draw_neon_button(
                    self.canvas,
                    fr,
                    flbl,
                    self.fonts["mono_xs"],
                    mouse_pos,
                    border=COLORS["cyan_neon"] if active_f else COLORS["cyan_dim"],
                    fill=(18, 48, 58) if active_f else COLORS["ui_card"],
                    active=active_f,
                )

                def mk_filter(fk=fkey):
                    self.shop_filter = fk
                    self.shop_page = 0

                self.register_click(fr, mk_filter)
                fx += fw + 7

            filtered_items = [
                (sidx, it)
                for sidx, it in enumerate(SHOP_ITEMS)
                if self.shop_filter == "all" or it.get("slot") == self.shop_filter
            ]
            filtered_items.sort(key=lambda pair: (int(pair[1].get("req_floor", 1)), int(pair[1].get("price", 0)), pair[0]))

            per_page = 6
            total_pages = max(1, (len(filtered_items) + per_page - 1) // per_page)
            self.shop_page = max(0, min(self.shop_page, total_pages - 1))
            start = self.shop_page * per_page
            page_items = filtered_items[start:start + per_page]
            owned = get_owned_equipment_ids(self.player)
            unlocked_floor = int(self.player.get("unlocked_floor", 1))

            tier_colors = {1: COLORS["cyan_mid"], 2: COLORS["cyan_neon"], 3: COLORS["magic_magenta"], 4: COLORS["gold"]}

            for i, (sidx, item) in enumerate(page_items):
                col, row = i % 2, i // 2
                ir = pygame.Rect(grid_x + col * (cw + gap_x), grid_y + row * (rh + gap_y), cw, rh)
                is_hov = ir.collidepoint(mouse_pos)
                if is_hov:
                    hovered_item = item

                req_floor = int(item.get("req_floor", 1))
                boss_locked = unlocked_floor < req_floor
                base_b = BUILD_BADGE_COLORS.get(item.get("build", "hybrid"), COLORS["cyan_mid"])
                b_col = (138, 60, 72) if boss_locked else (tuple(min(255, c + 40) for c in base_b) if is_hov else base_b)
                draw_cyber_panel(
                    self.canvas,
                    ir,
                    bg=(14, 15, 22) if boss_locked else (COLORS["ui_card_hi"] if is_hov else COLORS["ui_card"]),
                    border=b_col,
                    radius=9,
                    alpha=246,
                    corners=is_hov,
                    double_border=True,
                )

                slot_r = pygame.Rect(ir.x + 12, ir.y + 26, 58, 58)
                draw_checker_box(self.canvas, slot_r, cell=10, border=b_col)
                ic = self.sprites.get_item_icon(item, size=50)
                self.canvas.blit(ic, ic.get_rect(center=slot_r.center))

                # Tier-Abzeichen unter dem Icon
                t_col = tier_colors.get(req_floor, COLORS["gold"])
                draw_text(self.canvas, f"T{req_floor}", self.fonts["mono_xs"], COLORS["text_dim"] if boss_locked else t_col, (slot_r.centerx, slot_r.bottom + 11), anchor="center", outline=True)

                slot_lbl = SLOT_NAMES.get(item["slot"], item["slot"])
                build_lbl = BUILD_NAMES.get(item.get("build", "hybrid"), "Hybrid")
                text_x = ir.x + 80
                text_max_w = 270

                draw_text(
                    self.canvas,
                    fit_text(item["name"], self.fonts["ui_md"], text_max_w),
                    self.fonts["ui_md"],
                    COLORS["text_dim"] if boss_locked else COLORS["text_main"],
                    (text_x, ir.y + 12),
                    outline=True,
                )
                sub_lbl = slot_lbl if item["slot"] == "consumable" else f"{slot_lbl} • {build_lbl}"
                draw_text(
                    self.canvas,
                    sub_lbl,
                    self.fonts["mono_xs"],
                    COLORS["coral"] if boss_locked else base_b,
                    (text_x, ir.y + 36),
                    outline=True,
                )

                bonus_lines = format_bonuses_for_card(item, self.fonts["ui_xxs"], text_max_w, max_lines=2)
                by = ir.y + 58
                for bl in bonus_lines:
                    draw_text(self.canvas, bl, self.fonts["ui_xxs"], COLORS["hp_green"] if not boss_locked else COLORS["text_dim"], (text_x, by))
                    by += 15

                already = (item["slot"] != "consumable" and item["id"] in owned)
                no_gold = self.player["gold"] < item["price"]
                bbtn = pygame.Rect(ir.right - 124, ir.y + 32, 112, 46)
                if boss_locked:
                    draw_neon_button(self.canvas, bbtn, f"BOSS {req_floor - 1} ({item['price']}G)", self.fonts["mono_xs"], mouse_pos, disabled=True)
                elif already:
                    draw_neon_button(self.canvas, bbtn, "IM BESITZ", self.fonts["mono_xs"], mouse_pos, disabled=True)
                else:
                    draw_neon_button(self.canvas, bbtn, f"{item['price']} GOLD", self.fonts["mono_sm"], mouse_pos, border=COLORS["hp_green"], fill=(16, 46, 36), disabled=no_gold)
                    if not no_gold:
                        def mk_buy(idx=sidx, is_eq=(item["slot"] != "consumable")):
                            ok, msg = buy_item_action(self.player, idx, auto_equip=True)
                            if ok:
                                self.sfx.play("shop_coins", duck=0.22)
                                if is_eq:
                                    self.sfx.schedule_sfx(0.09, "equip_armor", volume=0.82)
                            else:
                                self.sfx.play("card_locked")
                            self.push_toast(msg, COLORS["hp_green"] if ok else COLORS["sword_red"])

                        self.register_click(bbtn, mk_buy)

            comp_rect = pygame.Rect(grid_x, panel.bottom - 74, 2 * cw + gap_x, 30)
            self._draw_item_comparison_strip(comp_rect, hovered_item, "")

            prev_b = pygame.Rect(panel.centerx - 176, panel.bottom - 36, 118, 26)
            next_b = pygame.Rect(panel.centerx + 58, panel.bottom - 36, 118, 26)
            draw_neon_button(self.canvas, prev_b, "< ZURÜCK", self.fonts["mono_xs"], mouse_pos, border=COLORS["cyan_mid"], disabled=(self.shop_page == 0))
            draw_neon_button(self.canvas, next_b, "WEITER >", self.fonts["mono_xs"], mouse_pos, border=COLORS["cyan_mid"], disabled=(self.shop_page >= total_pages - 1))
            draw_text(self.canvas, f"SEITE {self.shop_page + 1} / {total_pages}", self.fonts["mono_sm"], COLORS["cyan_glow"], (panel.centerx, panel.bottom - 23), anchor="center", outline=True)
            if self.shop_page > 0:
                self.register_click(prev_b, lambda: setattr(self, "shop_page", self.shop_page - 1))
            if self.shop_page < total_pages - 1:
                self.register_click(next_b, lambda: setattr(self, "shop_page", self.shop_page + 1))

        else:
            inv = self.player["inventory"]
            if not inv:
                empty_r = pygame.Rect(panel.centerx - 240, panel.centery - 46, 480, 96)
                draw_cyber_panel(self.canvas, empty_r, bg=COLORS["ui_card"], border=COLORS["cyan_dim"], radius=10, corners=True)
                draw_text(self.canvas, "Beutel leer", self.fonts["ui_md"], COLORS["text_dim"], empty_r.center, anchor="center", outline=True)
                return

            per_page = 6
            total_pages = max(1, (len(inv) + per_page - 1) // per_page)
            self.sell_page = max(0, min(self.sell_page, total_pages - 1))
            start = self.sell_page * per_page
            page_inv = list(enumerate(inv[start:start + per_page], start=start))

            for i, (inv_idx, item) in enumerate(page_inv):
                col, row = i % 2, i // 2
                ir = pygame.Rect(grid_x + col * (cw + gap_x), grid_y + row * (rh + gap_y), cw, rh)
                is_hov = ir.collidepoint(mouse_pos)
                if is_hov:
                    hovered_item = item
                b_col = BUILD_BADGE_COLORS.get(item.get("build", "hybrid"), COLORS["cyan_dim"])
                draw_cyber_panel(
                    self.canvas,
                    ir,
                    bg=COLORS["ui_card_hi"] if is_hov else COLORS["ui_card"],
                    border=b_col,
                    radius=9,
                    alpha=246,
                    corners=is_hov,
                    double_border=True,
                )

                slot_r = pygame.Rect(ir.x + 12, ir.y + 26, 58, 58)
                draw_checker_box(self.canvas, slot_r, cell=10, border=b_col)
                ic = self.sprites.get_item_icon(item, size=50)
                self.canvas.blit(ic, ic.get_rect(center=slot_r.center))

                val = max(1, item["price"] // 2)
                slot_lbl = SLOT_NAMES.get(item["slot"], item["slot"])
                draw_text(self.canvas, fit_text(item["name"], self.fonts["ui_md"], 268), self.fonts["ui_md"], COLORS["text_main"], (ir.x + 80, ir.y + 10), outline=True)
                draw_text(self.canvas, slot_lbl, self.fonts["mono_xs"], COLORS["gold"], (ir.x + 80, ir.y + 32), outline=True)
                by = ir.y + 52
                for bl in format_bonuses_for_card(item, self.fonts["ui_xxs"], 266, max_lines=2):
                    draw_text(self.canvas, bl, self.fonts["ui_xxs"], COLORS["text_dim"], (ir.x + 80, by))
                    by += 15

                sbtn = pygame.Rect(ir.right - 124, ir.y + 34, 112, 44)
                draw_neon_button(self.canvas, sbtn, f"+{val} GOLD", self.fonts["mono_sm"], mouse_pos, border=COLORS["gold"], fill=(46, 36, 16))

                def mk_sell(idx=inv_idx):
                    ok, msg = sell_item_action(self.player, idx)
                    self.sfx.play("shop_coins" if ok else "card_locked", duck=0.16 if ok else 0.0)
                    self.push_toast(msg, COLORS["gold"] if ok else COLORS["sword_red"])

                self.register_click(sbtn, mk_sell)

            comp_rect = pygame.Rect(grid_x, panel.bottom - 74, 2 * cw + gap_x, 30)
            self._draw_item_comparison_strip(comp_rect, hovered_item, "")

            if total_pages > 1:
                prev_b = pygame.Rect(panel.centerx - 176, panel.bottom - 36, 118, 26)
                next_b = pygame.Rect(panel.centerx + 58, panel.bottom - 36, 118, 26)
                draw_neon_button(self.canvas, prev_b, "< ZURÜCK", self.fonts["mono_xs"], mouse_pos, border=COLORS["cyan_mid"], disabled=(self.sell_page == 0))
                draw_neon_button(self.canvas, next_b, "WEITER >", self.fonts["mono_xs"], mouse_pos, border=COLORS["cyan_mid"], disabled=(self.sell_page >= total_pages - 1))
                draw_text(self.canvas, f"SEITE {self.sell_page + 1} / {total_pages}", self.fonts["mono_sm"], COLORS["cyan_glow"], (panel.centerx, panel.bottom - 23), anchor="center", outline=True)
                if self.sell_page > 0:
                    self.register_click(prev_b, lambda: setattr(self, "sell_page", self.sell_page - 1))
                if self.sell_page < total_pages - 1:
                    self.register_click(next_b, lambda: setattr(self, "sell_page", self.sell_page + 1))

    def _draw_inventory_modal(self, panel, mouse_pos, anim_frame):
        """Ausrüstungs-Fenster mit echten Slot-Icons, visuellen Set-Pips & Live-Beutel-Vergleich."""
        calc = sync_and_get_stats(self.player)
        stats = calc["stats"]
        bonuses = calc["bonus_totals"]
        passive = calc["passive"]

        draw_text(self.canvas, "AUSRÜSTUNG", self.fonts["mono_lg"], COLORS["magic_magenta"], (panel.x + 54, panel.y + 11), outline=True)

        # Linke Spalte: Helden-Podest, 3 Slots mit Item-Icons, Kampfstile & Set-Synergien
        left = pygame.Rect(panel.x + 20, panel.y + 54, 508, panel.height - 68)
        draw_cyber_panel(self.canvas, left, bg=COLORS["ui_card"], border=COLORS["cyan_dim"], radius=10, alpha=246, corners=False, double_border=True)

        # Helden-Vorschau (unberührtes 3x-Sprite!) auf Schachbrett-Podest
        ped = pygame.Rect(left.x + 14, left.y + 14, 132, 148)
        draw_checker_box(self.canvas, ped, cell=12, border=COLORS["cyan_neon"])
        pygame.draw.rect(self.canvas, COLORS["cyan_neon"], ped, width=2, border_radius=6)
        h_big = self.sprites.get_hero(self.player["equipment"], scale=3, frame=int(self.global_time * 4.0) % 4, pose="idle")
        self.canvas.blit(h_big, h_big.get_rect(midbottom=(ped.centerx + 4, ped.bottom + 8)))

        # 3 Ausrüstungs-Slots rechts neben der Figur MIT echten Gegenstands-Icons
        empty_icons = {"weapon": "sword", "armor": "armor", "relic": "relic"}
        sy = left.y + 14
        hovered_bag_item = None
        for sk in ("weapon", "armor", "relic"):
            sr = pygame.Rect(left.x + 156, sy, 338, 46)
            eq = self.player["equipment"].get(sk)
            b_col = BUILD_BADGE_COLORS.get(eq.get("build"), COLORS["cyan_mid"]) if eq else COLORS["cyan_dim"]
            draw_cyber_panel(self.canvas, sr, bg=COLORS["ui_void"], border=b_col, radius=7, corners=False)

            ic_slot = pygame.Rect(sr.x + 6, sr.y + 5, 36, 36)
            draw_checker_box(self.canvas, ic_slot, cell=6, border=b_col)
            if eq is not None:
                eq_ic = self.sprites.get_item_icon(eq, size=32)
                self.canvas.blit(eq_ic, eq_ic.get_rect(center=ic_slot.center))
            else:
                ghost = self.sprites.icons_small[empty_icons[sk]].copy()
                ghost.set_alpha(75)
                self.canvas.blit(ghost, ghost.get_rect(center=ic_slot.center))

            slbl = SLOT_NAMES[sk].upper()
            if eq is None:
                draw_text(self.canvas, f"{slbl}: [LEER]", self.fonts["mono_xs"], COLORS["text_dim"], (sr.x + 50, sr.y + 16))
            else:
                draw_text(self.canvas, fit_text(eq["name"], self.fonts["ui_xs"], 206), self.fonts["ui_xs"], COLORS["text_main"], (sr.x + 50, sr.y + 6), outline=True)
                draw_text(self.canvas, BUILD_NAMES.get(eq.get('build', 'hybrid'), ''), self.fonts["mono_xs"], b_col, (sr.x + 50, sr.y + 25), outline=True)
                ubtn = pygame.Rect(sr.right - 74, sr.y + 9, 66, 28)
                draw_neon_button(self.canvas, ubtn, "Ablegen", self.fonts["mono_xs"], mouse_pos, border=COLORS["sword_red"], fill=(38, 16, 22))

                def mk_un(slot_k=sk):
                    ok, msg = unequip_slot_action(self.player, slot_k)
                    self.sfx.play("equip_armor" if ok else "card_locked", volume=0.80)
                    self.push_toast(msg, COLORS["cyan_neon"] if ok else COLORS["sword_red"])

                self.register_click(ubtn, mk_un)
            sy += 51

        # HP- & Rüstungs-Zusammenfassung + Kampfstile-Tabelle
        draw_text(
            self.canvas,
            f"HP {self.player['hp']}/{self.player['max_hp']}  •  RÜSTUNG {self.player['armor']}/{self.player['max_armor']}",
            self.fonts["mono_xs"],
            COLORS["gold"],
            (left.x + 14, left.y + 170),
            outline=True,
        )
        ty = left.y + 189
        for st in ACTION_ORDER:
            meta = STANCE_META[st]
            base = self.player["base_stats"][st]
            bon = bonuses[st]
            tot = stats[st]
            rr = pygame.Rect(left.x + 14, ty, left.width - 28, 34)
            pygame.draw.rect(self.canvas, COLORS["ui_void"], rr, border_radius=6)
            pygame.draw.rect(self.canvas, UI_FORGE["slate_mid"], rr, width=1, border_radius=6)
            pygame.draw.rect(self.canvas, meta["color"], (rr.x, rr.y, 5, rr.height), border_radius=3)
            self.canvas.blit(self.sprites.icons_small[st], (rr.x + 12, rr.y + 6))
            st_lbl = ACTIONS[st]["name"]
            if passive == meta["passive_id"]:
                st_lbl += f" ({meta['passive_tag']})"
            draw_text(self.canvas, st_lbl, self.fonts["ui_xs"], meta["color"], (rr.x + 40, rr.y + 8), outline=True)
            draw_text(self.canvas, f"ATK {tot['atk']:>2} | DEF {tot['def']:>2}", self.fonts["mono_sm"], COLORS["text_main"], (rr.right - 12, rr.y + 8), anchor="topright", outline=True)
            ty += 38

        # Block SETS mit visuellen 3er-Pips pro Archetyp
        draw_text(self.canvas, "SETS", self.fonts["mono_xs"], COLORS["cyan_neon"], (left.x + 14, ty + 4), outline=True)
        px_pip = left.x + 216
        for bk in ("berserk", "tank", "mage"):
            cnt = sum(1 for eq_i in self.player["equipment"].values() if eq_i and eq_i.get("build") == bk)
            bcol = BUILD_BADGE_COLORS[bk]
            draw_text(self.canvas, BUILD_NAMES[bk][:4].upper(), self.fonts["mono_xs"], bcol if cnt >= 2 else COLORS["text_dim"], (px_pip, ty + 4), outline=True)
            px_pip += 42
            for pi in range(3):
                pr_s = pygame.Rect(px_pip + pi * 11, ty + 6, 9, 9)
                pygame.draw.rect(self.canvas, bcol if pi < cnt else UI_FORGE["slate_deep"], pr_s, border_radius=2)
                pygame.draw.rect(self.canvas, bcol if pi < cnt else COLORS["cyan_dim"], pr_s, width=1, border_radius=2)
            px_pip += 42

        sy_y = ty + 23
        active_sets = [ln for ln in calc["set_lines"] if "(2/3)" in ln or "(3/3)" in ln]
        if not active_sets:
            draw_text(self.canvas, "Kein Set aktiv", self.fonts["ui_xxs"], COLORS["text_dim"], (left.x + 14, sy_y))
        else:
            for line in active_sets:
                col = COLORS["gold"] if "(3/3)" in line else COLORS["hp_green"]
                for wl in wrap_text(f"+ {line}", self.fonts["ui_xxs"], left.width - 30):
                    if sy_y + 14 <= left.bottom - 6:
                        draw_text(self.canvas, wl, self.fonts["ui_xxs"], col, (left.x + 14, sy_y))
                        sy_y += 15

        # Rechte Spalte: BEUTEL mit Live-Vergleichsleiste & Mausrad-Unterstützung
        right = pygame.Rect(left.right + 14, panel.y + 54, panel.right - (left.right + 14) - 20, panel.height - 68)
        draw_cyber_panel(self.canvas, right, bg=COLORS["ui_card"], border=COLORS["cyan_dim"], radius=10, alpha=246, corners=False, double_border=True)

        inv = self.player["inventory"]
        draw_text(self.canvas, f"BEUTEL ({len(inv)})", self.fonts["mono_sm"], COLORS["text_main"], (right.x + 14, right.y + 12), outline=True)

        if not inv:
            draw_text(self.canvas, "Beutel leer", self.fonts["ui_sm"], COLORS["text_dim"], right.center, anchor="center")
            return

        per_page = 5
        total_pages = max(1, (len(inv) + per_page - 1) // per_page)
        self.bag_page = max(0, min(self.bag_page, total_pages - 1))
        start = self.bag_page * per_page
        vis_inv = list(enumerate(inv[start:start + per_page], start=start))

        iy = right.y + 38
        for inv_idx, item in vis_inv:
            ir = pygame.Rect(right.x + 12, iy, right.width - 24, 62)
            is_hov = ir.collidepoint(mouse_pos)
            if is_hov:
                hovered_bag_item = item
            is_pot = item["slot"] == "consumable"
            b_col = COLORS["hp_green"] if is_pot else BUILD_BADGE_COLORS.get(item.get("build", "hybrid"), COLORS["cyan_dim"])
            draw_cyber_panel(
                self.canvas,
                ir,
                bg=COLORS["ui_card_hi"] if is_hov else COLORS["ui_void"],
                border=b_col,
                radius=7,
                corners=False,
            )

            mini_slot = pygame.Rect(ir.x + 8, ir.y + 11, 40, 40)
            draw_checker_box(self.canvas, mini_slot, cell=8, border=b_col)
            ic_s = self.sprites.get_item_icon(item, size=34)
            self.canvas.blit(ic_s, ic_s.get_rect(center=mini_slot.center))

            draw_text(self.canvas, fit_text(item["name"], self.fonts["ui_sm"], ir.width - 166), self.fonts["ui_sm"], COLORS["text_main"], (ir.x + 56, ir.y + 6), outline=True)
            by = ir.y + 26
            for bl in format_bonuses_for_card(item, self.fonts["ui_xxs"], ir.width - 166, max_lines=2):
                draw_text(self.canvas, bl, self.fonts["ui_xxs"], COLORS["hp_green"] if is_pot else COLORS["text_dim"], (ir.x + 56, by))
                by += 14

            abtn = pygame.Rect(ir.right - 96, ir.y + 14, 86, 34)
            draw_neon_button(
                self.canvas,
                abtn,
                "Trinken" if is_pot else "Anlegen",
                self.fonts["mono_xs"],
                mouse_pos,
                border=COLORS["hp_green"] if is_pot else COLORS["cyan_neon"],
                fill=(16, 44, 34) if is_pot else (16, 36, 52),
            )

            def mk_use(i_idx=inv_idx):
                ok, msg, healed = use_or_equip_action(self.player, i_idx)
                self.sfx.play("potion_drink" if healed > 0 else ("equip_armor" if ok else "card_locked"), duck=0.18 if ok else 0.0)
                self.push_toast(msg, COLORS["hp_green"] if ok else COLORS["sword_red"])
                if healed > 0:
                    self.spawn_floating(f"+{healed} HP", (200, 56), COLORS["hp_green"], big=True)

            self.register_click(abtn, mk_use)
            iy += 66

        # Live-Stat-Delta-Vorschau unten im Beutel
        bag_comp = pygame.Rect(right.x + 12, right.bottom - 66, right.width - 24, 28)
        self._draw_item_comparison_strip(bag_comp, hovered_bag_item, "")

        if total_pages > 1:
            pb = pygame.Rect(right.centerx - 138, right.bottom - 32, 92, 24)
            nb = pygame.Rect(right.centerx + 46, right.bottom - 32, 92, 24)
            draw_neon_button(self.canvas, pb, "< Zurück", self.fonts["mono_xs"], mouse_pos, border=COLORS["cyan_mid"], disabled=(self.bag_page == 0))
            draw_neon_button(self.canvas, nb, "Weiter >", self.fonts["mono_xs"], mouse_pos, border=COLORS["cyan_mid"], disabled=(self.bag_page >= total_pages - 1))
            draw_text(self.canvas, f"{self.bag_page + 1} / {total_pages}", self.fonts["mono_xs"], COLORS["cyan_glow"], (right.centerx, right.bottom - 20), anchor="center", outline=True)
            if self.bag_page > 0:
                self.register_click(pb, lambda: setattr(self, "bag_page", self.bag_page - 1))
            if self.bag_page < total_pages - 1:
                self.register_click(nb, lambda: setattr(self, "bag_page", self.bag_page + 1))

    def _draw_tavern_modal(self, panel, mouse_pos, anim_frame):
        """Taverne mit Kaminfeuer-Nische, visuellen Heil-Vorschaubalken & [Enter]-Schnellrast."""
        draw_text(self.canvas, "TAVERNE", self.fonts["mono_lg"], COLORS["gold"], (panel.x + 54, panel.y + 11), outline=True)

        hearth_card = pygame.Rect(panel.x + 36, panel.y + 68, 360, panel.height - 96)
        draw_cyber_panel(self.canvas, hearth_card, bg=COLORS["ui_card"], border=COLORS["gold_dark"], radius=10, corners=True, double_border=True)
        cat = self.sprites.catacombs
        brazier = cat.get_decor_scaled("chain_firebowl", scale=5)
        torch_img = cat.torch_frames[int(self.global_time * 8.0) % len(cat.torch_frames)]
        big_t = pygame.transform.scale(torch_img, (torch_img.get_width() * 2, torch_img.get_height() * 2))
        draw_additive_light(self.canvas, (hearth_card.centerx, hearth_card.y + 170), 135, (255, 134, 42), intensity=0.68)
        self.canvas.blit(brazier, brazier.get_rect(center=(hearth_card.centerx, hearth_card.y + 184)))
        self.canvas.blit(big_t, big_t.get_rect(center=(hearth_card.centerx, hearth_card.y + 158)))

        info_card = pygame.Rect(hearth_card.right + 24, panel.y + 68, panel.right - (hearth_card.right + 24) - 36, panel.height - 96)
        draw_cyber_panel(self.canvas, info_card, bg=COLORS["ui_card"], border=COLORS["cyan_dim"], radius=10, corners=True, double_border=True)

        tav_cost = get_tavern_cost(self.player)
        can_pay = self.player["gold"] >= tav_cost
        is_full = (self.player["hp"] >= self.player["max_hp"] and self.player["armor"] >= self.player["max_armor"])
        hp_gain = 0 if is_full else (
            (self.player["max_hp"] - self.player["hp"])
            if can_pay
            else min(self.player["max_hp"] - self.player["hp"], max(10, int(round(self.player["max_hp"] * 0.35))))
        )
        ar_gain = 0 if is_full else (self.player["max_armor"] - self.player["armor"])

        draw_text(self.canvas, f"{self.player['gold']}G", self.fonts["mono_md"], COLORS["gold"], (info_card.right - 24, info_card.y + 22), anchor="topright", outline=True)

        draw_text(self.canvas, f"HP (+{hp_gain})" if hp_gain > 0 else "HP", self.fonts["mono_xs"], COLORS["hp_green"], (info_card.x + 24, info_card.y + 68), outline=True)
        draw_glow_bar(
            self.canvas,
            (info_card.x + 24, info_card.y + 88, info_card.width - 48, 26),
            self.player["hp"],
            self.player["max_hp"],
            COLORS["hp_green"],
            font=self.fonts["mono_sm"],
            label_prefix="HP ",
            preview_gain=hp_gain,
        )

        draw_text(self.canvas, f"RÜSTUNG (+{ar_gain})" if ar_gain > 0 else "RÜSTUNG", self.fonts["mono_xs"], COLORS["shield_blue"], (info_card.x + 24, info_card.y + 132), outline=True)
        draw_glow_bar(
            self.canvas,
            (info_card.x + 24, info_card.y + 152, info_card.width - 48, 26),
            self.player["armor"],
            self.player["max_armor"],
            COLORS["shield_blue"],
            font=self.fonts["mono_sm"],
            label_prefix="RÜSTUNG ",
            preview_gain=ar_gain,
        )

        if is_full:
            done_r = pygame.Rect(info_card.x + 24, info_card.bottom - 82, info_card.width - 48, 52)
            draw_cyber_panel(self.canvas, done_r, bg=(14, 38, 28), border=COLORS["hp_green"], radius=9, corners=False)
            draw_text(self.canvas, "VOLL GEHEILT", self.fonts["mono_sm"], COLORS["hp_green"], done_r.center, anchor="center", outline=True)
        else:
            lbl = f"VOLL HEILEN ({tav_cost}G) [Enter]" if can_pay else "KAMINRAST (+35% HP) [Enter]"
            rbtn = pygame.Rect(info_card.x + 24, info_card.bottom - 82, info_card.width - 48, 52)
            draw_neon_button(self.canvas, rbtn, lbl, self.fonts["mono_sm"], mouse_pos, border=COLORS["hp_green"], fill=(16, 46, 36))

            def do_rest():
                ok, msg, healed, _ = rest_in_tavern_action(self.player)
                self.sfx.play("potion_drink" if ok else "card_locked")
                self.push_toast(msg, COLORS["hp_green"] if ok else COLORS["gold"])
                if healed > 0:
                    self.spawn_burst((hearth_card.centerx, hearth_card.y + 165), COLORS["hp_green"], 26)
                    self.spawn_floating(f"+{healed} HP", (hearth_card.centerx, hearth_card.y + 135), COLORS["hp_green"], big=True)

            self.register_click(rbtn, do_rest)

    def _draw_altar_modal(self, panel, mouse_pos):
        """Runen-Altar mit klarer 10/10-Rang-Leiste, Maximalstufe 35 (34 Runen) und 500G Stat-Reset."""
        draw_text(self.canvas, "RUNEN-ALTAR", self.fonts["mono_lg"], COLORS["cyan_neon"], (panel.x + 54, panel.y + 11), outline=True)

        calc = sync_and_get_stats(self.player)
        stats = calc["stats"]
        used_points = get_total_upgrades_count(self.player)
        at_total_cap = used_points >= MAX_TOTAL_UPGRADES

        bar = pygame.Rect(panel.x + 22, panel.y + 56, panel.width - 44, 42)
        draw_cyber_panel(self.canvas, bar, bg=COLORS["ui_card"], border=COLORS["gold"] if at_total_cap else COLORS["hp_green"], radius=8, corners=False)

        draw_text(
            self.canvas,
            f"STUFE {self.player['level']}/{MAX_HERO_LEVEL}   •   RUNEN {used_points}/{MAX_TOTAL_UPGRADES}   •   XP {self.player['xp']}   •   GOLD {self.player['gold']}G",
            self.fonts["mono_sm"],
            COLORS["gold"],
            (bar.x + 16, bar.centery),
            anchor="midleft",
            outline=True,
        )

        refund_xp = get_total_invested_xp(self.player)
        has_upgrades = refund_xp > 0
        can_respec = has_upgrades and self.player.get("gold", 0) >= RESPEC_COST
        respec_btn = pygame.Rect(bar.right - 246, bar.y + 5, 236, 32)
        respec_lbl = f"ZURÜCKSETZEN ({RESPEC_COST}G)"
        if has_upgrades and respec_btn.collidepoint(mouse_pos):
            draw_text(
                self.canvas,
                f"+{refund_xp} XP",
                self.fonts["mono_xs"],
                COLORS["cyan_glow"],
                (respec_btn.left - 10, bar.centery),
                anchor="midright",
                outline=True,
            )
        draw_neon_button(
            self.canvas,
            respec_btn,
            respec_lbl,
            self.fonts["mono_xs"],
            mouse_pos,
            border=COLORS["gold"] if can_respec else COLORS["cyan_dim"],
            fill=(48, 34, 14) if can_respec else COLORS["ui_void"],
            disabled=not can_respec,
        )

        def do_respec():
            ok, msg, _ = reset_xp_upgrades_action(self.player)
            self.sfx.play("altar_upgrade" if ok else "card_locked", randomize=False, duck=0.40 if ok else 0.0)
            self.push_toast(msg, COLORS["gold"] if ok else COLORS["sword_red"])
            if ok:
                self._sync_display_bars()
                save_player_silent(self.player)
                self.spawn_burst((WIDTH // 2, HEIGHT // 2), COLORS["gold"], 26)

        self.register_click(respec_btn, do_respec)

        uy = panel.y + 108
        for cfg in XP_UPGRADES:
            uid = cfg["id"]
            rank = int(self.player["upgrades"].get(uid, 0))
            is_skill_max = rank >= MAX_UPGRADE_RANK
            cost = get_upgrade_cost(self.player, uid)
            can_buy = (not is_skill_max) and (not at_total_cap) and (self.player["xp"] >= cost)
            accent = COLORS[cfg["color_key"]]

            ur = pygame.Rect(panel.x + 22, uy, panel.width - 44, 74)
            is_hov = ur.collidepoint(mouse_pos)
            draw_cyber_panel(
                self.canvas,
                ur,
                bg=COLORS["ui_card_hi"] if (can_buy and is_hov) else COLORS["ui_card"],
                border=COLORS["gold"] if is_skill_max else (accent if can_buy else COLORS["cyan_dim"]),
                radius=9,
                corners=(can_buy or is_skill_max),
            )

            ic_box = pygame.Rect(ur.x + 12, ur.y + 14, 46, 46)
            draw_checker_box(self.canvas, ic_box, cell=8, border=COLORS["gold"] if is_skill_max else (accent if can_buy else COLORS["cyan_dim"]))
            ic = self.sprites.icons[cfg["icon"]]
            self.canvas.blit(ic, ic.get_rect(center=ic_box.center))

            draw_text(self.canvas, cfg["name"], self.fonts["ui_md"], accent, (ur.x + 70, ur.y + 13), outline=True)

            # Einheitliche 10er-Rang-Anzeige (2x5 Blöcke + expliziter Zähler X/10) bei festem X-Versatz!
            pip_x0 = ur.x + 258
            for p_i in range(MAX_UPGRADE_RANK):
                group_gap = 6 if p_i >= 5 else 0
                pr_u = pygame.Rect(pip_x0 + p_i * 13 + group_gap, ur.y + 18, 10, 11)
                filled_u = p_i < rank
                p_col = COLORS["gold"] if is_skill_max else accent
                pygame.draw.rect(self.canvas, p_col if filled_u else UI_FORGE["slate_deep"], pr_u, border_radius=2)
                pygame.draw.rect(self.canvas, p_col if filled_u else COLORS["cyan_dim"], pr_u, width=1, border_radius=2)

            rk_lbl = f"{rank}/{MAX_UPGRADE_RANK}"
            draw_text(
                self.canvas,
                rk_lbl,
                self.fonts["mono_xs"],
                COLORS["gold"] if is_skill_max else COLORS["text_main"],
                (pip_x0 + MAX_UPGRADE_RANK * 13 + 14, ur.y + 16),
                outline=True,
            )

            # Klare Bonus- & Vorschauzeile (inkl. aktuellem Gesamtbonus dieses Skills)
            if uid == "vitality":
                cur_b = f"+{rank * 15} HP"
                nxt_s = f"Max. HP: {self.player['max_hp']}  ->  {self.player['max_hp'] + 15}   (Skill-Bonus: {cur_b})"
                max_s = f"Max. HP: {self.player['max_hp']}   (MAXIMUM 10/10 • +{MAX_UPGRADE_RANK * 15} HP)"
            elif uid == "armor_craft":
                cur_b = f"+{rank * 10} Rüst."
                nxt_s = f"Max. Rüstung: {self.player['max_armor']}  ->  {self.player['max_armor'] + 10}   (Skill-Bonus: {cur_b})"
                max_s = f"Max. Rüstung: {self.player['max_armor']}   (MAXIMUM 10/10 • +{MAX_UPGRADE_RANK * 10} Rüst.)"
            elif uid == "sword_mastery":
                cur_b = f"+{rank * 2}/+{rank}"
                nxt_s = f"Schwert: {stats['sword']['atk']}/{stats['sword']['def']}  ->  {stats['sword']['atk'] + 2}/{stats['sword']['def'] + 1}   (Skill-Bonus: {cur_b})"
                max_s = f"Schwert: {stats['sword']['atk']}/{stats['sword']['def']}   (MAXIMUM 10/10 • +20 ATK / +10 DEF)"
            elif uid == "shield_mastery":
                cur_b = f"+{rank}/+{rank * 2} & +{rank * 4}R"
                nxt_s = f"Schild: {stats['shield']['atk']}/{stats['shield']['def']}  ->  {stats['shield']['atk'] + 1}/{stats['shield']['def'] + 2} (+4 Rüst. • Bonus: {cur_b})"
                max_s = f"Schild: {stats['shield']['atk']}/{stats['shield']['def']}   (MAXIMUM 10/10 • +10 ATK / +20 DEF / +40R)"
            else:
                cur_b = f"+{rank * 2}/+{rank}"
                nxt_s = f"Magie: {stats['magic']['atk']}/{stats['magic']['def']}  ->  {stats['magic']['atk'] + 2}/{stats['magic']['def'] + 1}   (Skill-Bonus: {cur_b})"
                max_s = f"Magie: {stats['magic']['atk']}/{stats['magic']['def']}   (MAXIMUM 10/10 • +20 ATK / +10 DEF)"

            if is_skill_max:
                sub_txt, sub_col = max_s, COLORS["gold"]
            elif at_total_cap:
                sub_txt, sub_col = f"Runen-Limit ({MAX_TOTAL_UPGRADES}/{MAX_TOTAL_UPGRADES}) erreicht — Umskillen über Zurücksetzen ({RESPEC_COST}G)", COLORS["text_dim"]
            else:
                sub_txt, sub_col = nxt_s, COLORS["hp_green"] if can_buy else COLORS["cyan_glow"]
            draw_text(self.canvas, sub_txt, self.fonts["mono_xs"], sub_col, (ur.x + 70, ur.y + 45), outline=True)

            up_btn = pygame.Rect(ur.right - 154, ur.y + 17, 138, 40)
            if is_skill_max:
                btn_lbl, btn_bdr, btn_fill = "MAX 10/10", COLORS["gold"], (44, 34, 14)
            elif at_total_cap:
                btn_lbl, btn_bdr, btn_fill = f"LIMIT {MAX_TOTAL_UPGRADES}/{MAX_TOTAL_UPGRADES}", COLORS["cyan_dim"], COLORS["ui_void"]
            else:
                btn_lbl, btn_bdr, btn_fill = f"{cost} XP", COLORS["hp_green"], (16, 46, 36)

            draw_neon_button(
                self.canvas,
                up_btn,
                btn_lbl,
                self.fonts["mono_xs"],
                mouse_pos,
                border=btn_bdr,
                fill=btn_fill,
                disabled=not can_buy,
            )
            if not is_skill_max:
                def mk_up(u_id=uid, col=accent):
                    ok, msg = purchase_xp_upgrade(self.player, u_id)
                    self.sfx.play("altar_upgrade" if ok else "card_locked", randomize=False, duck=0.40 if ok else 0.0)
                    self.push_toast(msg, COLORS["hp_green"] if ok else COLORS["gold"])
                    if ok:
                        save_player_silent(self.player)
                        self.spawn_burst((WIDTH // 2, HEIGHT // 2), col, 22)

                self.register_click(up_btn, mk_up)
            uy += 80

    # ------------------------------------------------------------------------
    # RENDERING: DUNGEON-KAMPFBILDSCHIRM (ETAGEN-STEPPER + DUAL HP/RÜSTUNG)
    # ------------------------------------------------------------------------

    def _draw_battle_screen(self, mouse_pos, anim_frame):
        self.canvas.blit(self.battle_bg, (0, 0))
        rs = self.run_session
        if not rs:
            return

        calc = rs.get_player_calc()
        p_stats = calc["stats"]
        enemy = rs.enemy

        flicker = math.sin(self.global_time * 10.0) * 6.0
        cat = self.sprites.catacombs
        t_idx = int(self.global_time * 8.0) % len(cat.torch_frames)
        draw_additive_light(self.canvas, (WIDTH // 2, 345), 110 + flicker * 0.5, (44, 224, 240), intensity=0.45)
        for i, tx in enumerate((110, 412, WIDTH - 412, WIDTH - 110)):
            t_img = cat.torch_frames[(t_idx + i) % len(cat.torch_frames)]
            self.canvas.blit(t_img, t_img.get_rect(center=(tx, 162)))
            draw_additive_light(self.canvas, (tx, 156), 86 + flicker, (255, 142, 46), intensity=0.55)

        for m in self.ambient_motes[:12]:
            if 90 <= m["y"] <= 420:
                pygame.draw.rect(self.canvas, m["col"], (int(m["x"]), int(m["y"]), 3, 3))

        # OBEN: Geschmiedete Etagen-Kommandoleiste (Raum 1..6 Stepper, Kombo/Buffs, Ton, Analyse & Sicherheits-Rückzug)
        top_r = pygame.Rect(20, 8, WIDTH - 40, 48)
        draw_cyber_panel(self.canvas, top_r, bg=COLORS["ui_void"], border=COLORS["cyan_dim"], radius=8, corners=False)
        draw_text(self.canvas, f"ETAGE {rs.floor} • RUNDE {rs.round_num}", self.fonts["mono_md"], COLORS["gold"], (34, top_r.centery), anchor="midleft", outline=True)

        # Visueller 6-Räume-Stepper in der Kopfzeile
        step_x = 250
        for i in range(rs.total_rooms):
            is_boss_node = (i == rs.total_rooms - 1)
            lbl = "BOSS" if is_boss_node else str(i + 1)
            nw = 46 if is_boss_node else 28
            nr = pygame.Rect(step_x, 19, nw, 26)
            if i < rs.room_index:
                nb, nf, nt = COLORS["hp_green"], (14, 42, 32), COLORS["hp_green"]
            elif i == rs.room_index:
                nb = COLORS["gold"] if is_boss_node else COLORS["coral"]
                nf = (56, 22, 24)
                nt = COLORS["text_main"]
            else:
                nb, nf, nt = COLORS["cyan_dim"], COLORS["ui_card"], COLORS["text_dim"]
            pygame.draw.rect(self.canvas, UI_FORGE["edge"], nr.inflate(2, 2), border_radius=6)
            pygame.draw.rect(self.canvas, nf, nr, border_radius=5)
            pygame.draw.rect(self.canvas, nb, nr, width=2 if i == rs.room_index else 1, border_radius=5)
            draw_text(self.canvas, lbl, self.fonts["mono_xs"], nt, nr.center, anchor="center", outline=True)
            if i < rs.total_rooms - 1:
                conn_col = COLORS["hp_green"] if i < rs.room_index else COLORS["cyan_dim"]
                pygame.draw.line(self.canvas, conn_col, (nr.right + 2, nr.centery), (nr.right + 8, nr.centery), 2)
            step_x += nw + 10

        # Run-Buff-Kapsel (mit Hover-Tooltip für gesammelte Run-Karten!)
        pill_x = 496
        hovered_buff_pill = False

        applied_cards = rs.run_buffs.get("applied_cards", [])
        if applied_cards:
            bf_pill = pygame.Rect(pill_x, 18, 96, 28)
            hovered_buff_pill = bf_pill.collidepoint(mouse_pos)
            draw_cyber_panel(
                self.canvas,
                bf_pill,
                bg=COLORS["ui_card_hi"] if hovered_buff_pill else COLORS["ui_card"],
                border=COLORS["cyan_neon"] if hovered_buff_pill else COLORS["cyan_mid"],
                radius=6,
                corners=False,
            )
            draw_text(self.canvas, f"BUFFS ({len(applied_cards)})", self.fonts["mono_xs"], COLORS["cyan_glow"], bf_pill.center, anchor="center", outline=True)

        mix_btn = pygame.Rect(top_r.right - 228, top_r.y + 8, 92, 32)
        if draw_neon_button(
            self.canvas,
            mix_btn,
            "AUDIO [F2]",
            self.fonts["mono_xs"],
            mouse_pos,
            border=COLORS["gold"],
            fill=(38, 30, 14),
        ):
            self.register_hover("bat_mixer")
        self.register_click(mix_btn, lambda: setattr(self, "show_audio_modal", True))

        ret_armed = self.retreat_confirm_timer > 0.0
        ret_btn = pygame.Rect(top_r.right - 130, top_r.y + 8, 122, 32)
        if draw_neon_button(
            self.canvas,
            ret_btn,
            "SICHER? [ESC]" if ret_armed else "FLUCHT [ESC]",
            self.fonts["mono_xs"],
            mouse_pos,
            border=COLORS["sword_red"] if ret_armed else COLORS["cyan_dim"],
            fill=(56, 16, 24) if ret_armed else COLORS["ui_card"],
            active=ret_armed,
        ):
            self.register_hover("bat_ret")
        if rs.phase == "combat":
            self.register_click(ret_btn, self.request_battle_retreat)
        else:
            self.register_click(ret_btn, self.exit_run_to_hub)

        # DUAL HP + RÜSTUNG STATUS-PANELS (Held links, Gegner rechts!)
        p_hud = pygame.Rect(32, 62, 344, 98)
        draw_cyber_panel(
            self.canvas,
            p_hud,
            bg=COLORS["ui_void"],
            border=COLORS["hp_green"],
            radius=9,
            alpha=238,
            corners=True,
            header_h=28,
            header_col=COLORS["hp_green"],
        )
        draw_text(
            self.canvas,
            fit_text(f"{self.player['name']}  ST.{self.player['level']}", self.fonts["mono_sm"], 180),
            self.fonts["mono_sm"],
            COLORS["text_main"],
            (p_hud.x + 12, p_hud.y + 6),
            outline=True,
        )
        draw_text(
            self.canvas,
            f"+{rs.total_gold}G • +{rs.total_xp} XP",
            self.fonts["mono_xs"],
            COLORS["gold"],
            (p_hud.right - 12, p_hud.y + 8),
            anchor="topright",
            outline=True,
        )
        draw_glow_bar(
            self.canvas,
            (p_hud.x + 12, p_hud.y + 34, p_hud.width - 24, 24),
            self.disp_player_hp,
            self.player["max_hp"],
            COLORS["hp_green"],
            font=self.fonts["mono_xs"],
            label_prefix="HP ",
            trail_value=self.bar_trail["p_hp"],
        )
        draw_glow_bar(
            self.canvas,
            (p_hud.x + 12, p_hud.y + 63, p_hud.width - 24, 24),
            self.disp_player_armor,
            self.player["max_armor"],
            COLORS["shield_blue"],
            font=self.fonts["mono_xs"],
            label_prefix="RÜSTUNG ",
            trail_value=self.bar_trail["p_ar"],
        )

        e_col_main = COLORS["gold"] if enemy["is_boss"] else COLORS["coral"]
        e_hud = pygame.Rect(WIDTH - 376, 62, 344, 98)
        draw_cyber_panel(
            self.canvas,
            e_hud,
            bg=COLORS["ui_void"],
            border=e_col_main,
            radius=9,
            alpha=238,
            corners=True,
            header_h=28,
            header_col=e_col_main,
        )
        draw_text(
            self.canvas,
            fit_text(enemy["name"], self.fonts["ui_md"], 216),
            self.fonts["ui_md"],
            e_col_main,
            (e_hud.x + 12, e_hud.y + 4),
            outline=True,
        )
        draw_text(
            self.canvas,
            enemy["difficulty_label"].upper(),
            self.fonts["mono_xs"],
            COLORS["cyan_glow"],
            (e_hud.right - 12, e_hud.y + 8),
            anchor="topright",
            outline=True,
        )
        draw_glow_bar(
            self.canvas,
            (e_hud.x + 12, e_hud.y + 34, e_hud.width - 24, 24),
            self.disp_enemy_hp,
            enemy["max_hp"],
            COLORS["sword_red"],
            font=self.fonts["mono_xs"],
            label_prefix="HP ",
            trail_value=self.bar_trail["e_hp"],
        )
        draw_glow_bar(
            self.canvas,
            (e_hud.x + 12, e_hud.y + 63, e_hud.width - 24, 24),
            self.disp_enemy_armor,
            enemy["max_armor"],
            COLORS["shield_blue"],
            font=self.fonts["mono_xs"],
            label_prefix="RÜSTUNG ",
            trail_value=self.bar_trail["e_ar"],
        )

        # KÄMPFER-SPRITES (sin(lunge * pi/2) hält den Angreifer im 60ms Hit-Stop genau am Treffer-Peak!)
        hero_x = 312 + int(math.sin(self.hero_lunge * math.pi * 0.5) * 76)
        enemy_x = 810 - int(math.sin(self.enemy_lunge * math.pi * 0.5) * 76)

        if self.hero_flash > 0.0:
            hero_pose = "hurt"
        elif self.hero_lunge > 0.12:
            if self.last_turn_fx and self.last_turn_fx.get("player_move") == "shield":
                hero_pose = "guard"
            elif self.hero_lunge >= 0.40:
                hero_pose = "attack"
            else:
                hero_pose = "dash"
        else:
            hero_pose = "idle"

        h_frame = int(self.global_time * 4.0) % 4
        h_surf = self.sprites.get_hero(self.player["equipment"], scale=3, frame=h_frame, pose=hero_pose)
        if self.hero_flash > 0:
            h_surf = h_surf.copy()
            h_surf.fill((220, 220, 220, 0), special_flags=pygame.BLEND_RGB_ADD)
        self.canvas.blit(h_surf, h_surf.get_rect(midbottom=(hero_x, 384)))

        if self.enemy_flash > 0.0:
            enemy_pose = "hurt"
        elif self.enemy_lunge > 0.12:
            if self.last_turn_fx and self.last_turn_fx.get("enemy_move") == "shield":
                enemy_pose = "guard"
            else:
                enemy_pose = "attack"
        else:
            enemy_pose = "idle"

        e_surf = self.sprites.get_enemy(enemy["id"], scale=3, frame=anim_frame, pose=enemy_pose)
        if self.enemy_flash > 0:
            e_surf = e_surf.copy()
            e_surf.fill((220, 220, 220, 0), special_flags=pygame.BLEND_RGB_ADD)
        self.canvas.blit(e_surf, e_surf.get_rect(midbottom=(enemy_x, 375)))

        if self.vfx_slash_timer > 0 and self.vfx_slash_type:
            self._draw_combat_vfx(self.vfx_slash_target, self.vfx_slash_type, self.vfx_slash_timer / 0.42)

        # Gewählte Aktionen als große Pixel-Icons direkt in der Arena zwischen Held & Gegner
        if rs.phase == "combat":
            if self.last_turn_fx and self.clash_banner_timer > 0:
                fx = self.last_turn_fx
                p_mv = fx.get("player_move", "sword")
                e_mv = fx.get("enemy_move", "sword")
                p_key = p_mv if p_mv in self.sprites.clash_icons else "potion"
                e_key = e_mv if e_mv in self.sprites.clash_icons else "sword"

                elapsed = max(0.0, 2.5 - self.clash_banner_timer)
                pop = 1.16 - 0.16 * min(1.0, elapsed / 0.12)
                fade = min(1.0, self.clash_banner_timer / 0.35)
                outc = fx.get("outcome", "draw")

                p_scale = (1.06 if outc in ("win", "potion") else (0.86 if outc == "lose" else 0.98)) * pop
                e_scale = (1.06 if outc == "lose" else (0.86 if outc in ("win", "potion") else 0.98)) * pop
                p_alpha = int(255 * fade * (0.76 if outc == "lose" else 1.0))
                e_alpha = int(255 * fade * (0.76 if outc in ("win", "potion") else 1.0))

                p_pos = (488, 314)
                e_pos = (632, 314)
                p_col = STANCE_META[p_mv]["color"] if p_mv in STANCE_META else COLORS["hp_green"]
                e_col = STANCE_META[e_mv]["color"] if e_mv in STANCE_META else COLORS["coral"]

                for icon_key, pos, sc_f, al, glow_c, is_winner in (
                    (p_key, p_pos, p_scale, p_alpha, p_col, outc in ("win", "potion")),
                    (e_key, e_pos, e_scale, e_alpha, e_col, outc == "lose"),
                ):
                    if is_winner:
                        draw_additive_light(self.canvas, pos, 62, glow_c, intensity=0.40 * fade)
                    base_ic = self.sprites.clash_icons[icon_key]
                    if abs(sc_f - 1.0) > 0.03:
                        nw = max(16, int(round(base_ic.get_width() * sc_f)))
                        nh = max(16, int(round(base_ic.get_height() * sc_f)))
                        ic_s = pygame.transform.scale(base_ic, (nw, nh))
                    else:
                        ic_s = base_ic.copy()
                    if al < 255:
                        ic_s.set_alpha(al)
                    self.canvas.blit(ic_s, ic_s.get_rect(center=pos))

        # Phasen-abhängiger Unterbereich / Overlay
        if rs.phase == "combat":
            self._draw_dungeon_cards(mouse_pos, p_stats, calc["passive"])
        elif rs.phase == "loot":
            self._draw_loot_draft_overlay(mouse_pos)
        elif rs.phase == "intermission":
            self._draw_intermission_overlay(mouse_pos, anim_frame)
        elif rs.phase == "defeat":
            self._draw_defeat_overlay(mouse_pos)

        # Schwebendes Run-Buff-Tooltip über allem anzeigen, wenn BUFFS-Pille überfahren wird
        if hovered_buff_pill and applied_cards:
            vis_cards = applied_cards[-6:]
            bh_t = 34 + len(vis_cards) * 20
            bt_r = pygame.Rect(460, 58, 290, bh_t)
            draw_cyber_panel(self.canvas, bt_r, bg=COLORS["ui_void"], border=COLORS["cyan_neon"], radius=8, alpha=248, corners=True)
            draw_text(self.canvas, "AKTIVE RUN-VERSTÄRKUNGEN:", self.fonts["mono_xs"], COLORS["gold"], (bt_r.x + 12, bt_r.y + 9), outline=True)
            for bi, c_name in enumerate(vis_cards):
                draw_text(self.canvas, f"• {fit_text(c_name, self.fonts['ui_xs'], 264)}", self.fonts["ui_xs"], COLORS["cyan_glow"], (bt_r.x + 12, bt_r.y + 29 + bi * 20))

    def _draw_combat_vfx(self, pos, vtype, progress):
        cx, cy = int(pos[0]), int(pos[1])
        prog = max(0.0, min(1.0, progress))
        if vtype == "sword":
            span = int(68 * (1.2 - prog * 0.4))
            pygame.draw.line(self.canvas, COLORS["sword_red"], (cx - span, cy - span), (cx + span, cy + span), 8)
            pygame.draw.line(self.canvas, (255, 240, 220), (cx - span + 8, cy - span + 8), (cx + span - 8, cy + span - 8), 3)
        elif vtype == "shield":
            rad = int(32 + (1.0 - prog) * 52)
            pygame.draw.circle(self.canvas, COLORS["shield_blue"], (cx, cy), rad, 5)
            pygame.draw.circle(self.canvas, COLORS["cyan_glow"], (cx, cy), max(6, rad - 8), 2)
        elif vtype == "magic":
            pts = [(cx - 58, cy - 36), (cx - 18, cy - 8), (cx - 28, cy + 12), (cx + 18, cy + 4), (cx + 58, cy + 36)]
            pygame.draw.lines(self.canvas, COLORS["magic_magenta"], False, pts, 7)
            pygame.draw.lines(self.canvas, COLORS["cyan_glow"], False, pts, 2)

    def _draw_dungeon_cards(self, mouse_pos, p_stats, passive):
        """Symmetrisches Klein Arena-Kampfdeck: Links Spieler-ATK/DEF + 3 Aktionen, Mitte Elixier, Rechts Gegner-ATK/DEF + 3 Aktionen!"""
        rs = self.run_session
        enemy = rs.enemy if rs else None
        e_stats = enemy["stats"] if enemy else p_stats

        badge_w = 34
        gap_b = 8
        cw, ch = 98, 96
        gap = 10
        row_atk_y = 448
        row_def_y = 480
        pill_h = 26
        box_y = 514
        pip_y = 616

        # Links: Spieler-Legende + 3 Aktionsspalten (x = 28 .. 384, exakt unter p_hud!)
        lx_badge = 28
        px0 = lx_badge + badge_w + gap_b  # 70
        # Rechts: 3 Gegner-Aktionsspalten + Gegner-Legende (x = 736 .. 1092, exakt unter e_hud!)
        rx_badge = WIDTH - 28 - badge_w   # 1058
        ex0 = rx_badge - gap_b - (3 * cw + 2 * gap)  # 736

        draw_stat_legend_badge(self.canvas, (lx_badge, row_atk_y, badge_w, pill_h), "atk")
        draw_stat_legend_badge(self.canvas, (lx_badge, row_def_y, badge_w, pill_h), "def")
        help_badge_r = pygame.Rect(lx_badge, row_def_y + 32, badge_w, pill_h)
        hov_help = help_badge_r.collidepoint(mouse_pos)
        if hov_help:
            self.register_hover("bat_help")
        draw_stat_legend_badge(self.canvas, help_badge_r, "help", highlight=hov_help, font=self.fonts["mono_sm"])

        draw_stat_legend_badge(self.canvas, (rx_badge, row_atk_y, badge_w, pill_h), "atk")
        draw_stat_legend_badge(self.canvas, (rx_badge, row_def_y, badge_w, pill_h), "def")

        busy = self.turn_action_timer > 0.0
        hovered_player_stance = None

        # Vorab prüfen, welche Spieler-Aktion gehovert wird (für Ziel-Hervorhebung)
        for idx, stance in enumerate(ACTION_ORDER):
            r_chk = pygame.Rect(px0 + idx * (cw + gap), box_y, cw, ch)
            if r_chk.collidepoint(mouse_pos) and not busy and (rs.get_move_cooldown(stance) == 0 if rs else True):
                hovered_player_stance = stance

        last_e_move = None
        if self.last_turn_fx and self.clash_banner_timer > 0:
            last_e_move = self.last_turn_fx.get("enemy_move")

        # --- 1. SPIELER-AKTIONEN (LINKS) ---
        for idx, stance in enumerate(ACTION_ORDER):
            meta = STANCE_META[stance]
            cd = rs.get_move_cooldown(stance) if rs else 0
            rep = rs.get_repeat_count(stance) if rs else 0
            locked = cd > 0
            col_x = px0 + idx * (cw + gap)

            st_v = p_stats[stance]
            hov_col = (hovered_player_stance == stance)
            draw_battle_stat_pill(
                self.canvas,
                (col_x, row_atk_y, cw, pill_h),
                st_v["atk"],
                self.fonts["mono_sm"],
                text_col=COLORS["text_dim"] if locked else COLORS["text_main"],
                border_col=(112, 52, 62) if locked else (meta["glow"] if hov_col else None),
                highlight=hov_col,
            )
            draw_battle_stat_pill(
                self.canvas,
                (col_x, row_def_y, cw, pill_h),
                st_v["def"],
                self.fonts["mono_sm"],
                text_col=COLORS["text_dim"] if locked else COLORS["text_main"],
                border_col=(102, 52, 62) if locked else (COLORS["cyan_neon"] if hov_col else None),
                highlight=hov_col,
            )

            rect = pygame.Rect(col_x, box_y, cw, ch)
            hovered = rect.collidepoint(mouse_pos) and not busy
            if hovered and not locked:
                self.register_hover(f"card_{stance}")
            dr = rect.move(0, -5) if (hovered and not locked) else rect

            b_col = meta["glow"] if (hovered and not locked) else meta["color"]
            if hovered and not locked:
                draw_additive_light(self.canvas, dr.center, 58, meta["color"], intensity=0.38)

            draw_tactical_action_slot(
                self.canvas,
                dr,
                b_col,
                hovered=(hovered and not locked),
                locked=locked,
            )
            if not locked:
                draw_additive_light(self.canvas, dr.center, 36, meta["color"], intensity=0.32 if hovered else 0.16)

            art_surf = self.sprites.card_art[stance]
            self.canvas.blit(art_surf, art_surf.get_rect(center=(dr.centerx, dr.centery + 2)))

            if locked:
                veil = pygame.Surface((dr.width - 12, dr.height - 12), pygame.SRCALPHA)
                veil.fill((10, 6, 12, 188))
                pygame.draw.line(veil, (214, 56, 72, 145), (6, 6), (veil.get_width() - 6, veil.get_height() - 6), 3)
                pygame.draw.line(veil, (214, 56, 72, 145), (veil.get_width() - 6, 6), (6, veil.get_height() - 6), 3)
                self.canvas.blit(veil, (dr.x + 6, dr.y + 6))

                badge = pygame.Rect(dr.centerx - 38, dr.centery - 17, 76, 34)
                draw_cyber_panel(self.canvas, badge, bg=(26, 10, 16), border=(245, 78, 96), radius=6, alpha=246, corners=False)
                draw_text(self.canvas, "SPERRE", self.fonts["mono_xs"], (255, 118, 128), (badge.centerx, badge.y + 10), anchor="center", outline=True)
                draw_text(self.canvas, f"{cd} {'ZUG' if cd == 1 else 'ZÜGE'}", self.fonts["mono_xs"], COLORS["gold"], (badge.centerx, badge.y + 24), anchor="center", outline=True)
            else:
                # Dezent integriertes Hotkey-Abzeichen oben links im Modul
                hk_r = pygame.Rect(dr.x + 7, dr.y + 7, 17, 16)
                pygame.draw.rect(self.canvas, (14, 20, 30), hk_r, border_radius=3)
                pygame.draw.rect(self.canvas, b_col if hovered else (92, 116, 138), hk_r, width=1, border_radius=3)
                draw_text(self.canvas, meta["hotkey"], self.fonts["mono_xs"], COLORS["text_main"] if hovered else COLORS["text_dim"], hk_r.center, anchor="center", outline=True)

                if passive == meta["passive_id"]:
                    ptag = "VAMP" if stance == "sword" else ("DORN" if stance == "shield" else "BRUCH")
                    pw_t = self.fonts["mono_xs"].size(ptag)[0] + 8
                    syn_r = pygame.Rect(dr.right - pw_t - 6, dr.y + 7, pw_t, 16)
                    pygame.draw.rect(self.canvas, meta["bg"], syn_r, border_radius=3)
                    pygame.draw.rect(self.canvas, COLORS["gold"], syn_r, width=1, border_radius=3)
                    draw_text(self.canvas, ptag, self.fonts["mono_xs"], COLORS["gold"], syn_r.center, anchor="center", outline=True)

            if busy and not locked:
                p_frac = max(0.0, min(1.0, 1.0 - self.turn_action_timer / 0.68))
                p_w = int(round((dr.width - 16) * p_frac))
                pygame.draw.rect(self.canvas, (18, 24, 34), (dr.x + 8, dr.bottom - 6, dr.width - 16, 3), border_radius=2)
                if p_w > 0:
                    pygame.draw.rect(self.canvas, meta["color"], (dr.x + 8, dr.bottom - 6, p_w, 3), border_radius=2)

            charges_left = 0 if locked else max(0, 3 - rep)
            draw_action_charge_pips(
                self.canvas,
                col_x,
                pip_y,
                cw,
                charges_left=charges_left,
                max_charges=3,
                locked=locked,
                warn=(rep >= 2 and not locked),
            )

            self.register_click(rect, lambda st=stance: self.handle_battle_move(st))

        # --- 2. MITTE: BEUTEL / ELIXIER-SLOT [4] (wie in Klein Arena unten mittig) ---
        consumables = get_consumables_summary(self.player)
        p_total = sum(e["count"] for e in consumables)
        can_drink = (p_total > 0 and (self.player["hp"] < self.player["max_hp"] or self.player["armor"] < self.player["max_armor"]))
        pw_pot = 98
        pot_x = WIDTH // 2 - pw_pot // 2
        pr = pygame.Rect(pot_x, box_y, pw_pot, ch)
        hov_p = can_drink and not busy and pr.collidepoint(mouse_pos)
        dpr = pr.move(0, -5) if hov_p else pr
        p_col = COLORS["hp_green"] if can_drink else (86, 108, 128)

        if consumables:
            top_it = consumables[0]["item"]
            ar_v = top_it.get("armor_restore", 0)
            hp_v = top_it.get("heal", 0)
            eff_str = f"+{ar_v}R" if ar_v > hp_v else f"+{hp_v}HP"
        else:
            eff_str = "Leer"
        if p_total > 0 and not can_drink:
            eff_str = "Voll"

        draw_battle_stat_pill(
            self.canvas,
            (pot_x, row_def_y, pw_pot, pill_h),
            eff_str,
            self.fonts["mono_xs"],
            text_col=COLORS["hp_green"] if can_drink else COLORS["text_dim"],
            border_col=COLORS["hp_green"] if hov_p else None,
            highlight=hov_p,
        )

        if hov_p:
            draw_additive_light(self.canvas, dpr.center, 52, COLORS["hp_green"], intensity=0.34)
        draw_tactical_action_slot(
            self.canvas,
            dpr,
            p_col,
            hovered=hov_p,
            locked=False,
        )
        if can_drink:
            draw_additive_light(self.canvas, dpr.center, 32, COLORS["hp_green"], intensity=0.28 if hov_p else 0.14)

        pot_icon_k = "greater_potion" if (consumables and consumables[0]["item"]["id"] == "greater_heal_potion") else "potion"
        pot_surf = self.sprites.card_art[pot_icon_k].copy()
        if p_total == 0:
            pot_surf.set_alpha(88)
        self.canvas.blit(pot_surf, pot_surf.get_rect(center=(dpr.centerx, dpr.centery + 2)))

        hk4_r = pygame.Rect(dpr.x + 7, dpr.y + 7, 17, 16)
        pygame.draw.rect(self.canvas, (14, 20, 30), hk4_r, border_radius=3)
        pygame.draw.rect(self.canvas, p_col, hk4_r, width=1, border_radius=3)
        draw_text(self.canvas, "4", self.fonts["mono_xs"], COLORS["text_main"] if can_drink else COLORS["text_dim"], hk4_r.center, anchor="center", outline=True)

        if p_total > 0:
            cnt_txt = f"{p_total}x"
            cw_cnt = self.fonts["mono_xs"].size(cnt_txt)[0] + 8
            cnt_r = pygame.Rect(dpr.right - cw_cnt - 6, dpr.y + 7, cw_cnt, 16)
            pygame.draw.rect(self.canvas, (14, 26, 22), cnt_r, border_radius=3)
            pygame.draw.rect(self.canvas, COLORS["gold"], cnt_r, width=1, border_radius=3)
            draw_text(self.canvas, cnt_txt, self.fonts["mono_xs"], COLORS["gold"], cnt_r.center, anchor="center", outline=True)

        if can_drink:
            self.register_click(pr, lambda: self.handle_battle_potion())

        if self.show_potion_picker and len(consumables) > 1:
            vis_pot = consumables[:3]
            ph_pop = 18 + len(vis_pot) * 44
            pop = pygame.Rect(WIDTH // 2 - 142, row_def_y - ph_pop - 8, 284, ph_pop)
            draw_cyber_panel(self.canvas, pop, bg=COLORS["ui_void"], border=COLORS["hp_green"], radius=9, corners=True)
            for idx, entry in enumerate(vis_pot):
                it = entry["item"]
                eb = pygame.Rect(pop.x + 10, pop.y + 9 + idx * 44, pop.width - 20, 36)
                eff = f"+{it.get('armor_restore', 0)}R" if it.get("armor_restore", 0) > it.get("heal", 0) else f"+{it['heal']}HP"
                draw_neon_button(self.canvas, eb, f"{it['name']} ({eff}) [{entry['count']}x]", self.fonts["mono_xs"], mouse_pos, border=COLORS["hp_green"], fill=(16, 44, 34))
                self.register_click(eb, lambda iid=it["id"]: self.handle_battle_potion(item_id=iid))

        # --- 3. GEGNER-AKTIONEN & PARAMETER (RECHTS — EXAKTER SPIEGEL DES SPIELERS!) ---
        target_countered = STANCE_META[hovered_player_stance]["beats"] if hovered_player_stance else None
        for idx, stance in enumerate(ACTION_ORDER):
            meta = STANCE_META[stance]
            col_x = ex0 + idx * (cw + gap)
            ev = e_stats[stance]
            e_cd = rs.get_enemy_move_cooldown(stance) if rs else 0
            e_rep = rs.get_enemy_repeat_count(stance) if rs else 0
            e_locked = e_cd > 0
            was_just_used = (last_e_move == stance)
            is_counter_target = (target_countered == stance) and not e_locked

            draw_battle_stat_pill(
                self.canvas,
                (col_x, row_atk_y, cw, pill_h),
                ev["atk"],
                self.fonts["mono_sm"],
                text_col=COLORS["text_dim"] if e_locked else (COLORS["gold"] if was_just_used else COLORS["text_main"]),
                border_col=(112, 52, 62) if e_locked else (meta["glow"] if was_just_used else None),
                highlight=(was_just_used and not e_locked),
            )
            draw_battle_stat_pill(
                self.canvas,
                (col_x, row_def_y, cw, pill_h),
                ev["def"],
                self.fonts["mono_sm"],
                text_col=COLORS["text_dim"] if e_locked else (COLORS["cyan_glow"] if is_counter_target else COLORS["text_main"]),
                border_col=(102, 52, 62) if e_locked else (COLORS["cyan_neon"] if (was_just_used or is_counter_target) else None),
                highlight=((was_just_used or is_counter_target) and not e_locked),
            )

            er = pygame.Rect(col_x, box_y, cw, ch)
            if was_just_used and not e_locked:
                draw_additive_light(self.canvas, er.center, 54, meta["color"], intensity=0.38)
            draw_tactical_action_slot(
                self.canvas,
                er,
                meta["glow"] if (was_just_used and not e_locked) else meta["color"],
                hovered=is_counter_target,
                locked=e_locked,
                active_flash=(was_just_used and not e_locked),
            )
            if not e_locked:
                draw_additive_light(self.canvas, er.center, 34, meta["color"], intensity=0.30 if was_just_used else 0.14)

            e_art = self.sprites.card_art[stance]
            self.canvas.blit(e_art, e_art.get_rect(center=(er.centerx, er.centery + 2)))

            if e_locked:
                e_veil = pygame.Surface((er.width - 12, er.height - 12), pygame.SRCALPHA)
                e_veil.fill((10, 6, 12, 188))
                pygame.draw.line(e_veil, (214, 56, 72, 145), (6, 6), (e_veil.get_width() - 6, e_veil.get_height() - 6), 3)
                pygame.draw.line(e_veil, (214, 56, 72, 145), (e_veil.get_width() - 6, 6), (6, e_veil.get_height() - 6), 3)
                self.canvas.blit(e_veil, (er.x + 6, er.y + 6))

                ebadge = pygame.Rect(er.centerx - 38, er.centery - 17, 76, 34)
                draw_cyber_panel(self.canvas, ebadge, bg=(26, 10, 16), border=(245, 78, 96), radius=6, alpha=246, corners=False)
                draw_text(self.canvas, "SPERRE", self.fonts["mono_xs"], (255, 118, 128), (ebadge.centerx, ebadge.y + 10), anchor="center", outline=True)
                draw_text(self.canvas, f"{e_cd} {'ZUG' if e_cd == 1 else 'ZÜGE'}", self.fonts["mono_xs"], COLORS["gold"], (ebadge.centerx, ebadge.y + 24), anchor="center", outline=True)

            e_charges_left = 0 if e_locked else max(0, 3 - e_rep)
            draw_action_charge_pips(
                self.canvas,
                col_x,
                pip_y,
                cw,
                charges_left=e_charges_left,
                max_charges=3,
                locked=e_locked,
                warn=(e_rep >= 2 and not e_locked),
            )

        # Schwebendes Kampfmechanik-Tooltip beim Überfahren des [?]-Symbols unten links
        if hov_help:
            tt = pygame.Rect(lx_badge, row_atk_y - 148, 360, 138)
            pygame.draw.rect(self.canvas, UI_FORGE["edge"], tt.inflate(4, 4), border_radius=8)
            pygame.draw.rect(self.canvas, (7, 10, 16), tt, border_radius=7)
            pygame.draw.rect(self.canvas, (18, 28, 40), (tt.x + 2, tt.y + 2, tt.width - 4, 58), border_top_left_radius=6, border_top_right_radius=6)
            pygame.draw.line(self.canvas, (44, 66, 88), (tt.x + 10, tt.y + 60), (tt.right - 10, tt.y + 60), 1)
            pygame.draw.rect(self.canvas, (148, 178, 204), tt, width=2, border_radius=7)

            draw_text(self.canvas, "Schwert schlägt Magie, Magie schlägt Schild,", self.fonts["ui_xs"], COLORS["text_main"], (tt.centerx, tt.y + 20), anchor="center", outline=True)
            draw_text(self.canvas, "Schild schlägt Schwert.", self.fonts["ui_xs"], COLORS["cyan_glow"], (tt.centerx, tt.y + 41), anchor="center", outline=True)

            draw_text(self.canvas, "Rüstung fängt Schaden vor den HP ab.", self.fonts["ui_xs"], COLORS["text_main"], (tt.centerx, tt.y + 78), anchor="center", outline=True)
            draw_text(self.canvas, "Schild-Sieg lädt Rüstung • 2+ Siege = Kombo.", self.fonts["ui_xs"], COLORS["text_dim"], (tt.centerx, tt.y + 99), anchor="center", outline=True)
            draw_text(self.canvas, "ATK = Angriff • DEF = Abwehr • 3x = 2Z Sperre.", self.fonts["mono_xs"], COLORS["gold"], (tt.centerx, tt.y + 120), anchor="center", outline=True)

    def _draw_loot_draft_overlay(self, mouse_pos):
        """Klein Arena-Roguelite-Wahl: 1 aus 3 Run-Verstärkungskarten nach dem Raumsieg!"""
        rs = self.run_session
        rew = rs.last_room_reward or {}
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((4, 6, 12, 194))
        self.canvas.blit(dim, (0, 0))

        panel = pygame.Rect(WIDTH // 2 - 468, 92, 936, 476)
        # Dunkler Schiefer-Eisen-Außenrahmen wie im Dark-Fantasy-Referenzbild
        draw_forged_card(
            self.canvas,
            panel,
            (108, 120, 142),
            bg=(13, 16, 23),
            header_h=0,
            hovered=False,
            thick=10,
            ribbon=False,
        )

        # Überlappende geschmiedete Antike-Bronze-Kopfplakette mit S-Eisenbeschlägen & Eck-Ornamenten
        crest_r = pygame.Rect(panel.centerx - 232, panel.y - 20, 464, 74)
        for dir_s, sx_b in ((-1, crest_r.left - 36), (1, crest_r.right + 6)):
            # Geschwungene Eisen-Konsolen links & rechts neben dem Wappen
            sc_pts = [
                (sx_b + (28 if dir_s < 0 else 2), panel.y - 6),
                (sx_b + (8 if dir_s < 0 else 22), panel.y + 2),
                (sx_b + (2 if dir_s < 0 else 28), panel.y + 18),
                (sx_b + (16 if dir_s < 0 else 14), panel.y + 26),
                (sx_b + (28 if dir_s < 0 else 2), panel.y + 14),
            ]
            pygame.draw.polygon(self.canvas, UI_FORGE["edge"], sc_pts)
            pygame.draw.polygon(self.canvas, (76, 86, 104), sc_pts)
            pygame.draw.polygon(self.canvas, (118, 132, 154), sc_pts, 1)

        c_cut = 10
        c_pts = [
            (crest_r.left + c_cut, crest_r.top), (crest_r.right - c_cut, crest_r.top),
            (crest_r.right, crest_r.top + c_cut), (crest_r.right, crest_r.bottom - c_cut),
            (crest_r.right - c_cut, crest_r.bottom), (crest_r.left + c_cut, crest_r.bottom),
            (crest_r.left, crest_r.bottom - c_cut), (crest_r.left, crest_r.top + c_cut),
        ]
        pygame.draw.polygon(self.canvas, UI_FORGE["edge"], [(x, y + 3) for x, y in c_pts])
        pygame.draw.polygon(self.canvas, (124, 92, 42), c_pts)
        c_in = crest_r.inflate(-14, -14)
        ci_pts = [
            (c_in.left + 6, c_in.top), (c_in.right - 6, c_in.top),
            (c_in.right, c_in.top + 6), (c_in.right, c_in.bottom - 6),
            (c_in.right - 6, c_in.bottom), (c_in.left + 6, c_in.bottom),
            (c_in.left, c_in.bottom - 6), (c_in.left, c_in.top + 6),
        ]
        pygame.draw.polygon(self.canvas, (28, 23, 18), ci_pts)
        pygame.draw.polygon(self.canvas, UI_FORGE["edge"], c_pts, 3)
        pygame.draw.polygon(self.canvas, (198, 154, 78), c_pts, 1)
        pygame.draw.polygon(self.canvas, (168, 126, 58), ci_pts, 1)
        # Kleine goldene Eck-Schnörkel in der Plakette
        for fx_s in (c_in.left + 12, c_in.right - 12):
            pygame.draw.circle(self.canvas, (168, 126, 58), (fx_s, c_in.bottom - 8), 4, 1)

        headline = (
            f"BOSS BEZWUNGEN — ETAGE {rew.get('next_floor', 2)} FREI"
            if rew.get("boss_cleared")
            else f"RAUM {rs.room_index + 1} GESCHAFFT"
        )
        draw_text(self.canvas, headline, self.fonts["mono_lg"], (242, 206, 122), (crest_r.centerx, crest_r.y + 24), anchor="center", outline=True)
        draw_text(
            self.canvas,
            f"+{rew.get('gold', 0)} GOLD   •   +{rew.get('xp', 0)} XP",
            self.fonts["mono_sm"],
            COLORS["hp_green"],
            (crest_r.centerx, crest_r.y + 50),
            anchor="center",
            outline=True,
        )

        cw, ch, gap = 276, 356, 24
        sx = panel.centerx - (3 * cw + 2 * gap) // 2
        cy = panel.y + 84
        cards_ready = (self.loot_reveal_timer >= 0.72)

        for idx, card in enumerate(rs.loot_choices):
            # Sanfte Klein Arena-Staffelung (0.00s, 0.11s, 0.22s) mit Cubic Ease-Out + Alpha-Fade
            t_raw = max(0.0, min(1.0, (self.loot_reveal_timer * 0.62 - idx * 0.11) / 0.34))
            ease = 1.0 - (1.0 - t_raw) ** 3
            if ease <= 0.01:
                continue
            slide_y = int((1.0 - ease) * 48)
            cr = pygame.Rect(sx + idx * (cw + gap), cy + slide_y, cw, ch)
            hov = cards_ready and cr.collidepoint(mouse_pos)
            if hov:
                self.register_hover(f"loot_card_{idx}", is_loot=True)
            dcr = cr.move(0, -10) if hov else cr
            pal = SHRINE_METALS.get(card["color_key"], SHRINE_METALS["gold"])
            if hov:
                draw_additive_light(self.canvas, dcr.center, 134, pal["glow"], intensity=0.34 * ease)

            # Geschmiedete Schrein-Karte auf eigener Surface für butterweichen Alpha- & Scale-Einblend-Effekt
            card_surf = pygame.Surface((cw + 16, ch + 24), pygame.SRCALPHA)
            lr = pygame.Rect(8, 16, cw, ch)
            niche_r, _ = draw_loot_shrine_card(card_surf, lr, card["color_key"], card["icon"], hovered=hov)

            # Rauten-Wappen [1..3] in gedämpftem Schrein-Metall + Kategoriespruchband
            draw_diamond_crest(
                card_surf,
                (lr.centerx, lr.top + 2),
                16,
                fill=(18, 22, 30),
                border=pal["rim"],
                text=str(idx + 1),
                font=self.fonts["mono_sm"],
                text_col=(244, 246, 250),
            )
            draw_text(card_surf, card["tag"], self.fonts["mono_xs"], (236, 240, 246), (lr.centerx, lr.y + 29), anchor="center", outline=True)

            # Hochdetaillierte 48x48->96x96 Artefakt-Illustration + funkelnde Sterne in der Bogenöffnung
            art = self.sprites.loot_art.get(card["icon"], self.sprites.clash_icons.get(card["icon"], self.sprites.card_art[card["icon"]]))
            card_surf.blit(art, art.get_rect(midbottom=(niche_r.centerx, niche_r.bottom - 13)))

            spark_pts = ((-48, -22), (50, -16), (-42, 22), (46, 20))
            for si, (sox, soy) in enumerate(spark_pts):
                tw = 0.45 + 0.55 * math.sin(self.global_time * 3.6 + idx * 1.9 + si * 2.2)
                if tw > 0.48:
                    spx, spy = niche_r.centerx + sox, niche_r.centery + soy + 6
                    sc = tuple(min(255, int(c * tw + 120)) for c in pal["glow"])
                    pygame.draw.rect(card_surf, sc, (spx, spy, 2, 2))
                    if tw > 0.76:
                        pygame.draw.line(card_surf, sc, (spx - 3, spy), (spx + 4, spy), 1)
                        pygame.draw.line(card_surf, sc, (spx, spy - 3), (spx, spy + 4), 1)

            text_top = niche_r.bottom + 24
            draw_text(card_surf, card["name"], self.fonts["ui_md"], pal["title"], (lr.centerx, text_top), anchor="center", outline=True)

            for li, line in enumerate(wrap_text(card["desc"], self.fonts["ui_sm"], cw - 42)[:3]):
                draw_text(card_surf, line, self.fonts["ui_sm"], COLORS["text_main"] if hov else (172, 184, 202), (lr.centerx, text_top + 28 + li * 20), anchor="center")

            pick_btn = pygame.Rect(lr.x + 26, lr.bottom - 52, cw - 52, 34)
            draw_neon_button(
                card_surf,
                pick_btn,
                f"[{idx + 1}] WÄHLEN",
                self.fonts["mono_sm"],
                (mouse_pos[0] - dcr.x + 8, mouse_pos[1] - dcr.y + 16) if hov else (-99, -99),
                border=pal["rim"] if hov else pal["hi"],
                fill=(10, 13, 20),
            )

            if ease < 0.995:
                sc_c = 0.92 + 0.08 * ease
                sw_c = max(20, int(round(card_surf.get_width() * sc_c)))
                sh_c = max(20, int(round(card_surf.get_height() * sc_c)))
                scaled_card = pygame.transform.smoothscale(card_surf, (sw_c, sh_c))
                scaled_card.set_alpha(int(255 * ease))
                self.canvas.blit(scaled_card, scaled_card.get_rect(center=(dcr.centerx, dcr.centery - 4)))
            else:
                self.canvas.blit(card_surf, (dcr.x - 8, dcr.y - 16))

            if cards_ready:
                self.register_click(cr, lambda i=idx: self.handle_loot_pick(i))

    def _draw_intermission_overlay(self, mouse_pos, anim_frame):
        """Zwischenstopp nach der Beutekarte: Vorschau auf den nächsten Raum inkl. Vitalbalken oder Rückzug."""
        rs = self.run_session
        nxt = rs.get_next_room_preview()
        nxt_en = nxt["enemy"]

        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((4, 6, 12, 190))
        self.canvas.blit(dim, (0, 0))

        card = pygame.Rect(WIDTH // 2 - 340, 114, 680, 418)
        b_col = COLORS["gold"] if nxt["is_new_floor"] else COLORS["cyan_neon"]
        draw_cyber_panel(
            self.canvas,
            card,
            bg=COLORS["ui_panel"],
            border=b_col,
            radius=12,
            corners=True,
            double_border=True,
            header_h=72,
            header_col=b_col,
        )

        title = f"ETAGE {nxt['floor']} — RAUM 1/{rs.total_rooms}" if nxt["is_new_floor"] else f"NÄCHSTER RAUM {nxt['room_num']}/{rs.total_rooms}"
        draw_text(self.canvas, title, self.fonts["mono_lg"], b_col, (card.centerx, card.y + 24), anchor="center", outline=True)
        draw_text(self.canvas, fit_text(rs.last_loot_msg, self.fonts["ui_sm"], card.width - 48), self.fonts["ui_sm"], COLORS["hp_green"], (card.centerx, card.y + 52), anchor="center", outline=True)

        # Nächster Gegner + Dein Status (unentdeckte Gegner bleiben als '?' geheim!)
        nxt_seen = is_enemy_discovered(self.player, nxt["floor"], nxt["room_num"] - 1, nxt_en["id"])
        prev_r = pygame.Rect(card.x + 26, card.y + 88, card.width - 52, 174)
        draw_cyber_panel(self.canvas, prev_r, bg=COLORS["ui_card"], border=COLORS["cyan_dim"], radius=9, corners=False)

        art_r = pygame.Rect(prev_r.x + 16, prev_r.y + 16, 132, 142)
        draw_checker_box(self.canvas, art_r, cell=12, border=COLORS["gold"] if nxt_en["is_boss"] else COLORS["cyan_mid"])
        if nxt_seen:
            es = self.sprites.get_enemy(nxt_en["id"], scale=2, frame=anim_frame, trim=True)
            self.canvas.blit(es, es.get_rect(midbottom=(art_r.centerx, art_r.bottom - 14)))
            draw_text(self.canvas, nxt_en['name'], self.fonts["ui_md"], COLORS["gold"] if nxt_en["is_boss"] else COLORS["coral"], (prev_r.x + 164, prev_r.y + 14), outline=True)
            draw_text(self.canvas, f"HP {nxt_en['max_hp']}   •   RÜSTUNG {nxt_en['max_armor']}", self.fonts["mono_sm"], COLORS["shield_blue"], (prev_r.x + 164, prev_r.y + 42), outline=True)
            draw_text(self.canvas, fit_text(nxt_en["tendency"], self.fonts["ui_xs"], prev_r.width - 180), self.fonts["ui_xs"], COLORS["cyan_glow"], (prev_r.x + 164, prev_r.y + 66))
        else:
            ms = self.sprites.mystery_icons[(bool(nxt_en["is_boss"]), 4)]
            self.canvas.blit(ms, ms.get_rect(center=art_r.center))
            draw_text(self.canvas, "???", self.fonts["ui_md"], COLORS["gold"] if nxt_en["is_boss"] else COLORS["text_dim"], (prev_r.x + 164, prev_r.y + 14), outline=True)
            draw_text(self.canvas, "Unentdeckt", self.fonts["ui_xs"], COLORS["cyan_mid"], (prev_r.x + 164, prev_r.y + 46))

        # Eigene Vitalbalken direkt im Intermission-Fenster
        bw_half = (prev_r.width - 190) // 2
        draw_glow_bar(
            self.canvas,
            (prev_r.x + 164, prev_r.y + 118, bw_half, 22),
            self.player["hp"],
            self.player["max_hp"],
            COLORS["hp_green"],
            font=self.fonts["mono_xs"],
            label_prefix="HP ",
        )
        draw_glow_bar(
            self.canvas,
            (prev_r.x + 164 + bw_half + 10, prev_r.y + 118, bw_half, 22),
            self.player["armor"],
            self.player["max_armor"],
            COLORS["shield_blue"],
            font=self.fonts["mono_xs"],
            label_prefix="RÜST ",
        )

        btn_next = pygame.Rect(card.centerx - 220, card.y + 280, 440, 48)
        next_lbl = f"ETAGE {nxt['floor']} BETRETEN [Enter]" if nxt["is_new_floor"] else f"WEITER [Enter]"
        draw_neon_button(self.canvas, btn_next, next_lbl, self.fonts["mono_md"], mouse_pos, border=COLORS["hp_green"], fill=(16, 48, 36))
        self.register_click(btn_next, self.handle_advance_room)

        btn_exit = pygame.Rect(card.centerx - 220, card.y + 342, 440, 42)
        draw_neon_button(
            self.canvas,
            btn_exit,
            f"RÜCKZUG (+{rs.total_gold}G • +{rs.total_xp} XP) [ESC]",
            self.fonts["mono_xs"],
            mouse_pos,
            border=COLORS["cyan_mid"],
            fill=COLORS["ui_card"],
        )
        self.register_click(btn_exit, self.exit_run_to_hub)

    def _draw_defeat_overlay(self, mouse_pos):
        summ = self.run_session.defeat_summary or {}
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((4, 6, 12, 196))
        self.canvas.blit(dim, (0, 0))

        card = pygame.Rect(WIDTH // 2 - 300, 142, 600, 352)
        draw_cyber_panel(
            self.canvas,
            card,
            bg=COLORS["ui_panel"],
            border=COLORS["sword_red"],
            radius=12,
            corners=True,
            double_border=True,
            header_h=68,
            header_col=COLORS["sword_red"],
        )
        draw_text(self.canvas, f"NIEDERLAGE — ETAGE {summ.get('floor', 1)}, RAUM {summ.get('room_num', 1)}", self.fonts["mono_lg"], COLORS["sword_red"], (card.centerx, card.y + 34), anchor="center", outline=True)

        loot_box = pygame.Rect(card.x + 36, card.y + 92, card.width - 72, 126)
        draw_cyber_panel(self.canvas, loot_box, bg=COLORS["ui_card"], border=COLORS["cyan_dim"], radius=9, corners=False)
        draw_text(self.canvas, f"+{summ.get('total_xp', 0)} XP   •   +{summ.get('total_gold', 0)} GOLD", self.fonts["mono_md"], COLORS["gold"], (loot_box.centerx, loot_box.y + 44), anchor="center", outline=True)
        draw_text(self.canvas, f"-{summ.get('fee', 0)}G Heiler", self.fonts["ui_xs"], COLORS["text_dim"], (loot_box.centerx, loot_box.y + 84), anchor="center")

        cbtn = pygame.Rect(card.centerx - 185, card.bottom - 72, 370, 48)
        draw_neon_button(self.canvas, cbtn, "ZURÜCK ZUR FESTUNG [Enter]", self.fonts["mono_md"], mouse_pos, border=COLORS["cyan_neon"], fill=(16, 40, 52))
        self.register_click(cbtn, self.exit_run_to_hub)

    # ------------------------------------------------------------------------
    # RENDERING: INTERAKTIVES 4-BUS AUDIO- & MUSIK-MISCHPULT ([F2])
    # ------------------------------------------------------------------------

    def _draw_audio_settings_overlay(self, mouse_pos):
        """Zeichnet das 4-Bus-Audio-Mischpult mit Live-Stem-Anzeige, Modus-Wahl & ziehbaren Reglern."""
        dim = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        dim.fill((3, 5, 10, 205))
        self.canvas.blit(dim, (0, 0))

        panel = pygame.Rect(WIDTH // 2 - 330, HEIGHT // 2 - 215, 660, 430)
        draw_cyber_panel(
            self.canvas,
            panel,
            bg=COLORS["ui_panel"],
            border=COLORS["gold"],
            radius=12,
            alpha=250,
            corners=True,
            double_border=True,
            header_h=48,
            header_col=COLORS["gold"],
        )

        draw_text(self.canvas, "AUDIO & MUSIK", self.fonts["mono_lg"], COLORS["gold"], (panel.x + 22, panel.y + 11), outline=True)
        close_btn = pygame.Rect(panel.right - 138, panel.y + 9, 120, 30)
        if draw_neon_button(self.canvas, close_btn, "Fertig [ESC]", self.fonts["mono_xs"], mouse_pos, border=COLORS["cyan_neon"], fill=(16, 40, 52)):
            self.register_hover("aud_close")
        self.register_click(close_btn, lambda: setattr(self, "show_audio_modal", False))

        # 1. Obere Schnell-Schalter: Gesamtton, Musik, Ambience
        ty = panel.y + 60
        bw_t = 196
        gap_t = 14
        tx0 = panel.centerx - (3 * bw_t + 2 * gap_t) // 2

        b_mute = pygame.Rect(tx0, ty, bw_t, 34)
        m_on = not self.sfx.muted
        if draw_neon_button(
            self.canvas,
            b_mute,
            f"GESAMT: {'AN' if m_on else 'STUMM'} [M]",
            self.fonts["mono_xs"],
            mouse_pos,
            border=COLORS["hp_green"] if m_on else COLORS["sword_red"],
            fill=(16, 44, 34) if m_on else (46, 16, 22),
            active=m_on,
        ):
            self.register_hover("aud_t_master")
        self.register_click(b_mute, self.toggle_audio_mute)

        b_mus = pygame.Rect(tx0 + bw_t + gap_t, ty, bw_t, 34)
        mus_on = self.sfx.music_enabled
        if draw_neon_button(
            self.canvas,
            b_mus,
            f"MUSIK: {'AN' if mus_on else 'AUS'}",
            self.fonts["mono_xs"],
            mouse_pos,
            border=COLORS["cyan_neon"] if mus_on else COLORS["cyan_dim"],
            fill=(16, 42, 54) if mus_on else COLORS["ui_void"],
            active=mus_on,
        ):
            self.register_hover("aud_t_music")

        def do_tog_music():
            self.sfx.toggle_music()
            self.sfx.play("ui_click", volume=0.7)

        self.register_click(b_mus, do_tog_music)

        b_amb = pygame.Rect(tx0 + 2 * (bw_t + gap_t), ty, bw_t, 34)
        amb_on = self.sfx.ambience_enabled
        if draw_neon_button(
            self.canvas,
            b_amb,
            f"UMGEBUNG: {'AN' if amb_on else 'AUS'}",
            self.fonts["mono_xs"],
            mouse_pos,
            border=COLORS["water_bright"] if amb_on else COLORS["cyan_dim"],
            fill=(14, 42, 36) if amb_on else COLORS["ui_void"],
            active=amb_on,
        ):
            self.register_hover("aud_t_amb")

        def do_tog_amb():
            self.sfx.toggle_ambience()
            self.sfx.play("ui_click", volume=0.7)

        self.register_click(b_amb, do_tog_amb)

        # 2. Fünf zieh- & scrollbare Bus-Lautstärkeregler
        sliders = [
            ("master", "Gesamt", self.sfx.master_volume, COLORS["gold"]),
            ("music", "Musik", self.sfx.music_volume, COLORS["cyan_neon"]),
            ("ambience", "Umgebung", self.sfx.ambience_volume, COLORS["water_bright"]),
            ("sfx_combat", "Kampf-SFX", self.sfx.sfx_combat_volume, COLORS["sword_red"]),
            ("sfx_ui", "Menü-SFX", self.sfx.sfx_ui_volume, COLORS["magic_magenta"]),
        ]
        sy = panel.y + 106
        for bus_key, title_s, val, col in sliders:
            row_r = pygame.Rect(panel.x + 22, sy, panel.width - 44, 50)
            is_row_hov = row_r.collidepoint(mouse_pos)
            draw_cyber_panel(
                self.canvas,
                row_r,
                bg=COLORS["ui_card_hi"] if is_row_hov else COLORS["ui_card"],
                border=col if (is_row_hov or self.dragging_slider == bus_key) else COLORS["cyan_dim"],
                radius=8,
                corners=False,
            )
            draw_text(self.canvas, title_s, self.fonts["ui_xs"], COLORS["text_main"], (row_r.x + 14, row_r.y + 6), outline=True)
            pct = f"{int(round(val * 100))}%"
            draw_text(self.canvas, pct, self.fonts["mono_sm"], col, (row_r.right - 14, row_r.y + 5), anchor="topright", outline=True)

            minus_r = pygame.Rect(row_r.x + 14, row_r.y + 25, 28, 19)
            plus_r = pygame.Rect(row_r.right - 42, row_r.y + 25, 28, 19)
            bar_r = pygame.Rect(minus_r.right + 10, row_r.y + 27, plus_r.left - (minus_r.right + 20), 15)
            self.audio_slider_rects[bus_key] = bar_r

            draw_neon_button(self.canvas, minus_r, "-", self.fonts["mono_xs"], mouse_pos, border=COLORS["cyan_mid"], fill=COLORS["ui_void"])
            draw_neon_button(self.canvas, plus_r, "+", self.fonts["mono_xs"], mouse_pos, border=COLORS["cyan_mid"], fill=COLORS["ui_void"])

            def mk_step(bk=bus_key, delta=-0.05):
                cur = getattr(self.sfx, f"{bk}_volume")
                self.sfx.set_bus_volume(bk, cur + delta, save=True)
                self.sfx.play("ui_click", volume=0.55)

            self.register_click(minus_r, lambda bk=bus_key: mk_step(bk, -0.05))
            self.register_click(plus_r, lambda bk=bus_key: mk_step(bk, +0.05))

            draw_glow_bar(self.canvas, bar_r, val * 100.0, 100.0, col, border_col=col)
            knob_x = bar_r.x + int(round((bar_r.width - 4) * max(0.0, min(1.0, val)))) + 2
            knob_r = pygame.Rect(knob_x - 5, bar_r.y - 3, 10, bar_r.height + 6)
            pygame.draw.rect(self.canvas, UI_FORGE["edge"], knob_r.inflate(2, 2), border_radius=3)
            pygame.draw.rect(self.canvas, COLORS["text_main"], knob_r, border_radius=3)
            pygame.draw.rect(self.canvas, col, knob_r, width=1, border_radius=3)
            sy += 54

        # 3. Untere Reset-Leiste
        fy = panel.bottom - 44
        reset_b = pygame.Rect(panel.centerx - 106, fy, 212, 32)
        if draw_neon_button(self.canvas, reset_b, "Zurücksetzen", self.fonts["mono_xs"], mouse_pos, border=COLORS["gold_dark"], fill=COLORS["ui_card"]):
            self.register_hover("aud_reset")

        def do_reset_audio():
            self.sfx.muted = False
            self.sfx.music_enabled = True
            self.sfx.ambience_enabled = True
            self.sfx.music_mode = "stems"
            self.sfx.set_bus_volume("master", 0.80, save=False)
            self.sfx.set_bus_volume("music", 0.72, save=False)
            self.sfx.set_bus_volume("ambience", 0.62, save=False)
            self.sfx.set_bus_volume("sfx_combat", 0.88, save=False)
            self.sfx.set_bus_volume("sfx_ui", 0.78, save=True)
            self.sfx.play("altar_upgrade", volume=0.75, randomize=False, duck=0.30)

        self.register_click(reset_b, do_reset_audio)

    # ------------------------------------------------------------------------
    # SPIELSCHLEIFE
    # ------------------------------------------------------------------------

    def run(self):
        while self.running:
            dt = min(0.05, self.clock.tick(FPS) / 1000.0)
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.render()
        pygame.quit()

    async def run_async(self):
        """Asynchrone Spielschleife für WebAssembly (pygbag / Vercel)."""
        while self.running:
            dt = min(0.05, self.clock.tick(FPS) / 1000.0)
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.render()
            await asyncio.sleep(0)
        pygame.quit()


def run_self_test(preview_dir=None):
    """Testet den kompletten Dungeon-Flow: Hub, Etagen-Start, Kampf + Rüstung, Loot-Draft & XP-Training."""
    app = KleinArenaGUI(headless=True)
    app.start_new_game()
    app.player["gold"] = 180
    app.player["xp"] = 110
    buy_item_action(app.player, 5, auto_equip=True)  # Plattenpanzer (+Rüstung!)
    app.update(0.15)
    app.render()
    if preview_dir:
        os.makedirs(preview_dir, exist_ok=True)
        pygame.image.save(app.canvas, os.path.join(preview_dir, "v3_01_hub.png"))

    # Dungeon Etagen-Übersicht
    app.open_station_modal("arena")
    app.update(0.1)
    app.render()
    if preview_dir:
        pygame.image.save(app.canvas, os.path.join(preview_dir, "v3_02_dungeon_launch.png"))

    # XP-Training am Runen-Altar + 500G Stat-Reset testen
    app.open_station_modal("guide", altar_tab="training")
    purchase_xp_upgrade(app.player, "armor_craft")
    assert app.player["upgrades"]["armor_craft"] == 1
    app.player["gold"] = 600
    ok_res, _, refunded = reset_xp_upgrades_action(app.player)
    assert ok_res and refunded == 45 and app.player["gold"] == 100 and app.player["level"] == 1
    purchase_xp_upgrade(app.player, "armor_craft")
    app.update(0.1)
    app.render()
    if preview_dir:
        pygame.image.save(app.canvas, os.path.join(preview_dir, "v3_03_xp_training.png"))

    # Etagen-Run starten (Raum 1: Goblin -> Cooldown 3x->2Z, Hit-Stop 60ms & weiße Schadens-Unterlage testen!)
    app.start_dungeon_run(1)
    app.show_enemy_inspect = True
    app.run_session.enemy["max_hp"] = 180
    app.run_session.enemy["hp"] = 180
    app.run_session.enemy["max_armor"] = 45
    app.run_session.enemy["armor"] = 45
    app._sync_display_bars()

    # 3x Schwert hintereinander -> danach 2 Züge Cooldown auf Schwert + 60 ms Hit-Stop + Aktions-Delay testen!
    for i_mv in range(3):
        app.run_session.next_enemy_move = "magic"
        app.handle_battle_move("sword", force=(i_mv > 0))
        if i_mv == 0:
            # Spam-Klick sofort danach muss durch turn_action_timer blockiert sein
            rnd_spam = app.run_session.round_num
            app.handle_battle_move("shield")
            assert app.run_session.round_num == rnd_spam, "Spam-Klick während Aktions-Delay muss blockiert werden!"
        assert app.hit_stop_timer > 0.0, "Hit-Stop muss bei starkem Treffer aktiv sein!"
        app.update(0.06)  # Hit-Stop läuft ab
        app.update(0.05)  # Hauptleiste fährt herunter, weiße Schadens-Unterlage bleibt sichtbar

    assert app.run_session.get_move_cooldown("sword") == 2, "Schwert muss nach 3x Nutzung 2 Züge gesperrt sein!"
    assert app.run_session.get_enemy_move_cooldown("magic") == 2, "Gegner-Magie muss nach 3x Nutzung 2 Züge gesperrt sein!"
    round_before_locked = app.run_session.round_num
    app.handle_battle_move("sword", force=True)
    assert app.run_session.round_num == round_before_locked, "Gesperrter Zug darf keine Runde verbrauchen!"
    assert app.bar_trail["e_hp"] > app.disp_enemy_hp or app.bar_trail["e_ar"] > app.disp_enemy_armor, "Weiße Schadens-Unterlage muss sichtbar sein!"

    app.run_session.telegraph = app.run_session.enemy["telegraphs"]["sword"]
    app.render()
    if preview_dir:
        pygame.image.save(app.canvas, os.path.join(preview_dir, "v3_04_battle_armor.png"))

    # 2 andere Züge -> Schwert zählt 2 -> 1 -> 0 herunter und wird wieder frei!
    app.run_session.next_enemy_move = "sword"
    app.handle_battle_move("shield", force=True)
    assert app.run_session.get_move_cooldown("sword") == 1
    app.run_session.next_enemy_move = "sword"
    app.handle_battle_move("shield", force=True)
    assert app.run_session.get_move_cooldown("sword") == 0
    assert app.run_session.get_repeat_count("shield") == 2

    # Raum 1 beenden -> 3-Karten-Loot-Draft testen!
    app.run_session.enemy["armor"] = 0
    app.run_session.enemy["hp"] = 1
    app.run_session.next_enemy_move = "magic"
    app.handle_battle_move("sword", force=True)
    assert app.run_session.phase == "loot", f"Expected loot phase, got {app.run_session.phase}"
    for _ in range(14):
        app.update(0.05)
    app.render()
    if preview_dir:
        pygame.image.save(app.canvas, os.path.join(preview_dir, "v3_05_loot_draft.png"))

    # Karte 1 wählen -> Intermission -> weiter zu Raum 2 (Steingolem!)
    app.handle_loot_pick(0)
    assert app.run_session.phase == "intermission"
    app.update(0.05)
    app.render()
    if preview_dir:
        pygame.image.save(app.canvas, os.path.join(preview_dir, "v3_06_intermission.png"))

    app.handle_advance_room()
    assert app.run_session.room_index == 1 and app.run_session.enemy["id"] == "stone_golem"
    assert app.run_session.get_move_cooldown("sword") == 0 and app.run_session.get_repeat_count("shield") == 0
    pygame.quit()
    print("Dungeon v3 GUI Self-Test erfolgreich (Cooldown 3x->2Z, Hit-Stop 60ms, Balken-Rücklauf & SFX-Fallback)!")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        out_dir = sys.argv[sys.argv.index("--self-test") + 1] if len(sys.argv) > sys.argv.index("--self-test") + 1 else None
        run_self_test(out_dir)
    else:
        KleinArenaGUI().run()
