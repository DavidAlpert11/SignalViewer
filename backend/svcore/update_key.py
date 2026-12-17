"""SEC2: the release signature's public keys, built into every package (update_keys.json beside this file - a data
file, so the build's update test can give its copy of a built package a throw-away key without rebuilding it).

No key (a build from source, and every copy until the owner runs tools/make_signing_key.py): updates are checked
by checksum only, as before. One key or more: an update is offered, fetched and installed only when the release's
latest.json carries a valid signature (latest.json.sig) by one of them - a list, so a key can be replaced (the new one
is added in a release before the old one stops signing)."""
import base64
import binascii
import json
import os
from typing import List, Optional

from svcore import ed25519

KEYS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "update_keys.json")
SIG_NAME = "latest.json.sig"


def read_keys(path: str = KEYS_FILE) -> List[bytes]:
    """The 32-byte public keys in `path` ({"keys": ["<64 hex>", ...]}); a missing file is no key, a broken one too
    (logged by the caller as "not signed")."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    out = []
    for k in (data.get("keys") if isinstance(data, dict) else None) or []:
        try:
            b = bytes.fromhex(k) if isinstance(k, str) else b""
        except ValueError:
            continue
        if len(b) == 32:
            out.append(b)
    return out


def public_keys() -> List[bytes]:
    return read_keys()


def parse_signature(text: str) -> Optional[bytes]:
    """latest.json.sig: the 64-byte signature in base64 (one line)."""
    try:
        sig = base64.b64decode((text or "").strip(), validate=True)
    except (binascii.Error, ValueError):
        return None
    return sig if len(sig) == 64 else None


def verify(data: bytes, sig_text: str, keys: Optional[List[bytes]] = None) -> bool:
    """`data` (latest.json's exact bytes) is signed by one of the keys."""
    sig = parse_signature(sig_text)
    keys = public_keys() if keys is None else keys
    return sig is not None and any(ed25519.verify(k, data, sig) for k in keys)
