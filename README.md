# Klein Arena — Dungeon (RPG in Python — Konsole, Desktop-GUI & Web)

Rundenbasiertes Roguelite-Dungeon-RPG im Stil von **Klein Arena (Dungeon)**:
- **Etagen-Runs (`Etage` → `Raum 1..6`):** Bekämpfe pro Etage 6 Gegner in fester Reihenfolge — vom schwächsten `Goblin-Räuber` bis zum `Etagen-Boss Valtor` und weiter bis `Imperator Kael` (sowie Endlos-Modus ab Etage 5).
- **Duales HP- & Rüstungs-System:** Held und Gegner besitzen neben Lebenspunkten einen **Rüstungs-Balken (`Rüstung`)**, der Schaden vor den HP abfängt und durch Siege mit **Schild** regeneriert wird.
- **3-Karten-Beute-Draft:** Nach jedem bezwungenen Raum wählst du **1 von 3 Run-Verstärkungen** (Heilung, Rüstungsplatten, ATK/DEF-Buffs oder Tränke) und entscheidest, ob du in den nächsten Raum vorstößt oder die Beute sicher in die Festung bringst.
- **Manuelles Helden-Training für XP:** Gesammelte Erfahrungspunkte (`XP`) bleiben dauerhaft erhalten und werden im **Runen-Altar** (`[5]`) gezielt in dauerhafte Statuswerte investiert (`Vitalität`, `Rüstungshärtung`, `Schwertkunst`, `Schildwall`, `Arkane Macht`, max. Rang 10/10, Maximalstufe 35; Reset für 500 Gold).

## Voraussetzungen und Start

1. **Grafische Oberfläche (`pygame-ce`):**
```bash
pip install -r requirements.txt
python gui_main.py
```
- **Dungeon-Festung (Hub):** Bewege deinen Gladiator per `WASD` / Pfeiltasten oder Mausklick zum **Dungeon-Tor** (`[1]`), **Basar** (`[2]`), **Ausrüstungstisch** (`[3]`), **Tavernen-Kamin** (`[4]`) oder **Runen-Altar** (`[5]`). Speichern per `F5`, Audio-Mixer per `F2`, Vollbild per `F11`.
- **Dungeon-Kampf:** `[1]` Schwert, `[2]` Schild (Konter + Rüstung laden), `[3]` Magie, `[4]` Heiltrank. Jede Aktion hat 3 Ladungen in Folge (danach 2 Züge Sperre). Im Beute-Draft wählst du deine Karte per Klick oder `[1–3]`.

2. **Klassische Konsolen-Version (reine Python-Standardbibliothek, gleiche Regeln & `savegame.json`):**
```bash
python main.py
```

3. **Web-Build für Vercel (`pygbag`):**
```bash
pip install pygbag
python build_web.py
```
Erzeugt das fertige WebAssembly-Paket in `build/web/` (inkl. `vercel.json` mit COOP/COEP-Headern).

## Dateistruktur

- `gui_main.py` — Grafisches UI (`pygame-ce`) mit 1x→3x Pixel-Art-Festung, Arena-HUD, Etagen-Stepper, dualen HP-/Rüstungs-Balken, 3-Karten-Beute-Draft und XP-Training.
- `sprites.py` — Prozeduraler Pixel-Art-Generator (Logo, modulare Helden-Ausrüstung, 24 Gegner-Varianten über 4 Etagen, Festungs-Tilemap, Bosssaal & Icons).
- `engine.py` — Nicht-blockierende `DungeonRunSession` und Aktions-Controller (inkl. `localStorage`-Speicherung im Browser).
- `game_data.py` — Statische Spielkonstanten: RPS-Kampfstile, Ausrüstungs-Sets, Shop-Waren, geordnete Etagen-Gegner (`FLOOR_SEQUENCES`), `XP_UPGRADES` und `RUN_LOOT_CARDS`.
- `main.py` — Vollständige Konsolen-Version und geteilte Kernformeln (Rüstungs-Schaden, Etagen-Skalierung, XP-Upgrades, JSON-Speicherung).
- `sfx.py` — Adaptives 4-Bus-Audiosystem (`.ogg` Stems, Stinger, räumliches Hub-Wasser, Ducking & Hit-Stop-Sync).
- `build_web.py` — Build-Skript für das Browser-/Vercel-Deployment via `pygbag`.

## Lizenz & Credits

- Code: **MIT License** (siehe `LICENSE`).
- Dungeon-Tileset (`assets/RF_Catacombs_v1.0/`): **Szadi art** — Public Domain (siehe `assets/RF_Catacombs_v1.0/public-license.txt`).
