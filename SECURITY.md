# Security

## What counts

ratchet reads messages that anybody can send, and holds keys. A report is wanted for:

- a message that is read though its sender did not write it, or read as another text;
- the same key used for two messages, unless the program went on from old saved bytes, or a secret in a result where its documentation
  names none;
- a message or saved bytes that make the library panic or run without end, or that change a session although an error came;
- a definition in a `specs/` folder that is not what the description of Olm or Megolm, Matrix's specification, or the standard that it names, says;
- a theorem that is stated so that it is empty, or proved from an axiom, or a build rule that turns proofs off without saying so.

Not a vulnerability, since the README says it: secrecy is not proved, memory is not wiped, saved bytes are not encrypted, and a room's
session reads a repeated message again. Nor is what [docs/guarantees.md](docs/guarantees.md#what-we-do-not-promise) says is not
promised. A time that depends on a key is worth a report, though nothing here promises otherwise. A problem in Rattle's compiler or in
AnTT belongs to [Rattle](https://github.com/anthropics/rattle), and one in the design of Olm or Megolm to
[Matrix](https://matrix.org/security-disclosure-policy/).

## How to report

Use "Report a vulnerability" on the Security tab of the repository, which is private. Please do not open a public issue before there is a
fix. Say the version, what you called, and what you saw. Never send keys, saved sessions or messages of a real account.

Only the latest version is maintained.
