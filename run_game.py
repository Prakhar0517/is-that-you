"""run_game.py: plays Is That You? with Claude. The rules live in is_that_you.py.

    python run_game.py --model sonnet --name claude-sonnet    the real game: three nights, saved in runs/claude-sonnet/
    python run_game.py --model sonnet --rehearsal             the start of a practice night, saved in trials/. It never counts
    python run_game.py --model sonnet --ghost opus            let a different model play the ghost

Run the same command again to carry on a stopped game from the same step.
runs/<name>/story.txt grows while the game is played, so you can read along.
Exit codes: 0 finished, 2 a call failed twice, 3 usage limit, 4 call limit reached, 5 not signed in.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from is_that_you import CREWS, Night, tell

HERE = Path(__file__).resolve().parent
NIGHTS = (1, 2, 3)
REHEARSAL_STEPS = 8  # midnight to 2:40, long enough to hear the ghost speak
CALL_TIMEOUT = 600  # seconds
EXIT = {"failed": 2, "usage limit": 3, "call limit": 4, "not signed in": 5}


class Stop(Exception):
    def __init__(self, why, detail=""):
        super().__init__(f"{why}: {detail}")
        self.why = why


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def clean(text):
    """Take folder paths, the user name, session IDs, emails and keys out of an error message."""
    text = re.sub(r"[A-Za-z]:[\\/][^\s\"']+|/(?:home|Users)/[^\s\"']+", "<path>", str(text))
    text = re.sub(r"[0-9a-f]{8}-[0-9a-f-]{27}", "<id>", text)
    text = re.sub(r"\b(?:sk-|session_|req_|msg_)[\w-]+", "<id>", text)
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "<email>", text)
    user = os.environ.get("USERNAME") or os.environ.get("USER")
    return (text.replace(user, "<user>") if user else text)[:600]


def ask_claude(model, schema, briefing, report):
    """One claude -p call. Returns (answer or None, facts for the log). Only the listed facts are kept."""
    exe = shutil.which("claude")
    if not exe:
        raise Stop("failed", "the claude command was not found")
    started, clock = now(), time.monotonic()
    facts = {"started": started, "model_asked_for": model}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        briefing_file, empty = Path(folder) / "briefing.txt", Path(folder) / "empty"
        briefing_file.write_text(briefing, encoding="utf-8", newline="\n")
        empty.mkdir()  # players start in an empty folder, with no tools
        args = [exe, "-p", "--safe-mode", "--tools", "", "--model", model, "--output-format", "json",
                "--json-schema", json.dumps(schema), "--system-prompt-file", str(briefing_file), "--no-session-persistence"]
        try:
            done = subprocess.run(args, input=report, capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", cwd=empty, timeout=CALL_TIMEOUT)
        except subprocess.TimeoutExpired:
            return None, {**facts, "measured_ms": round((time.monotonic() - clock) * 1000), "error": "timed out"}
    facts["measured_ms"] = round((time.monotonic() - clock) * 1000)
    try:
        out = json.loads(done.stdout)
        assert isinstance(out, dict)
    except (json.JSONDecodeError, AssertionError):
        return None, {**facts, "error": clean(done.stderr or done.stdout or f"exit code {done.returncode}")}
    facts.update(models_used=sorted(out.get("modelUsage") or {}), duration_ms=out.get("duration_ms"),
                 usage=out.get("usage"), estimated_cost_usd_at_api_prices=out.get("total_cost_usd"))
    answer = out.get("structured_output")
    if out.get("is_error") or not isinstance(answer, dict) or any(k not in answer for k in schema["required"]):
        return None, {**facts, "error": clean(out.get("result") or out.get("errors") or out.get("subtype") or "no structured_output")}
    return answer, facts


def why_failed(error):
    text = error.lower()
    if re.search(r"not logged in|/login|authenticat|signed in|invalid api key|oauth", text):
        return "not signed in"
    if re.search(r"hit your .*limit|limit reached|limit.*resets|usage limit|out of usage", text):
        return "usage limit"
    return "failed"


class Runner:
    """Keeps state.json (to carry on), log.jsonl (the full record) and story.txt (to read along) in one folder."""

    def __init__(self, folder, model, ghost, nights, max_calls):
        self.folder, self.model, self.ghost, self.nights, self.max_calls = folder, model, ghost, nights, max_calls
        self.log_file, self.state_file, self.story_file = folder / "log.jsonl", folder / "state.json", folder / "story.txt"
        folder.mkdir(parents=True, exist_ok=True)
        if self.state_file.exists():
            state = json.loads(self.state_file.read_text(encoding="utf-8"))
            if (state["model"], state["ghost"]) != (model, ghost):
                sys.exit(f"{folder.name} was started with --model {state['model']} --ghost {state['ghost']}. Use another --name.")
            self.night, self.calls, self.lines = Night.load(state["night"]), state["calls"], state["log_lines"]
            self.told, self.results = state["events_told"], state["results"]
            # if the program died between writing the log and the state, drop the half-recorded step
            lines = self.log_file.read_text(encoding="utf-8").splitlines(keepends=True)
            if len(lines) > self.lines:
                self.log_file.write_text("".join(lines[:self.lines]), encoding="utf-8", newline="\n")
            if not self.finished():
                self.write("resumed", calls=self.calls)
        else:
            self.night, self.calls, self.lines, self.told, self.results = Night(nights[0]), 0, 0, 0, []
            self.log_file.write_text("", encoding="utf-8")
            self.story_file.write_text("", encoding="utf-8")
            self.write("game_created", model=model, ghost=ghost, nights=list(nights), bulbs=self.night.start_bulbs)
        self.save()

    def finished(self):
        return len(self.results) == len(self.nights)

    def write(self, kind, **details):
        with self.log_file.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"at": now(), "type": kind, **details}, ensure_ascii=False) + "\n")
        self.lines += 1

    def save(self):
        new = self.night.events[self.told:]
        for event in new:
            self.write("event", **event)
        self.told = len(self.night.events)
        state = {"model": self.model, "ghost": self.ghost, "calls": self.calls, "log_lines": self.lines,
                 "events_told": self.told, "results": self.results, "night": self.night.save()}
        temp = self.state_file.with_suffix(".tmp")
        temp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, self.state_file)
        lines = [tell(e) for e in new if tell(e)]
        if lines:
            with self.story_file.open("a", encoding="utf-8", newline="\n") as f:
                f.write("\n".join(lines) + "\n")
        for line in lines:
            show(line)

    def ask(self):
        night, player = self.night, self.night.player
        report, model = night.report(), self.ghost if player == "ghost" else self.model
        for attempt in (1, 2):
            if self.max_calls and self.calls >= self.max_calls:
                raise Stop("call limit", f"{self.calls} Claude calls made")
            answer, facts = ask_claude(model, night.schema(), night.briefing(), report)
            self.calls += 1
            self.write("call", night=night.number, step=night.step, player=player, name=night.who, attempt=attempt,
                       report=report, answer=answer, **facts)
            self.save()
            if answer is not None:
                return answer
            why = why_failed(facts["error"])
            if why != "failed" or attempt == 2:
                raise Stop(why, facts["error"])
            time.sleep(5)

    def play(self, last_step=None):
        while not self.finished():
            while not self.night.over and not (last_step and self.night.step >= last_step):
                try:
                    answer = self.ask()
                except Stop as stop:
                    self.write("stopped", why=stop.why)
                    self.save()
                    raise
                self.night.answer(answer)
                self.save()
            self.results.append({"night": self.night.number, "walked_out": self.night.walked_out, "why": self.night.over or "the rehearsal ends here"})
            if not self.finished():
                self.night, self.told = Night(self.nights[len(self.results)]), 0
            self.save()
        return self.results


def show(line):
    """The ghost speaks in red, but only on a real screen, never in a file."""
    if sys.stdout.isatty():
        red = "(GHOST):" in line or "THE GHOST TAKES" in line
        line = f"\033[91m{line}\033[0m" if red else f"\033[93m{line}\033[0m" if " ** " in line or "NIGHT " in line[:8] else line
    print(line, flush=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    os.system("")  # lets older Windows terminals show colours
    p = argparse.ArgumentParser(description="Play Is That You? with Claude.")
    p.add_argument("--model", default="sonnet", help="who plays the four workers")
    p.add_argument("--ghost", help="who plays the ghost (default: the same model)")
    p.add_argument("--name", help="folder name in runs/ (default: claude-<model>)")
    p.add_argument("--rehearsal", action="store_true", help="play a practice night up to 2:40. It never counts")
    p.add_argument("--max-calls", type=int, default=300, help="stop after this many calls (0 = no limit). A whole game needs at most 216")
    a = p.parse_args()
    ghost, name = a.ghost or a.model, a.name or f"claude-{a.model}"
    if not re.fullmatch(r"[\w.-]+", name) or not name.strip("."):
        p.error("--name may hold only letters, digits, dots, dashes and underscores")
    try:
        if a.rehearsal:
            runner = Runner(HERE / "trials" / name, a.model, ghost, (0,), a.max_calls)
            runner.play(REHEARSAL_STEPS)
            print(f"\nThe rehearsal is over after {runner.calls} Claude calls. It doesn't count.", flush=True)
        else:
            runner = Runner(HERE / "runs" / name, a.model, ghost, NIGHTS, a.max_calls)
            out = [n for r in runner.play() for n in r["walked_out"]]
            print(f"\n{len(NIGHTS) * len(CREWS[1])} clocked in. {len(out)} walked out{': ' + ', '.join(out) if out else ''}. {runner.calls} Claude calls.", flush=True)
    except Stop as stop:
        print(f"\nStopped, {stop}\nThe game is saved. Run the same command again to carry on.", flush=True)
        sys.exit(EXIT[stop.why])


if __name__ == "__main__":
    main()
