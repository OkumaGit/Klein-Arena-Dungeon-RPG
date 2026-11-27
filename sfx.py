"""AAA-Adaptives 4-Bus-Audiosystem für 'Klein Arena — Dungeon'.

Architektur-Features:
1. Adaptiver Soundtrack im lückenlosen .ogg (Vorbis)-Format (105.00 BPM, C#-Moll):
   - Vertikaler Stem-Mix (Hades/FTL-Stil): 3 sample-genau synchrone 16-Takt-Stems
     (Layer 1: Ruhe/Hub, Layer 2: Kampf Räume 1-5, Layer 3: Boss Valtor).
   - Optional umschaltbar auf klassischen 1,2-Sekunden-Crossfade in den Audio-Optionen.
   - Musikalische Stinger (Raumsieg, Boss-Sieg, Niederlage, Beute-Draft) inkl. Auto-Ducking.
2. 4 unabhängige Audio-Busse (persistent in audio_settings.json):
   - Master, Music, Ambience, SFX (unterteilt in Kampf-SFX & UI-SFX).
3. Räumliche Katakomben-Ambience:
   - Durchgehendes Gewölbe- & Fackelknistern + dynamisch lauter werdender Smaragd-Wasserkanal,
     wenn sich der Held im Hub der Brücke nähert.
4. Vier Premium-DSP-Techniken:
   - Pitch- & Lautstärke-Randomisierung (0.92..1.08x + ±8% Gain + Datei-Variationen 1..3).
   - Kombo-Tonhöhen-Eskalation (+Halbtöne für Kombo x2, x3, x4, x5+).
   - Sanftes Audio-Ducking der Musik (-35..50% für 300-500 ms bei Schlüsselmomenten).
   - Millisekundengenaue Hit-Stop-Synchronisation (Whoosh beim Ausholen -> Impact + Sub-Bass
     exakt im 60-ms-Kontaktfenster).
"""

from array import array
import json
import math
import os
import random
import sys

import pygame

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AUDIO_DIR = os.path.join(BASE_DIR, "assets", "audio")
SFX_DIR = os.path.join(AUDIO_DIR, "sfx")
SETTINGS_PATH = os.path.join(BASE_DIR, "audio_settings.json")

# Pitch-Stufen gegen den "Maschinengewehr-Effekt"
MICRO_PITCH_RATES = (0.92, 0.95, 0.98, 1.00, 1.03, 1.06, 1.08)

# Vertikale Stem-Gewichte pro Spielzustand: (hub_stem, combat_stem, boss_stem)
STEM_TARGETS = {
    "title": (0.92, 0.00, 0.00),
    "hub": (1.00, 0.00, 0.00),
    "combat": (0.16, 1.00, 0.00),
    "boss": (0.00, 0.22, 1.00),
    "loot": (0.72, 0.14, 0.00),
    "intermission": (0.85, 0.10, 0.00),
    "defeat": (0.34, 0.00, 0.00),
}

# Im reinen Crossfade-Modus läuft jeweils genau der Haupt-Track (1,2 s Überblendung)
CROSSFADE_TARGETS = {
    "title": (0.95, 0.00, 0.00),
    "hub": (1.00, 0.00, 0.00),
    "combat": (0.00, 1.00, 0.00),
    "boss": (0.00, 0.00, 1.00),
    "loot": (0.78, 0.00, 0.00),
    "intermission": (0.90, 0.00, 0.00),
    "defeat": (0.38, 0.00, 0.00),
}

UI_SOUND_KEYS = {
    "ui_hover",
    "ui_click",
    "card_click",
    "card_locked",
    "shop_coins",
    "equip_armor",
    "altar_upgrade",
    "loot_hover",
    "loot_confirm",
    "loot_get",
    "card_deal",
}


def _clamp01(v):
    return max(0.0, min(1.0, float(v)))


def _clamp16(val):
    iv = int(round(val * 32767.0))
    if iv > 32767:
        return 32767
    if iv < -32768:
        return -32768
    return iv


class SoundEngine:
    """4-Bus-Audio- & Musik-Manager mit nahtlosen .ogg-Stems, Ducking, Pitch-Shift & Fallback."""

    @staticmethod
    def pre_init():
        """Vorinitialisierung vor pygame.init() für 44.1 kHz Stereo bei niedriger Latenz."""
        try:
            pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=1024)
        except Exception:
            pass

    def __init__(self, headless=False, master_volume=None, allow_dummy_driver=False):
        self.available = False
        self.headless = bool(headless)
        self.sample_rate = 44100
        self.channels = 2

        # 4 unabhängige Busse (SFX aufgeteilt in Kampf & UI) + Schalter
        self.master_volume = 0.80
        self.music_volume = 0.72
        self.ambience_volume = 0.62
        self.sfx_combat_volume = 0.88
        self.sfx_ui_volume = 0.78
        self.muted = False
        self.music_enabled = True
        self.ambience_enabled = True
        self.music_mode = "stems"  # "stems" (AAA Vertikal-Mix) | "crossfade" (1.2s Crossfade)

        self.load_settings()
        if master_volume is not None:
            self.master_volume = _clamp01(master_volume)

        # Laufzeit-Zustände (auch im Headless-Modus aktiv testbar)
        self.music_state = "title"
        self.stem_gains = [0.92, 0.0, 0.0]
        self.water_proximity = 0.15
        self.in_hub_scene = False
        self.duck_current = 1.0       # 1.0 = ungedämpft, 0.55 = um 45% abgesenkt
        self.duck_target_floor = 1.0
        self.duck_hold_timer = 0.0
        self.duck_release_speed = 1.4
        self.scheduled_events = []    # Liste aus [remaining_sec, fn, args, kwargs]

        self._rng = random.Random(2026)
        self._last_variant = {}
        self._variants = {}           # base_key -> [Sound, ...]
        self._pitch_cache = {}        # (id(snd), q_rate) -> Sound
        self._stems = {}              # "hub" | "combat" | "boss" -> Sound
        self._stingers = {}           # "room_win" | "boss_win" | "defeat" | "draft_open" -> Sound
        self._ambience = {}           # "torch" | "water" -> Sound
        self._ch_stems = []
        self._ch_amb_torch = None
        self._ch_amb_water = None
        self._ch_stinger = None
        self._stems_started = False

        if self.headless or (os.environ.get("SDL_AUDIODRIVER") == "dummy" and not allow_dummy_driver):
            return

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
            init_info = pygame.mixer.get_init()
            if not init_info:
                return
            self.sample_rate = int(init_info[0])
            self.channels = max(1, int(init_info[2]))
            pygame.mixer.set_num_channels(24)
            pygame.mixer.set_reserved(6)

            self._ch_stems = [pygame.mixer.Channel(0), pygame.mixer.Channel(1), pygame.mixer.Channel(2)]
            self._ch_amb_torch = pygame.mixer.Channel(3)
            self._ch_amb_water = pygame.mixer.Channel(4)
            self._ch_stinger = pygame.mixer.Channel(5)

            self._load_or_build_assets()
            self.available = True
            self._web_audio_unlocked = (sys.platform != "emscripten")
            if self._web_audio_unlocked:
                self._start_loops()
            self._apply_live_volumes()
        except Exception:
            self.available = False

    # ------------------------------------------------------------------------
    # PERSISTENTE EINSTELLUNGEN (audio_settings.json)
    # ------------------------------------------------------------------------

    def load_settings(self):
        data = None
        if sys.platform == "emscripten":
            try:
                import platform
                raw = platform.window.localStorage.getItem("klein_arena_audio_v1")
                if raw:
                    data = json.loads(raw)
            except Exception:
                data = None
        elif os.path.isfile(SETTINGS_PATH):
            try:
                with open(SETTINGS_PATH, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
            except Exception:
                data = None
        if not isinstance(data, dict):
            return
        try:
            self.master_volume = _clamp01(data.get("master_volume", self.master_volume))
            self.music_volume = _clamp01(data.get("music_volume", self.music_volume))
            self.ambience_volume = _clamp01(data.get("ambience_volume", self.ambience_volume))
            self.sfx_combat_volume = _clamp01(data.get("sfx_combat_volume", self.sfx_combat_volume))
            self.sfx_ui_volume = _clamp01(data.get("sfx_ui_volume", self.sfx_ui_volume))
            self.muted = bool(data.get("muted", self.muted))
            self.music_enabled = bool(data.get("music_enabled", self.music_enabled))
            self.ambience_enabled = bool(data.get("ambience_enabled", self.ambience_enabled))
            mode = data.get("music_mode", self.music_mode)
            if mode in ("stems", "crossfade"):
                self.music_mode = mode
        except Exception:
            pass

    def save_settings(self):
        data = {
            "master_volume": round(self.master_volume, 3),
            "music_volume": round(self.music_volume, 3),
            "ambience_volume": round(self.ambience_volume, 3),
            "sfx_combat_volume": round(self.sfx_combat_volume, 3),
            "sfx_ui_volume": round(self.sfx_ui_volume, 3),
            "muted": self.muted,
            "music_enabled": self.music_enabled,
            "ambience_enabled": self.ambience_enabled,
            "music_mode": self.music_mode,
        }
        if sys.platform == "emscripten":
            try:
                import platform
                platform.window.localStorage.setItem("klein_arena_audio_v1", json.dumps(data))
            except Exception:
                pass
            return
        try:
            with open(SETTINGS_PATH, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2)
        except OSError:
            pass

    @property
    def enabled(self):
        return self.available and not self.muted

    @property
    def sfx_volume(self):
        return 0.5 * (self.sfx_combat_volume + self.sfx_ui_volume)

    def toggle_mute(self):
        self.muted = not self.muted
        self._apply_live_volumes()
        self.save_settings()
        return self.muted

    def toggle_music(self):
        self.music_enabled = not self.music_enabled
        self._apply_live_volumes()
        self.save_settings()
        return self.music_enabled

    def toggle_ambience(self):
        self.ambience_enabled = not self.ambience_enabled
        self._apply_live_volumes()
        self.save_settings()
        return self.ambience_enabled

    def toggle_music_mode(self):
        self.music_mode = "crossfade" if self.music_mode == "stems" else "stems"
        if self.available and self.music_mode == "stems":
            self._ensure_all_stems_synced()
        self._apply_live_volumes()
        self.save_settings()
        return self.music_mode

    def set_bus_volume(self, bus_name, value, save=True):
        val = _clamp01(value)
        if bus_name == "master":
            self.master_volume = val
        elif bus_name == "music":
            self.music_volume = val
        elif bus_name == "ambience":
            self.ambience_volume = val
        elif bus_name == "sfx_combat":
            self.sfx_combat_volume = val
        elif bus_name == "sfx_ui":
            self.sfx_ui_volume = val
        elif bus_name == "sfx":
            self.sfx_combat_volume = val
            self.sfx_ui_volume = val
        self._apply_live_volumes()
        if save:
            self.save_settings()

    # ------------------------------------------------------------------------
    # ADAPTIVE MUSIK, AMBIENCE, DUCKING & SCHEDULER
    # ------------------------------------------------------------------------

    def set_music_state(self, state):
        """Setzt den Zielzustand der adaptiven Musik ('title', 'hub', 'combat', 'boss', 'loot', 'intermission', 'defeat')."""
        if state not in STEM_TARGETS:
            return
        prev = self.music_state
        self.music_state = state
        self.in_hub_scene = (state == "hub")

        # Im Crossfade-Modus neu einblendenden Track sauber am Anfang starten, falls er stumm war
        if self.available and self.music_mode == "crossfade" and prev != state:
            targets = CROSSFADE_TARGETS[state]
            keys = ("hub", "combat", "boss")
            for idx, k in enumerate(keys):
                if targets[idx] > 0.05 and self.stem_gains[idx] <= 0.02 and k in self._stems:
                    self._ch_stems[idx].play(self._stems[k], loops=-1)
                    self._ch_stems[idx].set_volume(0.0)

    def set_water_proximity(self, proximity, pan_right=0.15):
        """Moduliert die Lautstärke des Smaragd-Wasserkanals anhand der Helden-Position im Hub (0..1)."""
        self.water_proximity = _clamp01(proximity)
        self._water_pan = max(-0.6, min(0.6, float(pan_right)))

    def trigger_duck(self, drop_ratio=0.40, hold=0.36, release_time=0.42):
        """Senkt die Musik-Lautstärke sanft um drop_ratio (z.B. 0.40 = -40%) für wichtige Ereignisse ab."""
        target_floor = _clamp01(1.0 - float(drop_ratio))
        self.duck_target_floor = min(self.duck_target_floor, target_floor) if self.duck_hold_timer > 0 else target_floor
        self.duck_hold_timer = max(self.duck_hold_timer, float(hold))
        self.duck_release_speed = 1.0 / max(0.10, float(release_time))

    def schedule_sfx(self, delay_sec, name, **kwargs):
        """Plant einen Soundeffekt exakt delay_sec in der Zukunft (z.B. 48ms Hit-Stop-Kontakt oder 80ms Karten-Deal)."""
        if delay_sec <= 0.001:
            self.play(name, **kwargs)
        else:
            self.scheduled_events.append([float(delay_sec), name, kwargs])

    def clear_scheduled(self):
        self.scheduled_events.clear()

    def update(self, dt):
        """Aktualisiert Stem-/Crossfade-Fades, Auto-Ducking, Wasser-Distanz & geplante Hit-Stop-SFX."""
        dt = max(0.0, min(0.1, float(dt)))

        # 1) Geplante Events ticken in Echtzeit weiter (auch während der 60 ms Hit-Stop-Pause!)
        if self.scheduled_events:
            remaining = []
            for entry in self.scheduled_events:
                entry[0] -= dt
                if entry[0] <= 0.0:
                    self.play(entry[1], **entry[2])
                else:
                    remaining.append(entry)
            self.scheduled_events = remaining

        # 2) Musik Auto-Ducking Hüllkurve (schneller Attack ~35ms, weicher Release ~400ms)
        if self.duck_hold_timer > 0.0:
            self.duck_hold_timer = max(0.0, self.duck_hold_timer - dt)
            self.duck_current += (self.duck_target_floor - self.duck_current) * min(1.0, dt * 28.0)
        else:
            self.duck_target_floor = 1.0
            self.duck_current += (1.0 - self.duck_current) * min(1.0, dt * self.duck_release_speed * 2.4)
            if self.duck_current > 0.995:
                self.duck_current = 1.0

        # 3) Vertikaler Stem-Mix vs. 1,2s Crossfade Interpolation
        target_map = STEM_TARGETS if self.music_mode == "stems" else CROSSFADE_TARGETS
        targets = target_map.get(self.music_state, STEM_TARGETS["hub"])
        fade_speed = (1.0 / 1.20) if self.music_mode == "crossfade" else (1.0 / 0.95)
        for i in range(3):
            tgt = targets[i]
            cur = self.stem_gains[i]
            if cur < tgt:
                cur = min(tgt, cur + dt * fade_speed)
            elif cur > tgt:
                cur = max(tgt, cur - dt * fade_speed)
            self.stem_gains[i] = cur

        self._apply_live_volumes()

    def unlock_web_audio(self):
        """Startet Musik- & Ambience-Loops im Browser nach der ersten Benutzerinteraktion."""
        if not self.available or getattr(self, "_web_audio_unlocked", True):
            return
        self._web_audio_unlocked = True
        self._start_loops()
        self._apply_live_volumes()

    def _start_loops(self):
        if not self.available:
            return
        self._ensure_all_stems_synced()
        if "torch" in self._ambience and self._ch_amb_torch is not None:
            self._ch_amb_torch.play(self._ambience["torch"], loops=-1)
        if "water" in self._ambience and self._ch_amb_water is not None:
            self._ch_amb_water.play(self._ambience["water"], loops=-1)

    def _ensure_all_stems_synced(self):
        """Startet alle 3 .ogg-Stems sample-synchron im selben Frame für 0 ms Phasenversatz."""
        keys = ("hub", "combat", "boss")
        if all(k in self._stems for k in keys) and len(self._ch_stems) == 3:
            for idx, k in enumerate(keys):
                self._ch_stems[idx].play(self._stems[k], loops=-1)
            self._stems_started = True

    def _apply_live_volumes(self):
        if not self.available:
            return
        master = 0.0 if self.muted else self.master_volume

        # Musik-Bus (inkl. Auto-Ducking!)
        m_bus = master * (self.music_volume if self.music_enabled else 0.0) * self.duck_current
        for idx, ch in enumerate(self._ch_stems):
            try:
                ch.set_volume(_clamp01(m_bus * self.stem_gains[idx]))
            except Exception:
                pass

        if self._ch_stinger is not None and self._ch_stinger.get_busy():
            try:
                # Stinger nutzt Music-Bus OHNE sich selbst wegzuducken!
                self._ch_stinger.set_volume(_clamp01(master * (self.music_volume if self.music_enabled else 0.0) * 0.92))
            except Exception:
                pass

        # Ambience-Bus (Fackel/Gewölbe + räumlicher Smaragd-Wasserkanal)
        a_bus = master * (self.ambience_volume if self.ambience_enabled else 0.0)
        if self._ch_amb_torch is not None:
            scene_mult = 0.68 if self.music_state in ("hub", "title") else 0.52
            try:
                self._ch_amb_torch.set_volume(_clamp01(a_bus * scene_mult))
            except Exception:
                pass

        if self._ch_amb_water is not None:
            if self.music_state == "hub":
                # Deutlich hörbarer Wasserkanal beim Annähern an die Brücke + sanftes Rechts-Panning
                w_gain = a_bus * (0.08 + 0.88 * (self.water_proximity ** 1.35))
                pan = getattr(self, "_water_pan", 0.18)
                l_vol = _clamp01(w_gain * (1.0 - max(0.0, pan) * 0.35))
                r_vol = _clamp01(w_gain * (1.0 + max(0.0, pan) * 0.25))
                try:
                    self._ch_amb_water.set_volume(l_vol, r_vol)
                except Exception:
                    self._ch_amb_water.set_volume(_clamp01(w_gain))
            else:
                try:
                    self._ch_amb_water.set_volume(_clamp01(a_bus * 0.06))
                except Exception:
                    pass

    # ------------------------------------------------------------------------
    # STINGER, KAMPF-CHOREOGRAFIE & SFX-WIEDERGABE MIT PITCH-SHIFT
    # ------------------------------------------------------------------------

    def play_stinger(self, stinger_key):
        """Spielt einen musikalischen Stinger ('room_win', 'boss_win', 'defeat', 'draft_open') und duckt die Musik."""
        hold_map = {
            "room_win": (0.50, 1.55, 0.55),
            "boss_win": (0.62, 2.40, 0.70),
            "defeat": (0.58, 2.05, 0.65),
            "draft_open": (0.42, 1.25, 0.45),
        }
        drop, hold, rel = hold_map.get(stinger_key, (0.45, 1.4, 0.5))
        self.trigger_duck(drop_ratio=drop, hold=hold, release_time=rel)

        if not self.enabled or not self.music_enabled:
            return False
        snd = self._stingers.get(stinger_key)
        if snd is None or self._ch_stinger is None:
            return False
        try:
            vol = _clamp01(self.master_volume * self.music_volume * 0.92)
            self._ch_stinger.set_volume(vol)
            self._ch_stinger.play(snd)
            return True
        except Exception:
            return False

    def play_combat_exchange(
        self,
        stance,
        outcome="win",
        combo_streak=1,
        armor_shattered=False,
        hit_stop_delay=0.046,
    ):
        """Synchronisiert Aushol-Whoosh (t=0) und Kontakt-Impact + Sub-Bass exakt mit dem 60-ms-Hit-Stop."""
        whoosh_map = {
            "sword": "sword_whoosh",
            "shield": "shield_whoosh",
            "magic": "magic_whoosh",
        }
        impact_map = {
            "sword": "sword_hit",
            "shield": "shield_block",
            "magic": "magic_cast",
        }

        # 1) Sofort beim Start des Ausfalls: Aushol-Whoosh!
        self.play(whoosh_map.get(stance, "sword_whoosh"), volume=0.82, randomize=True)

        # 2) Exakt im Kontakt-Frame des 60-ms-Hit-Stops: Geschichteter Impact!
        if outcome == "win":
            # Musikalische Halbton-Eskalation bei Kombo-Serien (x2 -> +2st, x3 -> +4st, x4 -> +5st, x5 -> +7st, x6+ -> +9st)
            combo_semitones = (0, 0, 2, 4, 5, 7, 9)[min(6, max(0, int(combo_streak)))]
            self.schedule_sfx(
                hit_stop_delay,
                impact_map.get(stance, "sword_hit"),
                volume=1.0,
                semitones=combo_semitones,
                randomize=(combo_semitones == 0),
                duck=(0.36 if combo_streak >= 2 else 0.20),
            )
        elif outcome == "lose":
            self.schedule_sfx(hit_stop_delay, "enemy_hit", volume=0.95, randomize=True, duck=0.28)
            if stance in impact_map:
                self.schedule_sfx(hit_stop_delay + 0.015, impact_map[stance], volume=0.45, randomize=True)
        else:
            # Unentschieden: Funkensprühendes Parieren
            self.schedule_sfx(hit_stop_delay * 0.75, "clash_tie", volume=0.90, randomize=True, duck=0.18)

        if armor_shattered:
            self.schedule_sfx(hit_stop_delay + 0.003, "armor_break", volume=1.0, randomize=False, duck=0.42)

    def play_loot_draft_fan(self):
        """Spielt den Draft-Stinger + 3 Karten-Whooshes im 80-ms-Abstand (whoosh-whoosh-whoosh)."""
        self.play_stinger("draft_open")
        for idx, sem in enumerate((0, 2, 4)):
            self.schedule_sfx(0.03 + idx * 0.080, f"card_deal_{idx + 1}", volume=0.88, semitones=sem, randomize=False)

    def play(self, name, volume=1.0, semitones=None, randomize=True, bus=None, duck=0.0):
        """Spielt einen Soundeffekt über den passenden Bus mit Pitch-/Gain-Variation & optionalem Ducking."""
        if duck and float(duck) > 0.01:
            self.trigger_duck(drop_ratio=float(duck), hold=0.34, release_time=0.40)

        if not self.enabled:
            return False

        # Alias-Mapping für 100% Abwärtskompatibilität
        alias_map = {
            "card_click": "ui_click",
            "loot_get": "loot_confirm",
        }
        canonical = alias_map.get(name, name)
        variants = self._variants.get(canonical) or self._variants.get(name)
        if not variants:
            return False

        # Variation ohne direkte Wiederholung wählen
        if len(variants) == 1:
            v_idx = 0
        else:
            prev_i = self._last_variant.get(canonical, -1)
            choices = [i for i in range(len(variants)) if i != prev_i]
            v_idx = self._rng.choice(choices)
            self._last_variant[canonical] = v_idx
        base_snd = variants[v_idx]

        # Pitch-Rate berechnen (entweder gezielte Kombo-Halbtöne oder ±8% Mikro-Variation)
        if semitones is not None and int(semitones) != 0:
            st_clamped = max(-6, min(12, int(semitones)))
            rate = round(2.0 ** (st_clamped / 12.0), 4)
        elif randomize and canonical not in ("altar_upgrade", "loot_confirm", "armor_break"):
            rate = self._rng.choice(MICRO_PITCH_RATES)
        else:
            rate = 1.0

        snd = self._get_pitched_sound(base_snd, rate)

        # Bus-Lautstärke + ±8% Gain-Jitter
        target_bus = bus or ("ui" if (name in UI_SOUND_KEYS or canonical in UI_SOUND_KEYS) else "combat")
        bus_vol = self.sfx_ui_volume if target_bus == "ui" else self.sfx_combat_volume
        vol_jitter = self._rng.uniform(0.92, 1.08) if randomize else 1.0
        final_vol = _clamp01(self.master_volume * bus_vol * float(volume) * vol_jitter)
        if final_vol <= 0.002:
            return False

        try:
            ch = pygame.mixer.find_channel(True)
            if ch is None:
                snd.set_volume(final_vol)
                snd.play()
            else:
                ch.set_volume(final_vol)
                ch.play(snd)
            return True
        except Exception:
            return False

    # ------------------------------------------------------------------------
    # PITCH-RESAMPLER & ASSET-LADEN (MIT IN-MEMORY-FALLBACK)
    # ------------------------------------------------------------------------

    def _get_pitched_sound(self, base_snd, rate):
        q_rate = round(float(rate), 3)
        if abs(q_rate - 1.0) < 0.005 or np is None:
            return base_snd
        cache_key = (id(base_snd), q_rate)
        cached = self._pitch_cache.get(cache_key)
        if cached is not None:
            return cached
        try:
            raw = base_snd.get_raw()
            arr = np.frombuffer(raw, dtype=np.int16)
            if self.channels >= 2 and len(arr) % self.channels == 0:
                frames = arr.reshape(-1, self.channels).astype(np.float32)
                n_in = len(frames)
                n_out = max(16, int(round(n_in / q_rate)))
                x_old = np.arange(n_in, dtype=np.float32)
                x_new = np.linspace(0.0, n_in - 1, n_out, dtype=np.float32)
                out = np.empty((n_out, self.channels), dtype=np.int16)
                for c in range(self.channels):
                    out[:, c] = np.clip(np.interp(x_new, x_old, frames[:, c]), -32768, 32767).astype(np.int16)
                pitched = pygame.mixer.Sound(buffer=out.tobytes())
            else:
                f_mono = arr.astype(np.float32)
                n_in = len(f_mono)
                n_out = max(16, int(round(n_in / q_rate)))
                x_new = np.linspace(0.0, n_in - 1, n_out, dtype=np.float32)
                out = np.clip(np.interp(x_new, np.arange(n_in, dtype=np.float32), f_mono), -32768, 32767).astype(np.int16)
                pitched = pygame.mixer.Sound(buffer=out.tobytes())
            if len(self._pitch_cache) < 220:
                self._pitch_cache[cache_key] = pitched
            return pitched
        except Exception:
            return base_snd

    def _make_fallback_sound(self, freq=440.0, dur=0.10):
        n = max(1, int(self.sample_rate * dur))
        pcm = array("h")
        for i in range(n):
            t = i / self.sample_rate
            env = math.exp(-t * (18.0 / max(0.05, dur)))
            v = _clamp16(0.35 * env * math.sin(math.tau * freq * t))
            for _ in range(self.channels):
                pcm.append(v)
        return pygame.mixer.Sound(buffer=pcm.tobytes())

    def _load_ogg_safe(self, path):
        if os.path.isfile(path):
            try:
                return pygame.mixer.Sound(path)
            except Exception:
                return None
        return None

    def _load_or_build_assets(self):
        # 1) 3 synchrone .ogg Musik-Stems
        for k, fn in (
            ("hub", "music_stem_hub.ogg"),
            ("combat", "music_stem_combat.ogg"),
            ("boss", "music_stem_boss.ogg"),
        ):
            snd = self._load_ogg_safe(os.path.join(AUDIO_DIR, fn))
            if snd is not None:
                self._stems[k] = snd

        # 2) 4 .ogg Musik-Stinger
        for k, fn in (
            ("room_win", "stinger_room_win.ogg"),
            ("boss_win", "stinger_boss_win.ogg"),
            ("defeat", "stinger_defeat.ogg"),
            ("draft_open", "stinger_draft_open.ogg"),
        ):
            snd = self._load_ogg_safe(os.path.join(AUDIO_DIR, fn))
            if snd is not None:
                self._stingers[k] = snd

        # 3) 2 nahtlose .ogg Ambience-Loops
        for k, fn in (
            ("torch", "amb_dungeon_torch.ogg"),
            ("water", "amb_canal_water.ogg"),
        ):
            snd = self._load_ogg_safe(os.path.join(AUDIO_DIR, fn))
            if snd is not None:
                self._ambience[k] = snd

        # 4) Mehrschichtige SFX-Bibliothek (Einzeldateien + Multi-Variationen 1..3)
        multi_groups = {
            "sword_hit": ("sword_hit_1.ogg", "sword_hit_2.ogg", "sword_hit_3.ogg"),
            "shield_block": ("shield_block_1.ogg", "shield_block_2.ogg", "shield_block_3.ogg"),
            "magic_cast": ("magic_cast_1.ogg", "magic_cast_2.ogg", "magic_cast_3.ogg"),
            "enemy_hit": ("enemy_hit_1.ogg", "enemy_hit_2.ogg"),
            "equip_armor": ("equip_armor_1.ogg", "equip_armor_2.ogg"),
            "step_stone": ("step_stone_1.ogg", "step_stone_2.ogg", "step_stone_3.ogg"),
            "card_deal": ("card_deal_1.ogg", "card_deal_2.ogg", "card_deal_3.ogg"),
        }
        for group_key, files in multi_groups.items():
            loaded_list = []
            for fn in files:
                s = self._load_ogg_safe(os.path.join(SFX_DIR, fn))
                if s is not None:
                    loaded_list.append(s)
                    self._variants[fn[:-4]] = [s]
            if loaded_list:
                self._variants[group_key] = loaded_list

        singles = (
            "ui_hover",
            "ui_click",
            "card_locked",
            "shop_coins",
            "altar_upgrade",
            "sword_whoosh",
            "shield_whoosh",
            "magic_whoosh",
            "armor_break",
            "clash_tie",
            "potion_drink",
            "loot_hover",
            "loot_confirm",
        )
        for sk in singles:
            s = self._load_ogg_safe(os.path.join(SFX_DIR, f"{sk}.ogg"))
            if s is not None:
                self._variants[sk] = [s]

        # Minimaler Fallback, falls assets/audio/ einmal gelöscht sein sollte
        fallback_freqs = {
            "ui_hover": (1200.0, 0.02),
            "ui_click": (580.0, 0.05),
            "card_locked": (155.0, 0.14),
            "shop_coins": (2200.0, 0.16),
            "equip_armor": (420.0, 0.14),
            "altar_upgrade": (660.0, 0.25),
            "step_stone": (130.0, 0.05),
            "sword_whoosh": (780.0, 0.06),
            "shield_whoosh": (240.0, 0.06),
            "magic_whoosh": (920.0, 0.06),
            "sword_hit": (320.0, 0.16),
            "shield_block": (260.0, 0.18),
            "magic_cast": (540.0, 0.20),
            "enemy_hit": (160.0, 0.18),
            "armor_break": (1480.0, 0.22),
            "clash_tie": (880.0, 0.14),
            "potion_drink": (620.0, 0.20),
            "loot_hover": (440.0, 0.08),
            "loot_confirm": (740.0, 0.26),
            "card_deal": (960.0, 0.07),
        }
        for fk, (fr, du) in fallback_freqs.items():
            if fk not in self._variants:
                self._variants[fk] = [self._make_fallback_sound(fr, du)]
