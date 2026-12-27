"""Whole lives by chance of three people who follow `docs/storing.md` word for word, each with a device that keeps one file. Between any two lines of
a list the program can end, answers of the server get lost, letters come late, twice or under another name, and now and then somebody has only an old
backup of the file and does what the page says about that.

- No place in a chain has two texts, neither in a room nor in letters.
- Each message in a room, and each letter, is there for whoever it was written for, or something says that it is not. That has to have a reason.
- Each text that a person wrote arrives once, or something says that it did not.
- An old message that comes again under another name is not taken for a new one.

The device that somebody had before an old copy came back doesn't count for letters: what it had not read is lost, as the page says.

Usage: lives.py PROGRAM [SEED [LIVES]]. A life that fails is cut down to the steps that it needs, and these are printed."""

import collections
import copy
import json
import random
import sys

from driver import Driver, Refused

PEOPLE, ROOMS = ["ann", "ben", "cem"], ["first", "second"]
WAYS = {"write": 8, "say": 2, "sync": 9, "keys": 2, "ask": 2, "copy": 2, "old copy": 1, "again": 1, "other name": 1, "used key": 0.5, "late": 1}
# What the page says to take out of an old copy.
TAKEN = ["readers", "texts", "events", "waiting", "places"]
stats = collections.Counter()


class Crash(Exception):
    """The program ends here."""


class Server:
    def __init__(self):
        self.devices, self.mail, self.room, self.names, self.count = {}, collections.defaultdict(list), collections.defaultdict(list), {}, 0

    def name(self, what):
        self.count += 1
        return f"{what}{self.count}"

    def take(self, device, transaction, what):
        """It knows the names of requests, and does each once."""
        if device not in self.devices:
            return
        if (device, transaction) in self.names:
            assert self.names[device, transaction] == what, "a second try has other bytes"
            return
        self.names[device, transaction] = what
        if what["to"] in ROOMS:
            self.room[what["to"]].append({**what, "id": self.name("event"), "by": device})
        else:
            self.mail[what["to"]].append({**what, "id": self.name("letter"), "by": device, "identity": self.devices[device]["identity"]})

    def claim(self, device):
        there = self.devices[device]
        there["given"].append(there["keys"].pop(0) if there["keys"] else there["fallback"])
        return there["given"][-1]


class Life:
    def __init__(self, call, seed):
        chance = random.Random(seed)
        self.call, self.server, self.now = call, Server(), 0
        self.crash, self.lost = chance.choice([0, 0.02, 0.1]), chance.choice([0, 0.05, 0.2])
        self.chance = chance
        # Who wrote each text and its bytes, whom each session of a room is for, who was given its key, and what stands at each place of a chain.
        self.written, self.meant, self.holders, self.chains, self.unknown = {}, {}, {}, {}, set()
        # Whether a letter can get lost though everybody does what the page says.
        self.may_lose = False
        self.people = {name: Person(self, name) for name in PEOPLE}

    def step(self, way, seed):
        self.chance = random.Random(seed)
        self.now += 1
        person = self.people[self.chance.choice(PEOPLE)]
        try:
            person.does(way)
        except Crash:
            stats["crashes"] += 1
        self.look()

    def look(self):
        """No place in a chain has two texts."""
        for of, events in [*self.server.room.items(), *self.server.mail.items()]:
            for event in events:
                raw = bytes.fromhex(event["bytes"])
                if of in ROOMS:
                    place = event["session"], self.call("read", self.reader(event), raw).split(" ")[0]
                else:
                    place = chain_of(event["kind"], raw)
                known = self.chains.setdefault(place, event["bytes"])
                assert known == event["bytes"], f"two texts have one key, place {place[1]} of a chain, by {event['by']}"

    def reader(self, event):
        return self.call("import", bytes.fromhex(self.keys[event["session"]]))

    keys = {}

    def end(self):
        self.crash = self.lost = 0
        for _ in range(4):
            for person in self.people.values():
                self.now += 20
                person.settle()
        self.look()
        for person in self.people.values():
            person.check()


def chain_of(kind, raw):
    """The ratchet key of a letter, and its place in the chain."""
    fields = parts(raw)
    if kind == "0":
        fields = parts(fields[4])
    return fields[1], fields[2]


def parts(raw):
    raw, at, found = raw[1:-8] if raw[1] == 0x0A and b"\x10" == raw[35:36] else raw[1:], 0, {}

    def varint():
        nonlocal at
        number = shift = 0
        while True:
            byte = raw[at]
            at += 1
            number |= (byte & 127) << shift
            shift += 7
            if byte < 128:
                return number

    while at < len(raw):
        tag = varint()
        if tag & 7:
            size = varint()
            found[tag >> 3] = raw[at:at + size]
            at += size
        else:
            found[tag >> 3] = varint()
    return found


class Person:
    """A device keeps one file, `disk`. Each change is made in a copy of it, and `save` replaces the whole."""

    def __init__(self, life, name):
        self.life, self.name, self.call, self.server = life, name, life.call, life.server
        self.copies, self.count, self.said, self.old_devices, self.late = [], 0, set(), set(), 0
        self.log_in({})

    def log_in(self, kept):
        self.count += 1
        self.device = f"{self.name}{self.count}"
        self.disk = {"account": None, "sessions": {}, "readers": {}, "rooms": {}, "outbox": [], "texts": {}, "events": {}, "waiting": [], "place": 0,
                     "places": {room: 0 for room in ROOMS}, "letters": {}, "shown": [], "healed": {}, "wanted": [], "asked": {}, **kept}
        account = self.call("new_account")
        self.disk["account"] = self.call("save_account", account)
        self.server.devices[self.device] = {"identity": self.call("identity_key", account), "keys": [], "fallback": None, "given": [], "old fallbacks": []}
        crash, lost, self.life.crash, self.life.lost = self.life.crash, self.life.lost, 0, 0
        self.give_out_keys()
        self.life.crash, self.life.lost = crash, lost

    # The world of a program

    def line(self):
        if self.life.chance.random() < self.life.crash:
            raise Crash

    def answer(self):
        """The server did it. Its answer can get lost, and the program ends."""
        if self.life.chance.random() < self.life.lost:
            stats["lost answers"] += 1
            raise Crash
        self.line()

    def save(self, state):
        self.line()
        self.disk = copy.deepcopy(state)
        self.line()

    def file(self):
        return copy.deepcopy(self.disk)

    def says(self, what):
        self.said.add(what)

    # Give out keys

    def give_out_keys(self):
        state = self.file()
        account = self.call("restore_account", state["account"])
        if self.call("one_time_keys", account) == "-" and len(self.server.devices[self.device]["keys"]) < 2:
            for _ in range(self.life.chance.choice([1, 3])):
                self.call("new_one_time", account)
            there = self.server.devices[self.device]
            if there["fallback"] is None or self.life.chance.random() < 0.3:
                self.call("new_fallback", account)
                # The account keeps two, so a letter to the one before them is lost.
                there["old fallbacks"].append(there["fallback"])
                self.life.may_lose |= any(key in there["given"] for key in there["old fallbacks"][:-1] if key)
            state["account"] = self.call("save_account", account)
            self.save(state)
        keys = self.call("one_time_keys", account)
        try:
            fallback = self.call("fallback_key", account)
        except Refused:
            fallback = "-"
        upload = [key.replace("-", "") for key in (keys, fallback)]
        if not any(upload):
            return
        there = self.server.devices[self.device]
        # A key that was taken since is there again after a second try, since the server has forgotten it.
        again = [key for key in cut(upload[0], 64) if key not in there["keys"]]
        self.life.may_lose |= any(key in there["given"] for key in again)
        there["keys"] += again
        there["fallback"] = upload[1] or there["fallback"]
        self.answer()
        self.call("published", account, "".join(upload) or "-")
        state["account"] = self.call("save_account", account)
        self.save(state)

    # Letters

    def letter(self, state, device, content):
        """`encrypt`, and beside the session its bytes with the name under which they go out. The caller saves."""
        identity = self.server.devices[device]["identity"]
        kept = state["sessions"].setdefault(identity, [])
        if kept:
            session = self.call("restore_session", kept[0])
        else:
            session = self.call("begin", self.call("restore_account", state["account"]), bytes.fromhex(identity), bytes.fromhex(self.server.claim(device)))
            kept.insert(0, None)
        kind, raw = self.call("encrypt", session, json.dumps(content).encode()).split(" ")
        kept[0] = self.call("save_session", session)
        self.put(state, {"to": device, "kind": kind, "bytes": raw})

    def put(self, state, what):
        # The next name comes from the file too, so no name stands for two things.
        state["last name"] = state.get("last name", 0) + 1
        state["outbox"].append([str(state["last name"]), what])

    def send(self):
        for name, what in list(self.disk["outbox"]):
            self.server.take(self.device, name, what)
            self.answer()
            state = self.file()
            state["outbox"] = [it for it in state["outbox"] if it[0] != name]
            self.save(state)

    def read_letter(self, event):
        state = self.file()
        state["place"] += 1
        identity, raw, account = event["identity"], bytes.fromhex(event["bytes"]), None
        kept = state["sessions"].setdefault(identity, [])
        plain, answers = None, set()
        belongs = [at for at, saved in enumerate(kept) if event["kind"] == "1" or self.call("is_begun_by", self.call("restore_session", saved), raw) == "true"]
        for at in belongs:
            session = self.call("restore_session", kept[at])
            try:
                plain = self.call("decrypt", session, event["kind"], raw)
            except Refused as error:
                answers.add(str(error))
                continue
            kept.insert(0, kept.pop(at))
            break
        if event["kind"] == "0" and not belongs:
            account = self.call("restore_account", state["account"])
            try:
                session, plain = self.call("accept", account, bytes.fromhex(identity), raw).split(" ")
                kept.insert(0, None)
            except Refused as error:
                answers.add(str(error))
        if plain is None:
            self.lost_letter(state, event, answers)
            return
        kept[0] = self.call("save_session", session)
        if account is not None:
            state["account"] = self.call("save_account", account)
        content = json.loads(bytes.fromhex(plain))
        state["letters"][event["id"]] = content
        if "key" in content:
            self.take_key(state, content, event["by"])
        elif "wants" in content:
            state["wanted"].append([event["by"], content["wants"]])
        self.save(state)

    def lost_letter(self, state, event, answers):
        """Not there any more: it was read, or it is lost. Then a new session, at most once an hour, and later the lost keys are asked for."""
        if event["id"] in state["letters"]:
            self.save(state)
            return
        assert self.life.may_lose, f"{self.name} can't read a letter by {event['by']}, and nothing has happened: {sorted(answers)}"
        stats["letters that nobody can read"] += 1
        self.says(event["id"])
        identity = event["identity"]
        if event["by"] in self.server.devices and self.life.now - state["healed"].get(identity, -100) > 10:
            state["healed"][identity] = self.life.now
            state["sessions"][identity].insert(0, None)
            before = state["sessions"][identity][1:]
            state["sessions"][identity] = []
            self.letter(state, event["by"], {"hello": True})
            state["sessions"][identity] += before
        self.save(state)

    def take_key(self, state, content, by):
        reader = self.call("new_reader" if content["key"] == "sent" else "import", bytes.fromhex(content["bytes"]))
        session = self.call("reader_id", reader)
        known = state["readers"].get(session)
        if known:
            old = self.call("import", known["bytes"])
            if self.call("continues", reader, old) != "true" or int(self.call("first_known", reader)) >= int(self.call("first_known", old)):
                return
        state["readers"][session] = {"bytes": self.call("export", reader, self.call("first_known", reader)), "room": content["room"], "by": by}

    # A room

    def ready_room(self, room):
        """The session of the room. A new one if there is none, if it is not ready, or if others are there."""
        others = sorted(set(self.server.devices) - {self.device})
        now = self.disk["rooms"].get(room)
        if now and now["is_ready"] and now["others"] == others and now["left"] > 0:
            return
        state = self.file()
        sender, reader = self.call("new_room").split(" ")
        session = self.call("sender_id", sender)
        own = self.call("export", reader, self.call("first_known", reader))
        self.life.keys[session] = own
        self.life.meant[session], self.life.holders[session] = {self.device, *others}, {self.device}
        state["readers"][session] = {"bytes": own, "room": room, "by": self.device}
        state["rooms"][room] = {"sender": self.call("save_sender", sender), "session": session, "others": others, "is_ready": False, "left": 5}
        self.save(state)
        key = self.call("session_key", sender)
        for device in others:
            self.letter(state, device, {"key": "sent", "bytes": key, "room": room})
        state["rooms"][room]["is_ready"] = True
        self.life.holders[session] = {self.device, *others}
        self.save(state)

    def write(self, room, text):
        self.ready_room(room)
        state = self.file()
        now = state["rooms"][room]
        sender = self.call("restore_sender", now["sender"])
        raw = self.call("write", sender, text.encode())
        now["sender"], now["left"] = self.call("save_sender", sender), now["left"] - 1
        self.put(state, {"to": room, "session": now["session"], "bytes": raw})
        self.line()
        self.disk = copy.deepcopy(state)
        self.life.written[text] = self.name, raw
        self.line()
        self.send()

    def read_room(self, room):
        for event in self.server.room[room][self.disk["places"][room]:]:
            state = self.file()
            state["places"][room] += 1
            self.read_message(state, event)
            self.save(state)

    def read_message(self, state, event):
        """Whether it can be read now. If not, it waits."""
        reader = state["readers"].get(event["session"])
        try:
            if reader is None:
                raise Refused("TooEarly")
            index, plain = self.call("read", self.call("import", reader["bytes"]), bytes.fromhex(event["bytes"])).split(" ")
        except Refused as error:
            assert str(error) == "TooEarly", error
            if event["id"] not in [it["id"] for it in state["waiting"]]:
                state["waiting"].append(event)
            return False
        if state["events"].setdefault(f"{event['session']} {index}", event["id"]) == event["id"]:
            state["texts"][event["id"]] = bytes.fromhex(plain).decode()
        else:
            self.says(event["id"])
        return True

    def read_waiting(self):
        state = self.file()
        waiting, state["waiting"] = state["waiting"], []
        found = [self.read_message(state, event) for event in waiting]
        if any(found):
            self.save(state)

    def show(self):
        for event in self.disk["texts"]:
            if event not in self.disk["shown"]:
                state = self.file()
                state["shown"].append(event)
                self.save(state)

    # Lost keys

    def ask(self):
        """Asks the devices of whoever wrote for the keys that are missing."""
        state = self.file()
        for event in state["waiting"]:
            if event["by"] in self.server.devices and event["by"] != self.device and self.life.now - state["asked"].get(event["session"], -100) > 10:
                state["asked"][event["session"]] = self.life.now
                self.letter(state, event["by"], {"wants": event["session"]})
        if state != self.disk:
            self.save(state)
        self.send()

    def give_wanted(self):
        """Gives a key again to whoever had it."""
        for by, session in list(self.disk["wanted"]):
            state = self.file()
            state["wanted"].remove([by, session])
            reader = state["readers"].get(session)
            if by in self.server.devices and reader and by in self.life.holders.get(session, ()):
                self.letter(state, by, {"key": "exported", "bytes": reader["bytes"], "room": reader["room"]})
            self.save(state)
        self.send()

    # What happens

    def sync(self):
        self.send()
        if self.life.now >= self.late:
            for event in self.server.mail[self.device][self.disk["place"]:]:
                self.read_letter(event)
        for room in ROOMS:
            self.read_room(room)
        self.read_waiting()
        self.show()
        self.give_wanted()

    def settle(self):
        self.give_out_keys()
        self.sync()
        self.ask()

    def does(self, way):
        chance, server = self.life.chance, self.server
        if way == "write":
            for _ in range(chance.choice([1, 1, 3])):
                self.write(chance.choice(ROOMS), f"text {server.name('t')} of {self.name}")
        elif way == "say":
            state = self.file()
            others = sorted(set(server.devices) - {self.device})
            for _ in range(chance.choice([1, 3])):
                self.letter(state, chance.choice(others), {"text": server.name("t")})
            self.save(state)
            self.send()
        elif way == "sync":
            self.sync()
        elif way == "late":
            # Its letters come later than what is in the rooms.
            self.late = self.life.now + chance.choice([3, 10])
            unread = server.mail[self.device][self.disk["place"]:]
            chance.shuffle(unread)
            server.mail[self.device][self.disk["place"]:] = unread
        elif way == "keys":
            self.give_out_keys()
        elif way == "ask":
            self.ask()
        elif way == "copy":
            self.copies.append((self.device, self.file()))
        elif way == "old copy" and self.copies:
            self.goes_on_with(chance.choice(self.copies)[1])
        elif way in ("again", "other name"):
            # The server gives something once more, or somebody sends an old message under another name.
            of, events = chance.choice([*server.room.items(), *server.mail.items()] or [(None, [])])
            if events:
                event = chance.choice(events)
                events.append({**event, "id": server.name("copy")} if way == "other name" and of in ROOMS else event)
                stats["repeats"] += 1
        elif way == "used key":
            other = chance.choice(sorted(set(server.devices) - {self.device}))
            used = [event for event in server.mail[self.device] if event["kind"] == "0"]
            if used:
                self.life.may_lose = True
                server.devices[self.device]["keys"].insert(0, parts(bytes.fromhex(chance.choice(used)["bytes"]))[1].hex())

    def goes_on_with(self, old):
        """An old copy comes back, from a backup: what the page says about that, line by line."""
        stats["old copies"] += 1
        before = self.device
        # Nothing on earth knows of what was written after the copy and is not on the server.
        self.life.unknown |= {what["bytes"] for _, what in self.disk["outbox"]} - {what["bytes"] for _, what in old["outbox"]}
        self.log_in({**{name: old[name] for name in TAKEN}, "shown": list(old["texts"])})
        self.server.devices.pop(before)
        self.tell_unsent(old)
        self.old_devices.add(before)
        self.life.may_lose = True

    def tell_unsent(self, old):
        """What the old device had not sent for sure, and is not there. Its own reader has the text."""
        arrived = {event["bytes"] for room in ROOMS for event in self.server.room[room]}
        for _, what in old["outbox"]:
            if what["to"] in ROOMS and what["bytes"] not in arrived:
                reader = self.call("import", old["readers"][what["session"]]["bytes"])
                self.says(bytes.fromhex(self.call("read", reader, bytes.fromhex(what["bytes"])).split(" ")[1]).decode())

    # What has to hold

    def check(self):
        disk, mine = self.disk, {self.device} | self.old_devices
        waiting = {event["id"] for event in disk["waiting"]}
        seen = collections.Counter()
        first = {}
        for room in ROOMS:
            for event in self.server.room[room]:
                first.setdefault(event["bytes"], event["id"])
                if event["id"] != first[event["bytes"]] or not mine & self.life.meant[event["session"]]:
                    continue
                stats["messages"] += 1
                assert event["id"] in disk["texts"] or event["id"] in waiting or event["id"] in self.said, \
                    f"{self.name} never sees {event['id']} by {event['by']} in the {room} room, and nothing says so"
                assert event["id"] not in waiting or self.life.may_lose, f"{self.name} never gets the key of {event['id']}, and nothing has happened"
                stats["messages that wait to the end"] += event["id"] in waiting
        for event, text in disk["texts"].items():
            seen[text] += 1
        assert not seen or max(seen.values()) == 1, f"{self.name} has a text twice: an old message under another name counts as new"
        # Only mail to the retired device is exempt. The new device has its own mailbox and cursor.
        for event in self.server.mail[self.device][:disk["place"]]:
            assert event["id"] in disk["letters"] or event["id"] in self.said, f"{self.name} lost a letter, and nothing says so"
        sent = {event["id"]: event for room in ROOMS for event in self.server.room[room] if event["id"].startswith("event")}
        there = collections.Counter(self.call("read", self.life.reader(event), bytes.fromhex(event["bytes"])).split(" ")[1] for event in sent.values())
        assert not there or max(there.values()) == 1, "a text is in a room twice"
        for text, (by, raw) in self.life.written.items():
            if by == self.name and raw not in self.life.unknown:
                assert text.encode().hex() in there or text in self.said, f"{self.name} wrote \"{text}\". It never arrived, and nothing says so"


def cut(text, size):
    return [text[at:at + size] for at in range(0, len(text), size)]


def fault_of(program, seed, steps):
    """What goes wrong in this life, or None."""
    driver = Driver(program)
    Life.keys = {}
    try:
        life = Life(driver.call, seed)
        for way, its_seed in steps:
            life.step(way, its_seed)
        life.end()
    except AssertionError as error:
        return str(error)
    finally:
        driver.process.kill()
        driver.process.communicate()
    return None


def kind_of(fault):
    return " ".join(word for word in fault.split() if word.isalpha() and word not in PEOPLE + ROOMS)


def shortened(program, seed, steps, fault):
    size = len(steps) // 2
    while size:
        at = 0
        while at < len(steps):
            fewer = steps[:at] + steps[at + size:]
            found = fault_of(program, seed, fewer)
            if found and kind_of(found) == kind_of(fault):
                steps, fault = fewer, found
            else:
                at += size
        size //= 2
    return steps, fault


def main():
    program = sys.argv[1]
    first = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    # Seed 103 catches a room marked ready before its key reaches the other devices.
    lives = int(sys.argv[3]) if len(sys.argv) > 3 else 120
    for seed in range(first, first + lives):
        chance = random.Random(-seed)
        steps = [(way, chance.randrange(10 ** 9)) for way in chance.choices(list(WAYS), list(WAYS.values()), k=chance.choice([10, 30, 60]))]
        fault = fault_of(program, seed, steps)
        if fault:
            steps, fault = shortened(program, seed, steps, fault)
            told = ", ".join(f"{random.Random(its_seed).choice(PEOPLE)}: {way}" for way, its_seed in steps)
            sys.exit(f"the life {seed}: {fault}\nafter these steps: {told}")
        stats["lives"] += 1
    print(f"from the life {first} on:", ", ".join(f"{number} {what}" for what, number in sorted(stats.items())))


if __name__ == "__main__":
    main()
