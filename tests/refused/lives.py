"""Faults that show only over time. `python3 tests/refused/lives.py NUMBER FOLDER` plants one in a copy of this repository. Its tests/lives.py has to fail
then, with the driver built from it. The first ones are in the program around the library, where no proof looks: it does something in another way than
docs/storing.md says. For the last ones, in the library, the packages are built without proofs."""

import sys
from pathlib import Path

LIVES, OLM, MEGOLM = "tests/lives.py", "olm/src/saved.rt", "megolm/src/sent.rt"
FAULTS = [
    # Only the readers and the texts come out of an old copy.
    (LIVES, '["readers", "texts", "events", "waiting", "places"]', '["readers", "texts", "places"]'),
    # Nobody looks at what the old copy had not sent.
    (LIVES, "        self.tell_unsent(old)\n", ""),
    # A message goes out before its session is saved.
    (LIVES, '        self.put(state, {"to": room, "session": now["session"], "bytes": raw})\n',
     '        self.put(state, {"to": room, "session": now["session"], "bytes": raw})\n        self.server.take(self.device, str(state["last name"]), state["outbox"][-1][1])\n'),
    # The session is saved before the letter that it has read.
    (LIVES, '        content = json.loads(bytes.fromhex(plain))\n', '        self.save(state)\n        content = json.loads(bytes.fromhex(plain))\n'),
    # Keys are given out before the account that has them is saved.
    (LIVES, '            state["account"] = self.call("save_account", account)\n            self.save(state)\n        keys =', "        keys ="),
    # A room counts as ready as soon as it has a session.
    (LIVES, '"others": others, "is_ready": False', '"others": others, "is_ready": True'),
    # A saved session forgets the keys of letters that others have overtaken.
    (OLM, "        self.skipped.write_to(bytes);\n", "        let none: Vec<Skipped> = Vec::new();\n        none.write_to(bytes);\n"),
    # A saved account forgets the fallback key that the newest one has replaced.
    (OLM, "        self.fallback.write_to(&mut bytes);\n",
     "        let mut newest = self.fallback.clone();\n        while newest.len() > 1 {\n            newest.remove(0);\n        }\n        newest.write_to(&mut bytes);\n"),
    # A room's session stays where it is after its fourth message.
    (MEGOLM, "        self.ratchet = self.ratchet.at(index + 1);\n", "        self.ratchet = self.ratchet.at(if index == 3 { 3 } else { index + 1 });\n"),
]

if __name__ == "__main__":
    number, folder = int(sys.argv[1]), Path(sys.argv[2])
    name, right, wrong = FAULTS[number]
    source = (folder / name).read_text()
    assert source.count(right) == 1, f"fault {number} fits {source.count(right)} times"
    (folder / name).write_text(source.replace(right, wrong))
    for build in (folder / package / "BUILD.bazel" for package in ("olm", "megolm", "device")):
        build.write_text(build.read_text().replace("rattle_library(\n", "rattle_library(\n    proved = False,\n"))
    print(number, name)
