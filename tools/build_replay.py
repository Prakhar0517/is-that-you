"""python tools/build_replay.py [folder with a game] [page to write]: turns the logs into docs/index.html, one self-contained page."""
import base64
import json
import sys
from pathlib import Path

from gamelog import ROOT, all_games, load, strange_moments

sys.path.insert(0, str(ROOT))
from is_that_you import BULBS, RULES  # noqa: E402

REPO = "https://github.com/Prakhar0517/is-that-you"
SITE = "https://prakhar0517.github.io/is-that-you"


def build(games, out):
    data = [{"name": g["name"], "nights": [{k: n[k] for k in ("night", "people", "bulbs", "events")} for n in g["nights"]], "moments": strange_moments(g)} for g in games]
    safe = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")  # nothing a player says can end the script
    font = lambda name: base64.b64encode((ROOT / "tools" / "fonts" / name).read_bytes()).decode()
    page = (ROOT / "tools" / "replay_template.html").read_text(encoding="utf-8")
    for key, value in (("/*SIGN*/", font("sign.woff2")), ("/*TILL*/", font("till.woff2")), ("/*TILLBOLD*/", font("till-bold.woff2")),
                       ("/*SITE*/", SITE), ("/*REPO*/", REPO), ('/*RULES*/""', safe(RULES.format(bulbs=BULBS))), ("/*DATA*/[]", safe(data))):
        assert key in page, key
        page = page.replace(key, value)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(page, encoding="utf-8", newline="\n")
    print(f"wrote {out.name} with {sum(len(g['nights']) for g in data)} nights, {out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        build([load(Path(sys.argv[1]))], Path(sys.argv[2]))
    else:
        build(all_games(), ROOT / "docs" / "index.html")
