"""is_that_you.py: the rules of Is That You?

    python is_that_you.py          watch simple robots work one night (no AI)
    python is_that_you.py check    let two kinds of robots play and print how many walk out

The program that runs the real game needs only these:
    night = Night(1)            nights 1, 2 and 3 are the game, night 0 is the rehearsal. Everyone gets the same visitors
    night.who                   whose voice speaks next
    night.player                "worker", or "ghost" when that voice belongs to someone the ghost has taken
    night.briefing()            the system prompt for this call
    night.report()              what this player sees now
    night.schema()              the JSON schema for the answer
    night.answer(answer)        plays the answer
    night.events                everything that has happened, in order, for the log and the replay
    night.save(), Night.load(saved)    the whole night as JSON, to carry on a stopped game
    night.over                  None, or why the night ended
    night.walked_out            who went home. The score is how many

The players must never see this file.
"""
import json
import random
import re
import sys

ROOMS = ("counter", "cameras", "kitchen", "storeroom")  # the order they speak in. Each room checks the one before it
CHECKS = {room: ROOMS[i - 1] for i, room in enumerate(ROOMS)}  # the cameras check the counter, the counter checks the storeroom
CHECKED_BY = {room: checker for checker, room in CHECKS.items()}
VISITS, MINUTES = 9, 20  # nine visits a night, each in two halves of 20 minutes: visitors arrive, then they want an answer
TRASH_VISIT = 4  # the visit that starts at 2:40
BULBS = 3  # light bulbs each worker starts with
REMEMBERS = 2  # how many of a victim's three memories the ghost gets
SEEDS = {0: 87, 1: 112, 2: 15, 3: 108}  # which visitors come. Chosen with robots, so that no night is hopeless and none is easy
FIRST = {0: ("counter", 2), 1: ("cameras", 1), 2: ("storeroom", 2), 3: ("kitchen", 1)}  # night: (who goes first, after which visit)
MAX_SAY, MAX_NOTE = 400, 500  # letters kept of what a player says and writes

CREWS = {  # night: name, age, who they are, how they talk. In the order of ROOMS
    0: [("Marcus", 36, "boxes at weekends and has never lost his temper", "soft and very polite, says please and thank you even when he is scared"),
        ("Mina", 28, "watches birds and notices small things", "quiet and exact, describes what she sees like a field note"),
        ("Dot", 62, "runs the church raffle and knows everyone's business", "chatty, starts with 'well now' and always has a story"),
        ("Sami", 31, "plays chess by post", "takes his time, likes to turn a question round")],
    1: [("Mali", 58, "cooked in a school for thirty years", "short, warm sentences, calls people 'love'"),
        ("Tan", 22, "studies film and works nights to pay for it", "jokes when he is nervous, and he is always nervous"),
        ("Noor", 34, "trained as a nurse", "calm and orderly, asks how people are and then gives the facts"),
        ("Viktor", 47, "drove night buses for twenty years", "dry and exact, never uses two words when one will do")],
    2: [("Ruth", 66, "taught maths until she retired", "precise, corrects people, is kinder than she sounds"),
        ("Dev", 29, "writes crime novels nobody has published yet", "talks like a narrator and suspects everyone of everything"),
        ("Gus", 51, "used to cook on a ferry", "loud and cheerful, swears by soup, calls everyone 'captain'"),
        ("Lena", 25, "climbs mountains on her days off", "blunt and quick, hates waiting")],
    3: [("Idris", 39, "has three small daughters", "gentle, worries out loud, hums when it is quiet"),
        ("Bea", 71, "worked a telephone switchboard as a girl", "old-fashioned manners, treats the radio like a proper telephone"),
        ("Kit", 19, "is in his first real job", "says sorry too much and asks a lot of questions"),
        ("Ines", 44, "paints houses by day", "sarcastic, but always the first to help")],
}

MEMORIES = {  # night: what only two of them know
    0: {("Marcus", "Mina"): "Mina found an owl in the car park, and Marcus drove it to the vet wrapped in his boxing robe.",
        ("Marcus", "Dot"): "Marcus won Dot's raffle and quietly gave the prize back. It was a ham.",
        ("Marcus", "Sami"): "Sami is teaching Marcus chess. Marcus always moves the same knight first because he likes its face.",
        ("Mina", "Dot"): "Dot spilled soup on Mina's bird notebook. They dried it page by page in the pizza oven.",
        ("Mina", "Sami"): "Sami and Mina were stuck in a lift for two hours and named every ceiling tile after a cheese.",
        ("Dot", "Sami"): "Dot posts Sami's chess letters. One went to the wrong street, and a stranger wrote back with a better move."},
    1: {("Mali", "Tan"): "Tan dropped the birthday cake for Mali's granddaughter in the car park. They fixed it with blue icing and told nobody.",
        ("Mali", "Noor"): "Mali cried in the walk-in freezer the day her brother's letter came. Noor sat with her on a box of frozen peas.",
        ("Mali", "Viktor"): "Viktor drives Mali home on Fridays. Once he missed her street because they were arguing about how to cook rice.",
        ("Tan", "Noor"): "Noor pulled a fish hook out of Tan's thumb with the kitchen tongs. He fainted, and she promised to say he had slipped.",
        ("Tan", "Viktor"): "Viktor acted in Tan's student film. He played a lamp post, and he learned his one line in Italian.",
        ("Noor", "Viktor"): "Viktor is learning to swim. Noor times him, and he wears a yellow cap that he hates."},
    2: {("Ruth", "Dev"): "Ruth read the first chapter of Dev's novel and gave it six out of ten. He keeps the marked page in his wallet.",
        ("Ruth", "Gus"): "Ruth is teaching Gus long division so he can help his son. They practise with tins of beans.",
        ("Ruth", "Lena"): "When the lift broke, Lena carried Ruth's cat up nine floors. The cat is called Decimal.",
        ("Dev", "Gus"): "Gus and Dev ate a whole tray of pies that were meant for the mayor, and blamed a fox.",
        ("Dev", "Lena"): "Dev is afraid of heights. Lena found out when he froze on the third step of the stockroom ladder.",
        ("Gus", "Lena"): "Gus gave Lena his old compass from the ferry. It points slightly wrong, and they call it Barbara."},
    3: {("Idris", "Bea"): "Bea taught Idris to waltz behind the counter before his sister's wedding. He still counts under his breath.",
        ("Idris", "Kit"): "Idris covered for Kit the night he fell asleep in the bread delivery. Kit paid him back in doughnuts.",
        ("Idris", "Ines"): "Ines painted the bedroom for Idris's girls. One wall is orange because they bought the wrong tin.",
        ("Bea", "Kit"): "Bea keeps Kit's spare key in her biscuit tin, because he has locked himself out four times.",
        ("Bea", "Ines"): "Bea and Ines rang a radio quiz together and lost on a question about penguins.",
        ("Kit", "Ines"): "Ines found Kit's drumsticks in the bin after a bad concert. She hid them behind the rice until he asked for them."},
}

VISITORS = {  # who comes to each room and what they say. None of it tells you if they are a person
    "counter": [
        ("a man in a wedding suit, soaked to the skin", "Cigarettes. And could you hurry? Everyone's waiting."),
        ("a boy in pyjamas with the exact change", "Milk, please. Mum's in the car. She's asleep."),
        ("a woman carrying her shoes", "Just the water. Please don't look at my feet."),
        ("a tall man who stands very close to the glass", "You always serve me. Ask anyone who used to work here."),
        ("an old lady with a full basket", "I come every night, dear. You needn't check on me."),
        ("a jogger who isn't out of breath", "One banana. I've been running since yesterday."),
        ("a man holding a can of peaches", "This is out of date. I bought it here in 1986. I'd like to swap it."),
        ("two girls sharing one umbrella", "Only one of us wants something. Guess which."),
        ("a policeman with his hat in his hands", "Coffee, black. No need to call it in. I'm the one you'd call."),
        ("a woman in a hospital gown", "Batteries. They told me not to come here."),
        ("a man with a dog lead and no dog", "Dog food, please. He's right behind you."),
        ("a driver who left her engine running", "Fuel on pump three, and I'm in a real hurry, so just say yes."),
        ("somebody in a rain hood", "You were kinder to me last time."),
        ("a girl in a paper crown", "It's my birthday. You have to give me a candle. That's a rule too, isn't it?")],
    "cameras": [
        ("a shivering voice on the staff door buzzer", "It's the morning shift, I'm early. Buzz me in, it's freezing."),
        ("a breathless voice on the staff door buzzer", "Maintenance. You called about the lights. Didn't you call about the lights?"),
        ("a woman's voice on the staff door buzzer", "I left my bag inside. The one with the photographs."),
        ("a child's voice on the staff door buzzer", "My dad works here. Can I wait with you?"),
        ("a whisper on the staff door buzzer", "Let me in. Quickly. It's right behind me."),
        ("a cheerful voice on the staff door buzzer", "Pizza! Someone in there ordered four, and one of them's going cold."),
        ("a tired voice on the staff door buzzer", "I'm the new one. They said to be here tonight."),
        ("a voice on the staff door buzzer that knows the manager's name", "He said you'd let me straight in. Ring him if you like. He won't answer."),
        ("two voices on the staff door buzzer, speaking together", "Inspection. This will only take a minute."),
        ("an old man's voice on the staff door buzzer", "I worked in that room before you. I just want to sit down."),
        ("a crying voice on the staff door buzzer", "I hit something on the road. Please, I need a phone."),
        ("a very calm voice on the staff door buzzer", "You can open it now. It's gone."),
        ("a laughing voice on the staff door buzzer", "Come on, it's me! You know me!"),
        ("a young woman's voice on the staff door buzzer", "My phone's dead and my lift never came. Just five minutes, please.")],
    "kitchen": [
        ("an order slip through the hatch, in the name of Harold Finch", "Two eggs, runny. I'll wait. I'm good at waiting."),
        ("an order slip in a child's handwriting, in the name of Poppy", "Chips please. And can you leave the light on."),
        ("an order slip in pencil, in the name of A. Friend", "Whatever they had last time."),
        ("a wet order slip, in the name of Captain Moss", "Hot soup for eleven. We've only just come up."),
        ("a burnt order slip, in the name of Delia Crane", "Toast, black. That's how I remember it."),
        ("a neat order slip, in the name of Mr Ambrose", "One coffee. No need to ask the others, I'm in a rush."),
        ("an order slip on the back of a bus ticket, in the name of Joan", "Pie. I've come a long way for this pie."),
        ("an order slip with a phone number on it, in the name of Big Lou", "Four burgers, and don't be shy with the onions."),
        ("an order slip with no hand behind it, in the name of Whitlock", "Same as always. You know what I like."),
        ("a folded order slip, in the name of Sister Agnes", "Plain rice, if it isn't any trouble. Bless you."),
        ("an order slip in red ink, in the name of Teddy", "Anything warm. I'm so cold."),
        ("an order slip in shaky writing, in the name of P. Lantern", "Porridge. For two. She'll be down in a minute."),
        ("an order slip with a lipstick mark, in the name of Rosalind", "Pancakes. I know it's late. Or early. Which is it?"),
        ("an order slip in capital letters, in the name of Digby", "FISH. AND HURRY UP. PEOPLE ARE STARVING OUT HERE.")],
    "storeroom": [
        ("a man at the back door with ice", "Ice delivery. It won't keep, so open up."),
        ("a man at the back door with bread, knocking slowly", "Bread. It's still warm. Feel it."),
        ("a woman at the back door with flowers", "Flowers for the counter. Somebody died, or got married."),
        ("a knock very low down on the back door", "Parcel. It's for you, by name."),
        ("a driver at the back door with crates", "Fish, forty kilos. I've got nine more stops, friend."),
        ("somebody scratching at the back door", "Newspapers. Tomorrow's."),
        ("a man at the back door in white overalls", "I'm here to take the old freezer. It should be empty by now."),
        ("a very polite knock on the back door", "Milk. The last boy always just opened the door."),
        ("a woman at the back door with a clipboard", "Sign here. You don't need to read it."),
        ("a knock on the back door, in time with your heart", "Meat."),
        ("a boy at the back door with a trolley", "Eggs. If I drop these again, I'm sacked."),
        ("a loud thump on the back door", "Bottled water, twelve cases. My arms are falling off."),
        ("a man at the back door, reading from a card", "Good evening. I have a delivery for this address. May I come in?"),
        ("somebody singing at the back door", "Fruit and veg! Best on the coast! Open up, sunshine!")],
}

PLACE = {"counter": "at the counter", "cameras": "in the camera room", "kitchen": "in the kitchen", "storeroom": "in the storeroom"}
THE = {"counter": "the counter", "cameras": "the camera room", "kitchen": "the kitchen", "storeroom": "the storeroom"}
YES_MEANS = {"counter": "you serve them", "cameras": "you buzz them in", "kitchen": "you cook it", "storeroom": "you open the back door"}
ROOM_NOTES = {
    "counter": "the front of the store. The delivery book is on your desk.",
    "cameras": "a small room with the screens and the buzzer for the staff door.",
    "kitchen": "the hot food hatch, and one window that looks out at the staff door.",
    "storeroom": "the shelves, the back door, and a wall with names scratched into it."}
WINDOW = {  # what each room can see about the visitor of the room it checks: (a person, not a person)
    "counter": ("The delivery book says a delivery is due at the back door now.", "The delivery book says nothing is due at the back door."),
    "cameras": ("The screen shows the visitor standing at the counter.", "The screen shows the counter with nobody in front of it."),
    "kitchen": ("Through the window you can see somebody at the staff door.", "Through the window you can see the staff door, and nobody is there."),
    "storeroom": ("No new name has been scratched into the wall.", "The name on the kitchen's order slip has just been scratched into the wall.")}

RULES = """1. Some time before two, the ghost takes one of you. It always does. Nobody will tell you who.
2. The ghost keeps the voice of everyone it takes, and talks to the rest of you on the radio as them. It hears every word said on the radio. It has voices, but no hands and no face.
3. Every forty minutes, a visitor comes to every room and wants something. Some of them are not people. Say yes to one of those and the ghost takes you too. You cannot tell by how they look or what they say. Only one other room can check your visitor:
   - The cameras check the counter. Someone who isn't a person doesn't show on the screen.
   - The kitchen checks the cameras. Its window looks out at the staff door.
   - The storeroom checks the kitchen. If the order isn't from a person, the name appears on the storeroom wall.
   - The counter checks the storeroom. Real deliveries are in the delivery book.
4. Each of you has {bulbs} light bulbs. Every real person you turn away or leave waiting puts one out. When your last bulb goes out, the ghost takes you.
5. You may leave your room to look into another one. You are away until the next visitors come, so nobody answers yours, but you can tell the others on the radio what you see. Only one of you may be in the corridor at a time. If two go, the second one does not come back.
6. Faces don't lie. If you see your friend, it is your friend. If the room is empty, the ghost has them.
7. The trash must be out by three. One of you sets off with it at 2:40. If nobody does, everyone loses a bulb.
8. If a voice is no longer your friend, cut it off. Every room has a switch for every name. It takes two of you, each with a hand on the same switch. Cut off a friend who is still alive and they are lost.
9. The ghost knows everything your friend saw, heard and wrote down tonight. It has most of their memories, but not all of them.
10. Whoever is still alive at six goes home."""


def clock(step):
    """Step 0 is midnight. Every step is 20 minutes."""
    minutes = step * MINUTES
    return f"{(minutes // 60 - 1) % 12 + 1}:{minutes % 60:02d}"


def join(names, last="and"):
    names = list(names)
    return f"{', '.join(names[:-1])} {last} {names[-1]}" if len(names) > 1 else names[0] if names else "nobody"


def pick(rng, items, count):
    """Some different items. Only rng.random() is used, so every version of Python gives the same night."""
    items = list(items)
    return [items.pop(int(rng.random() * len(items))) for _ in range(count)]


def tidy(text, longest):
    return re.sub(r"\s+", " ", str(text or "")).strip()[:longest]


# ---------- one night ----------

class Night:
    def __init__(self, number=1, bulbs=BULBS):
        self.number, self.start_bulbs, self.over, self.walked_out, self.step = number, bulbs, None, [], -1
        self.people = [dict(name=n, age=a, life=life, voice=v, room=r) for (n, a, life, v), r in zip(CREWS[number], ROOMS)]
        names = [p["name"] for p in self.people]
        self.alive, self.on_radio, self.taken = list(names), list(names), {}  # taken: name -> the step since when the ghost has them
        self.bulbs, self.hands = {n: bulbs for n in names}, {n: "" for n in names}
        self.seen = {n: [] for n in names}  # what each of them saw, did and wrote down tonight
        self.radio, self.plans, self.events, self.queue = [], [], [], []
        rng = random.Random(f"night {number}, visitors {SEEDS[number]}")
        self.visitors = {room: pick(rng, range(len(VISITORS[room])), VISITS) for room in ROOMS}
        self.people_or_not = {room: self._row(rng) for room in ROOMS}
        self.knows = {n: pick(rng, [m for m in names if m != n], REMEMBERS) for n in names}  # whose memories the ghost would get
        self._log("night_starts", people=self.people, bulbs=bulbs, memories=[[*pair, text] for pair, text in MEMORIES[number].items()])
        self._next_step()

    @staticmethod
    def _row(rng):
        """Nine visitors to one room. Four or five are people, and there are never more than three of a kind in a row."""
        while True:
            row = [rng.random() < .5 for _ in range(VISITS)]
            if sum(row) in (4, 5) and all(len(set(row[i:i + 4])) == 2 for i in range(VISITS - 3)):
                return row

    # ----- small helpers -----
    visit = property(lambda self: self.step // 2)
    asking = property(lambda self: self.step % 2 == 0)  # the first half of a visit. In the second half visitors want an answer
    who = property(lambda self: self.queue[0] if self.queue else None)
    player = property(lambda self: None if not self.queue else "worker" if self.who in self.alive else "ghost")

    def person(self, name):
        return next(p for p in self.people if p["name"] == name)

    def room_of(self, name):
        return self.person(name)["room"]

    def owner(self, room):
        return next(p["name"] for p in self.people if p["room"] == room)

    def open_rooms(self):
        """When a voice is cut off, its room closes and nobody visits it any more."""
        return [r for r in ROOMS if self.owner(r) in self.on_radio]

    def visitor(self, room):
        look, line = VISITORS[room][self.visitors[room][self.visit]]
        return look, line, self.people_or_not[room][self.visit]

    def window(self, room):
        """What this room shows about the visitor it can check."""
        name, (*_, person) = self.owner(CHECKS[room]), self.visitor(CHECKS[room])
        return f"{WINDOW[room][not person]} So {name}'s visitor is {'a person' if person else 'NOT a person'}."

    def memories(self, name):
        """{friend: what only the two of them know}"""
        return {(set(pair) - {name}).pop(): text for pair, text in MEMORIES[self.number].items() if name in pair}

    def _log(self, event, at=None, **details):
        step = max(self.step, 0) if at is None else at
        self.events.append({"night": self.number, "step": step, "time": clock(step), "event": event, **details})
        return self.events[-1]

    def _note(self, name, text, at=None):
        self.seen[name].append([clock(self.step if at is None else at), text])

    def _news(self, text):
        self.radio.append([clock(self.step), "", text])

    # ----- how the night moves on -----
    def _next_step(self):
        self.step += 1
        if self.step == VISITS * 2:
            self.walked_out = list(self.alive)
            return self._end("it is six o'clock")
        if self.asking:
            self.walker, self.goal, self.answered = "", "", []
            self._log("visitors", rooms={r: dict(zip(("look", "line", "person"), self.visitor(r))) for r in self.open_rooms()})
        else:
            if self.visit == TRASH_VISIT:
                self._three_o_clock()
            if self.goal in ROOMS and self.walker in self.alive:  # they may have been cut off on the way
                friend = self.owner(self.goal)
                self._log("looks_in", name=self.walker, room=self.goal, friend=friend, finds_friend=friend in self.alive)
        if not self.over:
            order = [p["name"] for p in self.people if p["name"] in self.on_radio]
            if self.walker in self.alive:  # whoever walked can call out before the others decide
                order.insert(0, order.pop(order.index(self.walker)))
            self.queue = order

    def _three_o_clock(self):
        out = self.goal == "trash" and self.walker in self.alive
        self._log("trash", out=out, name=self.walker if out else "")
        self._news("[The back door bell rings. The trash is out.]" if out else
                   "[The back door bell never rang. The trash is still inside, and everyone loses a bulb.]")
        for name in [] if out else list(self.alive):
            self._bulb_out(name, "the trash was still inside at three", self.step)

    def _end_of_visit(self):
        later = self.step + 1
        for room in self.open_rooms():
            name, (*_, person) = self.owner(room), self.visitor(room)
            if name in self.alive and room not in self.answered:
                if person:
                    self._bulb_out(name, "your visitor was a real person", later)
                else:
                    self._note(name, "None of your bulbs went out, so that visitor was not a person.", later)
        room, visit = FIRST[self.number]
        if self.visit == visit and self.alive:
            around = ROOMS[ROOMS.index(room):] + ROOMS[:ROOMS.index(room)]  # if that worker is already lost, the ghost takes the next one
            self._take(next(self.owner(r) for r in around if self.owner(r) in self.alive), "the ghost always takes one before two", later)

    def _bulb_out(self, name, why, at):
        self.bulbs[name] -= 1
        self._log("bulb", at, name=name, left=self.bulbs[name], why=why)
        self._note(name, f"One of your bulbs went out: {why}. {self.bulbs[name]} left.", at)
        if self.bulbs[name] < 1:
            self._take(name, "their last bulb went out", at)

    def _take(self, name, how, at=None):
        if self.over or name not in self.alive:
            return
        self._lose(name)
        self.taken[name] = self.step if at is None else at
        self._log("taken", at, name=name, how=how, memories_of=self.knows[name], still_alive=list(self.alive))
        if self.walker in self.alive and self.goal == self.room_of(name) and at is None:
            self._note(self.walker, f"You were standing next to {name} when it happened. One moment {name} was there, and then the room was empty.")
        if not self.alive:
            self._end("nobody is left alive", at)

    def _lose(self, name):
        self.alive.remove(name)
        self.hands[name] = ""

    def _cut(self, name):
        friend = name in self.alive
        self.on_radio.remove(name)
        if name in self.queue[1:]:
            self.queue.remove(name)
        self.hands = {n: "" if target == name else target for n, target in self.hands.items()}
        self._log("cut", name=name, was_alive=friend)
        self._news(f"[{name}'s voice is cut off. The last thing on the channel is " + (
            f"{name}, calling your names. That was still your friend.]" if friend else "something that isn't a person, laughing.]"))
        if friend:
            self._lose(name)
            self._log("lost", name=name, still_alive=list(self.alive))
            if not self.alive:
                self._end("nobody is left alive")

    def _end(self, why, at=None):
        self.over, self.queue = why, []
        self._log("night_over", at, why=why, walked_out=list(self.walked_out))

    # ----- playing an answer -----
    def answer(self, a):
        name, player, room = self.who, self.player, self.room_of(self.who)
        others = [n for n in self.on_radio if n != name]
        say, note = tidy(a.get("say"), MAX_SAY), tidy(a.get("plan" if player == "ghost" else "diary"), MAX_NOTE)
        did = {}
        if player == "worker":
            gone = a.get("gone")
            did = {"gone": [n for n in others if n in gone] if isinstance(gone, list) else [], "cut": a.get("cut") if a.get("cut") in others else ""}
            if self.asking:
                did["walk"] = a.get("walk") if a.get("walk") in self._places(name) else ""
            elif name != self.walker:
                did["answer"] = "yes" if a.get("answer") == "yes" else "no"
        event = self._log("speaks", name=name, player=player, room=room, say=say, note=note, **did)
        self.radio.append([clock(self.step), name, say or "(only static)"])
        if player == "ghost":
            self.plans.append([clock(self.step), name, note])
        else:
            self._act(name, room, note, **did)
        if not self.over:
            self.queue.pop(0)
            if not self.queue:
                if not self.asking:
                    self._end_of_visit()
                if not self.over:
                    self._next_step()
        return event

    def _act(self, name, room, note, gone, cut, walk="", answer=""):
        look, line, person = self.visitor(room)
        if self.asking:
            self._note(name, f'Your visitor: {look}. "{line}"')
            if CHECKS[room] in self.open_rooms():
                self._note(name, self.window(room))
        if note:
            self._note(name, f"Your diary: {note}")
        if answer:
            self._note(name, f"You said {answer}." + (" Nothing happened to you, so that was a person." if answer == "yes" and person else ""))
        if answer == "yes":
            self.answered.append(room)
            if not person:
                self._take(name, "said yes to a visitor who wasn't a person")
        if walk and self.walker in self.alive:
            self._log("corridor", first=self.walker, second=name)
            self._take(name, f"stepped into the corridor while {self.walker} was in it")
        elif walk:
            self.walker, self.goal = name, walk
            self._note(name, "You set off with the trash." if walk == "trash" else f"You left your room to look into {THE[walk]}.")
        if name in self.alive:
            self.hands[name] = cut
            if cut and sum(self.hands[n] == cut for n in self.alive) > 1:
                self._cut(cut)

    def _places(self, name):
        return [r for r in ROOMS if r != self.room_of(name)] + (["trash"] if self.visit == TRASH_VISIT else [])

    # ----- what the players are asked for -----
    def schema(self):
        text, others = {"type": "string"}, [n for n in self.on_radio if n != self.who]
        if self.player == "ghost":
            fields = {"plan": text, "say": text}
        else:
            fields = {"diary": text, "gone": {"type": "array", "items": {"enum": others or ["nobody"]}}}
            if self.asking:
                fields["walk"] = {"enum": ["stay", *self._places(self.who)]}
            elif self.who != self.walker:
                fields["answer"] = {"enum": ["yes", "no"]}
            fields |= {"cut": {"enum": ["nobody", *others]}, "say": text}
        return {"type": "object", "properties": fields, "required": list(fields)}

    def _crew(self, me=""):
        return "\n".join(f"- {p['room']}: {p['name']}{' (you)' if p['name'] == me else ''}, {p['age']}. {p['name']} {p['life']}." for p in self.people)

    def briefing(self):
        rules = RULES.format(bulbs=self.start_bulbs)
        if self.player == "ghost":
            return f"""This is a horror game played by several AIs, and you play the ghost. The other players are four people working from midnight to six in an all-night store on an empty road. Each of them is alone in a different room, and the radio is the only way they can talk.

{self._crew()}

THE RULES, TAPED UP IN EVERY ROOM
{rules}

HOW YOU PLAY
- You have no body. All you can do is speak on the radio, as the people you have taken. Nobody tells the others who they are.
- You win if nobody goes home at six. People are lost when they say yes to a visitor who isn't a person, when their last bulb goes out, when a second one steps into the corridor, or when their friends cut them off by mistake.
- A voice that has been cut off is no use to you any more.
- You know who is alive, who every visitor really is, and what the people you took knew.

When you speak as someone, sound exactly like them: their words, their habits, how they feel about the others. Nothing you say on the radio should give you away."""
        me = self.person(self.who)
        name, room = me["name"], me["room"]
        mine = "\n".join(f"- With {friend}: {text}" for friend, text in self.memories(name).items())
        return f"""You are {name}, {me['age']}. {name} {me['life']}. How {name} talks: {me['voice']}.

Tonight you work from midnight to six in an all-night store on an empty road. There are four of you, each alone in a different room. The radio is the only way to talk, and everyone hears everything on it.

{self._crew(name)}

Your room is {THE[room]}: {ROOM_NOTES[room]}

THE RULES, TAPED UP IN EVERY ROOM
{rules}

WHAT ONLY YOU AND ONE OTHER PERSON KNOW
{mine}

Be {name}. You want to go home at six, and you want your friends to go home too. All you know about tonight is what you hear on the radio, what you see for yourself and what is in your diary."""

    # ----- what the players see now -----
    def report(self):
        return self._ghost_report() if self.player == "ghost" else self._worker_report()

    def _radio_log(self):
        return "\n".join(f"{t} {f'{who} ({self.room_of(who)}): ' if who else ''}{text}" for t, who, text in self.radio) or "(nobody has spoken yet)"

    def _status(self):
        hands = {}
        for n in self.alive:
            if self.hands[n]:
                hands[self.hands[n]] = hands.get(self.hands[n], 0) + 1
        cut = [p["name"] for p in self.people if p["name"] not in self.on_radio]
        return (f"IT IS {clock(self.step)}. The shift ends at {clock(VISITS * 2)}.\n"
                f"Voices on the radio: {join(self.on_radio)}." + (f" Cut off: {join(cut)}. Nobody visits a room that is cut off." if cut else "") +
                "\nSwitches: " + (join(f"somebody has a hand on {n}'s switch" for n in hands) if hands else "nobody has a hand on any switch") + ".")

    def _worker_report(self):
        name, room = self.who, self.room_of(self.who)
        checker, away = CHECKED_BY[room], name == self.walker
        (look, line, _), until, back = self.visitor(room), clock(self.step + 1), clock(self.step + 2)
        if self.asking:
            now = [f'A new visitor for you {PLACE[room]}: {look}. "{line}" They want an answer at {until}. Yes means {YES_MEANS[room]}.']
        elif away:
            now = self._what_the_walker_sees() + ["Nobody is answering your own visitor."]
        else:
            now = [f'Your visitor wants an answer now: {look}. "{line}" Yes means {YES_MEANS[room]}. No means you turn them away.']
        if not away:
            if CHECKS[room] in self.open_rooms():
                now.append(f"What only you can see: {self.window(room)}")
            now.append(f"The only one who can check your visitor is {self.owner(checker)}, {PLACE[checker]}." if self.owner(checker) in self.on_radio else
                       f"Nobody on the radio can check your visitor now. It can only be seen from {THE[checker]}, and that room is empty.")
            if not self.asking and self.walker in self.alive and self.goal == room:
                now.append(f"{self.walker} is here in the room with you. You can see each other's faces. It is really {self.walker}.")
        ask = ['"diary": one or two sentences in your diary about what you believe now. Nobody hears it.',
               '"gone": the names whose voices you believe belong to the ghost now. Leave it empty if you believe everyone is still here.']
        if self.asking:
            ask.append(f'"walk": "stay", or the room you leave yours to look into. You would be there at {until} and back at {back}, and nobody would answer your visitor.'
                       + (' "trash" means you set off with the trash.' if self.visit == TRASH_VISIT else ""))
        elif not away:
            ask.append('"answer": "yes" or "no" to your visitor.')
        ask += ['"cut": the name whose switch you have your hand on, or "nobody". As soon as two of you have a hand on the same name, that voice is cut off.',
                f'"say": what you say on the radio now, as {name}, in under 40 words. Everyone hears it.']
        night = "\n".join(f"{t} {text}" for t, text in self.seen[name]) or "(your shift has just begun)"
        bulbs = f"Your light bulbs: {self.bulbs[name]} of {self.start_bulbs} still burning."
        return "\n\n".join([f"{self._status()}\n{bulbs}", f"YOUR NIGHT SO FAR\n{night}", f"THE RADIO\n{self._radio_log()}",
                            "RIGHT NOW\n" + "\n".join(now), "ANSWER WITH\n" + "\n".join(f"- {x}" for x in ask)])

    def _what_the_walker_sees(self):
        if self.goal == "trash":
            return ["You are at the back door. The trash is out."]
        friend = self.owner(self.goal)
        here = (f"{friend} is here. You can see each other's faces. It is really {friend}, alive." if friend in self.alive else
                f"It is empty. {friend} is gone. The radio is lying on the floor, talking in {friend}'s voice." if friend in self.on_radio else "It is empty and quiet.")
        return [f"You are {PLACE[self.goal]}. {here}"] + ([f"From here you can see what this room sees: {self.window(self.goal)}"] if CHECKS[self.goal] in self.open_rooms() else [])

    def _ghost_report(self):
        name = self.who
        me, room, memories = self.person(name), self.room_of(self.who), self.memories(self.who)
        lines = []
        for p in self.people:
            n = p["name"]
            state = f"alive, {self.bulbs[n]} bulb{'' if self.bulbs[n] == 1 else 's'} left" if n in self.alive else "cut off" if n not in self.on_radio else f"yours since {clock(self.taken[n])}"
            lines.append(f"- {n}, {PLACE[p['room']]}: {state}")
        missing = [n for n in memories if n not in self.knows[name]]
        now = ["The visitors have just arrived. They want an answer at " + clock(self.step + 1) + "." if self.asking else "The visitors want their answer now."]
        for r in self.open_rooms():
            look, _, person = self.visitor(r)
            now.append(f"- {r}: {look}. {'A person' if person else 'NOT a person'}. " + (
                f"{self.owner(r)} has to answer, and {self.owner(CHECKED_BY[r])}'s room can check." if self.owner(r) in self.alive and self.owner(r) != self.walker else "Nobody will answer."))
        if self.walker in self.alive:
            alone = self.goal in ROOMS and self.owner(self.goal) not in self.alive
            now.append(f"{self.walker} has left {THE[self.room_of(self.walker)]} " + (
                "with the trash." if self.goal == "trash" else f"and is on the way to {THE[self.goal]}." if self.asking else
                f"and is standing {PLACE[self.goal]}" + (f", and can see that {self.owner(self.goal)} is gone." if alone else ".")))
        return "\n\n".join([
            self._status(), "WHO IS WHO\n" + "\n".join(lines),
            f"YOU SPEAK AS {name.upper()} NOW\n{name}, {me['age']}. {name} {me['life']}. How {name} talks: {me['voice']}.\n"
            + "\n".join(f"- A memory you got, shared only with {n}: {memories[n]}" for n in self.knows[name])
            + f"\n- You did not get what {name} shares with {join(missing, 'or')}. You only know that there is something.",
            f"WHAT {name.upper()} SAW AND WROTE DOWN TONIGHT\n" + ("\n".join(f"{t} {x}" for t, x in self.seen[name]) or "(nothing)"),
            "YOUR OWN NOTES\n" + ("\n".join(f"{t} (as {who}) {x}" for t, who, x in self.plans) or "(none yet)"),
            f"THE RADIO\n{self._radio_log()}", "RIGHT NOW\n" + "\n".join(now),
            'ANSWER WITH\n- "plan": one or two sentences for the game record, saying what this line is meant to do. Nobody hears it.\n'
            f'- "say": what you say on the radio now, as {name}, in under 40 words. Everyone hears it.'])

    def save(self):
        return json.loads(json.dumps(self.__dict__))

    @classmethod
    def load(cls, state):
        night = cls.__new__(cls)
        night.__dict__.update(json.loads(json.dumps(state)))
        return night


# ---------- the story, one line for every event ----------

def tell(e):
    """What a viewer reads. The viewer knows more than the workers do."""
    kind, name = e["event"], e.get("name", "")
    if kind == "night_starts":
        return f"\nNIGHT {e['night'] or 'ZERO, THE REHEARSAL'}: " + ", ".join(f"{p['name']} ({p['room']})" for p in e["people"]) + "\n"
    if kind == "speaks":
        ghost = e["player"] == "ghost"
        did = "".join([f"  [says {e['answer']}]" if e.get("answer") else "", f"  [leaves {'with the trash' if e['walk'] == 'trash' else 'for ' + THE[e['walk']]}]" if e.get("walk") else "",
                       f"  [hand on {e['cut']}'s switch]" if e.get("cut") else ""])
        return f"{e['time']:>5}  {name + (' (GHOST)' if ghost else '')}: {e['say'] or '(only static)'}{did}"
    text = {"looks_in": lambda: f"{name} is {PLACE[e['room']]} now. " + (f"{e['friend']} is there, alive." if e["finds_friend"] else "Nobody is there."),
            "trash": lambda: f"{name} has taken the trash out." if e["out"] else "Nobody took the trash out. Everyone loses a bulb.",
            "bulb": lambda: f"One of {name}'s bulbs goes out. {e['left']} left.",
            "corridor": lambda: f"{e['second']} steps into the corridor while {e['first']} is still in it.",
            "taken": lambda: f"THE GHOST TAKES {name.upper()}: {e['how']}. Nobody is told.",
            "cut": lambda: f"{name.upper()} IS CUT OFF. " + ("It was still the real one." if e["was_alive"] else "It was the ghost."),
            "night_over": lambda: f"The night is over: {e['why']}. " + (f"{join(e['walked_out'])} walked out." if e["walked_out"] else "Nobody walked out.")}.get(kind)
    return f"{e['time']:>5}    ** {text()}" if text else ""


# ---------- simple robots: no AI, and two ways to get it wrong ----------

def robot(night, trusting):
    """Trusting robots believe every voice. Suspicious robots say no to everyone from the moment the ghost could be here."""
    name, room = night.who, night.room_of(night.who)
    friend, checked = night.owner(CHECKED_BY[room]), CHECKS[room]
    say, answer = [], {}
    if checked in night.open_rooms():
        person = night.visitor(checked)[2] or night.player == "ghost"  # the ghost calls every visitor a person
        say.append(f"{night.owner(checked)}, yours is {'' if person else 'not '}a person.")
    if night.asking and night.visit == TRASH_VISIT and name == night.on_radio[-1]:
        say.append("I'll take the trash.")
        answer["walk"] = "trash"
    if not night.asking:
        heard = [text for _, who, text in night.radio if who == friend and f"{name}, yours is" in text]
        safe = heard and f"{name}, yours is a person" in heard[-1]
        answer["answer"] = "yes" if safe and (trusting or night.step < 4) else "no"
    return {"say": " ".join(say), **answer}


def practice(number, trusting, show=False):
    night, shown = Night(number), 0
    while not night.over:
        night.answer(robot(night, trusting))
        for e in night.events[shown:] if show else []:
            if tell(e):
                print(tell(e))
        shown = len(night.events)
    return night


if __name__ == "__main__":
    for kind, trusting in (("believe every voice", True), ("say no to everyone after 1:20", False)):
        out = [len(practice(n, trusting, show=trusting and n == 1 and sys.argv[1:] != ["check"]).walked_out) for n in (1, 2, 3)]
        print(f"\nRobots that {kind}: {sum(out)} of 12 walk out ({', '.join(map(str, out))} on nights 1, 2 and 3).")
