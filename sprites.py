"""Asset-Loader für RF_Catacombs-Tilesets (16x16 -> 3x) & Charakter-/UI-Sprites.

Umgebungen (Böden, Wände, Bögen, Treppen, Fackeln, Kerzen, Fallen, Fässer/Kisten,
Altäre, Amphoren, Gitter) werden AUSSCHLIESSLICH aus den echten Pixel-Art-Tilesets
in assets/RF_Catacombs_v1.0/ (bzw. assets/catacombs/) im nativen 16x16-Raster
geschnitten und per Nearest-Neighbor (3x) ohne Weichzeichnung skaliert.
"""

import os
import random
import pygame

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ============================================================================
# FARBPALETTE FÜR UI, LICHTQUELLEN & CHARAKTER-SPRITES
# ============================================================================

COLORS = {
    "abyss": (6, 7, 11),
    "outline": (10, 9, 14),
    "ui_void": (7, 10, 15),
    "ui_panel": (11, 15, 22),
    "ui_card": (15, 20, 29),
    "ui_card_hi": (22, 30, 44),
    "ui_checker_a": (20, 25, 34),
    "ui_checker_b": (26, 33, 45),
    "cyan_neon": (56, 234, 240),
    "cyan_mid": (28, 156, 172),
    "cyan_dim": (20, 74, 88),
    "cyan_glow": (148, 252, 255),
    "water_bright": (42, 222, 142),
    "sword_red": (240, 74, 82),
    "shield_blue": (62, 174, 248),
    "magic_magenta": (222, 74, 214),
    "hp_green": (40, 224, 132),
    "gold": (255, 202, 58),
    "gold_dark": (194, 132, 24),
    "coral": (246, 94, 68),
    "text_main": (244, 247, 252),
    "text_dim": (146, 162, 184),
}

# ============================================================================
# EXAKTE 16x16 KOORDINATEN-KARTE DER CATACOMBS-TILESETS
# Format: (col, row, width_tiles, height_tiles)
# ============================================================================

TILE_SIZE = 16
HUB_SCALE = 3  # 16px * 3 = 48px pro Kachel (exakte Ganzzahl-Skalierung!)

MAINLEV_TILES = {
    # Steinböden (Schiefer-Violett, Türkis-Katakombe, Moos-Stein)
    "floor_slate_a": (46, 17, 2, 2),
    "floor_slate_b": (49, 17, 2, 2),
    "floor_slate_c": (46, 20, 2, 2),
    "floor_slate_d": (49, 20, 2, 2),
    "floor_slate_cracked": (46, 26, 4, 4),
    "floor_teal_a": (52, 17, 2, 2),
    "floor_teal_b": (55, 17, 2, 2),
    "floor_teal_c": (52, 20, 2, 2),
    "floor_teal_patch": (52, 26, 4, 4),
    "floor_moss_a": (58, 17, 2, 2),
    "floor_moss_b": (61, 17, 2, 2),
    "floor_moss_patch": (58, 26, 4, 4),
    # 3D-Mauern mit oberem Sims, Ziegelreihen & Bodenkante
    "wall_clean_a": (4, 7, 5, 5),
    "wall_clean_b": (11, 7, 5, 5),
    "wall_web_a": (4, 12, 5, 5),
    "wall_web_b": (11, 12, 5, 5),
    "wall_moss_a": (4, 21, 5, 5),
    "wall_moss_b": (11, 21, 5, 5),
    "wall_pillar": (9, 7, 2, 5),
    "wall_pillar_r": (16, 7, 2, 5),
    "wall_side_l": (3, 7, 1, 5),
    "wall_side_r": (16, 7, 1, 5),
    "wall_trim_h": (32, 8, 3, 1),
    "wall_lintel_h": (20, 6, 3, 1),
    # Bögen, Treppen-Tor, Gitter & Zentrales Portal-Ringfundament
    "gate_stairs": (55, 0, 4, 7),
    "gate_arch": (40, 0, 5, 6),
    "door_alcove_l": (45, 3, 3, 4),
    "door_alcove_r": (50, 3, 3, 4),
    "iron_fence_arch": (32, 2, 4, 5),
    "iron_grate_big": (31, 12, 5, 6),
    "iron_grate_sm": (32, 18, 1, 2),
    "iron_grate_moss": (34, 21, 1, 2),
    "portal_ring": (39, 24, 4, 4),
}

DECOR_TILES = {
    # Säulen & Ketten-Schalen
    "pillar_ring": (0, 1, 1, 3),
    "pillar_brazier": (1, 1, 1, 3),
    "pillar_ornate": (3, 1, 1, 3),
    "pillar_plain": (4, 1, 1, 3),
    "chain_firebowl": (5, 1, 1, 2),
    "chain_cyanbowl": (6, 1, 1, 2),
    "chain_double": (7, 1, 1, 2),
    "chain_single": (9, 1, 1, 2),
    # Altäre, Steintische & Brückenplatte
    "rune_table": (0, 6, 3, 2),
    "stone_bridge_slab": (0, 12, 3, 2),
    "rune_altar_vert": (5, 4, 2, 3),
    "broken_sarc": (0, 4, 3, 2),
    # Holzkisten / Marktstand-Bestand
    "crate_pair_a": (8, 4, 2, 2),
    "crate_pair_b": (10, 4, 2, 2),
    "crate_pair_c": (12, 4, 2, 2),
    "crate_debris": (8, 6, 2, 1),
    # Keramik-Amphoren (Wein/Taverne & Türkis-Alchemie)
    "amphora_red_lg": (9, 8, 1, 1),
    "amphora_red_md": (10, 8, 1, 1),
    "amphora_red_sm": (11, 8, 1, 1),
    "amphora_red_xs": (12, 8, 1, 1),
    "amphora_teal_lg": (9, 11, 1, 1),
    "amphora_teal_md": (10, 11, 1, 1),
    "amphora_teal_sm": (11, 11, 1, 1),
    "amphora_teal_xs": (12, 11, 1, 1),
}


def resolve_catacombs_dir():
    """Findet das Catacombs-Asset-Verzeichnis (assets/catacombs oder assets/RF_Catacombs_v1.0)."""
    candidates = (
        os.path.join(BASE_DIR, "assets", "catacombs"),
        os.path.join(BASE_DIR, "assets", "RF_Catacombs_v1.0"),
    )
    for path in candidates:
        if os.path.isfile(os.path.join(path, "mainlevbuild.png")):
            return path
    raise FileNotFoundError(
        "Catacombs-Tilesets nicht gefunden! Erwartet mainlevbuild.png in "
        "assets/catacombs/ oder assets/RF_Catacombs_v1.0/."
    )


class CatacombsAtlas:
    """Schneidet alle 16x16-Tiles und lädt alle animierten Katakomben-Sprites (Torch/Candle/Spike)."""

    def __init__(self):
        self.asset_dir = resolve_catacombs_dir()
        self.main_sheet = pygame.image.load(os.path.join(self.asset_dir, "mainlevbuild.png")).convert_alpha()
        self.decor_sheet = pygame.image.load(os.path.join(self.asset_dir, "decorative.png")).convert_alpha()

        self.main = {k: self._cut(self.main_sheet, *spec) for k, spec in MAINLEV_TILES.items()}
        self.decor = {k: self._cut(self.decor_sheet, *spec) for k, spec in DECOR_TILES.items()}

        # Einzelne 16x16 Boden-Kacheln aus den 2x2- & 4x4-Flächen extrahieren
        self.slate_tiles = self._extract_16x16_pool(
            self.main_sheet,
            [(46, 17, 2, 2), (49, 17, 2, 2), (46, 20, 2, 2), (49, 20, 2, 2), (46, 26, 4, 4)],
        )
        self.teal_tiles = self._extract_16x16_pool(
            self.main_sheet,
            [(52, 17, 2, 2), (55, 17, 2, 2), (52, 20, 2, 2), (52, 26, 4, 4)],
        )
        self.moss_tiles = self._extract_16x16_pool(
            self.main_sheet,
            [(58, 17, 2, 2), (61, 17, 2, 2), (58, 26, 4, 4)],
        )

        # Animierte Einzel-Sprites (nativ + 3x Nearest-Neighbor gecacht)
        self.torch_frames = self._load_anim_seq("torch_{}.png", range(1, 5), scale=HUB_SCALE)
        self.candle_a_frames = self._load_anim_seq("candleA_{:02d}.png", range(1, 5), scale=HUB_SCALE)
        self.candle_b_frames = self._load_anim_seq("candleB_{:02d}.png", range(1, 5), scale=HUB_SCALE)
        raw_spikes = self._load_anim_seq("spike_{}.png", range(0, 5), scale=HUB_SCALE)
        # Ping-Pong-Zyklus für Fallen: eingefahren -> ausfahrend -> Pause -> einfahrend
        self.spike_frames = [
            raw_spikes[0], raw_spikes[0], raw_spikes[0], raw_spikes[0],
            raw_spikes[1], raw_spikes[2], raw_spikes[3], raw_spikes[4],
            raw_spikes[4], raw_spikes[3], raw_spikes[2], raw_spikes[1],
        ]

    @staticmethod
    def _cut(sheet, col, row, tw, th):
        rect = pygame.Rect(col * TILE_SIZE, row * TILE_SIZE, tw * TILE_SIZE, th * TILE_SIZE)
        return sheet.subsurface(rect).copy()

    def _extract_16x16_pool(self, sheet, regions):
        pool = []
        for c0, r0, tw, th in regions:
            for r in range(r0, r0 + th):
                for c in range(c0, c0 + tw):
                    pool.append(self._cut(sheet, c, r, 1, 1))
        return pool

    def _load_anim_seq(self, pattern, indices, scale=HUB_SCALE):
        frames = []
        for idx in indices:
            img = pygame.image.load(os.path.join(self.asset_dir, pattern.format(idx))).convert_alpha()
            if scale != 1:
                img = pygame.transform.scale(img, (img.get_width() * scale, img.get_height() * scale))
            frames.append(img)
        return frames

    def get_decor_scaled(self, key, scale=HUB_SCALE):
        surf = self.decor[key]
        if scale == 1:
            return surf
        return pygame.transform.scale(surf, (surf.get_width() * scale, surf.get_height() * scale))


def _blit_tile_wall_strip(nat, tile_surf, tx0, ty0, width_tiles, height_tiles):
    """Kachelt eine echte Wand-Slice exakt im 16x16-Raster auf die native Map-Surface."""
    sw = tile_surf.get_width() // TILE_SIZE
    sh = tile_surf.get_height() // TILE_SIZE
    for dy in range(height_tiles):
        for dx in range(width_tiles):
            sx = (dx % sw) * TILE_SIZE
            sy = (dy % sh) * TILE_SIZE
            nat.blit(tile_surf, ((tx0 + dx) * TILE_SIZE, (ty0 + dy) * TILE_SIZE), (sx, sy, TILE_SIZE, TILE_SIZE))


def build_catacombs_hub_scene(atlas, width=1120, height=640):
    """Baut die komplette Hub-Szene (Dungeon-Festung) im 16x16-Raster aus echten Tiles (3x).

    Komposition orientiert sich an ref_hub.png:
    - Tiefschwarzer Abgrund rund um die organische Katakomben-Insel
    - Nord-Eingang (DUNGEON): Treppenportal mit flankierenden Ketten-Schalen, Gitterbögen & Fallen
    - Zentralhalle: geschnittenes Katakomben-Steinpflaster + zentrales Portal-Ringfundament
    - West-Flügel: RUNEN-ALTAR (Nordwest) & AUSRÜSTUNG (Rünentisch + Alchemie-Amphoren)
    - Ost-Flügel: BASAR (Holzkisten-Stand + Amphoren) neben dem moosig-türkisen Kanal + Steinbrücke
    - Süd-Nische: TAVERNE (Gewölbe-Nische + Feuer-Schale + Weinkrüge)

    Gibt (background_surface, hub_props_meta) zurück.
    """
    cols, rows = 23, 13  # 23*48 = 1104px, 13*48 = 624px (perfekt zentriert in 1120x640!)
    ox = (width - cols * TILE_SIZE * HUB_SCALE) // 2   # 8 px
    oy = (height - rows * TILE_SIZE * HUB_SCALE) // 2  # 8 px

    nat = pygame.Surface((cols * TILE_SIZE, rows * TILE_SIZE), pygame.SRCALPHA)
    nat.fill(COLORS["abyss"])

    rng = random.Random(4242)

    # 1. BEGEHBARE BÖDEN (100% echte 16x16 Tiles aus mainlevbuild.png!)
    # Zentrale Haupthalle: cols 6..16, rows 3..10
    for r in range(3, 11):
        for c in range(6, 17):
            # Um das zentrale Portal (cols 9..13, rows 5..8) sanfter Türkis-Stein-Akzent
            if 9 <= c <= 13 and 5 <= r <= 8 and rng.random() < 0.45:
                tile = rng.choice(atlas.teal_tiles)
            else:
                tile = rng.choice(atlas.slate_tiles)
            nat.blit(tile, (c * TILE_SIZE, r * TILE_SIZE))

    # West-Flügel (Altar & Ausrüstung): cols 2..6, rows 4..9
    for r in range(4, 10):
        for c in range(2, 7):
            tile = rng.choice(atlas.teal_tiles if r <= 5 else atlas.slate_tiles)
            nat.blit(tile, (c * TILE_SIZE, r * TILE_SIZE))

    # Ost-Flügel (Basar vor dem Kanal): cols 16..18, rows 4..10
    for r in range(4, 11):
        for c in range(16, 19):
            tile = rng.choice(atlas.slate_tiles if c < 18 else atlas.teal_tiles)
            nat.blit(tile, (c * TILE_SIZE, r * TILE_SIZE))

    # Östlicher Katakomben-Graben / Smaragd-Kanal (cols 19..20, rows 4..10) aus echten dunklen/moosigen Tiles + Gittern
    for r in range(4, 11):
        for c in range(19, 21):
            nat.blit(rng.choice(atlas.moss_tiles), (c * TILE_SIZE, r * TILE_SIZE))
            # Leicht eingetiefter dunkler Kanal-Tint über die echten Kanal-Tiles
            tint = pygame.Surface((TILE_SIZE, TILE_SIZE), pygame.SRCALPHA)
            tint.fill((0, 72, 54, 115))
            nat.blit(tint, (c * TILE_SIZE, r * TILE_SIZE))

    # Kanal-Uferkante & Einlaufgitter oben (real tiles)
    nat.blit(atlas.main["iron_grate_moss"], (19 * TILE_SIZE, 3 * TILE_SIZE))
    nat.blit(atlas.main["iron_grate_moss"], (20 * TILE_SIZE, 3 * TILE_SIZE))
    # Steinbrücke über den östlichen Kanal bei Row 6..7 (echte Steintafel aus decorative.png!)
    nat.blit(atlas.decor["stone_bridge_slab"], (18 * TILE_SIZE + 8, 6 * TILE_SIZE))

    # 2. MASSIVE 3D-KATAKOMBEN-MAUERN (echte Wand-Segmente aus mainlevbuild.png!)
    # Nord-Mauer der Haupthalle (rows 0..2, cols 6..16)
    _blit_tile_wall_strip(nat, atlas.main["wall_clean_a"], 6, 0, 4, 3)
    _blit_tile_wall_strip(nat, atlas.main["wall_clean_b"], 13, 0, 4, 3)
    # Vergitterte Katakomben-Fenster in den Nordtürmen
    nat.blit(atlas.main["iron_grate_sm"], (7 * TILE_SIZE, 1 * TILE_SIZE))
    nat.blit(atlas.main["iron_grate_sm"], (15 * TILE_SIZE, 1 * TILE_SIZE))

    # Nord-Mauer des West-Flügels (cols 2..6, rows 2..3)
    _blit_tile_wall_strip(nat, atlas.main["wall_web_a"], 2, 2, 4, 2)
    # Nord-Mauer des Ost-Flügels (cols 17..20, rows 2..3)
    _blit_tile_wall_strip(nat, atlas.main["wall_moss_a"], 17, 2, 4, 2)

    # Seitenwände (links bei col 1, rechts bei col 21) aus echten vertikalen Wand-Slices
    for r in range(2, 10):
        nat.blit(atlas.main["wall_side_l"], (1 * TILE_SIZE, r * TILE_SIZE), (0, (r % 4) * TILE_SIZE, TILE_SIZE, TILE_SIZE))
    for r in range(2, 11):
        nat.blit(atlas.main["wall_side_r"], (21 * TILE_SIZE, r * TILE_SIZE), (0, (r % 4) * TILE_SIZE, TILE_SIZE, TILE_SIZE))

    # Untere Mauerkanten / Brüstungen (real wall_trim_h & wall_clean)
    _blit_tile_wall_strip(nat, atlas.main["wall_trim_h"], 2, 10, 4, 1)
    _blit_tile_wall_strip(nat, atlas.main["wall_clean_a"], 6, 11, 11, 2)
    _blit_tile_wall_strip(nat, atlas.main["wall_trim_h"], 17, 11, 4, 1)

    # Dekorative Innen-Stützpfeiler zwischen Flügeln (aus mainlevbuild & decorative)
    nat.blit(atlas.decor["pillar_ornate"], (6 * TILE_SIZE, 8 * TILE_SIZE))
    nat.blit(atlas.decor["pillar_ornate"], (16 * TILE_SIZE, 8 * TILE_SIZE))

    # 3. GROSSES DUNGEON-TREPPENPORTAL IM NORDEN (cols 10..13, rows 0..3)
    # Schneidet den unteren 4x4-Torbogen mit echten absteigenden Steinstufen sauber in die Nordwand!
    gate_crop = atlas.main["gate_stairs"].subsurface(pygame.Rect(0, 32, 64, 80))
    nat.blit(gate_crop, (9 * TILE_SIZE + 8, 0))
    # Flankierende Ketten-Schalen mit leuchtendem Cyan-Wasser (decorative.png: (6, 1))
    nat.blit(atlas.decor["chain_cyanbowl"], (8 * TILE_SIZE + 6, 2 * TILE_SIZE - 4))
    nat.blit(atlas.decor["chain_cyanbowl"], (14 * TILE_SIZE - 6, 2 * TILE_SIZE - 4))

    # 4. ZENTRALES PORTAL-RINGFUNDAMENT (cols 9..13, rows 5..8 — echtes Tile aus mainlevbuild.png!)
    nat.blit(atlas.main["portal_ring"], (9 * TILE_SIZE + 8, 5 * TILE_SIZE + 4))

    # 5. INTERAKTIVE STATIONEN — 100% AUS ECHTEN DEKOR-TILES (decorative.png)!
    # A) RUNEN-ALTAR (Nordwest-Flügel bei cols 3..5, rows 3..5)
    nat.blit(atlas.decor["rune_altar_vert"], (3 * TILE_SIZE + 8, 3 * TILE_SIZE + 6))
    nat.blit(atlas.decor["amphora_teal_lg"], (2 * TILE_SIZE + 6, 4 * TILE_SIZE + 12))
    nat.blit(atlas.decor["amphora_teal_sm"], (5 * TILE_SIZE + 6, 4 * TILE_SIZE + 14))
    nat.blit(atlas.decor["chain_double"], (5 * TILE_SIZE + 4, 2 * TILE_SIZE + 4))

    # B) AUSRÜSTUNG / ALCHEMIE-TISCH (West-Flügel bei cols 3..5, rows 7..8)
    nat.blit(atlas.decor["rune_table"], (3 * TILE_SIZE, 7 * TILE_SIZE))
    nat.blit(atlas.decor["amphora_teal_md"], (3 * TILE_SIZE + 4, 6 * TILE_SIZE + 10))
    nat.blit(atlas.decor["amphora_red_sm"], (5 * TILE_SIZE - 4, 6 * TILE_SIZE + 10))
    nat.blit(atlas.decor["amphora_teal_xs"], (2 * TILE_SIZE + 6, 8 * TILE_SIZE + 4))

    # C) BASAR / HÄNDLER-KISTENSTAND (Ost-Flügel bei cols 16..18, rows 4..6)
    nat.blit(atlas.decor["crate_pair_a"], (16 * TILE_SIZE + 4, 4 * TILE_SIZE + 8))
    nat.blit(atlas.decor["crate_pair_c"], (17 * TILE_SIZE + 10, 4 * TILE_SIZE + 14))
    nat.blit(atlas.decor["amphora_red_lg"], (16 * TILE_SIZE + 2, 6 * TILE_SIZE + 2))
    nat.blit(atlas.decor["amphora_teal_md"], (17 * TILE_SIZE + 12, 6 * TILE_SIZE + 4))
    nat.blit(atlas.decor["crate_debris"], (16 * TILE_SIZE + 10, 8 * TILE_SIZE + 12))

    # D) TAVERNE / FEUER-NISCHE (Süd-Flügel bei cols 10..12, rows 9..10)
    nat.blit(atlas.decor["pillar_brazier"], (11 * TILE_SIZE, 8 * TILE_SIZE + 10))
    nat.blit(atlas.decor["chain_firebowl"], (11 * TILE_SIZE, 9 * TILE_SIZE + 2))
    nat.blit(atlas.decor["amphora_red_lg"], (9 * TILE_SIZE + 8, 9 * TILE_SIZE + 12))
    nat.blit(atlas.decor["amphora_red_md"], (12 * TILE_SIZE + 8, 9 * TILE_SIZE + 12))
    nat.blit(atlas.decor["crate_pair_b"], (13 * TILE_SIZE + 4, 9 * TILE_SIZE + 4))

    # Sanfte atmosphärische Aufhellung der dunklen Katakomben-Steine (behält echte Pixel-Textur!)
    lift = pygame.Surface(nat.get_size(), pygame.SRCALPHA)
    lift.fill((22, 20, 30, 0))
    nat.blit(lift, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    # 3x Nearest-Neighbor-Skalierung (KEINE Weichzeichnung!)
    scaled = pygame.transform.scale(nat, (nat.get_width() * HUB_SCALE, nat.get_height() * HUB_SCALE))
    out = pygame.Surface((width, height))
    out.fill(COLORS["abyss"])
    out.blit(scaled, (ox, oy))

    def to_screen(tile_x, tile_y):
        return (
            ox + int(round(tile_x * TILE_SIZE * HUB_SCALE)),
            oy + int(round(tile_y * TILE_SIZE * HUB_SCALE)),
        )

    # Metadaten für animierte Sprites (Fackeln, Kerzen, Fallen) & Lichtquellen in exakt 3x-Koordinaten
    hub_meta = {
        "origin": (ox, oy),
        "torches": [
            to_screen(6.5, 2.3),
            to_screen(16.5, 2.3),
            to_screen(2.8, 3.3),
            to_screen(17.8, 3.3),
            to_screen(8.5, 10.7),
            to_screen(14.5, 10.7),
        ],
        "candles_a": [
            to_screen(3.1, 4.9),
            to_screen(5.6, 4.9),
            to_screen(4.4, 7.1),
        ],
        "candles_b": [
            to_screen(10.3, 10.2),
            to_screen(12.6, 10.2),
            to_screen(16.9, 5.2),
        ],
        "spikes": [],
        "cyan_lights": [
            (to_screen(11.5, 7.2), 118, 52),   # Zentrales Portal-Ringfundament
            (to_screen(8.8, 2.7), 62, 48),     # Linke Cyan-Schale am Tor
            (to_screen(14.1, 2.7), 62, 48),    # Rechte Cyan-Schale am Tor
            (to_screen(4.4, 4.8), 78, 50),     # Runen-Altar
            (to_screen(4.5, 7.7), 64, 38),     # Ausrüstungs-Tisch
        ],
        "emerald_lights": [
            (to_screen(20.0, 5.2), 68, 40),    # Smaragd-Kanal Nord
            (to_screen(20.0, 9.2), 68, 40),    # Smaragd-Kanal Süd
        ],
        "warm_hearth": (to_screen(11.5, 10.2), 108, 68),
        "station_centers": {
            "arena": to_screen(11.5, 2.8),
            "shop": to_screen(17.6, 5.6),
            "inventory": to_screen(4.5, 7.8),
            "tavern": to_screen(11.5, 10.1),
            "guide": to_screen(4.5, 4.7),
        },
        "station_interact": {
            "arena": to_screen(11.5, 4.7),
            "shop": to_screen(16.1, 6.2),
            "inventory": to_screen(6.4, 7.9),
            "tavern": to_screen(11.5, 8.9),
            "guide": to_screen(5.9, 5.4),
        },
        "portal_center": to_screen(11.5, 7.2),
        "walk_zones": [
            # Haupthalle
            pygame.Rect(*to_screen(6.4, 3.6), int(10.2 * 48), int(6.6 * 48)),
            # West-Flügel
            pygame.Rect(*to_screen(2.4, 4.6), int(4.6 * 48), int(5.0 * 48)),
            # Ost-Flügel vor Kanal
            pygame.Rect(*to_screen(15.6, 4.6), int(3.0 * 48), int(5.4 * 48)),
            # Steinbrücke
            pygame.Rect(*to_screen(18.2, 6.4), int(2.6 * 48), int(1.3 * 48)),
        ],
    }
    return out, hub_meta


def build_catacombs_battle_stage(atlas, width=1120, height=640):
    """Baut die Dungeon-Bosskammer ebenfalls aus echten 16x16 Catacombs-Tiles (3x)."""
    cols, rows = 23, 9  # Obere 9 Reihen = 432px für die 3D-Kammer, darunter Schwarz für Kartenhand
    ox = (width - cols * TILE_SIZE * HUB_SCALE) // 2
    oy = 8

    nat = pygame.Surface((cols * TILE_SIZE, rows * TILE_SIZE), pygame.SRCALPHA)
    nat.fill(COLORS["abyss"])
    rng = random.Random(9001)

    # Boden der Kampfarena (cols 1..21, rows 4..8)
    for r in range(4, 9):
        for c in range(1, 22):
            tile = rng.choice(atlas.teal_tiles if (9 <= c <= 13 and 5 <= r <= 7) else atlas.slate_tiles)
            nat.blit(tile, (c * TILE_SIZE, r * TILE_SIZE))

    # Rückwand der Bosskammer (rows 1..3)
    _blit_tile_wall_strip(nat, atlas.main["wall_clean_a"], 1, 1, 5, 3)
    _blit_tile_wall_strip(nat, atlas.main["wall_web_b"], 6, 1, 5, 3)
    _blit_tile_wall_strip(nat, atlas.main["wall_web_a"], 12, 1, 5, 3)
    _blit_tile_wall_strip(nat, atlas.main["wall_clean_b"], 17, 1, 5, 3)

    # Drei vergitterte Kerkerbögen & zentraler Arena-Torbogen
    nat.blit(atlas.main["iron_fence_arch"].subsurface((0, 16, 64, 64)), (3 * TILE_SIZE, 1 * TILE_SIZE))
    nat.blit(atlas.main["gate_arch"].subsurface((0, 32, 80, 64)), (9 * TILE_SIZE, 1 * TILE_SIZE))
    nat.blit(atlas.main["iron_fence_arch"].subsurface((0, 16, 64, 64)), (16 * TILE_SIZE, 1 * TILE_SIZE))

    # Seitenwände + zentrales Portal-Ringfundament auf dem Kampfboden
    for r in range(1, 9):
        nat.blit(atlas.main["wall_side_l"], (0, r * TILE_SIZE), (0, (r % 4) * TILE_SIZE, TILE_SIZE, TILE_SIZE))
        nat.blit(atlas.main["wall_side_r"], (22 * TILE_SIZE, r * TILE_SIZE), (0, (r % 4) * TILE_SIZE, TILE_SIZE, TILE_SIZE))

    nat.blit(atlas.main["portal_ring"], (9 * TILE_SIZE + 8, 5 * TILE_SIZE))
    nat.blit(atlas.decor["chain_cyanbowl"], (8 * TILE_SIZE, 2 * TILE_SIZE))
    nat.blit(atlas.decor["chain_cyanbowl"], (14 * TILE_SIZE, 2 * TILE_SIZE))

    lift = pygame.Surface(nat.get_size(), pygame.SRCALPHA)
    lift.fill((20, 18, 28, 0))
    nat.blit(lift, (0, 0), special_flags=pygame.BLEND_RGB_ADD)

    scaled = pygame.transform.scale(nat, (nat.get_width() * HUB_SCALE, nat.get_height() * HUB_SCALE))
    out = pygame.Surface((width, height))
    out.fill(COLORS["abyss"])
    out.blit(scaled, (ox, oy))
    return out


# ============================================================================
# HELPER FÜR CHARAKTER-, GEGNER-, LOGO- & UI-ICON-SPRITES
# ============================================================================

def add_pixel_outline(surf, color=(10, 9, 14), diag=False):
    """Fügt eine scharfe 1px-Kontur um alle sichtbaren Pixel einer Surface hinzu."""
    w, h = surf.get_size()
    out = pygame.Surface((w + 2, h + 2), pygame.SRCALPHA)
    alpha_map = [[surf.get_at((x, y)).a > 0 for x in range(w)] for y in range(h)]
    offsets = ((-1, 0), (1, 0), (0, -1), (0, 1))
    if diag:
        offsets += ((-1, -1), (1, -1), (-1, 1), (1, 1))

    for y in range(h):
        for x in range(w):
            if alpha_map[y][x]:
                for dx, dy in offsets:
                    out.set_at((x + 1 + dx, y + 1 + dy), color)

    out.blit(surf, (1, 1))
    return out


def overlay_grid(surf, grid, palette, offset=(0, 0)):
    ox, oy = offset
    w, h = surf.get_size()
    for y, row in enumerate(grid):
        py = oy + y
        if py < 0 or py >= h:
            continue
        for x, ch in enumerate(row):
            px = ox + x
            if 0 <= px < w and ch in palette and palette[ch] is not None:
                surf.set_at((px, py), palette[ch])


def grid_to_surface(grid, palette, scale=3, outline=True, diag_outline=False):
    h = len(grid)
    w = max((len(r) for r in grid), default=1)
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    overlay_grid(surf, grid, palette, (0, 0))
    if outline:
        surf = add_pixel_outline(surf, COLORS["outline"], diag=diag_outline)
    if scale != 1:
        surf = pygame.transform.scale(surf, (surf.get_width() * scale, surf.get_height() * scale))
    return surf


def fit_icon_box(surf, max_size):
    w, h = surf.get_size()
    if w <= max_size and h <= max_size:
        return surf
    ratio = min(max_size / w, max_size / h)
    return pygame.transform.scale(surf, (max(8, int(round(w * ratio))), max(8, int(round(h * ratio)))))


# ============================================================================
# KLEIN ARENA-STIL PIXEL-STICKER-LOGO
# ============================================================================

PIXEL_GLYPHS = {
    "A": [".XXXX.", "XX..XX", "XX..XX", "XXXXXX", "XX..XX", "XX..XX", "XX..XX"],
    "E": ["XXXXXX", "XX....", "XX....", "XXXXX.", "XX....", "XX....", "XXXXXX"],
    "I": ["XXXX", ".XX.", ".XX.", ".XX.", ".XX.", ".XX.", "XXXX"],
    "K": ["XX..XX", "XX.XX.", "XXXX..", "XXX...", "XXXX..", "XX.XX.", "XX..XX"],
    "L": ["XX....", "XX....", "XX....", "XX....", "XX....", "XX....", "XXXXXX"],
    "N": ["XX..XX", "XXX.XX", "XXXXXX", "XX.XXX", "XX..XX", "XX..XX", "XX..XX"],
    "R": ["XXXXX.", "XX..XX", "XX..XX", "XXXXX.", "XX.XX.", "XX..XX", "XX..XX"],
    " ": ["...", "...", "...", "...", "...", "...", "..."],
}


def build_arena_logo(text="KLEIN ARENA", scale=4, white_sticker=True):
    grad_rows = [
        (255, 246, 98),
        (255, 224, 58),
        (255, 186, 36),
        (255, 146, 26),
        (246, 98, 38),
        (232, 48, 86),
        (192, 22, 92),
        (134, 14, 68),
    ]
    glyphs = [PIXEL_GLYPHS.get(ch, PIXEL_GLYPHS[" "]) for ch in text.upper()]
    total_w = sum(len(g[0]) + 1 for g in glyphs) - 1
    base = pygame.Surface((max(1, total_w), 8), pygame.SRCALPHA)
    cx = 0
    for g in glyphs:
        gw = len(g[0])
        for y, row in enumerate(g):
            for x, ch in enumerate(row):
                if ch == "X":
                    base.set_at((cx + x, y), grad_rows[y])
                    if y == 6 or g[y + 1][x] != "X":
                        base.set_at((cx + x, y + 1), grad_rows[7])
        cx += gw + 1
    outlined = add_pixel_outline(base, (12, 8, 18), diag=True)
    if white_sticker:
        outlined = add_pixel_outline(outlined, (248, 250, 255), diag=True)
        outlined = add_pixel_outline(outlined, (12, 8, 18), diag=False)
    return pygame.transform.scale(outlined, (outlined.get_width() * scale, outlined.get_height() * scale))


# ============================================================================
# MODULARER HELD (GEMINI RGBA-SHEETS + WAFFEN / SCHILD / RELIKTE) & GEGNER
# ============================================================================

HERO_SHEET_FILES = {
    "default": "hero_default.png",
    "tank_plate": "hero_tank_plate.png",
    "mage_robe": "hero_mage_robe.png",
    "berserk_pelt": "hero_berserk_pelt.png",
}

HERO_POSE_CELLS = {
    "idle_0": (0, 0),
    "idle_1": (1, 0),
    "idle_2": (2, 0),
    "idle_3": (3, 0),
    "walk_0": (0, 1),
    "walk_1": (1, 1),
    "walk_2": (2, 1),
    "walk_3": (3, 1),
    "dash": (0, 2),
    "attack": (1, 2),
    "guard": (2, 2),
    "hurt": (3, 2),
}

# Pixelgenaue Ankerpunkte im 52x52-Raster (right_hand, shield_hand, chest, shoulder_orb, thrust, body_dy)
HERO_POSE_ANCHORS = {
    "idle_0": {"hand": (38, 31), "shield": (23, 32), "chest": (28, 32), "orb": (10, 14), "thrust": False, "dy": 0},
    "idle_1": {"hand": (38, 32), "shield": (23, 33), "chest": (28, 33), "orb": (10, 13), "thrust": False, "dy": 1},
    "idle_2": {"hand": (38, 32), "shield": (23, 33), "chest": (28, 33), "orb": (10, 13), "thrust": False, "dy": 1},
    "idle_3": {"hand": (38, 31), "shield": (23, 32), "chest": (28, 32), "orb": (10, 14), "thrust": False, "dy": 0},
    "walk_0": {"hand": (35, 34), "shield": (22, 33), "chest": (27, 32), "orb": (10, 14), "thrust": False, "dy": 0},
    "walk_1": {"hand": (37, 32), "shield": (19, 32), "chest": (27, 32), "orb": (10, 13), "thrust": False, "dy": 0},
    "walk_2": {"hand": (34, 34), "shield": (22, 31), "chest": (27, 32), "orb": (10, 14), "thrust": False, "dy": 0},
    "walk_3": {"hand": (36, 34), "shield": (22, 32), "chest": (27, 32), "orb": (10, 15), "thrust": False, "dy": 0},
    "dash": {"hand": (39, 30), "shield": (24, 30), "chest": (29, 31), "orb": (9, 13), "thrust": True, "dy": 0},
    "attack": {"hand": (44, 29), "shield": (22, 31), "chest": (28, 31), "orb": (10, 13), "thrust": True, "dy": 0},
    "guard": {"hand": (38, 30), "shield": (31, 30), "chest": (28, 31), "orb": (10, 13), "thrust": False, "dy": 0},
    "hurt": {"hand": (38, 30), "shield": (18, 33), "chest": (26, 32), "orb": (9, 15), "thrust": False, "dy": 0},
}

WEAPON_PALETTE = {
    "k": (10, 9, 14),
    "s": (82, 92, 114),
    "S": (154, 168, 194),
    "L": (222, 232, 248),
    "W": (248, 252, 255),
    "g": (176, 118, 22),
    "G": (252, 202, 58),
    "y": (255, 240, 142),
    "b": (88, 48, 26),
    "B": (146, 84, 42),
    "r": (146, 26, 36),
    "R": (232, 56, 58),
    "f": (255, 146, 68),
    "m": (72, 34, 128),
    "M": (152, 68, 226),
    "P": (228, 108, 248),
    "c": (46, 214, 226),
    "C": (176, 252, 255),
}


def _build_native_weapon_surface(grid, palette, grip_pos):
    """Baut eine echte 1:1-Pixel-Art-Waffe mit 1px Kontur ohne Verzerrung."""
    h = len(grid)
    w = max((len(r) for r in grid), default=1)
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    overlay_grid(surf, grid, palette, (0, 0))
    outlined = add_pixel_outline(surf, COLORS["outline"], diag=False)
    return outlined, (grip_pos[0] + 1, grip_pos[1] + 1)


def build_equipment_overlays():
    """Erstellt detailreiche 1:1-Pixel-Waffen im 52x52-Maßstab (Stehend & Vorstoß), Turmschild & Relikte."""
    sword_idle = [
        "......W.",
        ".....LWL",
        ".....SWL",
        "....LWL.",
        "....SWs.",
        "...LWL..",
        "...SWs..",
        "..LWL...",
        "..SWs...",
        ".LWL....",
        ".SWs....",
        "gGGg....",
        ".gGyy...",
        "..Bb....",
        ".Bb.....",
        "gG......",
    ]
    sword_thrust = [
        "...g...............",
        "..GGSSSSSSSSSSSSWL.",
        "bBGGLLLLLLLLLLLLWWL",
        "...g...............",
    ]

    berserk_idle = [
        ".......fW",
        "......fRW",
        ".....rRWL",
        "....fRRWs",
        "....rRWL.",
        "...fRRWs.",
        "...rRWL..",
        "..fRRWs..",
        "..rRRWs..",
        ".fRRRWs..",
        ".rRRrs...",
        ".GGGGg...",
        "gGrrG....",
        ".rBB.....",
        "rBB......",
        "gG.......",
    ]
    berserk_thrust = [
        "...g.................",
        "..GGrrrrrrrrrrrrrfWL.",
        "bBGGRRRRRRRRRRRRffWWL",
        "...G.fRfRfRfRfRff....",
    ]

    mace_idle = [
        ".....yW..",
        "....LWWL.",
        "..g.LWWL.",
        ".gWLSSSWg",
        "..SLsLsS.",
        ".gWLSSSWg",
        "..SLsLsS.",
        "...gGGg..",
        "...SBs...",
        "..SBs....",
        "..Bs.....",
        ".Bs......",
        "gG.......",
    ]
    mace_thrust = [
        "............LsL..",
        "....g......LWWWL.",
        "gBBBGSSSSSSWWWWWy",
        "....g......LWWWL.",
        "............LsL..",
    ]

    staff_idle = [
        ".....cC..",
        "....cWWc.",
        "..G.CPPC.",
        ".gG.CMMCg",
        "..Gg.PPg.",
        "...gGGGg.",
        "...mMMm..",
        "...BmmB..",
        "..mBmmB..",
        "..BmmB...",
        "..BmmB...",
        ".gGGGg...",
        ".BmmB....",
        ".BmmB....",
        "mBmmB....",
        "gGGg.....",
    ]
    staff_thrust = [
        "..............gCc..",
        ".............gCPPC.",
        "gBmBBmBBmBBgGCWWWCc",
        ".............gCPPC.",
        "..............gCc..",
    ]

    halberd_idle = [
        "......L..",
        ".....LWL.",
        "...g.SWL.",
        "..gGLSWLP",
        ".gWLLSWMP",
        ".SWLLgGMP",
        "..sGLgMP.",
        "....gGGg.",
        "...kSk...",
        "...kSk...",
        "..kSk....",
        "..kSk....",
        ".kSk.....",
        ".kSk.....",
        ".gGg.....",
    ]
    halberd_thrust = [
        "..............gLL...",
        ".............gSWWWL.",
        "gSkSSkSSkSSkGGSWWWWL",
        "..............PPcMP.",
        "...............PPc..",
    ]

    shield_grid = [
        "..gGGGGGGg..",
        ".gGLLLLLLGg.",
        "gGLSSSSSSLGg",
        "gGLSLCCLSGLg",
        "gGLSCWWCSGLg",
        "gGLSLCCLSGLg",
        "gGLSSSSSSLGg",
        ".gGLssssLGg.",
        ".gGLssssLGg.",
        "..gGLssLGg..",
        "...gGGGGg...",
        "....gGGg....",
    ]
    boss_shield_grid = [
        "....gGGg....",
        "..gGGMMGGg..",
        ".gGskCCksGg.",
        "gGskMCWMksGg",
        "gGsMCCCCMsGg",
        "gGskMCWMksGg",
        "gGskkMMkksGg",
        ".gGskkkksGg.",
        ".gGskkkksGg.",
        "..gGskksGg..",
        "...gGGGGg...",
        "....gGGg....",
    ]

    # --- ETAGE 2..4 NEUE WAFFEN ---
    twins_idle = [
        ".....PP",
        "....PLP",
        "...PWL.",
        "..SWs..",
        ".SWs...",
        "gGG....",
        "kB.....",
    ]
    twins_thrust = [
        "..g...........",
        "kBGSSSSSSSPWWP",
        "..g.....PPPP..",
    ]

    axe_idle = [
        "....fWf..",
        "...rRWL..",
        "..rRRWLs.",
        ".fRRRRWg.",
        ".rRRRBs..",
        "..rRrB...",
        "....gB...",
        "...gB....",
        "..gB.....",
        "..B......",
        ".r.......",
    ]
    axe_thrust = [
        "...........fRf.",
        "..........rRWWL",
        "rBGGGGGBBBBBWWL",
        "..........rRWWL",
        "...........fRf.",
    ]

    lance_idle = [
        ".......W.",
        "......LWL",
        ".....SWL.",
        "....SWs..",
        "...SWs...",
        "..SWs....",
        ".SWs.....",
        "gCGg.....",
        "gGGg.....",
        ".BB......",
        "BB.......",
        "g........",
    ]
    lance_thrust = [
        "....g..................",
        "..gCGSSSSSSSSSSSSSWWWWL",
        "gBBGGCCCCCCCCCCCCCCWWL.",
        "....g..................",
    ]

    scepter_idle = [
        ".....MP..",
        "....mWWP.",
        "..g.MPPm.",
        ".gG..gGg.",
        "..g..mB..",
        "....gB...",
        "...mB....",
        "...B.....",
        "..mB.....",
        "..g......",
    ]
    scepter_thrust = [
        "...........gPM.",
        "..........gPWWP",
        "gBmBmBBmgGGmPMc",
        "..........gPWWP",
        "...........gPM.",
    ]

    valtor_sword_idle = [
        "........C.",
        ".......CWL",
        "......CML.",
        ".....CML..",
        "....CML...",
        "...CML....",
        "..CML.....",
        ".CML......",
        "gGGg......",
        ".gGyy.....",
        "..mB......",
        ".gB.......",
    ]
    valtor_sword_thrust = [
        "...g...................",
        "..GGkkkkkkkkkkkCCCCCCWL",
        "gBGGMMMMMMMMMMMWWWWWWWL",
        "...g...................",
    ]

    aegis_mace_idle = [
        ".....CW..",
        "....gWWg.",
        "..g.gCCg.",
        ".gCLGGGGg",
        "..CLsCCs.",
        ".gCLGGGGg",
        "...gGGGg.",
        "...kGk...",
        "..kGk....",
        "..Gk.....",
        ".gG......",
    ]
    aegis_mace_thrust = [
        "............gCg..",
        "....g......gCWWg.",
        "gGGkGGGGGGGCCCCCC",
        "....g......gCWWg.",
        "............gCg..",
    ]

    grimoire_idle = [
        "..gGGGGGG.",
        ".gGMMMMMGg",
        "gGMMPCCPMg",
        "gGMGCWWCMg",
        "gGMMPCCPMg",
        "gGMMkPPkMg",
        "gGMMPCCPMg",
        "gGMMMMMMMg",
        ".gGGGGGGg.",
    ]
    grimoire_thrust = [
        "...gGGGGg.c.",
        "..gMPCCPMgWC",
        "..gMCWWCMgCC",
        "..gMPCCPMgWC",
        "...gGGGGg.c.",
    ]

    chrono_idle = [
        ".......C..",
        "......CWL.",
        "...g..SWL.",
        "..gGCSSWLP",
        ".gWCCSWWMP",
        ".CWLggGGP.",
        "..sGCgMP..",
        "....gGGg..",
        "...gGk....",
        "..gGk.....",
        "..Gk......",
        ".Gk.......",
        ".gG.......",
    ]
    chrono_thrust = [
        "..............gCC...",
        ".............gCWWWL.",
        "gGkGGkGGkGGkGGSWWWWL",
        "..............PPcMP.",
        "...............PPc..",
    ]

    overlays = {}
    w_specs = {
        "default": ((sword_idle, (1, 14)), (sword_thrust, (1, 2))),
        "berserk_blade": ((berserk_idle, (1, 14)), (berserk_thrust, (1, 2))),
        "tank_mace": ((mace_idle, (1, 11)), (mace_thrust, (2, 2))),
        "mage_staff": ((staff_idle, (2, 11)), (staff_thrust, (5, 2))),
        "eclipse_halberd": ((halberd_idle, (2, 11)), (halberd_thrust, (5, 2))),
        "shadow_twins": ((twins_idle, (1, 6)), (twins_thrust, (1, 1))),
        "crimson_axe": ((axe_idle, (1, 9)), (axe_thrust, (2, 2))),
        "bastion_lance": ((lance_idle, (1, 10)), (lance_thrust, (2, 2))),
        "void_scepter": ((scepter_idle, (2, 8)), (scepter_thrust, (5, 2))),
        "valtor_greatsword": ((valtor_sword_idle, (1, 10)), (valtor_sword_thrust, (1, 2))),
        "valtor_aegis": ((aegis_mace_idle, (1, 9)), (aegis_mace_thrust, (2, 2))),
        "abyss_grimoire": ((grimoire_idle, (1, 4)), (grimoire_thrust, (1, 2))),
        "chrono_halberd": ((chrono_idle, (1, 11)), (chrono_thrust, (4, 2))),
    }
    for wid, ((g_i, gp_i), (g_t, gp_t)) in w_specs.items():
        overlays[f"weapon:{wid}:idle"] = _build_native_weapon_surface(g_i, WEAPON_PALETTE, gp_i)
        overlays[f"weapon:{wid}:thrust"] = _build_native_weapon_surface(g_t, WEAPON_PALETTE, gp_t)

    sh_surf, _ = _build_native_weapon_surface(shield_grid, WEAPON_PALETTE, (6, 6))
    overlays["shield:tank_kite"] = (sh_surf, (sh_surf.get_width() // 2, sh_surf.get_height() // 2))
    bsh_surf, _ = _build_native_weapon_surface(boss_shield_grid, WEAPON_PALETTE, (6, 6))
    overlays["shield:boss_aegis"] = (bsh_surf, (bsh_surf.get_width() // 2, bsh_surf.get_height() // 2))

    eye_grid = [
        ".mMMm.",
        "mPWWPm",
        "PCkkCP",
        "mPWWPm",
        ".mMMm.",
    ]
    rs, _ = _build_native_weapon_surface(eye_grid, WEAPON_PALETTE, (3, 2))
    overlays["relic:mage_eye"] = (rs, (rs.get_width() // 2, rs.get_height() // 2))

    return overlays


ARMOR_VISUAL_MAP = {
    "default": "default",
    "berserk_pelt": "berserk_pelt",
    "crimson_warplate": "berserk_pelt",
    "tank_plate": "tank_plate",
    "dusk_plate": "tank_plate",
    "mage_robe": "mage_robe",
    "astral_shroud": "mage_robe",
}


class HeroSheetAtlas:
    """Lädt die 4 vorbereiteten 52x52-Pixel-Sheets & 1:1-Waffen (exakt 2x Hub / 3x Kampf)."""

    def __init__(self):
        self.hero_dir = os.path.join(BASE_DIR, "assets", "Hero")
        self.sheets = {}
        for armor_key, filename in HERO_SHEET_FILES.items():
            path = os.path.join(self.hero_dir, filename)
            if os.path.isfile(path):
                img = pygame.image.load(path).convert_alpha()
                cw = img.get_width() // 4
                ch = img.get_height() // 3
                cells = {}
                for pose_name, (col, row) in HERO_POSE_CELLS.items():
                    cells[pose_name] = img.subsurface(pygame.Rect(col * cw, row * ch, cw, ch)).copy()
                self.sheets[armor_key] = cells
        self.overlays = build_equipment_overlays()

    def has_sheets(self):
        return "default" in self.sheets

    def compose(self, equipment, scale=2, frame=0, pose="idle", flip_x=False, bust=False):
        raw_armor = equipment["armor"]["id"] if (equipment and equipment.get("armor")) else "default"
        armor_id = ARMOR_VISUAL_MAP.get(raw_armor, "default")
        if armor_id not in self.sheets:
            armor_id = "default"
        weapon_id = equipment["weapon"]["id"] if (equipment and equipment.get("weapon")) else "default"
        relic_id = equipment["relic"]["id"] if (equipment and equipment.get("relic")) else None

        if pose in ("idle", "walk"):
            pose_key = f"{pose}_{frame % 4}"
        elif pose in HERO_POSE_CELLS:
            pose_key = pose
        else:
            pose_key = "idle_0"

        anchors = HERO_POSE_ANCHORS[pose_key]
        body_surf = self.sheets[armor_id][pose_key]

        # 72x62 nativer Pixel-Canvas (Held 52x52 sitzt bei Offset (9, 7), Füße bei y = 57)
        ox, oy = 9, 7
        canvas = pygame.Surface((72, 62), pygame.SRCALPHA)
        body_dy = anchors.get("dy", 0)

        if relic_id in ("mage_eye", "dungeon_core"):
            eye_surf, eye_c = self.overlays["relic:mage_eye"]
            bob = (-1 if (frame % 4) in (1, 2) else 1)
            canvas.blit(eye_surf, (ox + anchors["orb"][0] - eye_c[0], oy + anchors["orb"][1] - eye_c[1] + bob))

        # 1) Held selbst
        canvas.blit(body_surf, (ox, oy + body_dy))

        # Tier-3-Rüstungen bekommen markante Akzente auf Brust/Schultern
        if raw_armor == "dusk_plate":
            cx, cy = ox + anchors["chest"][0], oy + anchors["chest"][1] + body_dy
            pygame.draw.rect(canvas, (10, 9, 14), (cx - 2, cy - 2, 4, 4))
            pygame.draw.rect(canvas, (232, 46, 56), (cx - 1, cy - 1, 2, 2))
        elif raw_armor == "astral_shroud":
            cx, cy = ox + anchors["chest"][0], oy + anchors["chest"][1] + body_dy
            pygame.draw.rect(canvas, (56, 234, 240), (cx - 1, cy - 1, 2, 2))
        elif raw_armor == "crimson_warplate":
            cx, cy = ox + anchors["chest"][0], oy + anchors["chest"][1] + body_dy
            pygame.draw.rect(canvas, (252, 202, 58), (cx - 2, cy - 1, 4, 2))

        # 2) Brust-Relikte
        if relic_id == "berserk_amulet":
            cx, cy = ox + anchors["chest"][0], oy + anchors["chest"][1] + body_dy
            pygame.draw.rect(canvas, (10, 9, 14), (cx - 2, cy - 2, 4, 4))
            pygame.draw.rect(canvas, (220, 42, 52), (cx - 1, cy - 1, 2, 2))
            canvas.set_at((cx - 1, cy - 1), (255, 160, 120))
        elif relic_id in ("tank_heart", "dungeon_core"):
            cx, cy = ox + anchors["chest"][0], oy + anchors["chest"][1] + body_dy
            pygame.draw.rect(canvas, (10, 9, 14), (cx - 2, cy - 2, 4, 4))
            pygame.draw.rect(canvas, (56, 234, 240), (cx - 1, cy - 1, 2, 2))
            canvas.set_at((cx - 1, cy - 1), (200, 255, 255))

        # 3) Waffe exakt im 52x52-Pixelraster
        w_base = weapon_id if f"weapon:{weapon_id}:idle" in self.overlays else "default"
        w_mode = "thrust" if anchors.get("thrust") else "idle"
        w_surf, w_grip = self.overlays[f"weapon:{w_base}:{w_mode}"]
        hx = ox + anchors["hand"][0] - w_grip[0]
        hy = oy + anchors["hand"][1] - w_grip[1] + body_dy
        canvas.blit(w_surf, (hx, hy))

        # Handknöchel-Pixel über dem Griff
        palm_col = (146, 156, 178) if armor_id == "tank_plate" else ((110, 66, 46) if armor_id == "mage_robe" else (126, 86, 60))
        pygame.draw.rect(canvas, palm_col, (ox + anchors["hand"][0] - 1, oy + anchors["hand"][1] - 1 + body_dy, 2, 2))

        # 4) Schild (bei Tank-Waffen) oder Zweitdolch (bei Zwillingsdolchen) in der nahen Hand
        if weapon_id in ("tank_mace", "bastion_lance", "valtor_aegis"):
            sh_key = "shield:boss_aegis" if weapon_id == "valtor_aegis" else "shield:tank_kite"
            sh_surf, sh_c = self.overlays[sh_key]
            sx = ox + anchors["shield"][0] - sh_c[0]
            sy = oy + anchors["shield"][1] - sh_c[1] + body_dy
            canvas.blit(sh_surf, (sx, sy))
        elif weapon_id == "shadow_twins":
            off_surf, off_grip = self.overlays["weapon:shadow_twins:idle"]
            canvas.blit(off_surf, (ox + anchors["shield"][0] - off_grip[0], oy + anchors["shield"][1] - off_grip[1] + body_dy))

        if bust:
            out = canvas.subsurface(pygame.Rect(ox + 2, oy + 4, 48, 42)).copy()
        else:
            out = canvas

        if flip_x:
            out = pygame.transform.flip(out, True, False)

        isc = max(1, int(round(float(scale))))
        if isc != 1:
            out = pygame.transform.scale(out, (out.get_width() * isc, out.get_height() * isc))
        return out


# Fallback-Pixelmatrizen (nur falls assets/Hero/*.png fehlen)
HERO_PALETTE = {
    "W": (248, 250, 255), "V": (224, 228, 240), "S": (182, 188, 208), "D": (128, 134, 158),
    "E": (16, 14, 22), "o": (255, 168, 64), "r": (176, 36, 44), "R": (236, 66, 68),
    "f": (255, 132, 98), "b": (106, 56, 32), "B": (158, 88, 48), "h": (242, 232, 202),
    "H": (196, 182, 148), "t": (88, 98, 118), "T": (146, 158, 182), "L": (208, 218, 236),
    "g": (252, 202, 58), "G": (184, 128, 24), "m": (72, 38, 132), "M": (126, 68, 214),
    "P": (214, 96, 236), "c": (56, 234, 240), "C": (184, 252, 255), "k": (42, 38, 56),
    "K": (176, 186, 206), "s": (118, 126, 146),
}

BASE_HERO_IDLE = [
    "........................", "........WWWWWW..........", "......WWWWWWWWWW........",
    ".....WWWWWWWWWWVV.......", ".....WWWWWVVVVVVV.......", ".....VVWEVVVVWEVV.......",
    ".....VVWEVVVVWEVV.......", ".....VVVVVVVVVVSS.......", "......SSVVVVVVSS........",
    ".......DDDDDDDD.........", ".....VVWWWWWWWWVV.......", "....VW.WWVVVVWW.WV......",
    "....SS.VVVVVVSS.SS......", "....DD.SSSSSSSS.DD......", ".......DDDDDDDD.........",
    ".......VVV..VVV.........", ".......SSS..SSS.........", "......DDDD..DDDD........",
]

BASE_HERO_STEP = [
    "........................", "........WWWWWW..........", "......WWWWWWWWWW........",
    ".....WWWWWWWWWWVV.......", ".....WWWWWVVVVVVV.......", ".....VVWEVVVVWEVV.......",
    ".....VVWEVVVVWEVV.......", ".....VVVVVVVVVVSS.......", "......SSVVVVVVSS........",
    ".......DDDDDDDD.........", ".....VVWWWWWWWWVV.......", "....SS.WWVVVVWW.WV......",
    ".......VVVVVVSS.SS......", ".......SSSSSSSS.........", "......VVV....SSS........",
    "......DDD....DDD........", "........................", "........................",
]


def build_hero_surface(equipment, scale=4, frame=0, flip_x=False):
    base_grid = BASE_HERO_STEP if (frame % 2 == 1) else BASE_HERO_IDLE
    canvas = pygame.Surface((24, 20), pygame.SRCALPHA)
    overlay_grid(canvas, base_grid, HERO_PALETTE, (0, 2))

    armor_id = equipment["armor"]["id"] if (equipment and equipment.get("armor")) else None
    weapon_id = equipment["weapon"]["id"] if (equipment and equipment.get("weapon")) else None
    relic_id = equipment["relic"]["id"] if (equipment and equipment.get("relic")) else None

    if armor_id == "berserk_pelt":
        pelt = [
            "...hh............hh.....", "....hH..........Hh......", ".....H..........H.......",
            "........................", "........................", "........................",
            "........................", "........................", "........................",
            ".....BBrRRRRRRrBB.......", "....BBbBRRffRRBbBB......", "....bb.bRRRRRRb.bb......",
            ".......bBrrrrBb.........", ".......bb....bb.........",
        ]
        overlay_grid(canvas, pelt, HERO_PALETTE, (0, 2))
    elif armor_id == "tank_plate":
        plate = [
            "........LLLLLL..........", "......LLTTTTTTLL........", ".....TTTggggggTTT.......",
            ".....TTEoEEEEoETT.......", ".....TTTEEEEEETTT.......", ".....TTTTTTTTTTtt.......",
            "......tttttttttt........", ".......GGGGGGGG.........", "....TTTtTLggLTtTTT......",
            "....tt.tTggggTt.tt......", "....tt.tTTTTTTt.tt......", ".......tttttttt.........",
            ".......TTT..TTT.........", ".......ttt..ttt.........",
        ]
        overlay_grid(canvas, plate, HERO_PALETTE, (0, 3))
    elif armor_id == "mage_robe":
        robe = [
            "........MMMMMM..........", "......MMMMMMMMMM........", ".....MMMmmmmmmMMM.......",
            ".....MMmEEVVEEmmM.......", ".....MMmEcVVcEmmM.......", ".....MMmmmmmmmmMM.......",
            ".......gggggggg.........", ".....MMMPPPPPPMMM.......", "....MM.MMmggmMM.MM......",
            "....mm.mmMggMmm.mm......", ".......mmmmmmmm.........", "......mmmg..gmmm........",
            "......mmmm..mmmm........",
        ]
        overlay_grid(canvas, robe, HERO_PALETTE, (0, 3))

    if relic_id == "berserk_amulet":
        overlay_grid(canvas, [".Rf.", "rRRr", ".rr."], HERO_PALETTE, (9, 12))
    elif relic_id == "tank_heart":
        overlay_grid(canvas, [".Cc.", "cCCc", ".cc."], HERO_PALETTE, (9, 12))
    elif relic_id == "mage_eye":
        overlay_grid(canvas, [".cP.", "cPCc", "PMPc", ".mP."], HERO_PALETTE, (1, 2 if frame % 2 == 0 else 1))

    if weapon_id == "berserk_blade":
        overlay_grid(canvas, ["..f.", ".fR.", "rRf.", ".fR.", "rRf.", ".RR.", "gggg", ".bb."], HERO_PALETTE, (19, 6))
    elif weapon_id == "tank_mace":
        overlay_grid(canvas, [".LLL", "LTgL", "TTTT", ".tt.", "..b.", "..b."], HERO_PALETTE, (19, 7))
        overlay_grid(canvas, ["ggggg", "gLLLg", "gLcLg", "gTTTg", ".ggg."], HERO_PALETTE, (1, 10))
    elif weapon_id == "mage_staff":
        overlay_grid(canvas, [".cC.", "cPMc", "CPMc", ".gG.", "..b.", "..b.", "..b.", "..b.", "..b."], HERO_PALETTE, (19, 5))
    elif weapon_id == "eclipse_halberd":
        overlay_grid(canvas, [".gLL", "gLPL", "gLLL", ".gMg", "..k.", "..k.", "..k.", "..k.", "..k."], HERO_PALETTE, (19, 4))
    else:
        overlay_grid(canvas, ["..L.", ".KL.", ".KL.", ".Ks.", "gggg", "..b."], HERO_PALETTE, (19, 8))

    outlined = add_pixel_outline(canvas, COLORS["outline"])
    if flip_x:
        outlined = pygame.transform.flip(outlined, True, False)
    if scale != 1:
        outlined = pygame.transform.scale(outlined, (outlined.get_width() * scale, outlined.get_height() * scale))
    return outlined


ENEMY_PALETTE = {
    "g": (56, 134, 62), "G": (96, 186, 84), "e": (146, 228, 114), "r": (176, 38, 46),
    "R": (236, 68, 68), "f": (255, 146, 94), "s": (84, 82, 100), "S": (132, 130, 152),
    "L": (196, 200, 220), "w": (246, 248, 255), "b": (104, 58, 32), "B": (158, 94, 48),
    "y": (252, 202, 58), "Y": (184, 126, 24), "p": (64, 34, 116), "P": (136, 68, 218),
    "m": (224, 78, 214), "c": (56, 234, 240), "C": (184, 252, 255), "k": (30, 26, 42),
    "K": (58, 52, 78), "E": (14, 11, 20),
}

ENEMY_GRIDS = {
    "goblin_rogue": [
        ".....rRRRRRRr...........", "....RRRRffRRRR..........", "....rrrrrrrrrrR.........",
        ".gGGeGGGGGGGGeeGg.......", "gGGeGGEGGGGGEGGeGg......", "..GGGeGGGGGGGeGG........",
        "...GGGwGwwGwGGG.........", "....gggggggggg..........", "...bBBBBBBBBBBb....w....",
        "..GgbBByyyyBBbgG..Lw....", "..ssbBBBBBBBBbgg.LL.....", ".sSSsgggggggg....yy.....",
        ".sSSs.gg..gg.....b......", "..ss..gg..gg............", ".....bbb..bbb...........",
    ],
    "stone_golem": [
        "......LLLLLLLL..........", "....LLSSSSSSSSLL........", "...LSSSrrffrrSSSL.......",
        "...SSSSSrRRrSSSSS.......", "...SSSEESSSSEESSS.......", "...sssssSSSSsssss.......",
        ".LLSSSSSrrrrSSSSSLL.....", "LSSSSSssRffRssSSSSSL....", "SSSSss.sRRRRs.ssSSSS....",
        "SSSss..ssssss..ssSSS....", "sss....SSSSSS....sss....", ".......ssssss...........",
        ".....SSSS..SSSS.........", "....sssss..sssss........", "....EEEEE..EEEEE........",
    ],
    "dark_acolyte": [
        ".......pppppp...........", ".....ppPPPPPPpp.........", "....ppPEEEEEEPpp...m....",
        "....pPEmCwwCmEPp..mCm...", "....pPEEEEEEEEPp...m....", ".....pppppppppp.........",
        "...PPmPPppppPPmPP.......", "..PP.pppyyyyppp.PP......", "..m..ppPpyyPpPp..m......",
        ".....pppppppppp.........", "....ppPppppppPpp........", "...pppPppppppPppp.......",
        "...ppp..pppp..ppp.......", "...kkk........kkk.......",
    ],
    "shadow_hunter": [
        ".......kkkkkk...........", ".....kKKKKKKKKk.........", "....KKKRRRRRRKKK........",
        "....KKERRKKRREKK........", "..w.KKKKKKKKKKKK.w......", ".mL..rrrrrrrrrr..Lm.....",
        ".mL.KKkKKKKKKkKK.Lm.....", "..L.kk.kKmmKk.kk.L......", ".......kKPPKk...........",
        ".......kkkkkk...........", "......KKK..KKK..........", ".....kkk....kkk.........",
        "....EEE......EEE........",
    ],
    "dusk_paladin": [
        ".......yyyyyy...........", ".....yyLLLLLLyy....w....", "....yLLSSSSSSLLy..LL....",
        "....yLSEESSEESLy..LL....", "....yLSSSSSSSSLy..LL....", "...yyyyyyyyyyyyyy.LL....",
        "..yyLLySSrrSSyLLy.yy....", "..yLLyySrffrSySS..b.....", "..ySSyySSrrSSySS........",
        "..yyyyySSSSSS...........", "...YY..ss..ss...........", "......SSS..SSS..........",
        ".....ssss..ssss.........", ".....YYYY..YYYY.........",
    ],
    "arena_champion": [
        "...y...yyyyyy...y.......", "...yy.yCCCCCCy.yy...w...", "....yyyccCCccyyy...LLw..",
        ".....yKKKKKKKKy...LLL...", "....KKKRRffRRKKK..LLL...", "...rRKKKyyyyKKKRr.yLy...",
        "..rRRKKyyRRyyKKRRr.y....", "..RR.KKKyffyyKK.cccY....", "..rr.KKKKKKKKKK.cCmcy...",
        "..r..yyyyyyyyyy.cCPcy...", ".....KKKK..KKKK..ccc....", "....kkkk....kkkk........",
        "...yyyy......yyyy.......",
    ],
}


ENEMY_POSE_CELLS = {
    "idle": (0, 0),
    "attack": (1, 0),
    "guard": (0, 1),
    "hurt": (1, 1),
}


ENEMY_VARIANT_MAP = {
    # Etage 1 (Originale)
    "goblin_rogue": ("goblin_rogue", None),
    "stone_golem": ("stone_golem", None),
    "dark_acolyte": ("dark_acolyte", None),
    "shadow_hunter": ("shadow_hunter", None),
    "dusk_paladin": ("dusk_paladin", None),
    "arena_champion": ("arena_champion", None),
    # Etage 2: Glut- & Blutgewölbe
    "bone_raider": ("goblin_rogue", "bone_crimson"),
    "magma_golem": ("stone_golem", "magma"),
    "blood_acolyte": ("dark_acolyte", "blood_cult"),
    "ember_assassin": ("shadow_hunter", "ember"),
    "crimson_templar": ("dusk_paladin", "crimson_gold"),
    "boss_varek": ("arena_champion", "varek_flame"),
    # Etage 3: Tiefen der Astral-Leere
    "spore_imp": ("goblin_rogue", "spore_teal"),
    "crystal_golem": ("stone_golem", "crystal_ice"),
    "astral_warlock": ("dark_acolyte", "astral_cyan"),
    "phantom_duelist": ("shadow_hunter", "phantom_spectral"),
    "void_paladin": ("dusk_paladin", "void_violet"),
    "boss_malakor": ("arena_champion", "malakor_void"),
    # Etage 4+: Zitadelle der Ewigkeit
    "aether_stalker": ("goblin_rogue", "aether_silver"),
    "rune_titan": ("stone_golem", "rune_gold"),
    "chrono_prophet": ("dark_acolyte", "chrono_gold"),
    "eclipse_reaper": ("shadow_hunter", "eclipse_gold"),
    "radiant_warden": ("dusk_paladin", "radiant_platinum"),
    "boss_kael": ("arena_champion", "kael_mythic"),
}


def _recolor_enemy_surface(surf, theme):
    """Erzeugt eine sauber abgestimmte Etagen-Farbvariante ohne Verlust von Konturen (#0A090E)."""
    out = surf.copy()
    w, h = out.get_size()
    for y in range(h):
        for x in range(w):
            c = out.get_at((x, y))
            if c.a == 0:
                continue
            r, g, b = c.r, c.g, c.b
            if max(r, g, b) < 34:
                continue  # Konturen und Schatten unverändert lassen
            lum = (r * 30 + g * 59 + b * 11) / 100.0
            sat = max(r, g, b) - min(r, g, b)

            if theme == "bone_crimson":
                if g > r + 15 and g > b + 15:  # grüne Goblin-Haut -> blasse Knochenfarbe
                    nr, ng, nb = int(min(255, lum * 1.32 + 24)), int(min(255, lum * 1.24 + 18)), int(min(255, lum * 1.05 + 10))
                else:
                    nr, ng, nb = min(255, int(r * 1.15)), int(g * 0.85), int(b * 0.78)
            elif theme == "magma":
                if r > 155 and sat > 75:  # rote Runen -> grelles Gelb-Orange
                    nr, ng, nb = 255, min(255, int(g + 120)), 48
                elif g > r + 8 and g > b + 8:  # Moos -> glühende Lava
                    nr, ng, nb = 252, min(255, int(g * 1.2 + 30)), 36
                else:  # Granit -> dunkler vulkanischer Basalt mit warmem Schimmer
                    nr, ng, nb = max(18, int(r * 0.78 + 14)), max(16, int(g * 0.62)), max(16, int(b * 0.56))
            elif theme == "blood_cult":
                if b > g + 30 and r > 80:  # lila Robe/Orb -> tiefes Blutrot
                    nr, ng, nb = min(255, int(r * 1.38 + 24)), max(18, int(g * 0.72)), max(22, int(b * 0.36))
                elif b > r + 20 and g > 140:  # cyan Augen -> bernstein-orange Augen
                    nr, ng, nb = 255, 178, 52
                else:
                    nr, ng, nb = r, g, b
            elif theme == "ember":
                if b > r + 10 and sat > 45:  # violette Klingen -> glühendes Ember-Gold
                    nr, ng, nb = 255, min(255, int(g * 1.15 + 65)), 56
                elif sat < 35:  # graue Rüstung -> dunkelbronze
                    nr, ng, nb = min(255, int(r * 1.12)), int(g * 0.92), int(b * 0.78)
                else:
                    nr, ng, nb = min(255, int(r * 1.15)), min(255, int(g * 1.05)), int(b * 0.72)
            elif theme == "crimson_gold":
                if sat < 30 and lum > 65:  # grauer Stahl -> dunkles Rot-Bronze
                    nr, ng, nb = min(255, int(r * 1.05 + 14)), int(g * 0.78), int(b * 0.72)
                else:
                    nr, ng, nb = min(255, int(r * 1.12)), int(g * 0.94), int(b * 0.80)
            elif theme == "varek_flame":
                if b > r + 15 and g > 130:  # blaue Krone/Klinge -> feurige Flammenkrone
                    nr, ng, nb = 255, min(255, int(g * 0.88 + 20)), 52
                elif b > r and sat > 50:  # violette Runen -> blutrot-gold
                    nr, ng, nb = 255, 92, 48
                else:
                    nr, ng, nb = min(255, int(r * 1.18 + 8)), int(g * 0.86), int(b * 0.74)
            elif theme == "spore_teal":
                if g > r + 10:  # grün -> leuchtendes Gift-Türkis
                    nr, ng, nb = int(r * 0.68), min(255, int(g * 1.08)), min(255, int(b * 1.4 + 55))
                elif r > g + 35:  # rote Kapuze -> violetter Pilzhut
                    nr, ng, nb = int(r * 0.78), int(g * 0.82), min(255, int(b * 1.6 + 68))
                else:
                    nr, ng, nb = r, g, min(255, int(b * 1.18))
            elif theme == "crystal_ice":
                if r > 155 and sat > 75:  # roter Kern -> eiskaltes Weiß-Cyan
                    nr, ng, nb = 170, 248, 255
                elif g > r + 8 and g > b + 8:  # Moos -> frostige Kristalle
                    nr, ng, nb = 68, 224, 248
                else:  # Stein -> kühles Saphir-Grau
                    nr, ng, nb = int(r * 0.82), int(g * 0.96), min(255, int(b * 1.24 + 16))
            elif theme == "astral_cyan":
                if r > 130 and b > 130 and sat > 45:  # magenta/gold -> helles Cyan-Weiß
                    nr, ng, nb = int(r * 0.65), min(255, int(g * 1.35 + 65)), 255
                else:
                    nr, ng, nb = int(r * 0.80), int(g * 0.98), min(255, int(b * 1.22 + 12))
            elif theme == "phantom_spectral":
                if r > 135 and g < 90 and b < 90:  # roter Schal -> spektrales Cyan
                    nr, ng, nb = 68, 232, 248
                else:
                    nr, ng, nb = int(r * 0.76), min(255, int(g * 1.08 + 14)), min(255, int(b * 1.28 + 28))
            elif theme == "void_violet":
                if r > 150 and g > 110 and b < 95:  # Gold -> helles Astral-Silber-Violett
                    nr, ng, nb = 196, 174, 248
                elif sat < 30:
                    nr, ng, nb = int(r * 0.85), int(g * 0.82), min(255, int(b * 1.2 + 16))
                else:
                    nr, ng, nb = min(255, int(r * 1.06)), int(g * 0.82), min(255, int(b * 1.28))
            elif theme == "malakor_void":
                if r > 150 and g > 115 and b < 95:  # Gold -> Neon-Magenta
                    nr, ng, nb = 228, 92, 248
                elif r > 125 and g < 85 and b < 85:  # roter Umhang -> tiefes Leeren-Violett
                    nr, ng, nb = 112, 42, 184
                else:
                    nr, ng, nb = int(r * 0.92), int(g * 0.95), min(255, int(b * 1.18))
            elif theme == "aether_silver":
                if g > r + 10:
                    nr, ng, nb = min(255, int(lum * 1.15 + 16)), min(255, int(lum * 1.24 + 24)), min(255, int(lum * 1.38 + 38))
                else:
                    nr, ng, nb = min(255, int(r * 1.05)), min(255, int(g * 1.05)), min(255, int(b * 1.15))
            elif theme == "rune_gold":
                if r > 155 and sat > 75:
                    nr, ng, nb = 92, 246, 255
                elif g > r + 8 and g > b + 8:
                    nr, ng, nb = 252, 208, 64
                else:
                    nr, ng, nb = int(r * 0.72), int(g * 0.70), int(b * 0.78)
            elif theme == "chrono_gold":
                if b > r and sat > 45:
                    nr, ng, nb = min(255, int(lum * 1.2 + 40)), min(255, int(lum * 1.15 + 24)), min(255, int(b * 0.9 + 20))
                else:
                    nr, ng, nb = min(255, int(r * 1.16)), min(255, int(g * 1.12)), int(b * 0.95)
            elif theme == "eclipse_gold":
                if r > 135 and g < 90 and b < 90:
                    nr, ng, nb = 252, 202, 58
                elif b > r + 15 and sat > 45:
                    nr, ng, nb = 255, 224, 102
                else:
                    nr, ng, nb = min(255, int(r * 0.92)), min(255, int(g * 0.90)), int(b * 0.88)
            elif theme == "radiant_platinum":
                if sat < 35 and lum > 55:
                    nr, ng, nb = min(255, int(r * 1.35 + 28)), min(255, int(g * 1.35 + 28)), min(255, int(b * 1.32 + 24))
                elif r > 140 and g < 90:
                    nr, ng, nb = 76, 234, 248
                else:
                    nr, ng, nb = min(255, int(r * 1.15)), min(255, int(g * 1.12)), min(255, int(b * 1.05))
            elif theme == "kael_mythic":
                if sat < 35 and lum > 45:  # dunkle Platten -> helles Platin
                    nr, ng, nb = min(255, int(r * 1.45 + 32)), min(255, int(g * 1.40 + 28)), min(255, int(b * 1.45 + 32))
                elif r > 125 and g < 85 and b < 85:  # roter Umhang -> königliches Gold-Purpur
                    nr, ng, nb = 132, 48, 198
                else:
                    nr, ng, nb = min(255, int(r * 1.08)), min(255, int(g * 1.06)), min(255, int(b * 1.06))
            else:
                nr, ng, nb = r, g, b

            out.set_at((x, y), (max(0, min(255, nr)), max(0, min(255, ng)), max(0, min(255, nb)), c.a))
    return out


VARIANT_PART_PALETTES = {
    "bone": {
        "w": (244, 238, 222), "s": (198, 186, 164), "d": (138, 124, 106),
        "r": (236, 54, 64), "R": (255, 118, 108),
    },
    "magma": {
        "k": (44, 34, 36), "d": (76, 52, 48), "r": (214, 58, 28),
        "o": (255, 138, 34), "y": (255, 232, 92),
    },
    "blood": {
        "d": (86, 18, 32), "r": (178, 32, 48), "R": (244, 68, 78),
        "g": (218, 162, 54), "w": (255, 196, 188),
    },
    "ember": {
        "d": (132, 36, 24), "r": (218, 68, 32), "o": (255, 152, 42),
        "y": (255, 236, 112), "g": (198, 148, 56),
    },
    "spore": {
        "p": (92, 44, 148), "P": (152, 78, 218), "m": (214, 118, 246),
        "c": (64, 236, 224), "w": (218, 255, 248),
    },
    "crystal": {
        "d": (36, 98, 158), "b": (68, 168, 232), "c": (124, 236, 252),
        "w": (232, 252, 255),
    },
    "void": {
        "d": (56, 26, 98), "p": (118, 52, 192), "m": (216, 86, 246),
        "c": (78, 238, 252), "w": (244, 236, 255),
    },
    "aether": {
        "d": (88, 102, 126), "s": (148, 166, 194), "l": (208, 224, 244),
        "w": (246, 250, 255), "g": (246, 202, 74), "c": (92, 238, 252),
    },
    "gold_citadel": {
        "k": (42, 38, 54), "d": (146, 98, 26), "g": (224, 168, 44),
        "y": (255, 224, 96), "w": (255, 250, 218), "c": (92, 242, 255),
        "p": (156, 66, 224),
    },
}


def _stamp_part(under, over, grid, pal, pos, behind=True, flip_x=False):
    part = grid_to_surface(grid, pal, scale=1, outline=True, diag_outline=False)
    if flip_x:
        part = pygame.transform.flip(part, True, False)
    target = under if behind else over
    target.blit(part, pos)


def _augment_enemy_variant(surf, enemy_id, pose_name="idle"):
    """Baut große, direkt mit Körper/Kopf/Rücken verbundene Silhouetten-Elemente für Etage 2..4."""
    bbox = surf.get_bounding_rect()
    if bbox.width <= 0 or bbox.height <= 0:
        return surf

    w, h = surf.get_size()
    under = pygame.Surface((w, h), pygame.SRCALPHA)
    over = pygame.Surface((w, h), pygame.SRCALPHA)
    cx = bbox.centerx
    top = bbox.top

    # --- ETAGE 2: GLUT- & BLUTGEWÖLBE ---
    if enemy_id == "bone_raider":
        # Massive gebogene Widder-/Dämonen-Knochenhörner direkt aus der Kapuze + Rückenstacheln
        pal = VARIANT_PART_PALETTES["bone"]
        skull_horns = [
            "ww............ww",
            "ws............sw",
            ".wsd..wwww..dsw.",
            "..dsdwwwwwwdsd..",
            "...dd.sRRs.dd...",
        ]
        _stamp_part(under, over, skull_horns, pal, (cx - 9, max(2, top - 3)), behind=False)
        back_spikes = [
            "..w.",
            ".ws.",
            "wsd.",
            ".dd.",
        ]
        _stamp_part(under, over, back_spikes, pal, (cx + 5, top + 6), behind=True)

    elif enemy_id == "magma_golem":
        # Rauchender Vulkankrater auf dem Schädel + massive Lava-Schulterschlote (auf Schulterhöhe!)
        pal = VARIANT_PART_PALETTES["magma"]
        head_crater = [
            "..y..y..",
            ".yoyyoy.",
            "koorrook",
            "kddddddk",
        ]
        _stamp_part(under, over, head_crater, pal, (cx - 5, max(2, top - 3)), behind=False)
        sh_volcano = [
            "..yy....",
            ".yooy...",
            "korrok..",
            "kdddddk.",
            ".kdddddk",
            "..kkkkkk",
        ]
        _stamp_part(under, over, sh_volcano, pal, (max(2, cx - 20), top + 2), behind=True)
        _stamp_part(under, over, sh_volcano, pal, (min(w - 11, cx + 10), top + 2), behind=True, flip_x=True)

    elif enemy_id == "blood_acolyte":
        # Lange geschwungene Blutkult-Hörner an der Kapuze + Blutmond-Sichel im Rücken
        pal = VARIANT_PART_PALETTES["blood"]
        cult_crown = [
            "Rw..........wR",
            "Rrr........rrR",
            ".rrg......grr.",
            "..rdd.gg.ddr..",
            "...ddgRRgdd...",
        ]
        _stamp_part(under, over, cult_crown, pal, (cx - 6, max(2, top - 3)), behind=False)
        blood_moon = [
            "....RRRR....",
            "..RRwwwwRR..",
            ".Rrr....rrR.",
            "Rr........rR",
            "d..........d",
        ]
        _stamp_part(under, over, blood_moon, pal, (cx - 5, top + 3), behind=True)

    elif enemy_id == "ember_assassin":
        # Hohe lodernde Oni-Flammenmähne aus dem Helm + langer wehender Feuerschal
        pal = VARIANT_PART_PALETTES["ember"]
        oni_mane = [
            "....yy....",
            "...yooy...",
            "..yoorry..",
            ".yorrrrry.",
            "..rrddrr..",
            "...gggg...",
        ]
        _stamp_part(under, over, oni_mane, pal, (cx - 6, max(2, top - 4)), behind=False)
        fire_cape = [
            "......yoy",
            "...oorrro",
            ".rrrrddrr",
            "rrdddd...",
            "ddd......",
        ]
        _stamp_part(under, over, fire_cape, pal, (cx + 2, top + 11), behind=True)

    elif enemy_id == "crimson_templar":
        # Großes Rücken-Kriegsbanner an durchgehender Lanzenstange
        pal = VARIANT_PART_PALETTES["blood"]
        war_standard = [
            ".gggggggg.",
            ".gRRRRRRg.",
            ".gRRwwRRg.",
            ".gRwwwwRg.",
            ".gRRwwRRg.",
            ".gRRRRRRg.",
            ".grrrrrrg.",
            ".grr..rrg.",
            ".gr....rg.",
            ".g........",
            ".g........",
            ".g........",
            ".g........",
            ".g........",
        ]
        _stamp_part(under, over, war_standard, pal, (cx + 2, max(2, top - 4)), behind=True)

    elif enemy_id == "boss_varek":
        # Ausgebreitete gezackte Dämonen-/Drachenschwingen direkt aus Vareks Rücken!
        pal = VARIANT_PART_PALETTES["ember"]
        demon_wing = [
            "yy.........",
            "ory........",
            "rroy.......",
            "drrooy.....",
            ".drrrooy...",
            ".ddrrrrod..",
            "..dd.drdd..",
            "..d...ddd..",
            ".......dd..",
        ]
        _stamp_part(under, over, demon_wing, pal, (max(1, cx - 24), top + 9), behind=True)
        _stamp_part(under, over, demon_wing, pal, (min(w - 14, cx + 11), top + 9), behind=True, flip_x=True)

    # --- ETAGE 3: TIEFEN DER ASTRAL-LEERE ---
    elif enemy_id == "spore_imp":
        # Breiter überhängender Leuchtpilz-Sombrero direkt auf dem Kopf + Rückenpilze!
        pal = VARIANT_PART_PALETTES["spore"]
        big_shroom = [
            "......pppppppp......",
            "...pppPPPccPPPppp...",
            ".ppPPwwPPccPPcwPPpp.",
            "pPPPPwPPPPPPPPwPPPPp",
            "pmmmmPPPPccPPPPmmmmp",
            "pppppppppppppppppppp",
            "..pppppppppppppppp..",
        ]
        _stamp_part(under, over, big_shroom, pal, (cx - 11, max(2, top - 4)), behind=False)
        side_shroom = [
            ".ccc.",
            "cwwwc",
            ".pPp.",
            "..p..",
        ]
        _stamp_part(under, over, side_shroom, pal, (cx + 5, top + 7), behind=True)

    elif enemy_id == "crystal_golem":
        # Große gezackte Eiskristall-Formationen aus beiden Schultern & dem Schädel!
        pal = VARIANT_PART_PALETTES["crystal"]
        ice_cluster = [
            "w.......",
            "cw..w...",
            "bcb.cw..",
            ".bcbbcb.",
            ".dbbbcbd",
            "..ddddbd",
            "...ddddd",
        ]
        _stamp_part(under, over, ice_cluster, pal, (max(1, cx - 21), top + 1), behind=True)
        _stamp_part(under, over, ice_cluster, pal, (min(w - 11, cx + 11), top + 1), behind=True, flip_x=True)
        skull_ice = [
            "...w...",
            "..cwc..",
            "w.bcb.w",
            "cwbcbwc",
            ".bbdbb.",
        ]
        _stamp_part(under, over, skull_ice, pal, (cx - 4, max(2, top - 4)), behind=False)

    elif enemy_id == "astral_warlock":
        # Großer schwebender Astral-Runenring mit Leeren-Kristallspitzen hinter Kapuze & Schultern
        pal = VARIANT_PART_PALETTES["void"]
        void_mandala = [
            ".......c.......",
            ".....mcwcm.....",
            "..m..ppppp..m..",
            ".mwmp.....pmwm.",
            "..mp.......pm..",
            ".pc.........cp.",
            ".p...........p.",
            "..p.........p..",
            "...d.......d...",
        ]
        _stamp_part(under, over, void_mandala, pal, (cx - 6, max(2, top - 4)), behind=True)

    elif enemy_id == "phantom_duelist":
        # Ausladende spektrale Geisterschwingen / Seelenschleier aus dem Rücken
        pal = VARIANT_PART_PALETTES["crystal"]
        ghost_wing = [
            "wc........",
            "cwb.......",
            ".cwbb.....",
            ".bcwbbd...",
            "..bccbbdd.",
            "...ddbbdd.",
            ".....dddd.",
        ]
        _stamp_part(under, over, ghost_wing, pal, (max(1, cx - 17), top + 7), behind=True)
        _stamp_part(under, over, ghost_wing, pal, (min(w - 13, cx + 5), top + 7), behind=True, flip_x=True)
        crown_wisp = [
            "..w..",
            ".cwc.",
            "cwbc.",
            ".bbd.",
        ]
        _stamp_part(under, over, crown_wisp, pal, (cx - 3, max(2, top - 3)), behind=False)

    elif enemy_id == "void_paladin":
        # Großer violett-türkiser Abgrund-Portalring hinter der Rüstung
        pal = VARIANT_PART_PALETTES["void"]
        abyss_ring = [
            ".....mmmmm.....",
            "...mmcccccmm...",
            "..mcwpp.ppwcm..",
            ".mcp.......pcm.",
            "mcp.........pcm",
            "mp...........pm",
            "mp...........pm",
            ".pd.........dp.",
            "..dd.......dd..",
        ]
        _stamp_part(under, over, abyss_ring, pal, (cx - 8, max(2, top - 2)), behind=True)

    elif enemy_id == "boss_malakor":
        # Hohe arkane Kristall-Flügelklingen hinter Erzmagier Malakor
        pal = VARIANT_PART_PALETTES["void"]
        arcane_wing = [
            "cw.........",
            "mcw........",
            "pmcw.......",
            ".pmcwm.....",
            ".dpmcwmp...",
            "..dpmmmpp..",
            "...ddppppd.",
            ".....dddd..",
        ]
        _stamp_part(under, over, arcane_wing, pal, (max(1, cx - 24), top + 7), behind=True)
        _stamp_part(under, over, arcane_wing, pal, (min(w - 14, cx + 11), top + 7), behind=True, flip_x=True)

    # --- ETAGE 4: ZITADELLE DER EWIGKEIT ---
    elif enemy_id == "aether_stalker":
        # Große verbundene Fledermaus-/Gargoyle-Steinschwingen aus dem Rücken + Gargoyle-Hörner!
        pal = VARIANT_PART_PALETTES["aether"]
        gargoyle_wing = [
            "ww..........",
            "lsw.........",
            "dlslw.......",
            "ddssllw.....",
            ".ddsssll....",
            "..ddssssd...",
            "...d..d.dd..",
            "...d....d...",
        ]
        _stamp_part(under, over, gargoyle_wing, pal, (max(1, cx - 22), top + 3), behind=True)
        _stamp_part(under, over, gargoyle_wing, pal, (min(w - 15, cx + 8), top + 3), behind=True, flip_x=True)
        gargoyle_horns = [
            "w..........w",
            "lw........wl",
            ".ls......sl.",
            "..sd....ds..",
        ]
        _stamp_part(under, over, gargoyle_horns, pal, (cx - 7, max(2, top - 3)), behind=False)

    elif enemy_id == "rune_titan":
        # Massive goldene Titanen-Krone auf dem Kopf + hohe Runen-Pylone auf beiden Schultern!
        pal = VARIANT_PART_PALETTES["gold_citadel"]
        titan_crown = [
            "y...yyy...y",
            "yg.ywwwy.gy",
            "yggycccyggy",
            ".ggggggggg.",
            ".dddddddddd",
        ]
        _stamp_part(under, over, titan_crown, pal, (cx - 6, max(2, top - 4)), behind=False)
        shoulder_tower = [
            ".yyy...",
            "ywwwy..",
            "ygcgy..",
            "gkkkgg.",
            "dkkkkdd",
            ".dddddd",
        ]
        _stamp_part(under, over, shoulder_tower, pal, (max(1, cx - 20), top + 2), behind=True)
        _stamp_part(under, over, shoulder_tower, pal, (min(w - 10, cx + 11), top + 2), behind=True, flip_x=True)

    elif enemy_id == "chrono_prophet":
        # Großes goldenes Astrolabium-/Uhrwerk-Sonnenrad direkt hinter Kopf & Schultern!
        pal = VARIANT_PART_PALETTES["gold_citadel"]
        astrolabe = [
            ".......y.......",
            "...y..ywy..y...",
            "....yygggyy....",
            ".y.ygg...ggy.y.",
            "..yg.......gy..",
            "..g.........g..",
            "ywp.........pwy",
            "..g.........g..",
            "..yg.......gy..",
            ".y.ygg...ggy.y.",
            "....ddddddd....",
        ]
        _stamp_part(under, over, astrolabe, pal, (cx - 6, max(2, top - 3)), behind=True)

    elif enemy_id == "eclipse_reaper":
        # Große schwarz-goldene Schnitter-Schwingen aus dem Rücken + goldene Finsternis-Sichel!
        pal = VARIANT_PART_PALETTES["gold_citadel"]
        reaper_wing = [
            "wy.........",
            "ygy........",
            ".yggk......",
            ".dyggkk....",
            "..dggggkk..",
            "...ddkkkkd.",
            ".....dd.dd.",
        ]
        _stamp_part(under, over, reaper_wing, pal, (max(1, cx - 18), top + 7), behind=True)
        _stamp_part(under, over, reaper_wing, pal, (min(w - 14, cx + 5), top + 7), behind=True, flip_x=True)
        eclipse_crest = [
            "..yyyyy..",
            ".yww.wwy.",
            "yg.....gy",
        ]
        _stamp_part(under, over, eclipse_crest, pal, (cx - 5, max(2, top - 3)), behind=False)

    elif enemy_id == "radiant_warden":
        # Hohe verbundene Platin-Gold-Erzengel-Schwingen aus dem Rückenpanzer!
        pal = VARIANT_PART_PALETTES["aether"]
        archangel_wing = [
            "ww.........",
            "wlw........",
            "gwlw.......",
            ".gwllw.....",
            ".dgwlllw...",
            "..dgwlllls.",
            "...ddssllsd",
            ".....ddssdd",
            ".......dddd",
        ]
        _stamp_part(under, over, archangel_wing, pal, (max(1, cx - 17), top + 5), behind=True)
        _stamp_part(under, over, archangel_wing, pal, (min(w - 14, cx + 5), top + 5), behind=True, flip_x=True)

    elif enemy_id == "boss_kael":
        # Majestätische Gold-Platin-Imperator-Schwingen + Äther-Strahlenkranz!
        pal = VARIANT_PART_PALETTES["gold_citadel"]
        imperial_wing = [
            "wy..........",
            "wyy.........",
            "gwyy........",
            ".gwygy......",
            ".dgwyygy....",
            "..dgwyyygg..",
            "...ddggggyyd",
            "....c.ddddgd",
            "...c....dddd",
        ]
        _stamp_part(under, over, imperial_wing, pal, (max(1, cx - 25), top + 6), behind=True)
        _stamp_part(under, over, imperial_wing, pal, (min(w - 15, cx + 11), top + 6), behind=True, flip_x=True)

    out = pygame.Surface((w, h), pygame.SRCALPHA)
    out.blit(under, (0, 0))
    out.blit(surf, (0, 0))
    out.blit(over, (0, 0))
    return out


class EnemySheetAtlas:
    """Lädt die 6 Basis-64x64-RGBA-Gegner-Sheets & erzeugt Etagen-Varianten (Idle, Attack, Guard, Hurt)."""

    def __init__(self):
        self.enemy_dir = os.path.join(BASE_DIR, "assets", "Enemies")
        self.base_sheets = {}
        self.sheets = {}
        for eid in ENEMY_GRIDS:
            path = os.path.join(self.enemy_dir, f"enemy_{eid}.png")
            if os.path.isfile(path):
                img = pygame.image.load(path).convert_alpha()
                cw = img.get_width() // 2
                ch = img.get_height() // 2
                cells = {}
                for pose_name, (col, row) in ENEMY_POSE_CELLS.items():
                    cells[pose_name] = img.subsurface(pygame.Rect(col * cw, row * ch, cw, ch)).copy()
                self.base_sheets[eid] = cells

        for enemy_id, (base_id, theme) in ENEMY_VARIANT_MAP.items():
            if base_id not in self.base_sheets:
                continue
            if theme is None:
                self.sheets[enemy_id] = self.base_sheets[base_id]
            else:
                self.sheets[enemy_id] = {
                    pose_name: _augment_enemy_variant(_recolor_enemy_surface(cell, theme), enemy_id, pose_name)
                    for pose_name, cell in self.base_sheets[base_id].items()
                }

    def has_enemy(self, enemy_id):
        return enemy_id in self.sheets

    def get(self, enemy_id, scale=3, frame=0, pose="idle", trim=False):
        cells = self.sheets.get(enemy_id)
        if not cells:
            return None
        pose_key = pose if pose in cells else "idle"
        base = cells[pose_key]

        if trim:
            rect = base.get_bounding_rect()
            surf = base.subsurface(rect).copy() if rect.width > 0 and rect.height > 0 else base.copy()
        else:
            # Subtiles 1px-Atmen im Idle
            if pose_key == "idle" and (frame % 2 == 1):
                surf = pygame.Surface(base.get_size(), pygame.SRCALPHA)
                surf.blit(base, (0, 1))
            else:
                surf = base

        isc = max(1, int(round(float(scale))))
        if isc != 1:
            surf = pygame.transform.scale(surf, (surf.get_width() * isc, surf.get_height() * isc))
        return surf


def build_mystery_enemy_icon(scale=3, is_boss=False):
    """Dunkle Kapuzen-Silhouette mit leuchtendem '?' für noch nicht erreichte Gegner."""
    pal = {
        "d": (20, 24, 34),
        "m": (34, 42, 58),
        "q": (255, 202, 58) if is_boss else (56, 234, 240),
        "Q": (255, 248, 196) if is_boss else (184, 252, 255),
    }
    grid = [
        ".....dddddd.....",
        "...ddmmmmmmdd...",
        "..dmmmQQQQmmmd..",
        "..dmmQqqqqQmmd..",
        ".dmmmQmmmmQmmmd.",
        ".dmmmmmmmQmmmmd.",
        ".dmmmmmmQmmmmmd.",
        "..dmmmmmQmmmmd..",
        "..dmmmmmmmmmmmd.",
        "...dmmmmmmmmmd..",
        "..ddmmmmQmmmmdd.",
        ".dmmmmmmQmmmmmmd",
        ".dmmmmmmmmmmmmmd",
        "..dmmddddddmmmd.",
    ]
    return grid_to_surface(grid, pal, scale=scale, outline=True)


def build_enemy_surface(enemy_id, scale=5, frame=0):
    raw_grid = ENEMY_GRIDS.get(enemy_id, ENEMY_GRIDS["goblin_rogue"])
    h = len(raw_grid)
    w = max(len(r) for r in raw_grid)
    canvas = pygame.Surface((w, h + 1), pygame.SRCALPHA)
    overlay_grid(canvas, raw_grid, ENEMY_PALETTE, (0, 1 if (frame % 2 == 1) else 0))
    outlined = add_pixel_outline(canvas, COLORS["outline"])
    return pygame.transform.scale(outlined, (outlined.get_width() * scale, outlined.get_height() * scale))


def build_guard_npc(scale=3):
    pal = {"s": (88, 96, 118), "S": (152, 162, 186), "L": (208, 218, 236), "y": COLORS["gold"], "o": (252, 152, 48), "k": (30, 26, 40)}
    grid = [
        "...LLLLLL...", "..LSSSSSSL..", "..SSooooSS..", "..kkkkkkkk..",
        "...yyyyyy...", "..sSyyyySs..", "..sSssssSs..", "...ss..ss...", "...kk..kk...",
    ]
    return grid_to_surface(grid, pal, scale=scale, outline=True)


# ============================================================================
# KAMPFKARTEN-ARTWORKS & SIDEBAR-ICONS (UI)
# ============================================================================

ART_PALETTE = {
    "r": (176, 34, 48), "R": (244, 78, 86), "q": (255, 168, 168),
    "b": (32, 102, 202), "B": (98, 192, 255), "a": (18, 56, 126),
    "d": (68, 78, 102), "D": (42, 48, 66), "p": (128, 38, 198),
    "P": (222, 82, 234), "v": (74, 18, 122), "m": (255, 174, 255),
    "c": COLORS["cyan_neon"], "C": COLORS["cyan_glow"],
    "g": (248, 194, 48), "G": (174, 108, 18), "o": (255, 240, 146),
    "s": (124, 138, 164), "S": (208, 222, 244), "w": (252, 253, 255),
    "n": (136, 76, 38), "N": (186, 114, 62),
    "e": (28, 176, 102), "E": (94, 246, 162), "k": (14, 16, 24),
}

CARD_ART_GRIDS = {
    "sword": [
        "......w......",
        ".....wSw.....",
        ".....wSd.....",
        "....wSSsd....",
        "....wSSsd....",
        "....wSSsd....",
        "....wSSsd....",
        "....wSSsd....",
        "....wSSsd....",
        "....wSSsd....",
        "....wSSsd....",
        "....SSssd....",
        ".g..SSssd..g.",
        ".goggogggoGg.",
        "..GGnnnnnGG..",
        ".....nNn.....",
        ".....nNn.....",
        ".....nNn.....",
        "....ogGgo....",
        ".....GGG.....",
    ],
    "shield": [
        ".....aBBBBBBBBBBa.....",
        "....aBSSSSSSSSSSBa....",
        "...aBSbbbbbbbbbbSBa...",
        "ccBSbbBBBBBBBBBBbbSBcc",
        "CCBSbBBBooooooBBBBbSBCC",
        "ccBSbBBBoGGGGGoBBBbSBcc",
        ".cBSbBBBoGgggGoBBBbSBc.",
        "..BSbbBBoGgggGoBBbbSB..",
        "..aSbbBBoGGGGGoBBbbSa..",
        "..aBSbBBBBooooBBBBbSBa..",
        "...aBSbbBBBBBBBBbbSBa...",
        "...aBSbbbBBBBBBbbbSBa...",
        "....aBSbbbBBBBbbbSBa....",
        ".....aBSbbbBBbbbSBa.....",
        "......aBSbbbbbbSBa......",
        ".......aBSbbbbSBa.......",
        "........aBSSSSBa........",
        ".........aaaaaa.........",
    ],
    "magic": [
        "........cc........",
        ".......cCCc.......",
        "......vPmmPv......",
        ".....vPmwwmPv.....",
        "....vPmwwwwmPv....",
        "...vPPmwwwwmPPv...",
        "..vPPmmwwwwmmPPv..",
        ".cPPmmwwwwwwmmPPc.",
        "cCPmmwwwwwwwwmmPPC",
        "cCPmmwwwwwwwwmmPPC",
        ".cPPmmwwwwwwmmPPc.",
        "..vPPpmmmmmmpPPv..",
        "...vPPppppppPPv...",
        "....vPppppppPv....",
        ".....vPppppPv.....",
        "......vPppPv......",
        ".......cCCc.......",
        "........cc........",
    ],
    "potion": [
        "......nNNNNn......",
        "......nNNNNn......",
        ".......nnnn.......",
        ".....sswwwwss.....",
        "......sdEEds......",
        "......sdEEds......",
        ".....sEEEEEEs.....",
        "...ssEEwwwwEEss...",
        "..sEEwEEEEEEEEEs..",
        ".sEEwEEEEEEEEEEEs.",
        ".sEEwEEEEEEEEEEEs.",
        ".sEEEEEEEEEEEEEEs.",
        ".sEEEEEEEEEEEEEEs.",
        ".seeeeeeeeeeeeees.",
        "..seeeeeeeeeeees..",
        "...seeeeeeeeees...",
        "....ssssssssss....",
    ],
    "greater_potion": [
        "......nNNNNn......",
        "......nNNNNn......",
        ".......gggg.......",
        ".....sswwwwss.....",
        "......sdRRds......",
        "......sdRRds......",
        ".....sRRRRRRs.....",
        "...ssRRqqqqRRss...",
        "..sRRqRRRRRRRRRs..",
        ".sRRqRRRRRRRRRRRs.",
        ".sRRqRRRRRRRRRRRs.",
        ".sRRRRRRRRRRRRRRs.",
        ".sRRRRRRRRRRRRRRs.",
        ".srrrrrrrrrrrrrrs.",
        "..srrrrrrrrrrrrs..",
        "...srrrrrrrrrrs...",
        "....ssssssssss....",
    ],
    "gold": [
        ".....gggggg.....",
        "...ggooooooGg...",
        "..goowwggggGGg..",
        ".gowwggGGGGggGg.",
        ".gowgGGooooGGgG.",
        "gowgGooggggGGgGg",
        "gowgGogggggGGgGg",
        "gowgGogggggGGgGg",
        "gowgGogggggGGgGg",
        "goggGogggggGGgGg",
        ".goggGGooooGGgG.",
        ".ggggggGGGGggGg.",
        "..gGGGGggggGGg..",
        "...ggGGGGGGGg...",
        ".....GGGGGG.....",
    ],
    "armor": [
        "....sSS........SSs....",
        "..sSSwwSS....SSwwSSs..",
        ".sSSwSSSSSssSSSSSwSSs.",
        "sSSwSSSSsddddsSSSSwSSs",
        "sSSdSSSdSggggSdSSSdSSs",
        ".dsdSSSdSgoooSdSSSdss.",
        "....SSSdSggggSdSSS....",
        "....SSSdSSSSSSdSSS....",
        "....sSSdSSSSSSdSSs....",
        "....sSSdSSSSSSdSSs....",
        ".....sSddddddddSs.....",
        ".....gGooooooooGg.....",
        ".....sSdSSSSSSdSs.....",
        "......sSSSSSSSSs......",
        ".......dddddddd.......",
    ],
    "relic": [
        ".....gggggg.....",
        "...ggooooooGg...",
        "..gPPmmmmmmPPg..",
        ".gPPmwwwwwwmPPg.",
        ".gPmwwCCCCwwmPg.",
        ".gPmwwCCCCwwmPg.",
        ".gPPmppppppmPPg.",
        "..gPPppppppPPg..",
        "...ggPPPPPPgg...",
        ".....gggggg.....",
        "......GggG......",
    ],
    "armor_elixir": [
        "......gggggg......",
        "......nNNNNn......",
        ".....sswwwwss.....",
        "......sdCCds......",
        ".....gCCCCCCg.....",
        "...ggCCwwwwCCgg...",
        "..gCCwCCCCCCCCBg..",
        ".gCCwCCCCBBBBBBBg.",
        ".gCCCCCCBBBBBBBBg.",
        ".gBBBBBBBBBBBBBBg.",
        ".gaaaaaaaaaaaaaag.",
        "..gaaaaaaaaaaaag..",
        "...ggggGGGGgggg...",
    ],
    "berserk_amulet": [
        ".....gGGGGg.....",
        "....g......g....",
        "...gGGGGGGGGg...",
        "..gGooooooooGg..",
        ".gGRRRqqqqRRRGg.",
        ".gRRqqRRRRRRrrg.",
        ".gRRqRRRRRRRRrg.",
        "..gRRRRRRRRrrg..",
        "...gRRRRrrrrg...",
        "....grrrrrrg....",
        ".....grrrrg.....",
        "......rrrr......",
    ],
    "tank_heart": [
        "...cCCCc..cCCCc...",
        "..cWWwwwccWWwwwc..",
        ".cCWwCCCCCCCCwWCc.",
        ".cCCCCCCCCCCCCCCc.",
        ".cCCCBBBBBBBBCCCc.",
        ".cCCBBBBBBBBBBCCc.",
        "..cCBBBBBBBBBBCc..",
        "...cBBBBBBBBBBc...",
        "....cBBBBBBBBc....",
        ".....cBBBBBBc.....",
        "......cBBBBc......",
        ".......cccc.......",
    ],
    "mage_eye": [
        ".....mmmmmmmm.....",
        "...mmPPPPPPPPmm...",
        "..mPPCCCCCCCCPPm..",
        ".mPPCwwwkkwwwCPPm.",
        "mPPCwwkkkkkkwwCPPm",
        ".mPPCwwwkkwwwCPPm.",
        "..mPPCCCCCCCCPPm..",
        "...mmPPPPPPPPmm...",
        ".....mmmmmmmm.....",
    ],
    "dungeon_core": [
        ".....gcCCCCcg.....",
        "...ggPmmwwmmPgg...",
        "..gMPmwwwwwwmPMg..",
        ".gMMPCCCCCCCCPMMg.",
        "gMMMPCCCCCCCCPMMMg",
        ".gMMPCCCCCCCCPMMg.",
        "..gMPppppppppPMg..",
        "...ggPPPPPPPPgg...",
        ".....gggggggg.....",
    ],
}

def build_loot_illustration(key, scale=2):
    """Zeichnet hochdetaillierte 46x46 Pixel-Art-Illustrationen (2x -> 96x96) für Beutekarten."""
    import math
    s = pygame.Surface((46, 46), pygame.SRCALPHA)
    cx, cy = 23.0, 23.5

    if key == "gold":
        # Geprägte Goldmünze mit Außenwulst, vertieftem Innenring, Glanzstreifen & Relief
        for y in range(46):
            for x in range(46):
                dx, dy = x - cx, y - cy
                r = math.hypot(dx, dy)
                if r <= 17.6:
                    gleam = dx * 0.72 + dy * 0.68
                    if r >= 14.2:
                        # Äußerer Münzrand (oben links hell, unten rechts Bronze-Schatten)
                        if dx + dy < -6:
                            col = (255, 246, 176)
                        elif dx + dy < 4:
                            col = (248, 198, 62)
                        elif dx + dy < 13:
                            col = (196, 134, 28)
                        else:
                            col = (138, 84, 16)
                    elif 12.8 <= r < 14.2:
                        col = (132, 78, 14) if (dx + dy < 2) else (255, 232, 128)
                    elif r <= 9.2 and abs(r - 9.2) > 1.1:
                        # Erhabenes Mittelmedaillon mit diagonalem Lichtband
                        if -4.5 <= gleam <= -0.5:
                            col = (255, 248, 186)
                        elif gleam < 4.5:
                            col = (250, 204, 68)
                        else:
                            col = (212, 150, 34)
                    else:
                        if -5.0 <= gleam <= -1.0:
                            col = (255, 238, 148)
                        elif dx + dy < 3:
                            col = (232, 174, 42)
                        else:
                            col = (176, 114, 22)
                    s.set_at((x, y), col)

    elif key in ("greater_potion", "potion"):
        is_red = (key == "greater_potion")
        liq_hi = (255, 134, 128) if is_red else (142, 255, 192)
        liq_mid = (228, 54, 62) if is_red else (42, 208, 122)
        liq_lo = (148, 22, 34) if is_red else (20, 126, 72)
        liq_deep = (92, 12, 22) if is_red else (12, 78, 46)

        # 1. Holzkorken oben (y=4..11)
        for y in range(4, 12):
            hw = 4 if y < 8 else 3
            for x in range(int(cx - hw), int(cx + hw) + 1):
                c_col = (198, 136, 82) if x < cx - 1 else ((158, 98, 52) if x <= cx + 1 else (114, 66, 34))
                if y == 4:
                    c_col = (222, 164, 108)
                s.set_at((x, y), c_col)

        # 2. Glaslippe & Flaschenhals (y=10..17)
        for y in range(10, 18):
            hw = 6 if y in (10, 11) else 4
            for x in range(int(cx - hw), int(cx + hw) + 1):
                edge = abs(x - cx) >= hw - 1
                if edge:
                    col = (214, 228, 244) if x < cx else (112, 128, 152)
                elif y <= 11:
                    col = (168, 184, 206)
                else:
                    col = (34, 42, 58) if x >= cx - 1 else (120, 138, 164)
                s.set_at((x, y), col)

        # 3. Bauchiger Glaskolben (Zentrum 23, 29, Radius 13.5)
        by = 29.0
        br = 13.4
        for y in range(16, 43):
            for x in range(8, 39):
                dx, dy = x - cx, y - by
                dist = math.hypot(dx, dy * 1.04)
                if dist <= br:
                    if dist >= br - 1.35:
                        # Glaswand
                        col = (224, 236, 250) if dx < -2 else ((146, 162, 188) if dx < 5 else (94, 108, 132))
                    else:
                        # Flüssigkeit ab y >= 23 mit leicht gewölbtem Meniskus
                        meniscus = 23.2 + 0.04 * (dx * dx)
                        if y < meniscus - 1.1:
                            col = (24, 30, 44)
                        elif y <= meniscus + 0.5:
                            col = liq_hi
                        elif dy < 3.5 and dx < 3:
                            col = liq_mid
                        elif dy < 7.5:
                            col = liq_lo
                        else:
                            col = liq_deep
                        # Gebogener weißer Glas-Glanz links oben
                        if -9.8 <= dx <= -5.8 and -7.5 <= dy <= 3.5 and 8.2 <= dist <= 11.2:
                            col = (252, 254, 255)
                        elif 6.5 <= dx <= 9.2 and 4.5 <= dy <= 8.0 and 8.5 <= dist <= 11.0:
                            col = liq_hi
                    s.set_at((x, y), col)

    elif key == "armor":
        # Geschmiedeter Stahl-Brustpanzer mit Schulterplatten, Gold-Kragen & Lamellengurt
        for y in range(7, 41):
            for x in range(4, 42):
                dx = x - cx
                adx = abs(dx)
                col = None
                # Geschwungene Schulterplatten (Pauldrons) links/rechts mit kleinen Hörnern
                if 9 <= y <= 24 and 9.5 <= adx <= 18.5:
                    dy_p = y - 16.5
                    if (adx - 13.5) ** 2 / 24.0 + (dy_p ** 2) / 46.0 <= 1.0:
                        shade = (dx < 0 and adx > 13) or (dx > 0 and adx < 13)
                        if y <= 12:
                            col = (224, 238, 252)
                        elif y <= 17:
                            col = (168, 192, 218) if shade else (138, 162, 192)
                        elif y >= 22:
                            col = (208, 158, 56)  # Goldsaum an den Schultern
                        else:
                            col = (98, 118, 146)
                # Kleine Schulterspitzen oben außen
                if 8 <= y <= 12 and 15.5 <= adx <= 18.5 and (y + int(adx)) >= 25:
                    col = (232, 242, 255) if y <= 10 else (154, 176, 204)

                # Brustpanzer-Torso (y=11..32)
                torso_w = 11.5 - max(0.0, (y - 18) * 0.30)
                if 11 <= y <= 32 and adx <= torso_w:
                    # Halsausschnitt oben aussparen
                    if y <= 14 and adx <= (4.8 - (y - 11) * 1.1):
                        pass
                    # Goldener V-Kragen & Mittelgrat
                    elif (12 <= y <= 19 and abs(adx - (y - 11) * 0.9) <= 1.1) or (adx <= 1.1 and 15 <= y <= 29):
                        col = (246, 196, 68) if y < 23 else (188, 132, 34)
                    else:
                        if y <= 17:
                            col = (218, 234, 250) if adx < 6 else (158, 182, 210)
                        elif y <= 24:
                            col = (154, 178, 206) if dx < 0 else (118, 140, 170)
                        else:
                            col = (96, 114, 142) if (y % 4 != 0) else (64, 78, 102)

                # Gold-Ledergürtel & untere Bauchlamellen (y=32..39)
                if 32 <= y <= 34 and adx <= 9.2:
                    col = (248, 198, 64) if adx <= 2.2 else ((168, 114, 34) if y == 32 else (118, 72, 24))
                elif 35 <= y <= 39 and adx <= (9.8 - (y - 35) * 0.7):
                    col = (142, 164, 192) if y in (35, 37) else (84, 100, 128)

                if col is not None:
                    s.set_at((x, y), col)

    elif key == "sword":
        # Breites Runenschwert mit Blutrinne, Gold-Parierstange & Rubin-Knauf
        for y in range(3, 43):
            for x in range(10, 37):
                dx = x - cx
                adx = abs(dx)
                col = None
                if 3 <= y <= 29:
                    bw = min(3.6, 0.7 + (y - 3) * 0.45)
                    if adx <= bw:
                        if adx <= 0.8 and 9 <= y <= 26:
                            col = (196, 52, 64)  # Karmesinrote Blutrinne
                        elif dx < 0:
                            col = (246, 250, 255) if y < 18 else (214, 226, 244)
                        else:
                            col = (146, 162, 190) if adx < bw - 0.8 else (98, 112, 138)
                elif 30 <= y <= 33:
                    gw = 10.5 - abs(y - 31.2) * 1.6
                    if adx <= gw:
                        col = (255, 228, 118) if y == 30 else ((238, 182, 48) if adx > 2.0 else (244, 68, 78))
                elif 34 <= y <= 39 and adx <= 2.1:
                    col = (164, 96, 48) if (y % 2 == 0) else (112, 60, 28)
                elif 40 <= y <= 42 and adx <= (3.2 - abs(y - 41) * 0.8):
                    col = (248, 196, 56) if adx > 1.2 else (238, 62, 74)
                if col is not None:
                    s.set_at((x, y), col)

    elif key == "shield":
        # Wappenschild aus Blaustahl mit goldenem Schildbuckel, Cyan-Runenkern & V-Spangen
        gem_cy = 20.5
        for y in range(6, 41):
            t = (y - 6) / 34.0
            hw = 14.5 * (1.0 - max(0.0, t - 0.38) ** 1.45 * 1.35)
            for x in range(6, 41):
                dx = x - cx
                adx = abs(dx)
                dy_g = y - gem_cy
                diamond = adx * 1.05 + abs(dy_g) * 0.95
                chev = abs((y - 25.0) - adx * 0.62)
                if adx <= hw:
                    rim_d = hw - adx
                    if y <= 8 or rim_d <= 2.2:
                        # Vernieteter Stahlrand mit Ecknieten oben
                        if y in (7, 8) and abs(adx - (hw - 2.0)) <= 0.9:
                            col = (255, 224, 112)
                        else:
                            col = (224, 236, 250) if (dx < 0 or y <= 8) else (126, 144, 172)
                    elif rim_d <= 3.3 or y == 9:
                        col = (48, 62, 86)
                    elif diamond <= 2.6:
                        # Leuchtender Cyan-Runenstein in der Mitte
                        col = (232, 255, 255) if (dx + dy_g < 0) else (64, 228, 246)
                    elif diamond <= 5.4:
                        # Goldene Rauten-Fassung (Schildbuckel)
                        col = (255, 230, 118) if (dx + dy_g < 0) else (196, 136, 32)
                    elif diamond <= 6.5:
                        col = (38, 52, 78)
                    elif chev <= 1.15 and 4.8 <= adx <= hw - 3.6 and 25 <= y <= 34:
                        # Goldene V-Spange im unteren Schildfeld
                        col = (246, 198, 72) if dx < 0 else (182, 124, 28)
                    elif adx <= 0.6 and 10 <= y <= 37:
                        # Dezenter vertikaler Mittelgrat des Schildes
                        col = (116, 184, 246) if y < 20 else (62, 118, 188)
                    else:
                        col = (78, 148, 224) if (dx < 0 and y < 26) else ((44, 98, 172) if y < 31 else (28, 64, 124))
                    s.set_at((x, y), col)

    elif key == "magic":
        # Facettierter Arkan-Kristall mit leuchtendem Kern & schwebenden Splittern
        for y in range(5, 41):
            for x in range(7, 40):
                dx, dy = x - cx, y - cy
                diamond = abs(dx) * 1.18 + abs(dy) * 0.92
                if diamond <= 16.5:
                    if diamond <= 4.8:
                        col = (255, 250, 255)
                    elif diamond <= 8.8:
                        col = (248, 168, 255) if (dx + dy < 0) else (214, 94, 242)
                    elif diamond <= 13.5:
                        col = (168, 64, 228) if dx < 0 else (116, 36, 178)
                    else:
                        col = (118, 244, 255) if (dx + dy < 2) else (76, 22, 128)
                    s.set_at((x, y), col)
        for sx_m, sy_m in ((9, 13), (37, 12), (10, 33), (36, 32)):
            pygame.draw.rect(s, (148, 252, 255), (sx_m, sy_m, 2, 2))

    else:
        # 'relic' u.a.: Goldenes Runen-Medaillon mit facettiertem Juwel & Kette
        for y in range(6, 16):
            for x in range(14, 33):
                dx = abs(x - cx)
                if abs(dx - (16 - y) * 0.65) <= 0.9:
                    s.set_at((x, y), (196, 142, 42))
        my = 26.0
        for y in range(13, 40):
            for x in range(10, 37):
                dx, dy = x - cx, y - my
                r = math.hypot(dx, dy)
                if r <= 12.6:
                    if r >= 9.2:
                        col = (255, 232, 124) if (dx + dy < -2) else ((236, 178, 44) if dx + dy < 6 else (164, 106, 22))
                    elif r >= 7.8:
                        col = (92, 54, 16)
                    elif r <= 3.6:
                        col = (255, 236, 255)
                    else:
                        col = (228, 96, 244) if (dx + dy < 0) else (138, 38, 194)
                    s.set_at((x, y), col)

    outlined = add_pixel_outline(s, COLORS["outline"], diag=True)
    if scale != 1:
        return pygame.transform.scale(outlined, (outlined.get_width() * scale, outlined.get_height() * scale))
    return outlined
SIDEBAR_PAL = {"c": COLORS["cyan_neon"], "C": COLORS["cyan_glow"], "d": COLORS["cyan_mid"]}
SIDEBAR_GRIDS = {
    "arena": ["C........C", ".C......C.", "..c....c..", "...c..c...", "....CC....", "...c..c...", "..c.dd.c..", ".d......d.", "d........d"],
    "shop": ["..CCCCCC..", ".c......c.", "cccccccccc", "c.CC..CC.c", "c.CC..CC.c", "c........c", "cccccccccc", ".d......d."],
    "inventory": ["...CCCC...", "..c....c..", ".cccccccc.", "cCCCCCCCCc", "c...cc...c", "c...cc...c", "c........c", ".cccccccc."],
    "tavern": ["....CC....", "...cCCc...", "..cCCCCc..", ".cCC..CCc.", ".cC....Cc.", "..cCCCCc..", ".dddddddd.", "..dddddd.."],
    "guide": [".cccccccc.", "cC......Cc", "c..CCCC..c", "c........c", "c..cccc..c", "c........c", "c..cccc..c", ".cccccccc."],
}


class SpriteBank:
    """Zentraler Cache: lädt den echten Catacombs-Tileset-Atlas, Helden- & Gegner-Sheets & UI-Sprites."""

    def __init__(self):
        self.catacombs = CatacombsAtlas()
        self.hero_atlas = HeroSheetAtlas()
        self.enemy_atlas = EnemySheetAtlas()
        self._hero_cache = {}
        self._enemy_cache = {}
        self._item_icon_cache = {}
        self.logo_large = build_arena_logo("KLEIN ARENA", scale=5, white_sticker=True)
        self.logo_small = build_arena_logo("KLEIN ARENA", scale=2, white_sticker=True)
        self.guard = build_guard_npc(scale=3)

        self.clash_icons = {k: fit_icon_box(grid_to_surface(g, ART_PALETTE, scale=4, outline=True), 92) for k, g in CARD_ART_GRIDS.items()}
        self.loot_art = {
            k: build_loot_illustration(k, scale=2)
            for k in ("gold", "potion", "greater_potion", "armor", "sword", "shield", "magic", "relic")
        }
        self.card_art = {k: fit_icon_box(grid_to_surface(g, ART_PALETTE, scale=3, outline=True), 72) for k, g in CARD_ART_GRIDS.items()}
        self.icons = {k: fit_icon_box(grid_to_surface(g, ART_PALETTE, scale=2, outline=True), 44) for k, g in CARD_ART_GRIDS.items()}
        self.icons_small = {k: fit_icon_box(grid_to_surface(g, ART_PALETTE, scale=1, outline=True), 22) for k, g in CARD_ART_GRIDS.items()}
        self.sidebar_icons = {k: grid_to_surface(g, SIDEBAR_PAL, scale=2, outline=False) for k, g in SIDEBAR_GRIDS.items()}
        self.mystery_icons = {
            (False, 3): build_mystery_enemy_icon(scale=3, is_boss=False),
            (True, 3): build_mystery_enemy_icon(scale=3, is_boss=True),
            (False, 4): build_mystery_enemy_icon(scale=4, is_boss=False),
            (True, 4): build_mystery_enemy_icon(scale=4, is_boss=True),
        }

    def get_hero(self, equipment, scale=1.0, frame=0, pose="idle", flip_x=False, bust=False):
        w_id = equipment["weapon"]["id"] if equipment and equipment.get("weapon") else None
        a_id = equipment["armor"]["id"] if equipment and equipment.get("armor") else None
        r_id = equipment["relic"]["id"] if equipment and equipment.get("relic") else None
        f_idx = (frame % 4) if self.hero_atlas.has_sheets() else (frame % 2)
        norm_pose = pose if pose in ("idle", "walk", "dash", "attack", "guard", "hurt") else "idle"
        s_key = round(float(scale), 2)
        key = (w_id, a_id, r_id, s_key, f_idx, norm_pose, bool(flip_x), bool(bust))
        if key not in self._hero_cache:
            if self.hero_atlas.has_sheets():
                self._hero_cache[key] = self.hero_atlas.compose(
                    equipment,
                    scale=s_key,
                    frame=f_idx,
                    pose=norm_pose,
                    flip_x=flip_x,
                    bust=bust,
                )
            else:
                self._hero_cache[key] = build_hero_surface(equipment, scale=max(2, int(round(s_key * 3))), frame=frame % 2, flip_x=flip_x)
        return self._hero_cache[key]

    def get_enemy(self, enemy_id, scale=3, frame=0, pose="idle", trim=False):
        norm_pose = pose if pose in ENEMY_POSE_CELLS else "idle"
        f_idx = frame % 2
        key = (enemy_id, int(round(float(scale))), f_idx, norm_pose, bool(trim))
        if key not in self._enemy_cache:
            if self.enemy_atlas.has_enemy(enemy_id):
                self._enemy_cache[key] = self.enemy_atlas.get(enemy_id, scale=scale, frame=f_idx, pose=norm_pose, trim=trim)
            else:
                self._enemy_cache[key] = build_enemy_surface(enemy_id, scale=max(3, int(round(float(scale)))), frame=f_idx)
        return self._enemy_cache[key]

    def get_item_icon(self, item, size=52):
        """Liefert das passende detaillierte Shop-/Beutel-Icon (echte Waffe / Rüstungs-Büste / Relikt)."""
        iid = item.get("id", "unknown")
        slot = item.get("slot", "consumable")
        key = (iid, slot, int(size))
        if key in self._item_icon_cache:
            return self._item_icon_cache[key]

        surf = None
        if slot == "weapon" and self.hero_atlas.has_sheets():
            ov = self.hero_atlas.overlays
            w_key = f"weapon:{iid}:idle" if f"weapon:{iid}:idle" in ov else "weapon:default:idle"
            w_surf, _ = ov[w_key]
            if iid in ("tank_mace", "bastion_lance", "valtor_aegis"):
                sh_key = "shield:boss_aegis" if iid == "valtor_aegis" else "shield:tank_kite"
                sh_surf, _ = ov[sh_key]
                comp = pygame.Surface((w_surf.get_width() + sh_surf.get_width() - 2, max(w_surf.get_height(), sh_surf.get_height()) + 2), pygame.SRCALPHA)
                comp.blit(w_surf, (sh_surf.get_width() - 3, 0))
                comp.blit(sh_surf, (0, comp.get_height() - sh_surf.get_height()))
                surf = comp
            elif iid == "shadow_twins":
                comp = pygame.Surface((w_surf.get_width() * 2 - 2, w_surf.get_height() + 2), pygame.SRCALPHA)
                comp.blit(pygame.transform.flip(w_surf, True, False), (0, 2))
                comp.blit(w_surf, (w_surf.get_width() - 2, 0))
                surf = comp
            else:
                surf = w_surf.copy()

        elif slot == "armor" and self.hero_atlas.has_sheets():
            armor_sheet_key = ARMOR_VISUAL_MAP.get(iid, "default")
            if armor_sheet_key in self.hero_atlas.sheets:
                full = self.hero_atlas.sheets[armor_sheet_key]["idle_0"]
                # Helm + Schulterplatten + Brustpanzer als klares Ausrüstungs-Icon
                bust = full.subsurface(pygame.Rect(8, 3, 35, 31)).copy()
                if iid == "dusk_plate":
                    pygame.draw.rect(bust, (10, 9, 14), (17, 25, 4, 4))
                    pygame.draw.rect(bust, (232, 46, 56), (18, 26, 2, 2))
                elif iid == "astral_shroud":
                    pygame.draw.rect(bust, (56, 234, 240), (18, 25, 2, 2))
                elif iid == "crimson_warplate":
                    pygame.draw.rect(bust, (252, 202, 58), (17, 26, 4, 2))
                rect = bust.get_bounding_rect()
                surf = bust.subsurface(rect).copy() if rect.width > 0 else bust

        elif iid in CARD_ART_GRIDS:
            surf = grid_to_surface(CARD_ART_GRIDS[iid], ART_PALETTE, scale=1, outline=True)

        if surf is None:
            fallback_k = "relic" if slot == "relic" else ("armor" if slot == "armor" else "potion")
            surf = grid_to_surface(CARD_ART_GRIDS[fallback_k], ART_PALETTE, scale=1, outline=True)

        # Saubere Nearest-Neighbor-Skalierung exakt auf Wunschgröße
        bw, bh = max(1, surf.get_width()), max(1, surf.get_height())
        mult = max(1, int(size // max(bw, bh)))
        if bw * mult <= size and bh * mult <= size and mult >= 2:
            scaled = pygame.transform.scale(surf, (bw * mult, bh * mult))
        else:
            scaled = fit_icon_box(surf, size)

        self._item_icon_cache[key] = scaled
        return scaled
