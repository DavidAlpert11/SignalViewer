#!/usr/bin/env python3
"""SEC2: make the release signing key - once, on the owner's own computer (never in CI).

    python tools/make_signing_key.py

Makes an Ed25519 key pair, ADDS the public key to backend/svcore/update_keys.json (commit that file: every package
then carries it and accepts only signed releases) and prints the PRIVATE key once, for the GitHub secret
SV_UPDATE_SIGNING_KEY (Settings -> Secrets and variables -> Actions -> New repository secret). The private key is
never written to a file of the repository. Run it again only to replace the key: the old public key stays in the list
(copies already installed trust it) until you remove it, a few releases later.

--keys-file / --private-out: for the build's update test and the tests only (a throw-away pair; the private key goes to
a file outside the repository instead of the screen).
"""
import argparse
import json
import os
import secrets
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "backend"))
from svcore import ed25519  # noqa: E402
from svcore.update_key import KEYS_FILE  # noqa: E402
from sign_latest import shown  # noqa: E402  (the tools' one way to name a path)


def add_key(path: str, pub_hex: str) -> list:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        data = {}
    keys = [k for k in (data.get("keys") or []) if isinstance(k, str)]
    if pub_hex not in keys:
        keys.append(pub_hex)
    data["keys"] = keys
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2)
        f.write("\n")
    return keys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--keys-file", default=KEYS_FILE, help="where the public key is added (default: the repository's)")
    ap.add_argument("--private-out", help="write the private key to this file instead of printing it (throw-away keys)")
    a = ap.parse_args(argv)
    if not a.private_out and (os.environ.get("CI") or os.environ.get("GITHUB_ACTIONS")):
        print("Refused: the real signing key is made on your own computer, never in CI (its log would show it).",
              file=sys.stderr)
        return 2
    real = os.path.abspath(a.keys_file) == os.path.abspath(KEYS_FILE)
    if a.private_out and real:
        print("Refused: a private key written to a file is a throw-away one - give it its own --keys-file.",
              file=sys.stderr)
        return 2
    seed = secrets.token_bytes(32)
    pub = ed25519.public_key(seed).hex()
    keys = add_key(a.keys_file, pub)
    if a.private_out:
        fd = os.open(a.private_out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="ascii") as f:
            f.write(seed.hex() + "\n")
        print(f"throw-away key: public {pub} added to {a.keys_file}; private in {a.private_out}")
        return 0
    print(f"The public key {pub} was added to {a.keys_file} ({len(keys)} key(s) in it).\n")
    print("1. Add this PRIVATE key as the repository secret SV_UPDATE_SIGNING_KEY (GitHub -> the repository -> Settings ->")
    print("   Secrets and variables -> Actions -> New repository secret). Keep no other copy unless it is a safe one;")
    print("   anyone with it can sign a release your users' copies will install.\n")
    print("   " + seed.hex() + "\n")
    print(f"2. Commit {shown(a.keys_file)} (git add, commit, push). From the next release on, every")
    print("   package accepts only releases signed with this key; the build fails at a tag without the secret.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
