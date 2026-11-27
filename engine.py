"""Nicht-blockierende Dungeon-Run- und Spiel-Engine für das grafische UI.

Teilt Daten, Rüstungs-Berechnung, Etagen-Skalierung, XP-Upgrades und savegame.json
zu 100% mit game_data.py und main.py.
"""

import json
import os
import random
import sys

from game_data import (
    ACTION_ORDER,
    ACTIONS,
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
from main import (
    RESPEC_COST,
    SAVE_PATH,
    TAVERN_COST,
    apply_damage_with_armor,
    apply_run_loot_card,
    calc_tie_damage,
    calc_win_damage,
    can_afford_any_upgrade,
    copy_item,
    create_dungeon_enemy,
    create_player,
    ensure_player_schema,
    equip_item_from_inventory,
    format_item_bonuses,
    get_active_set_bonuses,
    get_arena_rank,
    get_cheapest_upgrade_cost,
    get_consumables_summary,
    get_enemy_template_by_id,
    get_floor_enemy_sequence,
    get_floor_theme,
    get_owned_equipment_ids,
    get_tavern_cost,
    get_total_invested_xp,
    get_total_upgrades_count,
    get_upgrade_cost,
    is_enemy_discovered,
    make_empty_run_buffs,
    mark_enemy_discovered,
    purchase_xp_upgrade,
    reset_xp_upgrades_action,
    resolve_rps,
    roll_enemy_intent,
    roll_loot_choices,
    sync_and_get_stats,
)


WEB_SAVE_KEY = "klein_arena_save_v1"


def _get_web_storage():
    if sys.platform != "emscripten":
        return None
    try:
        import platform
        return platform.window.localStorage
    except Exception:
        return None


def has_savegame():
    """Prüft, ob eine Speicherdatei (Desktop) oder ein Browser-Save (Web) existiert."""
    ls = _get_web_storage()
    if ls is not None:
        try:
            return ls.getItem(WEB_SAVE_KEY) is not None
        except Exception:
            return False
    return os.path.exists(SAVE_PATH)


def save_player_silent(player):
    """Speichert den Spielstand ohne Konsolenausgabe (JSON oder localStorage im Browser)."""
    ls = _get_web_storage()
    if ls is not None:
        try:
            ls.setItem(WEB_SAVE_KEY, json.dumps(player, ensure_ascii=False))
            return True, "Spielstand im Browser gespeichert!"
        except Exception as exc:
            return False, f"Fehler beim Speichern: {exc}"
    try:
        with open(SAVE_PATH, "w", encoding="utf-8") as fh:
            json.dump(player, fh, ensure_ascii=False, indent=2)
        return True, "Spielstand erfolgreich gespeichert!"
    except OSError as exc:
        return False, f"Fehler beim Speichern: {exc}"


def load_player_silent():
    """Lädt und migriert den Spielstand aus savegame.json bzw. Browser-localStorage."""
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
        ls = _get_web_storage()
        if ls is not None:
            raw = ls.getItem(WEB_SAVE_KEY)
            if not raw:
                return None, "Kein Browser-Spielstand vorhanden."
            data = json.loads(raw)
        else:
            with open(SAVE_PATH, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        if not isinstance(data, dict) or not required_keys.issubset(data.keys()):
            return None, "Speicherdatei ist beschädigt oder inkompatibel."
        ensure_player_schema(data)
        sync_and_get_stats(data)
        return data, f"Willkommen zurück, {data['name']}!"
    except (OSError, json.JSONDecodeError, Exception) as exc:
        return None, f"Konnte Spielstand nicht laden: {exc}"


def buy_item_action(player, shop_index, auto_equip=True):
    """Kauft einen Gegenstand aus SHOP_ITEMS und legt Ausrüstung optional direkt an."""
    if shop_index < 0 or shop_index >= len(SHOP_ITEMS):
        return False, "Ungültiger Gegenstand."

    selected = SHOP_ITEMS[shop_index]
    owned_ids = get_owned_equipment_ids(player)
    req_floor = int(selected.get("req_floor", 1))
    unlocked_floor = int(player.get("unlocked_floor", 1))

    if unlocked_floor < req_floor:
        return False, f"Gesperrt! Besiege zuerst den Boss auf Etage {req_floor - 1} (schaltet Etage {req_floor} frei)."
    if selected["slot"] != "consumable" and selected["id"] in owned_ids:
        return False, "Diesen Ausrüstungsgegenstand besitzt du bereits!"
    if player["gold"] < selected["price"]:
        return False, f"Nicht genug Gold ({selected['price']} benötigt)."

    player["gold"] -= selected["price"]
    bought = copy_item(selected)
    player["inventory"].append(bought)

    if auto_equip and bought["slot"] != "consumable":
        equip_item_from_inventory(player, len(player["inventory"]) - 1)
        return True, f"Gekauft & angelegt: {bought['name']}!"

    return True, f"Gekauft: {bought['name']} (-{bought['price']} Gold)"


def sell_item_action(player, inv_index):
    """Verkauft einen Gegenstand aus dem Beutel für 50% des Kaufpreises."""
    if inv_index < 0 or inv_index >= len(player["inventory"]):
        return False, "Kein Gegenstand ausgewählt."
    sold = player["inventory"].pop(inv_index)
    sell_price = max(1, sold["price"] // 2)
    player["gold"] += sell_price
    return True, f"{sold['name']} verkauft (+{sell_price} Gold)!"


def use_or_equip_action(player, inv_index):
    """Trinkt einen Heiltrank oder rüstet einen Gegenstand aus dem Beutel aus."""
    if inv_index < 0 or inv_index >= len(player["inventory"]):
        return False, "Kein Gegenstand ausgewählt.", 0

    chosen = player["inventory"][inv_index]
    if chosen["slot"] == "consumable":
        if player["hp"] >= player["max_hp"] and player["armor"] >= player["max_armor"]:
            return False, "HP und Rüstung sind bereits voll!", 0
        potion = player["inventory"].pop(inv_index)
        before_hp, before_ar = player["hp"], player["armor"]
        player["hp"] = min(player["max_hp"], player["hp"] + potion["heal"])
        player["armor"] = min(player["max_armor"], player["armor"] + potion.get("armor_restore", 0))
        healed = player["hp"] - before_hp
        ar_gain = player["armor"] - before_ar
        return True, f"{potion['name']}: +{healed} HP, +{ar_gain} Rüstung!", healed

    equip_item_from_inventory(player, inv_index)
    return True, f"Ausgerüstet: {chosen['name']}!", 0


def unequip_slot_action(player, slot_key):
    """Legt einen getragenen Gegenstand zurück in den Beutel."""
    item = player["equipment"].get(slot_key)
    if item is None:
        return False, "Dieser Platz ist bereits leer."
    player["equipment"][slot_key] = None
    player["inventory"].append(item)
    sync_and_get_stats(player)
    return True, f"{item['name']} in den Beutel gelegt."


def rest_in_tavern_action(player):
    """Führt eine Rast in der Taverne durch (füllt HP & Rüstung auf)."""
    if player["hp"] >= player["max_hp"] and player["armor"] >= player["max_armor"]:
        return False, "HP und Rüstung sind bereits voll!", 0, 0

    tav_cost = get_tavern_cost(player)
    if player["gold"] >= tav_cost:
        before = player["hp"]
        player["gold"] -= tav_cost
        player["hp"] = player["max_hp"]
        player["armor"] = player["max_armor"]
        healed = player["hp"] - before
        return True, f"Zimmer genommen: +{healed} HP & volle Rüstung (-{tav_cost}G)!", healed, tav_cost

    heal = max(10, int(round(player["max_hp"] * 0.35)))
    before = player["hp"]
    player["hp"] = min(player["max_hp"], player["hp"] + heal)
    player["armor"] = player["max_armor"]
    healed = player["hp"] - before
    return True, f"Kaminrast: +{healed} HP & volle Rüstung (kostenlos)!", healed, 0


class DungeonRunSession:
    """Verwaltet einen sequentiellen Etagen-Run im Klein-Arena-Dungeon-Stil."""

    def __init__(self, player, start_floor=1):
        ensure_player_schema(player)
        self.player = player
        self.floor = max(1, int(start_floor))
        self.room_index = 0  # 0..5 (Raum 1..6)
        self.run_buffs = make_empty_run_buffs()
        sync_and_get_stats(self.player, self.run_buffs)
        # Beim Betreten des Dungeon ist die Rüstung stets voll geladen.
        self.player["armor"] = self.player["max_armor"]

        self.total_gold = 0
        self.total_xp = 0
        self.rooms_cleared = 0

        self.phase = "combat"  # "combat" | "loot" | "intermission" | "defeat"
        self.loot_choices = []
        self.last_room_reward = None
        self.last_loot_msg = ""
        self.defeat_summary = None

        self._spawn_current_room()

    @property
    def total_rooms(self):
        return len(DUNGEON_FLOOR_SEQUENCE)

    def _spawn_current_room(self):
        self.enemy = create_dungeon_enemy(self.floor, self.room_index)
        mark_enemy_discovered(self.player, self.floor, self.room_index, self.enemy["id"])
        self.round_num = 1
        self.win_streak = 0
        self.enemy_history = []
        self.consecutive_move = None
        self.consecutive_count = 0
        self.move_cooldowns = {stance: 0 for stance in ACTION_ORDER}
        self.enemy_consecutive_move = None
        self.enemy_consecutive_count = 0
        self.enemy_move_cooldowns = {stance: 0 for stance in ACTION_ORDER}
        self.phase = "combat"
        self.next_enemy_move, self.telegraph = roll_enemy_intent(self.enemy, self.enemy_move_cooldowns)

    def get_move_cooldown(self, stance):
        """Verbleibende gesperrte Züge für eine Kampfaktion (0 = einsatzbereit)."""
        return int(self.move_cooldowns.get(stance, 0))

    def get_repeat_count(self, stance):
        """Anzahl direkt aufeinanderfolgender Einsätze dieser Aktion (0..2)."""
        return self.consecutive_count if self.consecutive_move == stance else 0

    def get_enemy_move_cooldown(self, stance):
        """Verbleibende gesperrte Züge für eine Gegner-Aktion (0 = einsatzbereit)."""
        return int(self.enemy_move_cooldowns.get(stance, 0))

    def get_enemy_repeat_count(self, stance):
        """Anzahl direkt aufeinanderfolgender Einsätze dieser Gegner-Aktion (0..2)."""
        return self.enemy_consecutive_count if self.enemy_consecutive_move == stance else 0

    def _tick_enemy_cooldowns_after_turn(self, played_stance=None):
        """Zählt Gegner-Sperren herunter und sperrt eine Gegner-Aktion nach 3x Folge für 2 Züge."""
        for st in ACTION_ORDER:
            if self.enemy_move_cooldowns.get(st, 0) > 0:
                self.enemy_move_cooldowns[st] -= 1

        locked_move = None
        if played_stance in ACTION_ORDER:
            if played_stance == self.enemy_consecutive_move:
                self.enemy_consecutive_count += 1
            else:
                self.enemy_consecutive_move = played_stance
                self.enemy_consecutive_count = 1

            if self.enemy_consecutive_count >= 3:
                self.enemy_move_cooldowns[played_stance] = 2
                self.enemy_consecutive_move = None
                self.enemy_consecutive_count = 0
                locked_move = played_stance
        else:
            self.enemy_consecutive_move = None
            self.enemy_consecutive_count = 0

        return locked_move

    def _tick_cooldowns_after_turn(self, played_stance=None):
        """Zählt aktive Sperren herunter und sperrt eine Aktion nach 3x Nutzung für 2 Züge."""
        for st in ACTION_ORDER:
            if self.move_cooldowns.get(st, 0) > 0:
                self.move_cooldowns[st] -= 1

        locked_move = None
        if played_stance in ACTION_ORDER:
            if played_stance == self.consecutive_move:
                self.consecutive_count += 1
            else:
                self.consecutive_move = played_stance
                self.consecutive_count = 1

            if self.consecutive_count >= 3:
                self.move_cooldowns[played_stance] = 2
                self.consecutive_move = None
                self.consecutive_count = 0
                locked_move = played_stance
        else:
            self.consecutive_move = None
            self.consecutive_count = 0

        return locked_move

    def get_player_calc(self):
        return sync_and_get_stats(self.player, self.run_buffs)

    def get_next_room_preview(self):
        """Liefert Infos über den nächsten Raum (bzw. Raum 1 der nächsten Etage nach Boss)."""
        if self.enemy["is_boss"]:
            nf, nr = self.floor + 1, 0
        else:
            nf, nr = self.floor, self.room_index + 1
        next_en = create_dungeon_enemy(nf, nr)
        return {
            "floor": nf,
            "room_num": nr + 1,
            "enemy": next_en,
            "is_new_floor": self.enemy["is_boss"],
        }

    def play_move(self, player_move):
        """Führt eine Runde Schwert / Schild / Magie inkl. Rüstungs-Absorption & Cooldown aus."""
        if self.phase != "combat":
            return None

        cd = self.get_move_cooldown(player_move)
        if cd > 0:
            unit = "Zug" if cd == 1 else "Züge"
            return {
                "type": "cooldown",
                "move": player_move,
                "remaining": cd,
                "message": f"{ACTIONS[player_move]['name']} ist noch {cd} {unit} gesperrt!",
            }

        calc = self.get_player_calc()
        p_stats = calc["stats"]
        passive = calc["passive"]
        e_move = self.next_enemy_move

        self.enemy_history.append(e_move)
        outcome = resolve_rps(player_move, e_move)

        e_ar_dmg = e_hp_dmg = 0
        p_ar_dmg = p_hp_dmg = 0
        p_ar_gain = e_ar_gain = 0
        healed_player = 0
        notes = []

        if outcome == "win":
            self.win_streak += 1
            ignore_def = (passive == "mage_pierce" and player_move == "magic")
            pierce_ratio = 0.5 if ignore_def else 0.0
            base_dmg = calc_win_damage(
                p_stats[player_move]["atk"],
                self.enemy["stats"][e_move]["def"],
                ignore_def=ignore_def,
            )
            combo_bonus = max(2, int(round(base_dmg * 0.20))) if self.win_streak >= 2 else 0
            total_dmg = base_dmg + combo_bonus

            if ignore_def:
                notes.append("Rüstungsbruch!")
            if combo_bonus > 0:
                notes.append(f"Kombo x{self.win_streak} (+{combo_bonus})")

            # Schild-Sieg lädt Rüstung auf!
            if player_move == "shield":
                regen = min(14, max(4, p_stats["shield"]["def"] // 3))
                if passive == "tank_thorns":
                    th_dmg = min(14, max(4, p_stats["shield"]["def"] // 4))
                    total_dmg += th_dmg
                    regen += 5
                    notes.append(f"Dornen +{th_dmg} DMG")
                before_ar = self.player["armor"]
                self.player["armor"] = min(self.player["max_armor"], self.player["armor"] + regen)
                p_ar_gain = self.player["armor"] - before_ar
                if p_ar_gain > 0:
                    notes.append(f"+{p_ar_gain} Rüstung")
            elif passive == "berserk_vamp" and player_move == "sword":
                vamp_amt = max(7, int(round(self.player["max_hp"] * 0.08)))
                healed_player = min(vamp_amt, self.player["max_hp"] - self.player["hp"])
                self.player["hp"] = min(self.player["max_hp"], self.player["hp"] + vamp_amt)
                if healed_player > 0:
                    notes.append(f"Lebensraub +{healed_player} HP")

            e_ar_dmg, e_hp_dmg = apply_damage_with_armor(self.enemy, total_dmg, pierce_armor_ratio=pierce_ratio)
            headline = f"RUNDE GEWONNEN! {ACTIONS[player_move]['your']} {ACTIONS[player_move]['verb']}!"

        elif outcome == "lose":
            self.win_streak = 0
            dmg = calc_win_damage(self.enemy["stats"][e_move]["atk"], p_stats[player_move]["def"])
            p_ar_dmg, p_hp_dmg = apply_damage_with_armor(self.player, dmg)
            if e_move == "shield":
                e_regen = max(3, self.enemy["stats"]["shield"]["def"] // 3)
                before_e_ar = self.enemy["armor"]
                self.enemy["armor"] = min(self.enemy["max_armor"], self.enemy["armor"] + e_regen)
                e_ar_gain = self.enemy["armor"] - before_e_ar
            headline = f"KONTER! {ACTIONS[e_move]['the']} des Gegners {ACTIONS[e_move]['verb']}!"

        else:
            self.win_streak = 0
            dmg_e = calc_tie_damage(p_stats[player_move]["atk"])
            dmg_p = calc_tie_damage(self.enemy["stats"][e_move]["atk"])
            e_ar_dmg, e_hp_dmg = apply_damage_with_armor(self.enemy, dmg_e)
            p_ar_dmg, p_hp_dmg = apply_damage_with_armor(self.player, dmg_p)
            if player_move == "shield":
                before_ar = self.player["armor"]
                self.player["armor"] = min(self.player["max_armor"], self.player["armor"] + 3)
                p_ar_gain = self.player["armor"] - before_ar
            if self.enemy["hp"] <= 0 and self.player["hp"] <= 0:
                self.player["hp"] = 1
                headline = "DOPPELTREFFER AM LIMIT! Du überlebst mit 1 HP!"
            else:
                headline = f"UNENTSCHIEDEN! Beide treffen mit {ACTIONS[player_move]['name']}."

        locked_move = self._tick_cooldowns_after_turn(player_move)
        enemy_locked_move = self._tick_enemy_cooldowns_after_turn(e_move)
        if locked_move is not None:
            notes.append(f"{ACTIONS[locked_move]['name']} erschöpft (2 Züge)")
        if enemy_locked_move is not None:
            notes.append(f"Gegner-{ACTIONS[enemy_locked_move]['name']} gesperrt (2 Züge)")

        turn_data = {
            "type": "clash",
            "outcome": outcome,
            "player_move": player_move,
            "enemy_move": e_move,
            "enemy_armor_dmg": e_ar_dmg,
            "enemy_hp_dmg": e_hp_dmg,
            "player_armor_dmg": p_ar_dmg,
            "player_hp_dmg": p_hp_dmg,
            "player_armor_gain": p_ar_gain,
            "enemy_armor_gain": e_ar_gain,
            "healed_player": healed_player,
            "notes": notes,
            "headline": headline,
            "streak": self.win_streak,
            "locked_move": locked_move,
        }

        self._check_room_end()
        return turn_data

    def drink_potion(self, item_id=None):
        """Trinkt einen Heiltrank im Raumkampf (+HP & +Rüstung, kleiner Streifhieb)."""
        if self.phase != "combat":
            return None

        consumables = get_consumables_summary(self.player)
        if not consumables:
            return {"type": "error", "message": "Keine Heiltränke im Beutel!"}
        if self.player["hp"] >= self.player["max_hp"] and self.player["armor"] >= self.player["max_armor"]:
            return {"type": "error", "message": "HP und Rüstung sind bereits voll!"}

        chosen_entry = consumables[0]
        if item_id is not None:
            for entry in consumables:
                if entry["item"]["id"] == item_id:
                    chosen_entry = entry
                    break

        calc = self.get_player_calc()
        p_stats = calc["stats"]
        e_move = self.next_enemy_move

        potion = self.player["inventory"].pop(chosen_entry["first_index"])
        before_hp, before_ar = self.player["hp"], self.player["armor"]
        self.player["hp"] = min(self.player["max_hp"], self.player["hp"] + potion["heal"])
        self.player["armor"] = min(self.player["max_armor"], self.player["armor"] + potion.get("armor_restore", 0))
        healed = self.player["hp"] - before_hp
        ar_gain = self.player["armor"] - before_ar
        self.win_streak = 0

        best_def = max(s["def"] for s in p_stats.values())
        graze = max(2, (self.enemy["stats"][e_move]["atk"] - best_def // 2) // 3)
        p_ar_dmg, p_hp_dmg = apply_damage_with_armor(self.player, graze)
        self.enemy_history.append(e_move)

        headline = (
            f"{potion['name']} (+{healed} HP, +{ar_gain} Rüst.)! "
            f"{self.enemy['name']} streift dich (-{p_ar_dmg + p_hp_dmg})."
        )
        self._tick_cooldowns_after_turn(None)
        self._tick_enemy_cooldowns_after_turn(e_move)
        turn_data = {
            "type": "potion",
            "outcome": "potion",
            "player_move": "potion",
            "enemy_move": e_move,
            "enemy_armor_dmg": 0,
            "enemy_hp_dmg": 0,
            "player_armor_dmg": p_ar_dmg,
            "player_hp_dmg": p_hp_dmg,
            "player_armor_gain": ar_gain,
            "enemy_armor_gain": 0,
            "healed_player": healed,
            "notes": [potion["name"]],
            "headline": headline,
            "streak": 0,
            "locked_move": None,
        }

        self._check_room_end()
        return turn_data

    def _check_room_end(self):
        if self.enemy["hp"] <= 0:
            reward_gold = random.randint(self.enemy["gold_range"][0], self.enemy["gold_range"][1])
            reward_xp = random.randint(self.enemy["xp_range"][0], self.enemy["xp_range"][1])
            self.player["gold"] += reward_gold
            self.player["xp"] += reward_xp
            self.player["wins"] += 1
            self.total_gold += reward_gold
            self.total_xp += reward_xp
            self.rooms_cleared += 1

            room_num = self.room_index + 1
            if self.floor > self.player["best_floor"] or (
                self.floor == self.player["best_floor"] and room_num > self.player["best_room"]
            ):
                self.player["best_floor"] = self.floor
                self.player["best_room"] = room_num

            unlocked_next = False
            if self.enemy["is_boss"]:
                self.player["boss_wins"] += 1
                if self.floor >= self.player["unlocked_floor"]:
                    self.player["unlocked_floor"] = self.floor + 1
                    unlocked_next = True

            self.last_room_reward = {
                "enemy_name": self.enemy["name"],
                "gold": reward_gold,
                "xp": reward_xp,
                "boss_cleared": self.enemy["is_boss"],
                "unlocked_next_floor": unlocked_next,
                "next_floor": self.floor + 1,
            }
            self.loot_choices = roll_loot_choices(3)
            self.phase = "loot"
            return

        if self.player["hp"] <= 0:
            fee = min(self.player["gold"], 8 + self.floor * 5)
            self.player["gold"] -= fee
            sync_and_get_stats(self.player)
            self.player["hp"] = max(1, self.player["max_hp"] // 2)
            self.player["armor"] = self.player["max_armor"]
            self.defeat_summary = {
                "floor": self.floor,
                "room_num": self.room_index + 1,
                "enemy_name": self.enemy["name"],
                "rooms_cleared": self.rooms_cleared,
                "total_gold": self.total_gold,
                "total_xp": self.total_xp,
                "fee": fee,
                "healed_to": self.player["hp"],
            }
            self.phase = "defeat"
            return

        self.round_num += 1
        self.next_enemy_move, self.telegraph = roll_enemy_intent(self.enemy, self.enemy_move_cooldowns)

    def choose_loot_card(self, index):
        """Wählt eine der 3 Roguelite-Beutekarten nach einem Raumsieg."""
        if self.phase != "loot" or index < 0 or index >= len(self.loot_choices):
            return None
        card = self.loot_choices[index]
        msg = apply_run_loot_card(self.player, self.run_buffs, card, floor=self.floor)
        self.last_loot_msg = f"{card['name']}: {msg}"
        self.phase = "intermission"
        return self.last_loot_msg

    def advance_to_next_room(self):
        """Wechselt zum nächsten Gegner der Etage bzw. startet Raum 1 der nächsten Etage."""
        if self.phase != "intermission":
            return
        if self.enemy["is_boss"]:
            self.floor += 1
            self.room_index = 0
        else:
            self.room_index += 1
        self._spawn_current_room()

    def retreat_safely(self):
        """Beendet den aktuellen Run sicher in der Festung und behält alle Beute & XP."""
        sync_and_get_stats(self.player)
        self.player["armor"] = self.player["max_armor"]
        return {
            "rooms_cleared": self.rooms_cleared,
            "total_gold": self.total_gold,
            "total_xp": self.total_xp,
        }


__all__ = [
    "ACTION_ORDER",
    "ACTIONS",
    "BUILD_NAMES",
    "BUILD_SETS",
    "DUNGEON_FLOOR_SEQUENCE",
    "ENEMY_TEMPLATES",
    "FLOOR_SEQUENCES",
    "FLOOR_THEMES",
    "RUN_LOOT_CARDS",
    "SHOP_ITEMS",
    "SLOT_NAMES",
    "TAVERN_COST",
    "XP_UPGRADES",
    "DungeonRunSession",
    "buy_item_action",
    "can_afford_any_upgrade",
    "create_dungeon_enemy",
    "create_player",
    "ensure_player_schema",
    "format_item_bonuses",
    "get_active_set_bonuses",
    "get_arena_rank",
    "get_cheapest_upgrade_cost",
    "get_consumables_summary",
    "get_enemy_template_by_id",
    "get_floor_enemy_sequence",
    "get_floor_theme",
    "get_owned_equipment_ids",
    "get_tavern_cost",
    "get_upgrade_cost",
    "has_savegame",
    "is_enemy_discovered",
    "load_player_silent",
    "mark_enemy_discovered",
    "purchase_xp_upgrade",
    "rest_in_tavern_action",
    "save_player_silent",
    "sell_item_action",
    "sync_and_get_stats",
    "unequip_slot_action",
    "use_or_equip_action",
]
