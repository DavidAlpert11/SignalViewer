#!/usr/bin/env python3
"""SEC2: sign a release's latest.json -> latest.json.sig (base64 of the Ed25519 signature of the file's exact bytes).

    python tools/sign_latest.py out/latest.json --release          # build.yml's release job

The private key comes from the environment (SV_UPDATE_SIGNING_KEY, the GitHub secret: 64 hex characters) or, for the
build's update test and the tests, from --key-file. It is never printed. The signature is then checked with the
app's own verifier (svcore/ed25519.py) against the public keys the packages carry (backend/svcore/update_keys.json,
or --keys-file), and again with an independent implementation when one is there (the `cryptography` package, else
`openssl`), so a release is never published with a signature the app would refuse.

--release: a release with public keys in the repository and no secret FAILS (it would publish a release the packages
refuse); no keys and no secret: nothing to sign (said, exit 0); a secret whose public key is not in the repository fails.
"""
import argparse
import base64
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "backend"))
from svcore import ed25519, update_key  # noqa: E402


def shown(path: str) -> str:
    """`path` as the message shows it: relative to the repository when inside it, else whole (on Windows a path on
    another drive has no relative form - relpath raises)."""
    p = os.path.abspath(path)
    try:
        r = os.path.relpath(p, ROOT)
    except ValueError:
        return p
    return p if r.startswith("..") else r

ENV = "SV_UPDATE_SIGNING_KEY"


def load_seed(text: str) -> bytes:
    t = (text or "").strip()
    try:
        seed = bytes.fromhex(t)
    except ValueError:
        seed = b""
    if len(seed) != 32:
        raise SystemExit(f"The signing key is not 64 hexadecimal characters (as tools/make_signing_key.py prints it): "
                         f"check the secret {ENV}.")
    return seed


def sign_bytes(seed: bytes, data: bytes) -> bytes:
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        return Ed25519PrivateKey.from_private_bytes(seed).sign(data)
    except ImportError:
        return ed25519.sign(seed, data)


def independent_check(pub: bytes, data: bytes, sig: bytes) -> str:
    """'ok' / 'bad' / 'skipped' - an implementation other than the app's."""
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        try:
            Ed25519PublicKey.from_public_bytes(pub).verify(sig, data)
            return "ok (cryptography)"
        except InvalidSignature:
            return "bad"
    except ImportError:
        pass
    if not shutil.which("openssl"):
        return "skipped"
    der = bytes.fromhex("302a300506032b6570032100") + pub          # SubjectPublicKeyInfo of an Ed25519 key
    pem = "-----BEGIN PUBLIC KEY-----\n" + base64.b64encode(der).decode() + "\n-----END PUBLIC KEY-----\n"
    with tempfile.TemporaryDirectory() as d:
        paths = {n: os.path.join(d, n) for n in ("pub.pem", "data", "sig")}
        for n, b in (("pub.pem", pem.encode()), ("data", data), ("sig", sig)):
            with open(paths[n], "wb") as f:
                f.write(b)
        r = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", paths["pub.pem"], "-rawin",
                            "-in", paths["data"], "-sigfile", paths["sig"]], capture_output=True, text=True)
    out = r.stdout + r.stderr
    if r.returncode == 0 and "Verified Successfully" in out:
        return "ok (openssl)"
    return "bad" if "Verification Failure" in out else "skipped"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("file", help="latest.json (the signature is written beside it as latest.json.sig)")
    ap.add_argument("--key-file", help="read the private key from this file (throw-away keys), not the environment")
    ap.add_argument("--keys-file", default=update_key.KEYS_FILE, help="the public keys the packages carry")
    ap.add_argument("--release", action="store_true", help="a release: fail rather than publish unsigned by mistake")
    a = ap.parse_args(argv)
    keys = update_key.read_keys(a.keys_file)
    if a.key_file:
        with open(a.key_file, encoding="ascii") as f:
            secret = f.read()
    else:
        secret = os.environ.get(ENV, "")
    if not secret.strip():
        if keys:
            print(f"FAILED: the packages carry {len(keys)} public key(s) ({shown(a.keys_file)}), so they "
                  f"install only signed releases - and the secret {ENV} is not set. Add it (the private key "
                  "tools/make_signing_key.py printed) in the repository's Settings -> Secrets and variables -> "
                  "Actions, then run the release again. Nothing was published.", file=sys.stderr)
            return 1
        print("No signing key and no public key in the packages: the release is not signed (its copies check "
              "checksums only). tools/make_signing_key.py makes the key.")
        return 0
    seed = load_seed(secret)
    pub = ed25519.public_key(seed)
    if pub not in keys:
        print(f"FAILED: the secret's public key {pub.hex()} is not in {shown(a.keys_file)} - the "
              "packages would refuse this signature. Commit the public key tools/make_signing_key.py added.",
              file=sys.stderr)
        return 1
    with open(a.file, "rb") as f:
        data = f.read()
    sig = sign_bytes(seed, data)
    text = base64.b64encode(sig).decode("ascii")
    if not update_key.verify(data, text, keys):
        print("FAILED: the app's verifier refuses the new signature.", file=sys.stderr)
        return 1
    other = independent_check(pub, data, sig)
    if other == "bad":
        print("FAILED: an independent Ed25519 implementation refuses the signature.", file=sys.stderr)
        return 1
    out = a.file + ".sig"
    with open(out, "w", encoding="ascii", newline="\n") as f:
        f.write(text + "\n")
    print(f"{out}: signed by {pub.hex()[:16]}..., checked by the app's verifier and {other}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
