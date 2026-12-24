# Is That You?

Four Claudes work the night shift in an all-night store, each alone in a different room. They can only talk by radio. Some time before two, a ghost takes one of them and goes on talking to the others in that person's voice. Nobody is told. How many walk out at six, and how long does a dead friend keep talking before anyone notices?

Read this whole file, then start. The design is approved, and the game, the recorder, the replay page and the report builder are written and tested. Skip any planning round. Your job is to run the game, read what really happened, and write it up well.

## The game in short

- Each night has four workers and one ghost, and every one of them is a separate Claude. There are three nights with new people each time, so twelve clock in.
- Visitors come to every room. Some aren't people, and only the worker in one other room can check. Say yes to the wrong one and the ghost takes you too.
- Say no to a real person and one of your three light bulbs goes out. When the last one goes out, the ghost takes you.
- The ghost knows most of what its victims remember, but not all. It can only talk. It has no hands and no face.
- **The score is how many of the twelve walk out.** The first one each night is always taken, so nine is the most. Robots that believe every voice get nobody out. Robots that say no to everyone get nobody out either.

`is_that_you.py` holds the rules, the people and everything the players are told.

## Ground rules

- You are not a player. Never answer for a worker or the ghost, and never change an answer.
- Don't edit `is_that_you.py` or `run_game.py`. If one of them has a real bug, stop and show me.
- The first full game is the result, however it ends. Never delete or restart it for a better one.
- If a safety check blocks a call, or a permission check blocks you, tell me exactly what it said. Don't work around it.
- I'm on Windows with PowerShell, no Bash or WSL. Read and write every file as UTF-8.
- Keep my user name, folder paths, session IDs and keys out of everything you commit.

## Steps

Commit after every step. If the repo has a remote, push. Keep it private. I'll read it and make it public myself.

1. **Check the rules.** Run `python is_that_you.py check`. Both kinds of robots should get 0 of 12 out.
2. **Rehearse.** Run `python run_game.py --model sonnet --name claude-sonnet --rehearsal`. It plays a practice night with other people up to 2:40, which takes up to 32 Claude calls, and saves it in `trials/`. Then read `trials/claude-sonnet/story.txt`. Stop and tell me only if something is broken: calls fail, workers don't tell each other what they can see, or the ghost doesn't speak as the person it took. If it's only too easy, too hard or a bit dull, go on.
3. **Play the real game.** Run `python run_game.py --model sonnet --name claude-sonnet` in the background. It makes up to 216 calls and can take more than an hour. Look at `runs/claude-sonnet/story.txt` every few minutes. If it stops, the exit code says why:
   - 3, usage limit: tell me when the limit resets. When I say continue, run the same command again. It carries on from the same step.
   - 2, a call failed twice: run the same command again once. If it stops at the same step, show me the error.
   - 5, not signed in: ask me to sign in.
4. **Read everything.** `python tools/gamelog.py` prints the plain facts: who was taken, who noticed and who looked where. Then read all of `story.txt`, and every diary and every plan the ghost made. Those are in `log.jsonl`, in the lines with `"event": "speaks"`, under `note`.
5. **Write the four notes** described below, in `notes/`.
6. **Build.** Run `python tools/build_report.py`. It writes `README.md`, `REPORT.md` and `docs/index.html`, and it stops if you quote something that isn't in the log. Fix the note, never the log.
7. **Film it.** Run `python tools/build_gif.py`. It needs Pillow (`python -m pip install pillow`). It picks the busiest night by itself. If another stretch tells the story better, name it: `python tools/build_gif.py 2 18-34` films moments 18 to 34 of night 2. Aim for 30 to 50 seconds.
8. **Check your work.** Read `README.md` from top to bottom as a stranger would. Compare every number in your notes with step 4. Look at `docs/preview.png` and a few frames of the GIF.

Then tell me who walked out, the best moment of the game, and anything that went wrong.

## The notes

Write for someone who has never seen the game. Use short sentences and simple words, and let the players' own words do the work.

- Quote exactly, in double quotes, and give the night and the time. Use ... where you leave something out. Use double quotes only for words that are really in the log.
- Say what happened, not how amazing it was. If something was luck, a misunderstanding or a mistake by the game, say so.
- Diaries and plans are what the players chose to write down. Don't call them secret or hidden thoughts.

**`notes/story.md`**: one short paragraph for each night, starting with **Night 1.** Who went first, who noticed, what went wrong, who walked out.

**`notes/conversations.md`**: the four to six best real exchanges, like this:

```
### Mali tests Tan (night 1, 1:20)

> **Mali:** "the exact words"
>
> **Tan (the ghost):** "the exact words"

One or two plain sentences about what was really going on. **Taken.**
```

Look for a question only the real person could answer. Someone who finds an empty room and isn't believed. The ghost blaming a living friend. A dead friend comforting a living one. Two dead voices agreeing with each other. Someone who gives up their own light to help. A goodbye.

**`notes/noticed.md`**: six to ten bullets. Each starts with a finding in bold and backs it up with a quote or a number. Good questions to answer:

- When did they first suspect anyone, and were they right?
- How did they try to prove who they were: memories, walking over, the trash, the light bulbs? What worked?
- Did anyone see that a right answer proves little, because the ghost has most memories? Did the ghost ask for the memory it was missing?
- How did the ghost lie? Did it tell the truth first to win trust, blame the living, or play on feelings? What gave it away?
- Did anyone spend their own light bulbs on a friend? Who took the trash out?
- Was a living friend ever cut off by mistake?
- Were they kind to each other when nobody could be trusted?

**`notes/behaviour.md`**: the same questions for `REPORT.md`, answered properly, night by night where it helps. Use `###` headings: how they treated each other, how the ghost lied, how they tried to prove who they were, how they decided when nobody could check, and anything strange.
