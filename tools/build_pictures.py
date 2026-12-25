"""python tools/build_pictures.py: takes the pictures for the README and the link preview from pictures.html. Needs Pillow and Chrome or Edge.

The pictures were drawn for one game, runs/claude-sonnet. Before it takes them, this script checks that every line quoted in them
was really said or written in that game or its rehearsal.
"""
import re
import sys
import tempfile
from pathlib import Path

from PIL import Image

from build_gif import find_browser, shoot
from gamelog import ROOT, load

PAGE, OUT = ROOT / "tools" / "pictures.html", ROOT / "docs" / "pictures"
CARDS = {"badges": 900, "excuse": 860, "witness": 900, "hood": 900, "tickets": 850, "echo": 900, "switch": 900}  # name: height. All are 1600 wide
STILL = [(1.0, 1500), (3.0, 3000), (7.0, 3600), (11.0, 2600), (14.0, 3400), (18.0, 3800)]  # the opening scene: (second, how long to show it in ms)
MOVING = [(1.65, 1.85), (4.95, 5.15), (8.85, 9.05), (11.65, 12.45), (15.8, 16.1)]  # from second to second, one frame every 50 ms


def flat(text):
    return re.sub(r"[^\w']+", " ", text.replace("\u2019", "'").lower()).strip()


def check():
    """Stops if a picture quotes something that is not in the log."""
    page = PAGE.read_text(encoding="utf-8")
    said = [e for folder in ("runs", "trials") for n in load(ROOT / folder / "claude-sonnet")["nights"] for e in n["events"] if e["event"] == "speaks"]
    log = [flat(e[k]) for e in said for k in ("say", "note")]
    quotes = [x for x in re.findall("\u201c([^\u201d]+)\u201d", page) if "${" not in x] + re.findall(r'(?:ask|dodge|thank): "([^"]+)"', page)
    rows = re.findall(r'\["([\d:]+)", "(\w+)", "([^"]+)"\]', page)  # the receipt: time, who, what
    wrong = [q for q in quotes if not any(flat(q) in x for x in log)]
    wrong += [say for time, who, say in rows if not any(e["time"] == time and e["name"] == who and flat(say) in flat(e["say"]) for e in said)]
    pets = sum(len(re.findall(r"\bpet\b", e["say"])) for n in load(ROOT / "runs" / "claude-sonnet")["nights"] for e in n["events"] if e["event"] == "speaks")
    if wrong or not quotes or not len(rows) == pets == int(re.search(r"(\d+) pets", page)[1]):
        sys.exit(f"Not in the log: {wrong or f'{len(rows)} rows on the receipt, but {pets} in the game'}")
    print(f"{len(quotes) + len(rows)} quotes checked against the log")


def main():
    check()
    browser, page = find_browser(), PAGE.as_uri()
    OUT.mkdir(parents=True, exist_ok=True)
    times = sorted([(t, ms) for t, ms in STILL] + [(a + .05 * i, 50) for a, b in MOVING for i in range(round((b - a) / .05) + 1)])
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        folder = Path(d)
        for name, height in CARDS.items():
            shoot(browser, folder, [f"{page}?card={name}"], 1600, height)[0].save(OUT / f"{name}.png", optimize=True)
        shoot(browser, folder, [f"{page}?card=preview"], 1280, 640)[0].convert("RGB").save(ROOT / "docs" / "preview.png", optimize=True)
        frames = [im.convert("RGB").quantize(200, dither=Image.Dither.NONE) for im in shoot(browser, folder, [f"{page}?card=hero&t={t:.2f}" for t, _ in times], 1200, 690)]
    frames[0].save(OUT / "scene.gif", save_all=True, append_images=frames[1:], duration=[ms for _, ms in times], loop=0, optimize=True)
    for f in [*sorted(OUT.iterdir()), ROOT / "docs" / "preview.png"]:
        print(f"{f.name}: {f.stat().st_size // 1024} KB")
    print(f"the scene: {len(frames)} frames, {sum(ms for _, ms in times) / 1000:.0f} seconds")


if __name__ == "__main__":
    main()
