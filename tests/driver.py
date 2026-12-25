"""Talks to the test program: one line for a call, one line for its answer."""

import subprocess


def written(value):
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).hex() or "-"
    return str(value)


class Refused(Exception):
    """The call gave an error, and this is its name."""


class Driver:
    def __init__(self, program, preexec_fn=None):
        self.process = subprocess.Popen([program], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                        preexec_fn=preexec_fn)

    def call(self, *words):
        self.process.stdin.write(" ".join(map(written, words)) + "\n")
        self.process.stdin.flush()
        kind, _, result = self.process.stdout.readline().rstrip("\n").partition(" ")
        if kind == "error":
            raise Refused(result)
        if kind != "ok":
            raise RuntimeError(f"the program ended at {words[0]}")
        return result

    def bytes(self, *words):
        answer = self.call(*words)
        return b"" if answer == "-" else bytes.fromhex(answer)

    def refusal(self, *words, unchanged=()):
        """The name of the error. The accounts and sessions `unchanged`, such as ("session", "3"), have to stay as they are."""
        before = [self.call(f"save_{kind}", it) for kind, it in unchanged]
        try:
            answer = self.call(*words)
        except Refused as error:
            if [self.call(f"save_{kind}", it) for kind, it in unchanged] != before:
                raise RuntimeError(f"{words[0]} was refused, but changed something") from error
            return str(error)
        raise RuntimeError(f"{words[0]} gave {answer[:100]}, and an error was expected")
