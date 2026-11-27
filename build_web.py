"""Erzeugt das WebAssembly-Paket (build/web) für Vercel mit pygbag.

Desktop-Dateien (main.py für Konsole, gui_main.py für Desktop-GUI) bleiben unverändert.
Verwendung:
    python build_web.py
"""

import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT_WEB = os.path.join(ROOT, "build", "web")


def copy_runtime_assets(dst_assets):
    for sub in ("Enemies", "RF_Catacombs_v1.0", "audio"):
        src_sub = os.path.join(ROOT, "assets", sub)
        if os.path.isdir(src_sub):
            shutil.copytree(src_sub, os.path.join(dst_assets, sub), dirs_exist_ok=True)

    hero_src = os.path.join(ROOT, "assets", "Hero")
    hero_dst = os.path.join(dst_assets, "Hero")
    os.makedirs(hero_dst, exist_ok=True)
    for fn in os.listdir(hero_src):
        if fn.lower().endswith(".png"):
            shutil.copy2(os.path.join(hero_src, fn), os.path.join(hero_dst, fn))


def main():
    with tempfile.TemporaryDirectory(prefix="klein_arena_web_") as stage:
        for mod in ("game_data.py", "sprites.py", "sfx.py", "gui_main.py"):
            shutil.copy2(os.path.join(ROOT, mod), os.path.join(stage, mod))

        shutil.copy2(os.path.join(ROOT, "main.py"), os.path.join(stage, "game_core.py"))

        with open(os.path.join(ROOT, "engine.py"), "r", encoding="utf-8") as fh:
            eng_src = fh.read().replace("from main import (", "from game_core import (")
        with open(os.path.join(stage, "engine.py"), "w", encoding="utf-8") as fh:
            fh.write(eng_src)

        web_entry = (
            "import asyncio\n"
            "from gui_main import KleinArenaGUI\n\n"
            "async def main():\n"
            "    app = KleinArenaGUI(headless=False)\n"
            "    await app.run_async()\n\n"
            "asyncio.run(main())\n"
        )
        with open(os.path.join(stage, "main.py"), "w", encoding="utf-8") as fh:
            fh.write(web_entry)

        copy_runtime_assets(os.path.join(stage, "assets"))

        cmd = [sys.executable, "-m", "pygbag", "--build", "--title", "Klein Arena - Dungeon RPG", stage]
        print("Running:", " ".join(cmd))
        res = subprocess.run(cmd, check=False)
        if res.returncode != 0:
            raise SystemExit(res.returncode)

        built_web = os.path.join(stage, "build", "web")
        if not os.path.isdir(built_web):
            raise RuntimeError(f"Expected pygbag output missing: {built_web}")

        if os.path.isdir(OUT_WEB):
            shutil.rmtree(OUT_WEB)
        os.makedirs(os.path.dirname(OUT_WEB), exist_ok=True)
        shutil.copytree(built_web, OUT_WEB)
        print("WebAssembly build ready in:", OUT_WEB)


if __name__ == "__main__":
    main()
