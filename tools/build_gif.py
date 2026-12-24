"""Films docs/index.html with headless Chrome or Edge into docs/replay.gif, and takes docs/preview.png for link previews. Needs Pillow.

    python tools/build_gif.py            the night with the most drama, its most important moments
    python tools/build_gif.py 2 18-34    night 2, moments 18 to 34. The replay's address shows them as #night2-18 when paused
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

from gamelog import ROOT, all_games

W, H, PER_SHEET = 960, 600, 8
BROWSERS = [r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            "google-chrome", "chromium", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
LONGEST = 50_000  # ms
BIG = ("taken", "looks_in", "cut", "trash", "night_over")


def best_night(nights):
    return max(nights, key=lambda n: (sum(e["event"] in ("taken", "cut", "looks_in") for e in n["events"]), n["night"]))


def moments(night):
    """The turning points, with the lines around them if there is time for them."""
    events = night["events"]
    big = [i for i, e in enumerate(events) if e["event"] in BIG]
    for around in ((-1, 0, 1), (-1, 0), (0,)):
        near = {i + k for i in big for k in around if 0 <= i + k < len(events)} | {0}
        chosen = [i for i in sorted(near) if events[i]["event"] in (*BIG, "speaks", "night_starts")]
        if sum(hold(events[i]) for i in chosen) <= LONGEST:
            break
    return chosen


def hold(e):
    """How long to show a moment, in ms."""
    if e["event"] == "speaks":
        return min(3600, 800 + 18 * len(e["say"]))
    return {"night_over": 4000, "night_starts": 1600}.get(e["event"], 1700)


def film(browser, folder, shots, w, h):
    """Several moments stacked in one tall page, so the browser starts only a few times. shots: (night, moment, how far into it)"""
    page, images = (ROOT / "docs" / "index.html").as_uri(), []
    for i in range(0, len(shots), PER_SHEET):
        part = shots[i:i + PER_SHEET]
        html, png = folder / f"{w}-{i}.html", folder / f"{w}-{i}.png"
        html.write_text("<style>body{margin:0}iframe{display:block;border:0}</style>" + "".join(
            f'<iframe width={w} height={h} src="{page}?frame=1&night={n}&i={m}&k={k}"></iframe>' for n, m, k in part), encoding="utf-8")
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-sandbox", "--hide-scrollbars", "--allow-file-access-from-files",
                        f"--user-data-dir={folder / 'profile'}", f"--window-size={w},{h * len(part)}", "--virtual-time-budget=6000",
                        f"--screenshot={png}", html.as_uri()], capture_output=True, timeout=180, check=True)
        whole = Image.open(png).convert("RGB")
        images += [whole.crop((0, h * j, w, h * (j + 1))) for j in range(len(part))]
    return images


def main():
    browser = next((b for b in BROWSERS if Path(b).exists() or shutil.which(b)), None)
    if not browser:
        sys.exit("Chrome or Edge was not found")
    nights = all_games()[0]["nights"]
    night = next(n for n in nights if n["night"] == int(sys.argv[1])) if len(sys.argv) > 1 else best_night(nights)
    if len(sys.argv) > 2:
        first, last = map(int, sys.argv[2].split("-"))
        chosen = [i for i in range(first, last + 1) if night["events"][i]["event"] not in ("visitors", "corridor")]
    else:
        chosen = moments(night)
    events = night["events"]
    lies = [i for i in chosen if events[i]["event"] == "speaks" and events[i]["player"] == "ghost"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        frames = film(browser, Path(d), [(night["night"], i, .62 if events[i]["event"] != "speaks" else .35) for i in chosen], W, H)
        preview = film(browser, Path(d), [(night["night"], (lies or chosen)[0], .35)], 1200, 630)[0]
    preview.save(ROOT / "docs" / "preview.png")
    frames = [im.quantize(160, dither=Image.Dither.NONE) for im in frames]
    out = ROOT / "docs" / "replay.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=[hold(events[i]) for i in chosen], loop=0, optimize=True)
    print(f"night {night['night']}, {len(frames)} moments, {sum(hold(events[i]) for i in chosen) / 1000:.0f} seconds, {out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
