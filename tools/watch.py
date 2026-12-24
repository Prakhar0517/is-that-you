"""python tools/watch.py: follow the game in a second window while it is played. The ghost speaks in red.

It only reads the story, so it can't disturb the game. Ctrl+C stops watching, not the game.
"""
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from run_game import show  # noqa: E402


def newest():
    stories = [*ROOT.glob("trials/*/story.txt"), *ROOT.glob("runs/*/story.txt")]
    return max(stories, key=lambda f: f.stat().st_mtime, default=None)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    os.system("")  # lets older Windows terminals show colours
    current, done = None, 0
    print("Waiting for the game. Leave this window open.", flush=True)
    while True:
        story = newest()
        if story:
            text = story.read_text(encoding="utf-8", errors="replace")
            if story != current or len(text) < done:
                current, done = story, 0
                print(f"\n{'The rehearsal' if story.parent.parent.name == 'trials' else 'The real game'}: {story.parent.name}", flush=True)
            whole = text.rfind("\n") + 1  # never show half a line
            for line in text[done:whole].splitlines():
                show(line)
            done = max(done, whole)
        time.sleep(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
