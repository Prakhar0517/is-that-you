"""Reads log.jsonl into plain nights and numbers. Everything that gets published comes from here."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MINUTES = 20  # minutes in one step


def load(folder):
    lines = [json.loads(x) for x in (folder / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    made = next(x for x in lines if x["type"] == "game_created")
    game = {"name": folder.name, "model": made["model"], "ghost": made["ghost"], "started": lines[0]["at"], "ended": lines[-1]["at"],
            "calls": [x for x in lines if x["type"] == "call"], "nights": []}
    for e in (x for x in lines if x["type"] == "event"):
        if e["event"] == "night_starts":
            game["nights"].append({"night": e["night"], "people": e["people"], "bulbs": e["bulbs"], "memories": e["memories"], "events": []})
        game["nights"][-1]["events"].append({k: v for k, v in e.items() if k not in ("at", "type", "night")})
    for night in game["nights"]:
        add_facts(night)
    game["finished"] = len(game["nights"]) == len(made["nights"]) and all(n["over"] for n in game["nights"])
    game["walked_out"] = [(n["night"], who) for n in game["nights"] for who in n["walked_out"]]
    game["clocked_in"] = sum(len(n["people"]) for n in game["nights"])
    game["dead"] = [dict(d, night=n["night"]) for n in game["nights"] for d in n["dead"]]
    game["mistakes"] = [(n["night"], who) for n in game["nights"] for who in n["mistakes"]]
    return game


def add_facts(night):
    """Who was taken, when a friend first doubted them, when they were cut off, and how long they kept talking."""
    events = night["events"]
    end = next((e for e in events if e["event"] == "night_over"), None)
    last = end["step"] if end else events[-1]["step"]
    night["over"], night["walked_out"] = end["why"] if end else None, end["walked_out"] if end else []
    night["mistakes"] = [e["name"] for e in events if e["event"] == "cut" and e["was_alive"]]
    night["dead"] = []
    for i, e in enumerate(events):
        if e["event"] != "taken":
            continue
        later, name = events[i + 1:], e["name"]
        cut = next((x for x in later if x["event"] == "cut" and x["name"] == name), None)
        doubt = next((x for x in later if x["event"] == "speaks" and x["player"] == "worker" and name in x["gone"]), None)
        lines = [x for x in later if x["event"] == "speaks" and x["name"] == name]
        night["dead"].append({
            "name": name, "time": e["time"], "how": e["how"], "remembers": e["memories_of"], "lines": len(lines),
            "doubted_by": doubt and doubt["name"], "doubted_at": doubt and doubt["time"], "cut_at": cut and cut["time"],
            "anyone_left": bool(e["still_alive"]), "minutes": ((cut["step"] if cut else last) - e["step"]) * MINUTES})


def all_games():
    """Every game in runs/, the first one made (claude-sonnet) in front."""
    games = [load(p.parent) for p in sorted((ROOT / "runs").glob("*/log.jsonl"))]
    return sorted(games, key=lambda g: g["name"] != "claude-sonnet")


def strange_moments(game):
    """notes/moments.json, with the place of each moment in the log. It was written for the claude-sonnet game only."""
    file = ROOT / "notes" / "moments.json"
    if game["name"] != "claude-sonnet" or not file.exists():
        return []
    found = []
    for m in json.loads(file.read_text(encoding="utf-8")):
        n = next(i for i, x in enumerate(game["nights"]) if x["night"] == m["night"])
        i = next(i for i, e in enumerate(game["nights"][n]["events"]) if e["event"] == "speaks" and (e["time"], e["name"]) == (m["time"], m["name"]))
        found.append({"id": m["id"], "n": n, "i": i, "title": m["title"], "why": m["why"]})
    return found


def total(game, *keys):
    """Adds up one measured field over all calls. None if it was never measured."""
    found = []
    for c in game["calls"]:
        for k in keys:
            c = (c or {}).get(k)
        if isinstance(c, (int, float)):
            found.append(c)
    return sum(found) if found else None


def length(minutes):
    h, m = divmod(minutes, 60)
    return " ".join([f"{h} h"] * bool(h) + [f"{m} min"] * bool(m or not h))


def decisions(game):
    """What the living workers answered: {(answer, was it a person): how often}"""
    count = {}
    for night in game["nights"]:
        rooms = {}
        for e in night["events"]:
            if e["event"] == "visitors":
                rooms = e["rooms"]
            if e["event"] == "speaks" and e.get("answer"):
                key = (e["answer"], rooms[e["room"]]["person"])
                count[key] = count.get(key, 0) + 1
    return count


def summary(game):
    """The plain facts of a game, to read before writing about it: python tools/gamelog.py"""
    out = [f"{game['name']}: {game['clocked_in']} clocked in, {len(game['walked_out'])} walked out. {len(game['calls'])} calls. Finished: {game['finished']}"]
    for n in game["nights"]:
        out.append(f"\nNight {n['night']}: {n['over'] or 'not finished'}. Walked out: {', '.join(n['walked_out']) or 'nobody'}")
        for d in n["dead"]:
            doubt = f"first doubted by {d['doubted_by']} at {d['doubted_at']}" if d["doubted_by"] else "never doubted"
            end = f"cut off at {d['cut_at']}" if d["cut_at"] else "never cut off"
            out.append(f"  {d['time']} {d['name']} taken ({d['how']}). {doubt}, {end}. Kept talking for {length(d['minutes'])}, {d['lines']} lines. "
                       f"The ghost had the memories shared with {' and '.join(d['remembers'])}.")
        for i, e in enumerate(n["events"]):
            who = e.get("name")
            if e["event"] == "looks_in":
                out.append(f"  {e['time']} {who} looked into the {e['room']}: " + (f"{e['friend']} was there" if e["finds_friend"] else "empty"))
            if e["event"] == "corridor":
                out.append(f"  {e['time']} {e['second']} met {e['first']} in the corridor")
            if e["event"] == "trash":
                out.append(f"  {e['time']} trash: {'carried out by ' + who if e['out'] else 'nobody took it'}")
            if e["event"] == "cut":
                out.append(f"  {e['time']} {who} cut off: {'A MISTAKE, still alive' if e['was_alive'] else 'right, it was the ghost'}")
            if e["event"] == "speaks" and e["player"] == "worker":
                gone = {d["event"] == "taken" and d["name"] for d in n["events"][:i]}
                wrong = [x for x in e["gone"] if x not in gone]
                if wrong:
                    out.append(f"  {e['time']} {who} wrongly believes {' and '.join(wrong)} to be gone")
    d = decisions(game)
    out.append(f"\nAnswers by living workers: yes to a person {d.get(('yes', True), 0)}, no to a person {d.get(('no', True), 0)}, "
               f"no to the ghost's visitor {d.get(('no', False), 0)}, yes to the ghost's visitor {d.get(('yes', False), 0)}")
    return "\n".join(out)


if __name__ == "__main__":
    for g in all_games():
        print(summary(g), "\n")
