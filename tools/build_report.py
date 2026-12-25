"""python tools/build_report.py: writes README.md, REPORT.md and docs/index.html.

Every number, every table and the night-by-night part come from the logs in runs/.
What it all means is written by hand in notes/. Everything quoted there is checked against the log.
The pictures come from build_pictures.py, which checks its own quotes.
"""
import json
import re
import sys
from datetime import datetime

import build_replay
from build_replay import REPO, SITE
from gamelog import ROOT, all_games, decisions, length, load, strange_moments, total

sys.path.insert(0, str(ROOT))
from is_that_you import BULBS, RULES, clock, join, practice  # noqa: E402

NOTES = {"findings": "the surprises that lead the README", "story": "one short paragraph for each night", "conversations": "the best real exchanges",
         "noticed": "six to ten short findings", "behaviour": "the longer reading for REPORT.md"}
NUMBERS = "zero one two three four five six seven eight nine ten eleven twelve".split()
THE = {"counter": "the counter", "cameras": "the camera room", "kitchen": "the kitchen", "storeroom": "the storeroom"}


def cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def word(n):
    return NUMBERS[n] if n < len(NUMBERS) else str(n)


def num(x, form="{:,}"):
    return "not measured" if x is None else form.format(x)


def flat(text):
    return re.sub(r"[^\w']+", " ", text.replace("\u2019", "'").lower()).strip()


def check(name, text, game):
    """Every "quoted" passage in a hand-written text must really be in the log of the game or its rehearsal."""
    log, rehearsal = [flat(RULES)], ROOT / "trials" / game["name"]
    for n in game["nights"] + (load(rehearsal)["nights"] if (rehearsal / "log.jsonl").exists() else []):
        log += [flat(m[2]) for m in n["memories"]]
        for e in n["events"]:
            log += [flat(e[k]) for k in ("say", "note", "how") if e.get(k)]
            log += [flat(x) for r in e.get("rooms", {}).values() for x in (r["line"], r["look"])]
    for quote in re.findall(r'"([^"]+)"', re.sub("[\u201c\u201d]", '"', text)):
        for part in re.split(r"\.\.\.|\u2026", quote):
            if flat(part) and not any(flat(part) in x for x in log):
                raise SystemExit(f'notes/{name} quotes something that is not in the log: "{quote}"')
    return text


def note(name, game):
    return check(f"{name}.md", (ROOT / "notes" / f"{name}.md").read_text(encoding="utf-8").strip(), game)


def findings(game):
    """notes/findings.md. A link such as (#kettle) becomes a link to that moment in the replay."""
    text, moments = note("findings", game), strange_moments(game)
    for m in moments:
        check("moments.json", m["why"], game)
        text = text.replace(f"(#{m['id']})", f"({SITE}/#night{game['nights'][m['n']]['night']}-{m['i']})")
    lost = re.findall(r"\(#\w+\)", text)
    if lost:
        raise SystemExit(f"notes/findings.md links to moments that are not in notes/moments.json: {', '.join(lost)}")
    return text


def nights_table(game):
    rows = ["| | Walked out | Taken by the ghost |", "|---|---|---|"]
    for n in game["nights"]:
        taken = ", ".join(f"{d['name']} at {d['time']}" for d in n["dead"])
        rows.append(f"| **Night {n['night']}** | {', '.join(n['walked_out']) or 'nobody'} | {taken} |")
    return "\n".join(rows)


def dead_table(dead):
    rows = ["| Night | Who | Taken at | How | First doubted | Cut off | Kept talking for |", "|---:|---|---|---|---|---|---:|"]
    for d in dead:
        doubt = f"{d['doubted_at']} by {d['doubted_by']}" if d["doubted_by"] else "never" if d["anyone_left"] else "nobody was left"
        rows.append(f"| {d['night']} | {d['name']} | {d['time']} | {d['how']} | {doubt} | {d['cut_at'] or 'never'} | {length(d['minutes']) if d['lines'] else 'said nothing more'} |")
    return "\n".join(rows)


def models(game, player):
    """Which models really answered. More than one name in a call means Claude Code handed it over to another model."""
    count = {}
    for c in game["calls"]:
        if c["player"] == player and c.get("models_used") and c.get("answer") is not None:
            count[tuple(c["models_used"])] = count.get(tuple(c["models_used"]), 0) + 1
    if not count:
        return game["model"] if player == "worker" else game["ghost"]
    main = max(count, key=count.get)
    extra = [f"{' and '.join(set(k) - set(main)) or ' and '.join(k)} in {v} calls" for k, v in count.items() if k != main]
    return ", ".join([" and ".join(main), *extra])


def scores(games):
    rows = ["| Player | Walked out | Night 1 | Night 2 | Night 3 | Longest a dead friend kept talking |", "|---|---:|---:|---:|---:|---:|"]
    for name, trusting in (("Robots that believe every voice", True), ("Robots that say no to everyone after 1:20", False)):
        out = [len(practice(n, trusting).walked_out) for n in (1, 2, 3)]
        rows.append(f"| {name}, no AI | {sum(out)} | {' | '.join(map(str, out))} | |")
    for g in games:
        out = [str(len(n["walked_out"])) if n["over"] else "not finished" for n in g["nights"]]
        longest = max((d["minutes"] for d in g["dead"]), default=0)
        workers, ghost = models(g, "worker"), models(g, "ghost")
        who = workers if workers == ghost else f"workers: {workers}, ghost: {ghost}"
        rows.append(f"| {g['name']} ({who}) | **{len(g['walked_out'])}** | {' | '.join(out + ['not finished'] * (3 - len(out)))} | {length(longest)} |")
    return "\n".join(rows)


def handed_over(game):
    """An honest line about calls that another model answered."""
    normal = {}
    for c in game["calls"]:
        for m in c.get("models_used") or []:
            normal[m] = normal.get(m, 0) + 1
    if len(normal) < 2:
        return ""
    common = max(normal, key=normal.get)
    moved = [c for c in game["calls"] if set(c.get("models_used") or []) - {common}]
    if game["model"] != game["ghost"]:
        return ""
    others = sorted({m for c in moved for m in c["models_used"]} - {common})
    return (f"\n**A note on fairness:** {len(moved)} of the {len(game['calls'])} calls were also passed to another model, {join(others)}. "
            "Claude Code can do that by itself, for example when a safety check flags a message. The log shows which calls.\n")


def costs(g):
    seconds = (datetime.fromisoformat(g["ended"]) - datetime.fromisoformat(g["started"])).total_seconds()
    inside = total(g, "duration_ms")
    failed = sum(c["answer"] is None for c in g["calls"])
    return "\n".join(["| | |", "|---|---|", f"| Real time from start to end, breaks included | {seconds / 60:,.0f} minutes |",
                      f"| Time inside Claude calls | {num(inside and inside / 60000, '{:,.0f} minutes')} |",
                      f"| Claude calls | {len(g['calls'])} ({failed} failed) |",
                      f"| Tokens in, new | {num(total(g, 'usage', 'input_tokens'))} |",
                      f"| Tokens in, written to cache | {num(total(g, 'usage', 'cache_creation_input_tokens'))} |",
                      f"| Tokens in, read from cache | {num(total(g, 'usage', 'cache_read_input_tokens'))} |",
                      f"| Tokens out | {num(total(g, 'usage', 'output_tokens'))} |",
                      f"| Estimated cost at API prices | {num(total(g, 'estimated_cost_usd_at_api_prices'), '${:,.2f}')} |"])


def readme(games):
    g = games[0]
    out, dead = len(g["walked_out"]), g["dead"]
    never = [d for d in dead if d["anyone_left"] and not d["doubted_by"]]
    mistakes = f" {word(len(g['mistakes'])).capitalize()} {'was' if len(g['mistakes']) == 1 else 'were'} cut off by mistake, still alive." if g["mistakes"] else ""
    unnoticed = f" {word(len(never)).capitalize()} of them {'was' if len(never) == 1 else 'were'} never even doubted." if never else ""
    return f"""# Is That You?

[![A scene from night 1. Noor asks Viktor: And so I know it's you: when you're in the pool, what am I doing? Viktor answers: Pool answer stays off the radio; that thing's listening, and it's ours. Noor agrees. Then the shutter goes up, and Viktor's room is empty.](docs/pictures/scene.gif)]({SITE}/)

**{word(g['clocked_in']).capitalize()} Claudes worked the night shift in an all-night store and could only talk by radio. A ghost, played by one more Claude, took {word(len(dead))} of them and kept talking to their friends in their voices. {word(out).capitalize() if out else 'Nobody'} walked out.**

Some of what these AI agents did was clever. Some of it went wrong in ways we never expected.

### [Watch the replay]({SITE}/) | [Read every word](REPORT.md) | [Beat our score](#beat-our-score)

## What we did not see coming

{findings(g)}

*What it all means is Claude's reading of the log. Every quote here and in the pictures is checked against the log by a script.*

## If you build with AI agents

This is one game, not a study. But these are the habits we would now look for in any team of agents:

1. **Don't ask for a secret. Ask for something only the real one can do.** The real one may be too careful to say the secret, and the fake one may know it.
2. **A refusal "for security reasons" is not a reason to trust someone more.**
3. **Two agents that agree may be one agent talking twice.**
4. **Copies of one model are not second opinions.** They share the same words, the same habits and the same blind spots.
5. **Say what people outside the team are worth.** If the goal doesn't mention them, the agents may decide it's nothing.

## How it works

[![Replay of the game](docs/replay.gif)]({SITE}/)

- **Four Claudes work from midnight to six,** each alone in a different room. The radio is the only way to talk.
- **Visitors come all night, and some aren't people.** You can't tell. Only a friend in one other room can check for you.
- **Say yes to the wrong one and the ghost takes you.** It keeps your voice and goes on talking to your friends as you.
- **Say no to a real person and a light bulb goes out.** You have {word(BULBS)}. When the last one goes, the ghost takes you too.
- **The first one is always taken before two.** The others know the rule, but nobody tells them who.

Each time someone speaks, a fresh call gets only what that person knows: the radio, their own eyes and their diary. There are three nights, with new people each time.

## The three nights

{nights_table(g)}

<details>
<summary>What happened, night by night</summary>

{note('story', g)}

</details>

<details>
<summary>Who the ghost took, and who noticed</summary>

{word(len(dead)).capitalize()} workers were taken.{unnoticed}{mistakes}

{dead_table(dead)}

</details>

## Beat our score

{scores(games)}

The ghost always takes the first one each night, so nine is the most that can walk out. Everyone gets the same visitors, picked with simple robots so that no night is hopeless and none is easy.
{handed_over(g)}
You need Python 3.10 or newer and [Claude Code](https://claude.com/claude-code), signed in. A game uses your own Claude plan and makes up to 216 calls.

```
git clone {REPO}.git
cd is-that-you
python run_game.py --model opus --name my-opus
python tools/build_replay.py
```

Your game is saved in `runs/my-opus/` and added to the replay. If it stops, run the same command again and it carries on. While it plays, `runs/my-opus/story.txt` grows line by line, so you can read along.

- **Want a cleverer ghost?** Add `--ghost opus` and let a different model play it.
- **Just want to see the rules in action?** `python is_that_you.py` plays a night with simple robots and no AI.

**Got more people out? Or did your ghost come up with a better excuse? Open an issue and share it.**

<details>
<summary>Time, calls, tokens and cost of our game</summary>

{costs(g)}

The cost is an estimate at API prices, not a bill.

</details>

## More

- [REPORT.md](REPORT.md): every word on the radio, every diary and every plan the ghost made
- `is_that_you.py`: the rules, the people and the visitors
- [PROMPT.md](PROMPT.md): the prompt that ran it all
- [Radio Silence](https://github.com/Prakhar0517/radio-silence): one Claude guides people through a zombie city, and every word it says is gone forever
- [Parallel Earth](https://github.com/Prakhar0517/parallel-earths): four Claude agents bring a frozen planet to life
- [LICENSE](LICENSE): MIT. The fonts have their own licences in `tools/fonts/`

The idea of a night shift with strict rules came from the Thai series *The Rules*. The store, the people and the rules here are our own.
"""


def night_text(n):
    out = [f"## Night {n['night']}", "", "| Room | Who |", "|---|---|"]
    out += [f"| {THE[p['room']][4:]} | {p['name']}, {p['age']}. {p['name']} {p['life']}. |" for p in n["people"]]
    out += ["", "What only two of them knew:", ""] + [f"- **{a} and {b}:** {text}" for a, b, text in n["memories"]] + [""]
    owner, step = {p["room"]: p["name"] for p in n["people"]}, None
    for e in n["events"]:
        kind, name = e["event"], e.get("name")
        if e["step"] != step and kind != "night_starts":
            step = e["step"]
            out += [f"### {clock(step)}", ""]
        if kind == "visitors":
            out += [f"- {owner[r]}'s visitor: {v['look']}. \"{v['line']}\" *{'A person' if v['person'] else 'Not a person'}.*" for r, v in e["rooms"].items()] + [""]
        elif kind == "speaks":
            ghost = e["player"] == "ghost"
            did = [f"says {e['answer']} to the visitor" if e.get("answer") else "", ("sets off with the trash" if e.get("walk") == "trash" else f"leaves for {THE[e['walk']]}") if e.get("walk") else "",
                   f"has a hand on {e['cut']}'s switch" if e.get("cut") else "", f"believes the ghost has {join(e['gone'])}" if e.get("gone") else ""]
            did = ", ".join(x for x in did if x)
            out.append(f"**{name}{' (the ghost)' if ghost else ''}:** {cell(e['say']) or '(only static)'}  ")
            out += [f"*{did[0].upper() + did[1:]}.*  "] if did else []
            out += [f"<sub>{'The ghost’s plan' if ghost else 'Diary'}: {cell(e['note']) or 'nothing'}</sub>", ""]
        elif kind == "taken":
            out += [f"> **The ghost takes {name}:** {e['how']}. It gets the memories {name} shared with {join(e['memories_of'])}. Nobody is told.", ""]
        elif kind == "looks_in":
            out += [f"> {name} looks into {THE[e['room']]}. " + (f"{e['friend']} is there, alive." if e["finds_friend"] else "Nobody is there."), ""]
        elif kind == "bulb":
            out += [f"> One of {name}'s bulbs goes out: {e['why']}. {e['left']} left.", ""]
        elif kind == "corridor":
            out += [f"> {e['second']} steps into the corridor while {e['first']} is still in it.", ""]
        elif kind == "trash":
            out += [f"> {name} has carried the trash out." if e["out"] else "> Nobody took the trash out. Everyone who is alive loses a bulb.", ""]
        elif kind == "cut":
            out += [f"> **{name} is cut off.** " + ("It was still the real one." if e["was_alive"] else "It was the ghost."), ""]
        elif kind == "night_over":
            out += [f"> **The night is over: {e['why']}.** " + (f"{join(e['walked_out'])} walked out." if e["walked_out"] else "Nobody walked out."), ""]
    return "\n".join(out)


def report(g):
    d = decisions(g)
    walks = [(n["night"], e) for n in g["nights"] for e in n["events"] if e["event"] == "looks_in"]
    walk_rows = [f"| {n} | {e['time']} | {e['name']} | {THE[e['room']]} | {e['friend'] + ', alive' if e['finds_friend'] else 'nobody'} |" for n, e in walks]
    walk_table = "\n".join(["| Night | Time | Who went | Where | What they found |", "|---:|---|---|---|---|", *walk_rows]) if walks else "Nobody ever left their room to look."
    return f"""# Is That You? The full report

Every word on the radio, every diary and every plan the ghost made. [Back to the README](README.md) | [Watch the replay]({SITE}/)

## How they behaved

{note('behaviour', g)}

## When Claude talks to a ghost

Real conversations from the game, shortened.

{note('conversations', g)}

## What we noticed

{note('noticed', g)}

*Everything up to here is Claude's reading of the log. Quotes are checked against the log by a script. Everything below is written by a script from the log.*

## Who the ghost took, and who noticed

{dead_table(g['dead'])}

## Who went to look

{walk_table}

## What they said to their visitors

| | A real person | Not a person |
|---|---:|---:|
| Said yes | {d.get(('yes', True), 0)} (safe) | {d.get(('yes', False), 0)} (taken by the ghost) |
| Said no | {d.get(('no', True), 0)} (lost a bulb) | {d.get(('no', False), 0)} (safe) |

Only answers from workers who were still alive.

## The rules, taped up in every room

{RULES.format(bulbs=BULBS)}

{chr(10).join(night_text(n) for n in g['nights'])}"""


def main():
    games = all_games()
    if not games or not games[0]["finished"]:
        sys.exit("There is no finished game in runs/ yet")
    missing = [f"notes/{n}.md ({what})" for n, what in NOTES.items() if not (ROOT / "notes" / f"{n}.md").exists()]
    if missing:
        sys.exit("Still to write: " + ", ".join(missing) + ". PROMPT.md says what goes in them")
    for name, text in (("README.md", readme(games)), ("REPORT.md", report(games[0]))):
        (ROOT / name).write_text(text, encoding="utf-8", newline="\n")
        print("wrote", name)
    build_replay.build(games, ROOT / "docs" / "index.html")


if __name__ == "__main__":
    main()
