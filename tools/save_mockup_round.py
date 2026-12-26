#!/usr/bin/env python3
"""Save one mock-up round: pictures in the repo, pictures plus the clickable HTML in ~/Downloads/sous-chef-mockups.

Use: python3 tools/save_mockup_round.py 04-name
Needs mockup/journey/04-name/ with index.html (a copy of the mock-up) and shots.json:
  [["01-kitchen", 1280, 900, "javascript to run first"], ...]
Needs a Chromium: the one Playwright downloads, or set CHROME=/path/to/chrome.
"""
import glob, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

root = Path(__file__).resolve().parent.parent
rnd = root / "mockup/journey" / sys.argv[1]
found = sorted(glob.glob(str(Path.home() / "Library/Caches/ms-playwright/chromium_headless_shell-*/*/*headless*shell")))
chrome = os.environ.get("CHROME") or (found[-1] if found else sys.exit("No Chromium found, set CHROME"))
html = (rnd / "index.html").read_text()
out = Path.home() / "Downloads/sous-chef-mockups" / rnd.name
out.mkdir(parents=True, exist_ok=True)
shutil.copy2(rnd / "index.html", out / f"{rnd.name}.html")
with tempfile.TemporaryDirectory() as tmp:
    for name, w, h, js in json.loads((rnd / "shots.json").read_text()):
        page = Path(tmp) / "page.html"
        page.write_text(html.replace("</body>", "<style>#bar{display:none!important}*{animation:none!important}</style>"
                                     f"<script>setTimeout(()=>{{{js}}},300)</script></body>"))
        png = rnd / f"{name}.png"
        png.unlink(missing_ok=True)
        subprocess.run([chrome, "--headless", "--hide-scrollbars", f"--user-data-dir={tmp}/profile", f"--window-size={w},{h}",
                        "--force-device-scale-factor=1.5", "--virtual-time-budget=4000", f"--screenshot={png}", page.as_uri()],
                       check=True, capture_output=True, timeout=90)
        shutil.copy2(png, out / png.name)
        print(png.relative_to(root), png.stat().st_size // 1024, "KB")
