"""Talks to the test program: one line for a call, one line for its answer."""

import subprocess


def written(value):
    if isinstance(value, (bytes, bytearray)):
        return bytes(value).hex() or "-"
    return str(value)


class Driver:
    def __init__(self, program):
        self.process = subprocess.Popen([program], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)

    def call(self, *words):
        self.process.stdin.write(" ".join(map(written, words)) + "\n")
        self.process.stdin.flush()
        answer = self.process.stdout.readline()
        if not answer:
            raise RuntimeError(f"the program ended at {words[0]}")
        return answer.rstrip("\n")

    def bytes(self, *words):
        answer = self.call(*words)
        return b"" if answer == "-" else bytes.fromhex(answer)
