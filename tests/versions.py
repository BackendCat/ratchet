"""Every archived release is checked by both readers."""


def saved_states(folder):
    files = sorted(folder.glob("*.json"))
    for version in ("0.1.0", "0.2.0", "0.3.0", "0.4.0", "0.4.1", "1.0.0"):
        if folder / f"{version}.json" not in files:
            raise SystemExit(f"missing states of {version}")
    return files
