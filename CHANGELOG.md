# Changelog

## 0.1.0 - 2026-12-25

The first version: the end-to-end encryption of Matrix, for clients and bots in Rattle.

- `olm`: accounts with one-time and fallback keys, and sessions between two devices.
- `megolm`: the session of a room's sender, and those of its readers.
- `save` and `restore` for accounts and sessions, in a format of our own.
- `verify` for Ed25519, and Base64 with and without padding.
- Theorems on what a call writes and reads, and on whole conversations. Not on secrecy.
- Separate packages: X25519, Ed25519, SHA-512, AES-256-CBC, HKDF.
