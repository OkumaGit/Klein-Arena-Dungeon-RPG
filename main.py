"""Rundenbasiertes Dungeon-RPG 'Klein Arena — Dungeon' (Konsolen-Version & Kernlogik).

Implementiert im Klein-Arena-Dungeon-Stil:
- Etagenbasierte Runs mit fester Gegner-Abfolge vom schwächsten Monster bis zum Etagen-Boss;
- Rüstungs-Balken (Armor) zusätzlich zu HP für Held und Gegner (absorbiert Schaden,
  regeneriert bei Schild-Siegen);
- Roguelite-Kartenwahl (1 aus 3 Run-Verstärkungen) nach jedem abgeschlossenen Raum;
- Permanente Helden-Upgrades gegen gesammelte XP im Trainings-Menü.
"""

import json
import os
import random
import sys
import time

# Sicherstellen, dass das lokale Modul game_data aus jedem Arbeitsverzeichnis gefunden wird.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from game_data import (  # noqa: E402
    ACTION_ORDER,
    ACTIONS,
    ARENA_RANKS,
    BUILD_NAMES,
    BUILD_SETS,
    DUNGEON_FLOOR_SEQUENCE,
    ENEMY_TEMPLATES,
    FLOOR_SEQUENCES,
    FLOOR_THEMES,
    MAX_HERO_LEVEL,
    MAX_TOTAL_UPGRADES,
    MAX_UPGRADE_RANK,
    RUN_LOOT_CARDS,
    SHOP_ITEMS,
    SLOT_NAMES,
    XP_UPGRADES,
)

SAVE_PATH = os.path.join(BASE_DIR, "savegame.json")
TAVERN_COST = 15


def get_tavern_cost(player):
    """Skaliert die Tavernen-Vollheilung fair mit dem freigeschalteten Etagen-Fortschritt (15G..60G)."""
    if not player:
        return TAVERN_COST
    unl = max(1, min(4, int(player.get("unlocked_floor", 1))))
    return TAVERN_COST + (unl - 1) * 15

# ANSI-Farben werden nur in interaktiven Terminals aktiviert.
USE_COLOR = False
ANSI_CODES = {
    "reset": "\033[0m",
    "bold": "\033[1m",
    "dim": "\033[2m",
    "red": "\033[91m",
    "green": "\033[92m",
    "yellow": "\033[93m",
    "blue": "\033[94m",
    "magenta": "\033[95m",
    "cyan": "\033[96m",
    "white": "\033[97m",
}


# ============================================================================
# ABSCHNITT 1. TERMINAL-OBERFLÄCHE UND SICHERE EINGABE
# ============================================================================

def setup_terminal():
    """Konfiguriert UTF-8 Ein-/Ausgabe und ANSI-Farbunterstützung unter Windows."""
    global USE_COLOR
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stdin, "reconfigure"):
        sys.stdin.reconfigure(encoding="utf-8", errors="replace")

    USE_COLOR = sys.stdout.isatty() and ("NO_COLOR" not in os.environ)
    if USE_COLOR and os.name == "nt":
        os.system("")


def c(text, color):
    """Färbt einen bereits formatierten Text ein, sofern ANSI-Farben aktiv sind."""
    if not USE_COLOR or color not in ANSI_CODES:
        return str(text)
    return f"{ANSI_CODES[color]}{text}{ANSI_CODES['reset']}"


def make_bar(current, maximum, width=16, color="green"):
    """Erzeugt eine Text-Leiste für HP oder Rüstung im Format [████░░░░] 60/100."""
    safe_max = max(1, int(maximum))
    safe_cur = max(0, min(int(current), safe_max))
    filled = int(round((safe_cur / safe_max) * width))
    bar_text = ("█" * filled) + ("░" * (width - filled))
    return f"[{c(bar_text, color)}] {safe_cur}/{safe_max}"


def print_divider(char="─", width=70):
    """Gibt eine horizontale Trennlinie aus."""
    print(c(char * width, "dim"))


def print_header(title):
    """Gibt eine eingerahmte Überschrift aus."""
    print()
    print(c("═" * 70, "cyan"))
    print(c(f"  {title}", "bold"))
    print(c("═" * 70, "cyan"))


def pause_short(seconds=0.2):
    """Legt nur im interaktiven Terminal eine kurze Pause ein."""
    if sys.stdin.isatty() and seconds > 0:
        time.sleep(seconds)


def safe_input(prompt):
    """Liest sicher eine Zeile ein und beendet das Spiel sauber bei Strg+C / EOF."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print("\n" + c("Klein Arena wird beendet. Bis zum nächsten Mal im Dungeon!", "yellow"))
        sys.exit(0)


def ask_int_choice(prompt, valid_numbers):
    """Fragt eine Ganzzahl aus einer erlaubten Menge ab, ohne bei Fehleingaben abzustürzen."""
    valid_set = set(valid_numbers)
    sorted_vals = ", ".join(str(v) for v in sorted(valid_set))
    while True:
        raw = safe_input(prompt).strip()
        if not raw:
            print(c(f"Eingabefehler: Bitte gib eine Zahl ein ({sorted_vals}).", "red"))
            continue
        try:
            value = int(raw)
        except ValueError:
            print(c(f"Eingabefehler: Zahl erwartet ({sorted_vals}), erhalten: '{raw}'.", "red"))
            continue
        if value not in valid_set:
            print(c(f"Eingabefehler: Ungültige Option ({sorted_vals}).", "red"))
            continue
        return value


# ============================================================================
# ABSCHNITT 2. SPIELERZUSTAND, RÜSTUNG, WERTE UND XP-UPGRADES
# ============================================================================

def copy_item(item):
    """Erstellt eine unabhängige Kopie eines Item-Dictionaries ohne externe Bibliotheken."""
    copied = dict(item)
    if "bonuses" in item:
        copied["bonuses"] = {
            stance: dict(vals) for stance, vals in item["bonuses"].items()
        }
    return copied


def get_item_by_id(item_id):
    """Gibt die Gegenstandsvorlage aus dem Shop anhand ihrer ID zurück (oder None)."""
    for item in SHOP_ITEMS:
        if item["id"] == item_id:
            return item
    return None


def get_floor_enemy_sequence(floor):
    """Liefert die 6 einzigartigen Gegner-IDs für die jeweilige Etage (ab Etage 5 endlos variiert)."""
    fl = max(1, int(floor))
    if fl in FLOOR_SEQUENCES:
        return list(FLOOR_SEQUENCES[fl])
    # Endlos-Modus ab Etage 5: rotiert Etage 2..4 thematisch durch
    mapped = ((fl - 2) % 3) + 2
    return list(FLOOR_SEQUENCES[mapped])


def get_floor_theme(floor):
    """Name des jeweiligen Etagen-Bioms."""
    fl = max(1, int(floor))
    if fl in FLOOR_THEMES:
        return FLOOR_THEMES[fl]
    mapped = ((fl - 2) % 3) + 2
    return f"Abgrund {fl}: {FLOOR_THEMES[mapped]}"


def discovery_key(floor, room_index):
    return f"{int(floor)}:{int(room_index) + 1}"


def mark_enemy_discovered(player, floor, room_index, enemy_id):
    """Speichert, dass der Spieler diesen Gegner / Raum im Dungeon tatsächlich erreicht hat."""
    disc = player.setdefault("discovered_enemies", [])
    rk = discovery_key(floor, room_index)
    if rk not in disc:
        disc.append(rk)
    if enemy_id and enemy_id not in disc:
        disc.append(enemy_id)


def is_enemy_discovered(player, floor, room_index, enemy_id=None):
    """Prüft, ob der Gegner für das Dungeon- & Intermission-Preview bereits entdeckt wurde."""
    disc = player.get("discovered_enemies", [])
    if discovery_key(floor, room_index) in disc:
        return True
    # Etagen 1..4 haben komplett einzigartige IDs, ab Etage 5 zählt exakt der Raumschlüssel
    if int(floor) <= 4 and enemy_id and enemy_id in disc:
        return True
    return False


def get_enemy_template_by_id(enemy_id):
    """Gibt die Gegner-Vorlage anhand ihrer ID zurück."""
    for tpl in ENEMY_TEMPLATES:
        if tpl["id"] == enemy_id:
            return tpl
    return ENEMY_TEMPLATES[0]


def make_empty_run_buffs():
    """Erzeugt ein leeres Dictionary für temporäre Run-Verstärkungen."""
    return {
        "stats": {stance: {"atk": 0, "def": 0} for stance in ACTION_ORDER},
        "max_armor_bonus": 0,
        "applied_cards": [],
    }


def _apply_upgrades_to_base_stats(player):
    """Berechnet Basis-HP, Basis-Rüstung und Basis-Stats exakt aus player['upgrades']."""
    u = player.get("upgrades", {})
    r_vit = int(u.get("vitality", 0))
    r_arm = int(u.get("armor_craft", 0))
    r_swd = int(u.get("sword_mastery", 0))
    r_shd = int(u.get("shield_mastery", 0))
    r_mag = int(u.get("magic_mastery", 0))

    player["base_max_hp"] = 100 + r_vit * 15
    player["base_max_armor"] = 25 + r_arm * 10 + r_shd * 4
    player["base_stats"] = {
        "sword": {"atk": 15 + r_swd * 2, "def": 5 + r_swd * 1},
        "shield": {"atk": 8 + r_shd * 1, "def": 14 + r_shd * 2},
        "magic": {"atk": 18 + r_mag * 2, "def": 3 + r_mag * 1},
    }


def ensure_player_schema(player):
    """Ergänzt fehlende Felder aus älteren Spielständen (100% Abwärtskompatibilität inkl. Cap-Migration)."""
    player.setdefault("wins", 0)
    player.setdefault("boss_wins", 0)
    player.setdefault("base_max_armor", 25)
    player.setdefault("max_armor", player["base_max_armor"])
    player.setdefault("armor", player["max_armor"])
    player.setdefault("unlocked_floor", 1)
    player.setdefault("best_floor", 1)
    player.setdefault("best_room", 0)
    if "discovered_enemies" not in player:
        migrated = []
        bf = max(1, int(player.get("best_floor", 1)))
        br = max(0, int(player.get("best_room", 0)))
        for f in range(1, bf + 1):
            seq = get_floor_enemy_sequence(f)
            limit = len(seq) if f < bf else min(len(seq), br)
            for r_i in range(limit):
                migrated.append(discovery_key(f, r_i))
                if f <= 4:
                    migrated.append(seq[r_i])
        player["discovered_enemies"] = migrated
    upgrades = player.setdefault("upgrades", {})
    refunded_cap_xp = 0
    for cfg in XP_UPGRADES:
        uid = cfg["id"]
        upgrades.setdefault(uid, 0)
        while upgrades[uid] > MAX_UPGRADE_RANK:
            upgrades[uid] -= 1
            refunded_cap_xp += cfg["base_cost"] + upgrades[uid] * cfg["cost_step"]

    while sum(upgrades.values()) > MAX_TOTAL_UPGRADES:
        # Überschüssige Ränge fair vom höchsten Rang abbauen und XP erstatten
        top_cfg = max(XP_UPGRADES, key=lambda c_it: upgrades.get(c_it["id"], 0))
        uid = top_cfg["id"]
        if upgrades[uid] <= 0:
            break
        upgrades[uid] -= 1
        refunded_cap_xp += top_cfg["base_cost"] + upgrades[uid] * top_cfg["cost_step"]

    if refunded_cap_xp > 0:
        player["xp"] = player.get("xp", 0) + refunded_cap_xp
        _apply_upgrades_to_base_stats(player)

    player["level"] = min(MAX_HERO_LEVEL, 1 + sum(upgrades.values()))
    player.setdefault("xp_to_next", get_cheapest_upgrade_cost(player))
    return player


def create_player(name):
    """Erstellt das Start-Dictionary für den Spielerzustand."""
    clean_name = name.strip() or "Wanderer"
    starter_potion = get_item_by_id("heal_potion")
    inventory = [copy_item(starter_potion)] if starter_potion else []

    player = {
        "name": clean_name,
        "level": 1,
        "xp": 0,
        "xp_to_next": 45,
        "hp": 100,
        "max_hp": 100,
        "base_max_hp": 100,
        "armor": 25,
        "max_armor": 25,
        "base_max_armor": 25,
        "gold": 50,
        "base_stats": {
            "sword": {"atk": 15, "def": 5},
            "shield": {"atk": 8, "def": 14},
            "magic": {"atk": 18, "def": 3},
        },
        "equipment": {
            "weapon": None,
            "armor": None,
            "relic": None,
        },
        "inventory": inventory,
        "upgrades": {cfg["id"]: 0 for cfg in XP_UPGRADES},
        "wins": 0,
        "boss_wins": 0,
        "unlocked_floor": 1,
        "best_floor": 1,
        "best_room": 0,
        "discovered_enemies": [],
    }
    sync_and_get_stats(player)
    return player


def get_arena_rank(wins):
    """Ermittelt den Gladiatorenrang anhand der bisherigen Siege."""
    rank_title = ARENA_RANKS[0][1]
    for min_wins, title in ARENA_RANKS:
        if wins >= min_wins:
            rank_title = title
    return rank_title


def get_upgrade_cost(player, upgrade_id):
    """Berechnet die aktuellen XP-Kosten für das nächste Level eines Upgrades."""
    upgrades = player.get("upgrades", {})
    rank = upgrades.get(upgrade_id, 0)
    for cfg in XP_UPGRADES:
        if cfg["id"] == upgrade_id:
            return cfg["base_cost"] + rank * cfg["cost_step"]
    return 999


def get_total_upgrades_count(player):
    """Gibt die Summe aller aktuell investierten Runen-Upgrades zurück (0..MAX_TOTAL_UPGRADES)."""
    return sum(int(v) for v in player.get("upgrades", {}).values())


def get_cheapest_upgrade_cost(player):
    """Gibt die niedrigsten verfügbaren XP-Upgrade-Kosten zurück (für HUD-Fortschritt)."""
    if get_total_upgrades_count(player) >= MAX_TOTAL_UPGRADES:
        return 0
    avail_costs = [
        get_upgrade_cost(player, cfg["id"])
        for cfg in XP_UPGRADES
        if player.get("upgrades", {}).get(cfg["id"], 0) < MAX_UPGRADE_RANK
    ]
    return min(avail_costs) if avail_costs else 0


def can_afford_any_upgrade(player):
    """Gibt True zurück, wenn noch ein Upgrade frei ist und die XP dafür reichen."""
    if get_total_upgrades_count(player) >= MAX_TOTAL_UPGRADES:
        return False
    cheapest = get_cheapest_upgrade_cost(player)
    return cheapest > 0 and player.get("xp", 0) >= cheapest


RESPEC_COST = 500


def get_total_invested_xp(player):
    """Berechnet die gesamte bisher in XP-Upgrades investierte XP-Summe."""
    upgrades = player.get("upgrades", {})
    total = 0
    for cfg in XP_UPGRADES:
        r = int(upgrades.get(cfg["id"], 0))
        if r > 0:
            total += r * cfg["base_cost"] + (r * (r - 1) // 2) * cfg["cost_step"]
    return total


def reset_xp_upgrades_action(player):
    """Setzt alle gekauften XP-Upgrades für 500 Gold zurück und erstattet 100% der XP."""
    ensure_player_schema(player)
    total_ranks = sum(int(v) for v in player.get("upgrades", {}).values())
    if total_ranks <= 0:
        return False, "Keine gekauften Upgrades zum Zurücksetzen vorhanden.", 0
    if player.get("gold", 0) < RESPEC_COST:
        return False, f"Nicht genug Gold ({RESPEC_COST}G benötigt, vorhanden: {player.get('gold', 0)}G).", 0

    refund_xp = get_total_invested_xp(player)
    player["gold"] -= RESPEC_COST
    player["xp"] += refund_xp
    player["upgrades"] = {cfg["id"]: 0 for cfg in XP_UPGRADES}
    player["level"] = 1
    player["base_max_hp"] = 100
    player["base_max_armor"] = 25
    player["base_stats"] = {
        "sword": {"atk": 15, "def": 5},
        "shield": {"atk": 8, "def": 14},
        "magic": {"atk": 18, "def": 3},
    }
    sync_and_get_stats(player)
    return True, f"Werte zurückgesetzt: +{refund_xp} XP erstattet (-{RESPEC_COST}G)!", refund_xp


def purchase_xp_upgrade(player, upgrade_id):
    """Kauft ein permanentes Helden-Upgrade mit gesammelter XP."""
    ensure_player_schema(player)
    cfg = None
    for entry in XP_UPGRADES:
        if entry["id"] == upgrade_id:
            cfg = entry
            break
    if cfg is None:
        return False, "Unbekanntes Upgrade."

    cur_rank = int(player["upgrades"].get(upgrade_id, 0))
    if cur_rank >= MAX_UPGRADE_RANK:
        return False, f"{cfg['name']} hat bereits den maximalen Rang ({MAX_UPGRADE_RANK}/{MAX_UPGRADE_RANK})!"
    if get_total_upgrades_count(player) >= MAX_TOTAL_UPGRADES:
        return False, f"Maximalstufe {MAX_HERO_LEVEL} ({MAX_TOTAL_UPGRADES}/{MAX_TOTAL_UPGRADES} Runen) erreicht! Nutze Zurücksetzen ({RESPEC_COST}G) zum Umskillen."

    cost = get_upgrade_cost(player, upgrade_id)
    if player["xp"] < cost:
        return False, f"Nicht genug XP! Benötigt: {cost} XP, vorhanden: {player['xp']} XP."

    player["xp"] -= cost
    player["upgrades"][upgrade_id] = cur_rank + 1
    player["level"] = min(MAX_HERO_LEVEL, 1 + get_total_upgrades_count(player))

    if upgrade_id == "vitality":
        player["base_max_hp"] += 15
        player["hp"] += 15
    elif upgrade_id == "armor_craft":
        player["base_max_armor"] += 10
        player["armor"] += 10
    elif upgrade_id == "sword_mastery":
        player["base_stats"]["sword"]["atk"] += 2
        player["base_stats"]["sword"]["def"] += 1
    elif upgrade_id == "shield_mastery":
        player["base_stats"]["shield"]["atk"] += 1
        player["base_stats"]["shield"]["def"] += 2
        player["base_max_armor"] += 4
        player["armor"] += 4
    elif upgrade_id == "magic_mastery":
        player["base_stats"]["magic"]["atk"] += 2
        player["base_stats"]["magic"]["def"] += 1

    sync_and_get_stats(player)
    rank_now = player["upgrades"][upgrade_id]
    return True, f"{cfg['name']} auf Rang {rank_now}/{MAX_UPGRADE_RANK} verbessert (-{cost} XP)!"


def get_active_set_bonuses(player):
    """Zählt angelegte Gegenstände pro Build und bestimmt aktive Set-Boni."""
    counts = {"berserk": 0, "tank": 0, "mage": 0}
    for item in player["equipment"].values():
        if item is not None:
            build = item.get("build")
            if build in counts:
                counts[build] += 1

    set_bonuses = {stance: {"atk": 0, "def": 0} for stance in ACTION_ORDER}
    set_hp_bonus = 0
    set_armor_bonus = 0
    passive_key = None
    set_lines = []

    for build_key, set_cfg in BUILD_SETS.items():
        cnt = counts[build_key]
        if cnt == 0:
            continue

        tier_key = "3" if cnt >= 3 else ("2" if cnt >= 2 else None)
        if tier_key is None:
            set_lines.append(f"{set_cfg['title']} ({cnt}/3) — noch 1 Teil für den Set-Bonus")
            continue

        tier = set_cfg[tier_key]
        for stance, vals in tier["bonuses"].items():
            set_bonuses[stance]["atk"] += vals.get("atk", 0)
            set_bonuses[stance]["def"] += vals.get("def", 0)
        set_hp_bonus += tier.get("max_hp_bonus", 0)
        set_armor_bonus += tier.get("max_armor_bonus", 0)
        if tier.get("passive"):
            passive_key = tier["passive"]
        set_lines.append(f"{set_cfg['title']} ({cnt}/3): {tier['desc']}")

    return {
        "counts": counts,
        "bonuses": set_bonuses,
        "set_hp_bonus": set_hp_bonus,
        "set_armor_bonus": set_armor_bonus,
        "passive": passive_key,
        "set_lines": set_lines,
    }


def sync_and_get_stats(player, run_buffs=None):
    """Berechnet Gesamtwerte, max_hp und max_armor (inkl. optionaler Run-Buffs) neu."""
    ensure_player_schema(player)
    set_info = get_active_set_bonuses(player)
    equip_bonuses = {stance: {"atk": 0, "def": 0} for stance in ACTION_ORDER}
    equip_hp_bonus = 0
    equip_armor_bonus = 0

    for item in player["equipment"].values():
        if item is None:
            continue
        equip_hp_bonus += item.get("max_hp_bonus", 0)
        equip_armor_bonus += item.get("max_armor_bonus", 0)
        item_bonuses = item.get("bonuses", {})
        for stance in ACTION_ORDER:
            s_bonus = item_bonuses.get(stance, {})
            equip_bonuses[stance]["atk"] += s_bonus.get("atk", 0)
            equip_bonuses[stance]["def"] += s_bonus.get("def", 0)

    run_stats = (run_buffs or {}).get("stats", {})
    run_armor_bonus = (run_buffs or {}).get("max_armor_bonus", 0)

    total_stats = {}
    bonus_totals = {}
    for stance in ACTION_ORDER:
        r_atk = run_stats.get(stance, {}).get("atk", 0)
        r_def = run_stats.get(stance, {}).get("def", 0)
        b_atk = equip_bonuses[stance]["atk"] + set_info["bonuses"][stance]["atk"] + r_atk
        b_def = equip_bonuses[stance]["def"] + set_info["bonuses"][stance]["def"] + r_def
        bonus_totals[stance] = {"atk": b_atk, "def": b_def}
        total_stats[stance] = {
            "atk": max(1, player["base_stats"][stance]["atk"] + b_atk),
            "def": max(0, player["base_stats"][stance]["def"] + b_def),
        }

    player["max_hp"] = max(20, player["base_max_hp"] + equip_hp_bonus + set_info["set_hp_bonus"])
    player["max_armor"] = max(
        10,
        player["base_max_armor"] + equip_armor_bonus + set_info["set_armor_bonus"] + run_armor_bonus,
    )
    if player["hp"] > 0:
        player["hp"] = max(1, min(player["hp"], player["max_hp"]))
    player["armor"] = max(0, min(player["armor"], player["max_armor"]))
    player["xp_to_next"] = get_cheapest_upgrade_cost(player)

    return {
        "stats": total_stats,
        "bonus_totals": bonus_totals,
        "passive": set_info["passive"],
        "set_lines": set_info["set_lines"],
    }


def format_signed(value):
    """Formatiert einen Stat-Modifikator mit Vorzeichen (+/-)."""
    return f"+{value}" if value >= 0 else str(value)


def format_item_bonuses(item):
    """Gibt eine kompakte Beschreibung der Gegenstandsboni zurück."""
    if item["slot"] == "consumable":
        ar = item.get("armor_restore", 0)
        extra = f", +{ar} Rüstung" if ar > 0 else ""
        return f"Heilt +{item.get('heal', 0)} HP{extra}"

    parts = []
    bonuses = item.get("bonuses", {})
    for stance in ACTION_ORDER:
        st_bonus = bonuses.get(stance, {})
        atk = st_bonus.get("atk", 0)
        dfn = st_bonus.get("def", 0)
        stance_name = ACTIONS[stance]["name"]
        if atk != 0:
            parts.append(f"{format_signed(atk)} {stance_name}-ATK")
        if dfn != 0:
            parts.append(f"{format_signed(dfn)} {stance_name}-DEF")
    hp_bonus = item.get("max_hp_bonus", 0)
    if hp_bonus != 0:
        parts.append(f"{format_signed(hp_bonus)} Max. HP")
    armor_bonus = item.get("max_armor_bonus", 0)
    if armor_bonus != 0:
        parts.append(f"{format_signed(armor_bonus)} Rüstung")
    return ", ".join(parts) if parts else "Keine Boni"


def print_character_sheet(player):
    """Zeigt das detaillierte Charakterblatt inkl. Rüstung, Upgrades und Set-Boni."""
    calc = sync_and_get_stats(player)
    stats = calc["stats"]
    bonuses = calc["bonus_totals"]
    rank = get_arena_rank(player["wins"])

    print_header(f"KÄMPFERPROFIL: {player['name']} ({rank})")
    print(
        f"  Stufe: {c(player['level'], 'yellow')}   "
        f"Siege: {c(player['wins'], 'green')} (Bosse: {c(player['boss_wins'], 'magenta')})   "
        f"Gold: {c(player['gold'], 'yellow')}   "
        f"Freie XP: {c(player['xp'], 'cyan')}"
    )
    print(f"  Leben:   {make_bar(player['hp'], player['max_hp'], 18, 'green')}")
    print(f"  Rüstung: {make_bar(player['armor'], player['max_armor'], 18, 'blue')}")
    print(
        f"  Rekord:  Etage {c(player['best_floor'], 'yellow')}, "
        f"Raum {c(player['best_room'], 'cyan')}/{len(DUNGEON_FLOOR_SEQUENCE)}  "
        f"(Freigeschaltet bis Etage {player['unlocked_floor']})"
    )

    print()
    print(c("  Kampfstil-Werte (Basis + Ausrüstung/Set = Gesamt):", "bold"))
    print_divider()
    header_col = f"  {'Stil':<10} {'Basis ATK/DEF':<15} {'Bonus ATK/DEF':<16} {'Gesamt ATK/DEF':<15}"
    print(c(header_col, "dim"))
    for stance in ACTION_ORDER:
        s_name = f"{ACTIONS[stance]['name']:<10}"
        b = player["base_stats"][stance]
        bon = bonuses[stance]
        tot = stats[stance]
        base_str = f"{b['atk']:>2} / {b['def']:<2}"
        bon_str = f"{format_signed(bon['atk']):>3} / {format_signed(bon['def']):<3}"
        tot_str = f"{tot['atk']:>2} / {tot['def']:<2}"
        print(
            f"  {c(s_name, 'cyan')} "
            f"{base_str:<15} "
            f"{bon_str:<16} "
            f"{c(f'{tot_str:<15}', 'bold')}"
        )

    print()
    print(c("  Angelegte Ausrüstung:", "bold"))
    for slot_key in ("weapon", "armor", "relic"):
        slot_label = f"{SLOT_NAMES[slot_key]:<10}"
        item = player["equipment"].get(slot_key)
        if item is None:
            print(f"    • {slot_label}: {c('[Leer]', 'dim')}")
        else:
            b_tag = BUILD_NAMES.get(item.get("build", "hybrid"), "Allgemein")
            print(
                f"    • {slot_label}: {c(item['name'], 'green')} "
                f"[{b_tag}] ({format_item_bonuses(item)})"
            )

    if calc["set_lines"]:
        print()
        print(c("  Build-Synergien:", "bold"))
        for line in calc["set_lines"]:
            color = "magenta" if "(3/3)" in line else ("yellow" if "(2/3)" in line else "dim")
            print(f"    ► {c(line, color)}")


# ============================================================================
# ABSCHNITT 3. GEGNERSKALIERUNG (ETAGE & RAUM), RÜSTUNG & KAMPFFORMELN
# ============================================================================

def create_dungeon_enemy(floor, room_index):
    """Erzeugt den einzigartigen Gegner für (Etage, Raum 0..5) von schwach bis Etagen-Boss."""
    seq = get_floor_enemy_sequence(floor)
    idx = max(0, min(room_index, len(seq) - 1))
    enemy_id = seq[idx]
    template = get_enemy_template_by_id(enemy_id)

    # Etage 1..4 haben handbalancierte Templates; ab Etage 5 skaliert das Niveau streng über Etage 4!
    if floor in FLOOR_SEQUENCES:
        stat_src = template
        endless_step = 0
    else:
        stat_src = get_enemy_template_by_id(FLOOR_SEQUENCES[4][idx])
        endless_step = max(1, int(floor) - 4)

    hp_mult = 1.0 + 0.24 * endless_step
    armor_mult = 1.0 + 0.22 * endless_step
    reward_mult = 1.0 + 0.25 * endless_step

    max_idx = max(range(len(ACTION_ORDER)), key=lambda i: template["weights"][i])
    favored_stance = ACTION_ORDER[max_idx]

    scaled_stats = {}
    for stance in ACTION_ORDER:
        atk_step = 5 if stance == favored_stance else 4
        scaled_stats[stance] = {
            "atk": stat_src["stats"][stance]["atk"] + atk_step * endless_step,
            "def": stat_src["stats"][stance]["def"] + 2 * endless_step,
        }

    max_hp = int(round(stat_src["base_hp"] * hp_mult))
    max_armor = int(round(stat_src.get("base_armor", 12) * armor_mult))
    gold_min = int(round(stat_src["gold_range"][0] * reward_mult))
    gold_max = int(round(stat_src["gold_range"][1] * reward_mult))
    xp_min = int(round(stat_src["xp_range"][0] * reward_mult))
    xp_max = int(round(stat_src["xp_range"][1] * reward_mult))
    ename = template["name"] if floor in FLOOR_SEQUENCES else f"Abgrund-{template['name']} +{floor - 4}"

    return {
        "id": template["id"],
        "name": ename,
        "tier": template["tier"],
        "floor": floor,
        "room_num": idx + 1,
        "difficulty_label": "Etagen-Boss" if template["is_boss"] else f"Etage {floor} • Raum {idx + 1}",
        "is_boss": template["is_boss"],
        "hp": max_hp,
        "max_hp": max_hp,
        "armor": max_armor,
        "max_armor": max_armor,
        "weights": list(template["weights"]),
        "tendency": template["tendency"],
        "stats": scaled_stats,
        "gold_range": (gold_min, gold_max),
        "xp_range": (xp_min, xp_max),
        "telegraphs": dict(template["telegraphs"]),
        "desc": template["desc"],
    }


def apply_damage_with_armor(target, total_dmg, pierce_armor_ratio=0.0):
    """Wendet Schaden erst auf Rüstung und anschließend auf HP an.

    Gibt (armor_dmg, hp_dmg) zurück. Bei pierce_armor_ratio > 0 geht ein Teil direkt auf HP.
    """
    dmg = max(0, int(total_dmg))
    if dmg <= 0:
        return 0, 0

    direct_hp = int(round(dmg * max(0.0, min(1.0, pierce_armor_ratio))))
    normal_dmg = dmg - direct_hp

    cur_armor = max(0, int(target.get("armor", 0)))
    armor_absorbed = min(cur_armor, normal_dmg)
    target["armor"] = cur_armor - armor_absorbed

    overflow = normal_dmg - armor_absorbed
    hp_dmg = direct_hp + overflow
    target["hp"] = max(0, int(target["hp"]) - hp_dmg)
    return armor_absorbed, hp_dmg


def roll_loot_choices(count=3):
    """Zieht 3 unterschiedliche Roguelite-Beutekarten nach einem Raumsieg."""
    k = min(count, len(RUN_LOOT_CARDS))
    return [dict(card) for card in random.sample(RUN_LOOT_CARDS, k=k)]


def apply_run_loot_card(player, run_buffs, card, floor=1):
    """Wendet eine gewählte Beutekarte auf den aktuellen Dungeon-Run an."""
    cid = card["id"]
    run_buffs["applied_cards"].append(card["name"])

    if cid == "field_mend":
        hp_gain = max(12, int(round(player["max_hp"] * 0.35)))
        ar_gain = max(8, int(round(player["max_armor"] * 0.60)))
        old_hp, old_ar = player["hp"], player["armor"]
        player["hp"] = min(player["max_hp"], player["hp"] + hp_gain)
        player["armor"] = min(player["max_armor"], player["armor"] + ar_gain)
        return f"+{player['hp'] - old_hp} HP und +{player['armor'] - old_ar} Rüstung wiederhergestellt!"

    if cid == "aegis_plate":
        ar_bon = 14 + max(0, int(floor) - 1) * 5
        run_buffs["max_armor_bonus"] += ar_bon
        sync_and_get_stats(player, run_buffs)
        player["armor"] = player["max_armor"]
        return f"+{ar_bon} Max. Rüstung (Run) — Rüstung voll ({player['armor']}/{player['max_armor']})!"

    if cid == "blood_whetstone":
        run_buffs["stats"]["sword"]["atk"] += 4
        sync_and_get_stats(player, run_buffs)
        return "+4 Schwert-ATK für diesen Dungeon-Run!"

    if cid == "bastion_sigil":
        run_buffs["stats"]["shield"]["atk"] += 3
        run_buffs["stats"]["shield"]["def"] += 4
        sync_and_get_stats(player, run_buffs)
        player["armor"] = min(player["max_armor"], player["armor"] + 10)
        return "+3 Schild-ATK, +4 Schild-DEF & +10 Rüstung (Run)!"

    if cid == "astral_spark":
        run_buffs["stats"]["magic"]["atk"] += 4
        run_buffs["stats"]["magic"]["def"] += 2
        sync_and_get_stats(player, run_buffs)
        return "+4 Magie-ATK & +2 Magie-DEF für diesen Run!"

    if cid == "gladiator_fervor":
        for st in ACTION_ORDER:
            run_buffs["stats"][st]["atk"] += 2
        sync_and_get_stats(player, run_buffs)
        return "+2 ATK auf alle drei Kampfstile für diesen Run!"

    if cid == "alchemy_stash":
        pot_id = "greater_heal_potion" if int(floor) >= 3 else "heal_potion"
        pot = get_item_by_id(pot_id)
        if pot:
            player["inventory"].append(copy_item(pot))
        old_hp = player["hp"]
        heal_amt = max(20, int(round(player["max_hp"] * 0.20)))
        player["hp"] = min(player["max_hp"], player["hp"] + heal_amt)
        return f"{pot['name'] if pot else 'Heiltrank'} gefunden & +{player['hp'] - old_hp} HP geheilt!"

    if cid == "gold_hoard":
        bonus_gold = 25 + max(0, floor - 1) * 10
        player["gold"] += bonus_gold
        old_ar = player["armor"]
        player["armor"] = min(player["max_armor"], player["armor"] + 12)
        return f"+{bonus_gold} Gold eingesammelt & +{player['armor'] - old_ar} Rüstung!"

    return f"Karte angewendet: {card['name']}"


def roll_enemy_intent(enemy, blocked_moves=None):
    """Wählt den Zug des Gegners nach KI-Gewichtung (ohne gesperrte Aktionen) und gibt zu 35% einen Hinweis."""
    blocked = blocked_moves or {}
    eff_weights = [
        0 if blocked.get(action, 0) > 0 else max(1, int(w))
        for action, w in zip(ACTION_ORDER, enemy["weights"])
    ]
    if sum(eff_weights) <= 0:
        eff_weights = [1, 1, 1]

    if random.random() < 0.35:
        favored_move = random.choices(ACTION_ORDER, weights=eff_weights, k=1)[0]
        telegraph = enemy["telegraphs"].get(favored_move)
        boosted_weights = [
            0 if blocked.get(action, 0) > 0 else (80 if action == favored_move else 10)
            for action in ACTION_ORDER
        ]
        if sum(boosted_weights) <= 0:
            boosted_weights = eff_weights
        enemy_move = random.choices(ACTION_ORDER, weights=boosted_weights, k=1)[0]
        return enemy_move, telegraph

    enemy_move = random.choices(ACTION_ORDER, weights=eff_weights, k=1)[0]
    return enemy_move, None


def resolve_rps(player_move, enemy_move):
    """Bestimmt den Ausgang einer Klein-Arena-RPS-Runde: 'win', 'lose' oder 'tie'."""
    if player_move == enemy_move:
        return "tie"
    if ACTIONS[player_move]["beats"] == enemy_move:
        return "win"
    return "lose"


def calc_win_damage(winner_atk, loser_def, ignore_def=False):
    """Schadensformel für den Rundensieger: max(3, winner_atk - loser_def // 2)."""
    effective_def = 0 if ignore_def else (loser_def // 2)
    return max(3, winner_atk - effective_def)


def calc_tie_damage(move_atk):
    """Streifschaden bei Unentschieden: 30% des Angriffs (mindestens 3)."""
    return max(3, int(round(move_atk * 0.30)))


def get_consumables_summary(player):
    """Gruppiert Verbrauchsgegenstände im Inventar nach ID zur übersichtlichen Auswahl."""
    grouped = {}
    for idx, item in enumerate(player["inventory"]):
        if item.get("slot") != "consumable":
            continue
        item_id = item["id"]
        if item_id not in grouped:
            grouped[item_id] = {
                "item": item,
                "count": 0,
                "first_index": idx,
            }
        grouped[item_id]["count"] += 1
    return list(grouped.values())


# ============================================================================
# ABSCHNITT 4. KONSOLEN-DUNGEON (ETAGEN-RUNS) UND XP-TRAINING
# ============================================================================

def print_enemy_inspect(enemy):
    """Zeigt Werte und Kampftendenz des Gegners an, ohne die Runde zu verbrauchen."""
    print_divider()
    print(c(f"  Analyse: {enemy['name']} [{enemy['difficulty_label']}]", "yellow"))
    print(f"  {enemy['desc']}")
    print(f"  Verhalten: {c(enemy['tendency'], 'cyan')}")
    print(f"  Rüstung: {enemy['armor']}/{enemy['max_armor']} | HP: {enemy['hp']}/{enemy['max_hp']}")
    for stance in ACTION_ORDER:
        st = enemy["stats"][stance]
        s_name = f"{ACTIONS[stance]['name']:<8}"
        print(f"    • {s_name}: ATK {st['atk']:<3} | DEF {st['def']}")
    print_divider()


def run_room_battle(player, enemy, run_buffs):
    """Führt den rundenbasierten Raumkampf mit Rüstungs-Mechanik durch."""
    print_header(f"ETAGE {enemy['floor']} • RAUM {enemy['room_num']}/{len(DUNGEON_FLOOR_SEQUENCE)}: {enemy['name']}")
    print(f"  {enemy['desc']}")
    print(f"  Gegnertaktik: {c(enemy['tendency'], 'cyan')}")

    round_num = 1
    win_streak = 0
    enemy_history = []

    while player["hp"] > 0 and enemy["hp"] > 0:
        calc = sync_and_get_stats(player, run_buffs)
        p_stats = calc["stats"]
        passive = calc["passive"]

        e_move, telegraph = roll_enemy_intent(enemy)

        while True:
            print()
            print_divider("═")
            streak_txt = f" | Kombo: {c(f'x{win_streak}', 'magenta')}" if win_streak >= 1 else ""
            print(f"  {c(f'Runde {round_num}', 'bold')}{streak_txt}")
            print(
                f"  Du ({player['name']}):   HP {make_bar(player['hp'], player['max_hp'], 12, 'green')}  "
                f"RÜST {make_bar(player['armor'], player['max_armor'], 10, 'blue')}"
            )
            print(
                f"  {enemy['name']:<16} HP {make_bar(enemy['hp'], enemy['max_hp'], 12, 'red')}  "
                f"RÜST {make_bar(enemy['armor'], enemy['max_armor'], 10, 'cyan')}"
            )
            if enemy_history:
                recent = ", ".join(ACTIONS[m]["name"] for m in enemy_history[-4:])
                print(f"  Letzte Züge des Gegners: {c(recent, 'dim')}")
            if telegraph:
                print(f"  {c('► Hinweis:', 'yellow')} {c(telegraph, 'yellow')}")

            consumables = get_consumables_summary(player)
            potion_total = sum(entry["count"] for entry in consumables)

            print()
            print("  Wähle deine Aktion:")
            print(
                f"    1 — Schwert (ATK {p_stats['sword']['atk']:>2} / DEF {p_stats['sword']['def']:>2}) "
                f"{c('[schlägt Magie]', 'dim')}"
            )
            print(
                f"    2 — Schild  (ATK {p_stats['shield']['atk']:>2} / DEF {p_stats['shield']['def']:>2}) "
                f"{c('[schlägt Schwert + lädt Rüstung]', 'dim')}"
            )
            print(
                f"    3 — Magie   (ATK {p_stats['magic']['atk']:>2} / DEF {p_stats['magic']['def']:>2}) "
                f"{c('[schlägt Schild]', 'dim')}"
            )
            print(f"    4 — Heiltrank benutzen (im Beutel: {potion_total})")
            print("    5 — Gegner inspizieren (kostet keinen Zug)")

            choice = ask_int_choice("  Dein Zug (1-5): ", [1, 2, 3, 4, 5])

            if choice == 5:
                print_enemy_inspect(enemy)
                continue

            if choice == 4:
                if not consumables:
                    print(c("  Du hast keine Heiltränke im Beutel!", "red"))
                    continue
                if player["hp"] >= player["max_hp"] and player["armor"] >= player["max_armor"]:
                    print(c("  HP und Rüstung sind bereits voll!", "yellow"))
                    continue

                chosen_entry = consumables[0]
                if len(consumables) > 1:
                    print("  Welchen Trank möchtest du trinken?")
                    for idx, entry in enumerate(consumables, start=1):
                        it = entry["item"]
                        print(f"    {idx} — {it['name']} (+{it['heal']} HP, +{it.get('armor_restore', 0)} Rüst.) — {entry['count']}x")
                    print("    0 — Abbrechen")
                    p_choice = ask_int_choice(
                        f"  Auswahl (0-{len(consumables)}): ",
                        list(range(0, len(consumables) + 1)),
                    )
                    if p_choice == 0:
                        continue
                    chosen_entry = consumables[p_choice - 1]

                potion = player["inventory"].pop(chosen_entry["first_index"])
                before_hp, before_ar = player["hp"], player["armor"]
                player["hp"] = min(player["max_hp"], player["hp"] + potion["heal"])
                player["armor"] = min(player["max_armor"], player["armor"] + potion.get("armor_restore", 0))
                win_streak = 0

                best_def = max(s["def"] for s in p_stats.values())
                graze = max(2, (enemy["stats"][e_move]["atk"] - best_def // 2) // 3)
                g_ar, g_hp = apply_damage_with_armor(player, graze)
                enemy_history.append(e_move)

                print()
                print(
                    c(
                        f"  Du trinkst '{potion['name']}': +{player['hp'] - before_hp} HP, "
                        f"+{player['armor'] - before_ar} Rüstung!",
                        "green",
                    )
                )
                print(
                    f"  {enemy['name']} streift dich mit '{ACTIONS[e_move]['name']}' "
                    f"({c(f'-{g_ar} Rüst.', 'blue')}, {c(f'-{g_hp} HP', 'red')})."
                )
                round_num += 1
                pause_short()
                break

            p_move = ACTION_ORDER[choice - 1]
            enemy_history.append(e_move)
            outcome = resolve_rps(p_move, e_move)

            p_label = ACTIONS[p_move]["name"]
            e_label = ACTIONS[e_move]["name"]
            print()
            print(f"  Dein Zug: {c(p_label, 'cyan')}  |  Gegnerzug: {c(e_label, 'yellow')}")

            if outcome == "win":
                win_streak += 1
                ignore_def = (passive == "mage_pierce" and p_move == "magic")
                pierce_ratio = 0.5 if ignore_def else 0.0
                base_dmg = calc_win_damage(
                    p_stats[p_move]["atk"],
                    enemy["stats"][e_move]["def"],
                    ignore_def=ignore_def,
                )
                combo_bonus = max(2, int(round(base_dmg * 0.20))) if win_streak >= 2 else 0
                total_dmg = base_dmg + combo_bonus
                extra_notes = []

                if ignore_def:
                    extra_notes.append("Astraler Rüstungsbruch!")
                if combo_bonus > 0:
                    extra_notes.append(f"Kombo x{win_streak}: +{combo_bonus} DMG")

                # Schild-Sieg regeneriert Rüstung im Dungeon-Stil!
                if p_move == "shield":
                    regen = min(14, max(4, p_stats["shield"]["def"] // 3))
                    if passive == "tank_thorns":
                        th_dmg = min(14, max(4, p_stats["shield"]["def"] // 4))
                        total_dmg += th_dmg
                        regen += 5
                        extra_notes.append(f"Bastions-Dornen: +{th_dmg} DMG")
                    before_ar = player["armor"]
                    player["armor"] = min(player["max_armor"], player["armor"] + regen)
                    gained_ar = player["armor"] - before_ar
                    if gained_ar > 0:
                        extra_notes.append(f"Schild-Block: +{gained_ar} Rüstung")
                elif passive == "berserk_vamp" and p_move == "sword":
                    vamp_amt = max(7, int(round(player["max_hp"] * 0.08)))
                    healed = min(vamp_amt, player["max_hp"] - player["hp"])
                    player["hp"] = min(player["max_hp"], player["hp"] + vamp_amt)
                    extra_notes.append(f"Lebensraub: +{healed} HP")

                e_ar_dmg, e_hp_dmg = apply_damage_with_armor(enemy, total_dmg, pierce_armor_ratio=pierce_ratio)
                print(c(f"  RUNDE GEWONNEN! {ACTIONS[p_move]['your']} {ACTIONS[p_move]['verb']}.", "green"))
                note_str = f" ({'; '.join(extra_notes)})" if extra_notes else ""
                print(
                    f"  Schaden: {c(total_dmg, 'green')} "
                    f"[{c(f'-{e_ar_dmg} Rüst.', 'cyan')}, {c(f'-{e_hp_dmg} HP', 'red')}]{note_str}"
                )

            elif outcome == "lose":
                win_streak = 0
                dmg = calc_win_damage(enemy["stats"][e_move]["atk"], p_stats[p_move]["def"])
                p_ar_dmg, p_hp_dmg = apply_damage_with_armor(player, dmg)
                e_note = ""
                if e_move == "shield":
                    e_regen = max(3, enemy["stats"]["shield"]["def"] // 3)
                    enemy["armor"] = min(enemy["max_armor"], enemy["armor"] + e_regen)
                    e_note = f" ({enemy['name']} lädt +{e_regen} Rüstung auf)"
                print(c(f"  RUNDE VERLOREN! {ACTIONS[e_move]['the']} des Gegners {ACTIONS[e_move]['verb']}.", "red"))
                print(
                    f"  Du erleidest {c(dmg, 'red')} Schaden "
                    f"[{c(f'-{p_ar_dmg} Rüst.', 'blue')}, {c(f'-{p_hp_dmg} HP', 'red')}]{e_note}"
                )

            else:
                win_streak = 0
                dmg_to_enemy = calc_tie_damage(p_stats[p_move]["atk"])
                dmg_to_player = calc_tie_damage(enemy["stats"][e_move]["atk"])
                e_ar, e_hp = apply_damage_with_armor(enemy, dmg_to_enemy)
                p_ar, p_hp = apply_damage_with_armor(player, dmg_to_player)

                if p_move == "shield":
                    player["armor"] = min(player["max_armor"], player["armor"] + 3)

                if enemy["hp"] <= 0 and player["hp"] <= 0:
                    player["hp"] = 1
                    print(c("  DOPPELTREFFER AM LIMIT! Mit letzter Willenskraft überlebst du (1 HP)!", "yellow"))
                else:
                    print(c(f"  UNENTSCHIEDEN! Aufeinandertreffen gleicher Stile ({p_label}).", "yellow"))
                print(
                    f"  Gegner: -{e_ar} Rüst./-{e_hp} HP  |  Du: -{p_ar} Rüst./-{p_hp} HP"
                )

            round_num += 1
            pause_short()
            break

    return enemy["hp"] <= 0


def dungeon_menu(player):
    """Startet einen sequentiellen Klein Arena-Dungeon-Run über Etagen & Räume."""
    ensure_player_schema(player)
    sync_and_get_stats(player)

    print_header("DUNGEON — ETAGEN-RUN STARTEN")
    print(f"  Leben:   {make_bar(player['hp'], player['max_hp'], 16, 'green')}")
    print(f"  Rüstung: {make_bar(player['max_armor'], player['max_armor'], 16, 'blue')} (wird beim Start voll geladen)")
    print(f"  Rekord:  Etage {c(player['best_floor'], 'yellow')}, Raum {player['best_room']}/{len(DUNGEON_FLOOR_SEQUENCE)}")
    print()
    print("  Entdeckte Gegner auf Etage 1:")
    for idx, eid in enumerate(get_floor_enemy_sequence(1), start=1):
        tpl = get_enemy_template_by_id(eid)
        if is_enemy_discovered(player, 1, idx - 1, eid):
            tag = c(" [ETAGEN-BOSS]", "magenta") if tpl["is_boss"] else ""
            print(f"    Raum {idx}: {tpl['name']}{tag}")
        else:
            print(f"    Raum {idx}: ??? (Unbekannter Gegner)")
    print()

    start_floor = 1
    if player["unlocked_floor"] > 1:
        print(f"  Wähle Start-Etage (1 bis {player['unlocked_floor']}) oder 0 zum Abbrechen:")
        valid_floors = list(range(0, player["unlocked_floor"] + 1))
        choice = ask_int_choice(f"  Etage (0-{player['unlocked_floor']}): ", valid_floors)
        if choice == 0:
            return
        start_floor = choice
    else:
        print("  1 — Etage 1 betreten (Raum 1/6)")
        print("  0 — Zurück zur Festung")
        if ask_int_choice("  Auswahl (0-1): ", [0, 1]) == 0:
            return

    # Run initialisieren: Rüstung voll, HP wird von Raum zu Raum mitgenommen!
    run_buffs = make_empty_run_buffs()
    sync_and_get_stats(player, run_buffs)
    player["armor"] = player["max_armor"]

    floor = start_floor
    room_idx = 0
    total_run_gold = 0
    total_run_xp = 0

    while True:
        enemy = create_dungeon_enemy(floor, room_idx)
        mark_enemy_discovered(player, floor, room_idx, enemy["id"])
        won = run_room_battle(player, enemy, run_buffs)

        if not won:
            fee = min(player["gold"], 8 + floor * 5)
            player["gold"] -= fee
            sync_and_get_stats(player)
            player["hp"] = max(1, player["max_hp"] // 2)
            player["armor"] = player["max_armor"]
            print_header(f"RUN BEENDET auf Etage {floor}, Raum {room_idx + 1}!")
            print(f"  Die Arena-Heiler ziehen dich aus dem Dungeon ({player['hp']}/{player['max_hp']} HP).")
            print(f"  Behandlungskosten: {c(f'-{fee} Gold', 'yellow')}. Alle gesammelten XP ({total_run_xp} XP) bleiben erhalten!")
            print(c("  Tipp: Verbessere deine Werte im Helden-Training für XP!", "cyan"))
            return

        # Sieg im Raum!
        reward_gold = random.randint(enemy["gold_range"][0], enemy["gold_range"][1])
        reward_xp = random.randint(enemy["xp_range"][0], enemy["xp_range"][1])
        player["gold"] += reward_gold
        player["xp"] += reward_xp
        player["wins"] += 1
        total_run_gold += reward_gold
        total_run_xp += reward_xp

        if floor > player["best_floor"] or (floor == player["best_floor"] and (room_idx + 1) > player["best_room"]):
            player["best_floor"] = floor
            player["best_room"] = room_idx + 1

        boss_cleared = enemy["is_boss"]
        if boss_cleared:
            player["boss_wins"] += 1
            if floor >= player["unlocked_floor"]:
                player["unlocked_floor"] = floor + 1

        print_header(f"RAUM {room_idx + 1}/{len(DUNGEON_FLOOR_SEQUENCE)} GESCHAFFT! ({enemy['name']} besiegt)")
        print(f"  Beute: {c(f'+{reward_gold} Gold', 'yellow')}  |  Erfahrung: {c(f'+{reward_xp} XP', 'cyan')} (gesamt: {player['xp']} XP)")
        if boss_cleared:
            print(c(f"  ETAGEN-BOSS BEZWUNGEN! Etage {floor + 1} ist nun freigeschaltet!", "magenta"))

        # 3 Roguelite-Beutekarten zur Auswahl (wie im Klein Arena Dungeon!)
        cards = roll_loot_choices(3)
        print()
        print(c("  Wähle 1 von 3 Dungeon-Verstärkungen für diesen Run:", "bold"))
        for idx, card in enumerate(cards, start=1):
            print(f"    {idx} — {c(card['name'], 'cyan')} [{card['tag']}]: {card['desc']}")
        pick = ask_int_choice("  Karte wählen (1-3): ", [1, 2, 3])
        msg = apply_run_loot_card(player, run_buffs, cards[pick - 1], floor=floor)
        print(c(f"  ► {msg}", "green"))

        # Weiter in den nächsten Raum oder Beute sichern?
        next_floor = floor + 1 if boss_cleared else floor
        next_room = 0 if boss_cleared else room_idx + 1
        next_en = create_dungeon_enemy(next_floor, next_room)
        next_label = next_en["name"] if is_enemy_discovered(player, next_floor, next_room, next_en["id"]) else "??? (Unbekannt)"

        print()
        print(
            f"  Status: HP {make_bar(player['hp'], player['max_hp'], 12, 'green')}  "
            f"RÜST {make_bar(player['armor'], player['max_armor'], 10, 'blue')}"
        )
        print(f"  1 — Weiter zu Etage {next_floor}, Raum {next_room + 1}/{len(DUNGEON_FLOOR_SEQUENCE)} ({next_label})")
        print("  0 — Run beenden und sicher in die Festung zurückkehren")
        cont = ask_int_choice("  Deine Wahl (0-1): ", [0, 1])
        if cont == 0:
            sync_and_get_stats(player)
            player["armor"] = player["max_armor"]
            print(
                c(
                    f"  Du kehrst siegreich zurück! Run-Ausbeute: +{total_run_gold} Gold, +{total_run_xp} XP.",
                    "green",
                )
            )
            return

        floor = next_floor
        room_idx = next_room


def xp_training_menu(player):
    """Menü zum manuellen Verbessern der Heldenwerte gegen gesammelte XP."""
    ensure_player_schema(player)
    while True:
        sync_and_get_stats(player)
        print_header("HELDEN-TRAINING — WERTE MIT XP VERBESSERN")
        print(
            f"  Verfügbare XP: {c(f'{player['xp']} XP', 'cyan')}   |   "
            f"Heldenstufe: {c(player['level'], 'yellow')}   |   "
            f"HP: {player['max_hp']}   |   Rüstung: {player['max_armor']}"
        )
        print()
        for idx, cfg in enumerate(XP_UPGRADES, start=1):
            rank = player["upgrades"].get(cfg["id"], 0)
            cost = get_upgrade_cost(player, cfg["id"])
            afford = c(f"{cost} XP", "green") if player["xp"] >= cost else c(f"{cost} XP (zu wenig)", "red")
            print(f"  {idx} — {c(cfg['name'], 'bold')} [Rang {rank}] — Kosten: {afford}")
            print(f"      {c(cfg['desc'], 'dim')}")
        refund_preview = get_total_invested_xp(player)
        respec_idx = len(XP_UPGRADES) + 1
        print(f"  {respec_idx} — Werte zurücksetzen ({RESPEC_COST} Gold -> +{refund_preview} XP zurück)")
        print("  0 — Zurück zum Hauptmenü")

        valid = list(range(0, respec_idx + 1))
        choice = ask_int_choice(f"  Auswahl (0-{respec_idx}): ", valid)
        if choice == 0:
            return
        if choice == respec_idx:
            ok, msg, _ = reset_xp_upgrades_action(player)
            print(c(f"  {msg}", "green" if ok else "red"))
            continue
        ok, msg = purchase_xp_upgrade(player, XP_UPGRADES[choice - 1]["id"])
        print(c(f"  {msg}", "green" if ok else "red"))


# ============================================================================
# ABSCHNITT 5. SHOP, INVENTAR UND TAVERNE
# ============================================================================

def get_owned_equipment_ids(player):
    """Gibt alle Ausrüstungs-IDs zurück, die bereits getragen werden oder im Beutel liegen."""
    owned = set()
    for item in player["equipment"].values():
        if item is not None:
            owned.add(item["id"])
    for item in player["inventory"]:
        if item.get("slot") != "consumable":
            owned.add(item["id"])
    return owned


def equip_item_from_inventory(player, inv_index):
    """Legt einen Gegenstand aus dem Inventar an und legt den bisherigen zurück in den Beutel."""
    item = player["inventory"][inv_index]
    slot = item.get("slot")
    if slot not in ("weapon", "armor", "relic"):
        return None

    player["inventory"].pop(inv_index)
    old_item = player["equipment"].get(slot)
    if old_item is not None:
        player["inventory"].append(old_item)
    player["equipment"][slot] = item
    sync_and_get_stats(player)
    player["armor"] = player["max_armor"]
    return old_item


def buy_items_menu(player):
    """Untermenü zum Kauf von Ausrüstung und Heiltränken."""
    while True:
        print_header("ARENA-BASAR — WAREN KAUFEN")
        print(f"  Dein Goldbeutel: {c(f'{player['gold']} Gold', 'yellow')}")
        print()
        owned_ids = get_owned_equipment_ids(player)
        unlocked_floor = int(player.get("unlocked_floor", 1))

        for idx, item in enumerate(SHOP_ITEMS, start=1):
            slot_lbl = SLOT_NAMES.get(item["slot"], item["slot"])
            b_lbl = BUILD_NAMES.get(item.get("build", "hybrid"), "Allgemein")
            req_floor = int(item.get("req_floor", 1))
            status = ""
            if unlocked_floor < req_floor:
                status = c(f" [Gesperrt: Boss Etage {req_floor - 1} besiegen]", "red")
            elif item["id"] in owned_ids:
                status = c(" [Bereits im Besitz]", "dim")
            elif player["gold"] < item["price"]:
                status = c(" [Zu wenig Gold]", "red")

            print(
                f"  {idx:>2} — {c(item['name'], 'bold')} ({slot_lbl}, {b_lbl}) "
                f"— {c(f'{item['price']} Gold', 'yellow')}{status}"
            )
            print(f"       {format_item_bonuses(item)} | {c(item['desc'], 'dim')}")
        print("   0 — Zurück zum Shop")

        valid = list(range(0, len(SHOP_ITEMS) + 1))
        choice = ask_int_choice(f"  Wähle eine Ware (0-{len(SHOP_ITEMS)}): ", valid)
        if choice == 0:
            return

        selected = SHOP_ITEMS[choice - 1]
        req_floor = int(selected.get("req_floor", 1))
        if unlocked_floor < req_floor:
            print(c(f"  Noch gesperrt! Besiege zuerst den Boss auf Etage {req_floor - 1}.", "red"))
            continue
        if selected["slot"] != "consumable" and selected["id"] in owned_ids:
            print(c("  Diesen Ausrüstungsgegenstand besitzt du bereits!", "yellow"))
            continue
        if player["gold"] < selected["price"]:
            print(c(f"  Nicht genug Gold! Benötigt: {selected['price']}, vorhanden: {player['gold']}.", "red"))
            continue

        player["gold"] -= selected["price"]
        bought = copy_item(selected)
        player["inventory"].append(bought)
        print(c(f"  Gekauft: '{bought['name']}' für {bought['price']} Gold!", "green"))

        if bought["slot"] != "consumable":
            print("  Möchtest du diesen Gegenstand sofort anlegen?")
            print("    1 — Sofort anlegen")
            print("    2 — Im Beutel lassen")
            equip_now = ask_int_choice("  Auswahl (1-2): ", [1, 2])
            if equip_now == 1:
                old_item = equip_item_from_inventory(player, len(player["inventory"]) - 1)
                print(c(f"  '{bought['name']}' wurde angelegt!", "cyan"))
                if old_item is not None:
                    print(f"  Vorheriger Gegenstand '{old_item['name']}' wurde in den Beutel gelegt.")


def sell_items_menu(player):
    """Untermenü zum Verkauf nicht benötigter Gegenstände aus dem Beutel für 50% des Preises."""
    while True:
        print_header("ARENA-BASAR — GEGENSTÄNDE VERKAUFEN (50% WERT)")
        print(f"  Dein Goldbeutel: {c(f'{player['gold']} Gold', 'yellow')}")
        if not player["inventory"]:
            print(c("  Dein Beutel ist leer.", "dim"))
            return

        print()
        for idx, item in enumerate(player["inventory"], start=1):
            sell_price = max(1, item["price"] // 2)
            slot_lbl = SLOT_NAMES.get(item["slot"], item["slot"])
            print(
                f"  {idx:>2} — {item['name']} ({slot_lbl}) "
                f"— verkaufen für {c(f'+{sell_price} Gold', 'yellow')}"
            )
        print("   0 — Zurück zum Shop")

        valid = list(range(0, len(player["inventory"]) + 1))
        choice = ask_int_choice(f"  Was verkaufen (0-{len(player['inventory'])}): ", valid)
        if choice == 0:
            return

        sold = player["inventory"].pop(choice - 1)
        sell_price = max(1, sold["price"] // 2)
        player["gold"] += sell_price
        print(c(f"  '{sold['name']}' für +{sell_price} Gold verkauft!", "green"))


def shop_menu(player):
    """Hauptmenü des Shops."""
    while True:
        print_header("SHOP FÜR AUSRÜSTUNG UND TRÄNKE")
        print(f"  Dein Gold: {c(player['gold'], 'yellow')}")
        print("  1 — Ausrüstung und Tränke kaufen")
        print("  2 — Gegenstände aus dem Beutel verkaufen")
        print("  0 — Zurück zum Hauptmenü")

        choice = ask_int_choice("  Wähle eine Aktion (0-2): ", [0, 1, 2])
        if choice == 0:
            return
        if choice == 1:
            buy_items_menu(player)
        elif choice == 2:
            sell_items_menu(player)


def inventory_menu(player):
    """Menü zur Statusübersicht, zum Ausrüstungswechsel und zum Trinken von Heiltränken."""
    while True:
        print_character_sheet(player)
        print()
        print(c(f"  Gegenstände im Beutel ({len(player['inventory'])}):", "bold"))
        if not player["inventory"]:
            print(c("    (Beutel ist leer)", "dim"))
        else:
            for idx, item in enumerate(player["inventory"], start=1):
                slot_lbl = SLOT_NAMES.get(item["slot"], item["slot"])
                print(f"    {idx}. {item['name']} [{slot_lbl}] — {format_item_bonuses(item)}")

        print()
        print("  1 — Gegenstand anlegen oder Trank aus dem Beutel trinken")
        print("  2 — Angelegten Gegenstand in den Beutel legen")
        print("  0 — Zurück zum Hauptmenü")

        choice = ask_int_choice("  Wähle eine Aktion (0-2): ", [0, 1, 2])
        if choice == 0:
            return

        if choice == 1:
            if not player["inventory"]:
                print(c("  Im Beutel befindet sich momentan nichts.", "yellow"))
                continue
            print()
            for idx, item in enumerate(player["inventory"], start=1):
                action_word = "Trinken" if item["slot"] == "consumable" else "Anlegen"
                print(f"    {idx} — {action_word}: {item['name']} ({format_item_bonuses(item)})")
            print("    0 — Abbrechen")
            valid = list(range(0, len(player["inventory"]) + 1))
            pick = ask_int_choice(f"  Auswahl (0-{len(player['inventory'])}): ", valid)
            if pick == 0:
                continue

            chosen = player["inventory"][pick - 1]
            if chosen["slot"] == "consumable":
                if player["hp"] >= player["max_hp"] and player["armor"] >= player["max_armor"]:
                    print(c("  HP und Rüstung sind bereits voll — der Trank bleibt im Beutel.", "yellow"))
                    continue
                potion = player["inventory"].pop(pick - 1)
                before_hp, before_ar = player["hp"], player["armor"]
                player["hp"] = min(player["max_hp"], player["hp"] + potion["heal"])
                player["armor"] = min(player["max_armor"], player["armor"] + potion.get("armor_restore", 0))
                print(
                    c(
                        f"  Du trinkst '{potion['name']}': +{player['hp'] - before_hp} HP, "
                        f"+{player['armor'] - before_ar} Rüstung.",
                        "green",
                    )
                )
            else:
                old_item = equip_item_from_inventory(player, pick - 1)
                print(c(f"  Ausgerüstet: '{chosen['name']}'!", "green"))
                if old_item is not None:
                    print(f"  Alter Gegenstand '{old_item['name']}' wurde zurück in den Beutel gelegt.")

        elif choice == 2:
            occupied = [
                (slot_key, item)
                for slot_key, item in player["equipment"].items()
                if item is not None
            ]
            if not occupied:
                print(c("  Du trägst aktuell keine Ausrüstung.", "yellow"))
                continue
            print()
            for idx, (slot_key, item) in enumerate(occupied, start=1):
                print(f"    {idx} — {SLOT_NAMES[slot_key]} ablegen: {item['name']}")
            print("    0 — Abbrechen")
            valid = list(range(0, len(occupied) + 1))
            pick = ask_int_choice(f"  Auswahl (0-{len(occupied)}): ", valid)
            if pick == 0:
                continue

            slot_key, removed = occupied[pick - 1]
            player["equipment"][slot_key] = None
            player["inventory"].append(removed)
            sync_and_get_stats(player)
            print(c(f"  '{removed['name']}' abgelegt und in den Beutel gepackt.", "cyan"))


def tavern_menu(player):
    """Menü zum Ausruhen in der Taverne, um Lebenspunkte & Rüstung zu regenerieren."""
    print_header("TAVERNE 'ZUR GOLDENEN KLINGE'")
    print(f"  Leben:   {make_bar(player['hp'], player['max_hp'], 18, 'green')}")
    print(f"  Rüstung: {make_bar(player['armor'], player['max_armor'], 18, 'blue')}")
    print(f"  Gold:    {c(player['gold'], 'yellow')}")
    print()

    if player["hp"] >= player["max_hp"] and player["armor"] >= player["max_armor"]:
        print(c("  Du bist bei voller Kraft! Der Wirt lächelt — du brauchst gerade keine Rast.", "green"))
        return

    tav_cost = get_tavern_cost(player)
    if player["gold"] >= tav_cost:
        print(f"  1 — Ausruhen und HP + Rüstung komplett wiederherstellen ({tav_cost} Gold)")
        print("  0 — Taverne verlassen")
        choice = ask_int_choice("  Deine Wahl (0-1): ", [0, 1])
        if choice == 1:
            player["gold"] -= tav_cost
            player["hp"] = player["max_hp"]
            player["armor"] = player["max_armor"]
            print(
                c(
                    f"  Du hast dich bestens ausgeruht! HP: {player['hp']}/{player['max_hp']}, "
                    f"Rüstung: {player['armor']}/{player['max_armor']}.",
                    "green",
                )
            )
    else:
        print(c(f"  Nicht genug Gold für ein Zimmer ({tav_cost} benötigt), aber der Kaminplatz ist frei.", "yellow"))
        print("  1 — Kostenlose Rast am Kamin (+35% HP & volle Rüstung)")
        print("  0 — Taverne verlassen")
        choice = ask_int_choice("  Deine Wahl (0-1): ", [0, 1])
        if choice == 1:
            heal = max(10, int(round(player["max_hp"] * 0.35)))
            before = player["hp"]
            player["hp"] = min(player["max_hp"], player["hp"] + heal)
            player["armor"] = player["max_armor"]
            print(
                c(
                    f"  Du schöpfst neue Kraft am Feuer: +{player['hp'] - before} HP, Rüstung voll!",
                    "green",
                )
            )


# ============================================================================
# ABSCHNITT 6. SPEICHERN, HILFE UND HAUPTSPIELSCHLEIFE
# ============================================================================

def save_game(player):
    """Speichert das Spieler-Dictionary in einer JSON-Datei."""
    try:
        with open(SAVE_PATH, "w", encoding="utf-8") as fh:
            json.dump(player, fh, ensure_ascii=False, indent=2)
        print(c(f"  Spielstand gespeichert unter {SAVE_PATH}.", "green"))
        return True
    except OSError as exc:
        print(c(f"  Spielstand konnte nicht gespeichert werden: {exc}", "red"))
        return False


def load_game():
    """Lädt einen gespeicherten Spielstand aus der JSON-Datei und migriert alte Felder."""
    required_keys = {
        "name",
        "level",
        "xp",
        "hp",
        "max_hp",
        "base_max_hp",
        "gold",
        "base_stats",
        "equipment",
        "inventory",
    }
    try:
        with open(SAVE_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict) or not required_keys.issubset(data.keys()):
            print(c("  Speicherdatei ist beschädigt oder veraltet.", "red"))
            return None
        ensure_player_schema(data)
        sync_and_get_stats(data)
        return data
    except (OSError, json.JSONDecodeError) as exc:
        print(c(f"  Spielstand konnte nicht geladen werden: {exc}", "red"))
        return None


def show_arena_guide():
    """Zeigt eine kompakte Anleitung zu den Dungeon-Mechaniken von Klein Arena."""
    print_header("HANDBUCH ZUM DUNGEON")
    print("  1. Etagen-Fortschritt (Klein Arena-Modell):")
    print("     • Du bekämpfst pro Etage 6 Gegner in fester Reihenfolge — vom Goblin bis zum Etagen-Boss.")
    print("     • HP und Rüstung bleiben zwischen den Räumen bestehen. Nach jedem Raum wählst du 1 von 3 Run-Karten.")
    print("  2. Rüstungs-Balken & Stärkedreieck:")
    print("     • Schwert schlägt Magie  |  Magie durchbricht Schild  |  Schild stoppt Schwert")
    print("     • Deine Rüstung fängt Schaden vor den HP ab. Siege mit Schild laden deine Rüstung wieder auf!")
    print("     • Siegesserie (ab 2 in Folge) gewährt +20% Kombo-Schaden.")
    print("  3. Helden-Training für XP:")
    print("     • Gesammelte XP bleiben dauerhaft erhalten und werden im Training gezielt in Stats investiert.")
    print("  4. Builds und Ausrüstungssets (2 oder 3 Teile desselben Typs):")
    for set_cfg in BUILD_SETS.values():
        print(f"     • {c(set_cfg['title'], 'cyan')}:")
        print(f"       2/3: {set_cfg['2']['desc']}")
        print(f"       3/3: {set_cfg['3']['desc']}")


def help_and_save_menu(player):
    """Menü zum Speichern, Laden und Nachschlagen der Spielregeln."""
    while True:
        print_header("HILFE UND SPIELSTAND")
        print("  1 — Fortschritt speichern")
        print("  2 — Letzten Spielstand laden")
        print("  3 — Handbuch zu Dungeon, Rüstung und Builds")
        print("  0 — Zurück zum Hauptmenü")

        choice = ask_int_choice("  Wähle eine Aktion (0-3): ", [0, 1, 2, 3])
        if choice == 0:
            return player
        if choice == 1:
            save_game(player)
        elif choice == 2:
            loaded = load_game()
            if loaded is not None:
                player = loaded
                print(c(f"  Held {player['name']} (Stufe {player['level']}) geladen.", "green"))
        elif choice == 3:
            show_arena_guide()


def main():
    """Einstiegspunkt: Heldeninitialisierung und Hauptspielschleife."""
    setup_terminal()

    print_header("KLEIN ARENA — DUNGEON RPG")
    print("  Steige Etage für Etage hinab, sammle XP und schmiede deinen Gladiator!")

    player = None
    if os.path.exists(SAVE_PATH):
        print()
        print("  Ein gespeicherter Spielstand wurde gefunden.")
        print("    1 — Neues Spiel starten")
        print("    2 — Spielstand laden")
        start_choice = ask_int_choice("  Deine Wahl (1-2): ", [1, 2])
        if start_choice == 2:
            player = load_game()
            if player is not None:
                print(c(f"  Willkommen zurück in der Festung, {player['name']}!", "green"))

    if player is None:
        print()
        hero_name = safe_input("  Gib den Namen deines Gladiators ein (Enter für 'Wanderer'): ")
        player = create_player(hero_name)
        print(
            c(
                f"  Gladiator {player['name']} ist kampfbereit! "
                "Im Beutel liegt ein Heiltrank und im Goldbeutel klimpern 50 Gold.",
                "cyan",
            )
        )

    while True:
        sync_and_get_stats(player)
        rank = get_arena_rank(player["wins"])
        up_tag = c(" [UPGRADE VERFÜGBAR!]", "green") if can_afford_any_upgrade(player) else ""
        print()
        print(c("═" * 70, "blue"))
        print(
            f"  {c(player['name'], 'bold')} | St. {c(player['level'], 'yellow')} ({rank}) | "
            f"Gold: {c(player['gold'], 'yellow')} | XP: {c(player['xp'], 'cyan')}"
        )
        print(
            f"  HP: {make_bar(player['hp'], player['max_hp'], 13, 'green')}  "
            f"RÜST: {make_bar(player['armor'], player['max_armor'], 11, 'blue')}"
        )
        print(c("─" * 70, "dim"))
        print("  HAUPTMENÜ:")
        print(f"    1 — In den Dungeon hinabsteigen (freigeschaltet bis Etage {player['unlocked_floor']})")
        print(f"    2 — Helden-Training (Stats mit XP verbessern){up_tag}")
        print("    3 — Basar (Shop)")
        print("    4 — Inventar und Ausrüstung")
        print(f"    5 — Rast in der Taverne ({TAVERN_COST} Gold)")
        print("    6 — Hilfe und Spielstand")
        print("    0 — Spiel beenden")

        choice = ask_int_choice("  Wähle einen Menüpunkt (0-6): ", [0, 1, 2, 3, 4, 5, 6])
        if choice == 1:
            dungeon_menu(player)
        elif choice == 2:
            xp_training_menu(player)
        elif choice == 3:
            shop_menu(player)
        elif choice == 4:
            inventory_menu(player)
        elif choice == 5:
            tavern_menu(player)
        elif choice == 6:
            player = help_and_save_menu(player)
        elif choice == 0:
            print()
            print(c(f"  Leb wohl, {player['name']}! Der Dungeon erwartet deine Rückkehr.", "cyan"))
            break


if __name__ == "__main__":
    main()
