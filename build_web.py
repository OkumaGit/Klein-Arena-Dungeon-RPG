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


def patch_web_index(index_path):
    """Konfiguriert Canvas-Größe (1120x640), dunklen Hintergrund & sofortigen Start ohne hängendes Overlay."""
    with open(index_path, "r", encoding="utf-8") as fh:
        html = fh.read()

    replacements = [
        ('gui_divider : 2,', 'gui_divider : 1,'),
        ('ume_block : 1,', 'ume_block : 0,'),
        ('autorun : 0,', 'autorun : 1,'),
        ('fb_ar   :  1.77,', 'fb_ar   :  1.75,'),
        ('fb_width : "1280",', 'fb_width : "1120",'),
        ('fb_height : "720"', 'fb_height : "640"'),
        ('background-color:powderblue;', 'background-color: #05070c; overflow: hidden;'),
        ('platform.document.body.style.background = "#7f7f7f"', 'platform.document.body.style.background = "#05070c"'),
        ('background: green;\n            color: blue;', 'background: #0d121b; color: #f6ca3a; border: 1px solid #38eaf0; border-radius: 8px;'),
        ('width="1px"\nheight="1px"', 'width="1120px"\nheight="640px"'),
        ('width: 100%;\n            height: 100%;', 'max-width: 100vw;\n            max-height: 100vh;\n            object-fit: contain;'),
    ]
    for old, new in replacements:
        html = html.replace(old, new)

    with open(index_path, "w", encoding="utf-8") as fh:
        fh.write(html)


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
            "# /// script\n"
            "# dependencies = [\n"
            "#     'pygame-ce',\n"
            "# ]\n"
            "# ///\n"
            "import asyncio\n"
            "import sys\n"
            "import traceback\n"
            "import pygame\n\n"
            "def _set_box(msg, is_err=False):\n"
            "    if sys.platform == 'emscripten':\n"
            "        import platform\n"
            "        try:\n"
            "            box = platform.window.infobox\n"
            "            if msg is None:\n"
            "                box.style.display = 'none'\n"
            "            else:\n"
            "                box.style.display = 'block'\n"
            "                box.style.color = '#ff7788' if is_err else '#f6ca3a'\n"
            "                box.innerText = msg\n"
            "        except Exception:\n"
            "            pass\n\n"
            "async def main():\n"
            "    _set_box('Loading Klein Arena...')\n"
            "    await asyncio.sleep(0)\n"
            "    try:\n"
            "        from gui_main import KleinArenaGUI\n"
            "        app = KleinArenaGUI(headless=False)\n"
            "        app.render()\n"
            "        _set_box(None)\n"
            "        if sys.platform == 'emscripten':\n"
            "            import platform\n"
            "            try:\n"
            "                platform.window.config.gui_divider = 1\n"
            "                platform.window.window_resize()\n"
            "            except Exception:\n"
            "                pass\n"
            "        await app.run_async()\n"
            "    except Exception:\n"
            "        err = traceback.format_exc()\n"
            "        print(err)\n"
            "        _set_box(err, is_err=True)\n"
            "        while True:\n"
            "            await asyncio.sleep(1)\n\n"
            "asyncio.run(main())\n"
        )
        with open(os.path.join(stage, "main.py"), "w", encoding="utf-8") as fh:
            fh.write(web_entry)

        copy_runtime_assets(os.path.join(stage, "assets"))

        cmd = [
            sys.executable,
            "-m",
            "pygbag",
            "--build",
            "--ume_block",
            "0",
            "--title",
            "Klein Arena - Dungeon RPG",
            stage,
        ]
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
        patch_web_index(os.path.join(OUT_WEB, "index.html"))
        print("WebAssembly build ready in:", OUT_WEB)


if __name__ == "__main__":
    main()
