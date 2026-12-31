"""SEC2: the release signature. Ed25519 in pure Python against RFC 8032's vectors and an independent implementation;
the keys file; and every branch of the app with a public key built in: online and in a folder - valid, tampered
latest.json, tampered file, wrong key, missing signature - plus Try again, a kept offer and a pending update. Without
a key (today's copies) nothing changes: the other update tests run that way. The tools: make_signing_key, sign_latest."""
import base64
import hashlib
import json
import os
import secrets
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
from app import prefs, updates  # noqa: E402
from app import update_helper as uh  # noqa: E402
from app.main import app  # noqa: E402
from svcore import ed25519, update_key  # noqa: E402
from test_updates import ZIP, clean, online, zip_bytes  # noqa: E402,F401  (the fixtures)
import build_workflow  # noqa: E402
from test_updates_routes import _fresh_updates_dir, _pending, _put, wait_job  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import make_latest_json  # noqa: E402
import make_signing_key  # noqa: E402
import sign_latest  # noqa: E402

client = TestClient(app)
SEED = bytes(range(32))
PUB = ed25519.public_key(SEED)
OTHER = bytes(range(1, 33))

# RFC 8032, 7.1: TEST 1, 2, 3 (secret key, public key, message, signature)
RFC = [
    ("9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
     "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a", "",
     "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e065224901555fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"),
    ("4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
     "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c", "72",
     "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"),
    ("c5aa8df43f9f837bedb7442f31dcb7b166d38535076f094b85ce3a2e0b4458f7",
     "fc51cd8e6218a1a38da47ed00230f0580816ed13ba3303ac5deb911548908025", "af82",
     "6291d657deec24024827e69c3abe01a30ce548a284743a445e3680d7db5ac3ac18ff9b538d16f290ae67f760984dc6594a7c15e9716ed28dc027beceea1ec40a"),
]


# ------------------------------------------------------------------ Ed25519

@pytest.mark.parametrize("sk,pk,msg,sig", RFC)
def test_rfc8032_vectors(sk, pk, msg, sig):
    sk, pk, msg, sig = (bytes.fromhex(x) for x in (sk, pk, msg, sig))
    assert ed25519.public_key(sk) == pk and ed25519.sign(sk, msg) == sig
    assert ed25519.verify(pk, msg, sig)
    assert not ed25519.verify(pk, msg + b"x", sig)
    bad = bytearray(sig)
    bad[5] ^= 1
    assert not ed25519.verify(pk, msg, bytes(bad))


def test_malformed_input_is_false_never_an_error():
    pk, msg, sig = bytes.fromhex(RFC[0][1]), b"", bytes.fromhex(RFC[0][3])
    assert not ed25519.verify(pk[:31], msg, sig) and not ed25519.verify(pk, msg, sig[:63])
    s_too_big = sig[:32] + int.to_bytes(ed25519.Q + int.from_bytes(sig[32:], "little"), 32, "little")
    assert not ed25519.verify(pk, msg, s_too_big)            # the RFC's malleability check
    assert not ed25519.verify(b"\xff" * 32, msg, sig)         # not a point


def test_agrees_with_an_independent_implementation():
    c = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.ed25519")
    for _ in range(8):
        seed, msg = secrets.token_bytes(32), secrets.token_bytes(secrets.randbelow(300))
        k = c.Ed25519PrivateKey.from_private_bytes(seed)
        pub = k.public_key().public_bytes_raw()
        assert ed25519.public_key(seed) == pub
        assert ed25519.verify(pub, msg, k.sign(msg))
        k.public_key().verify(ed25519.sign(seed, msg), msg)   # raises when wrong


def test_the_keys_file(tmp_path):
    p = tmp_path / "k.json"
    assert update_key.read_keys(str(p)) == []
    p.write_text("{broken")
    assert update_key.read_keys(str(p)) == []
    p.write_text(json.dumps({"keys": [PUB.hex(), "zz", "ab", ed25519.public_key(OTHER).hex()]}))
    keys = update_key.read_keys(str(p))
    assert keys == [PUB, ed25519.public_key(OTHER)]
    data = b'{"version": "1.60.0"}'
    sig = base64.b64encode(ed25519.sign(OTHER, data)).decode()
    assert update_key.verify(data, sig, keys)                 # a list: the second key (a rotation) signs too
    assert not update_key.verify(data, sig, [PUB]) and not update_key.verify(data, "not base64!", keys)
    assert json.load(open(update_key.KEYS_FILE)) == {"keys": []}   # no real key is committed by anyone but the owner


# ------------------------------------------------------------------ the app with a key built in

@pytest.fixture
def signed(monkeypatch):
    monkeypatch.setattr(update_key, "public_keys", lambda: [PUB])
    yield
    _fresh_updates_dir()        # the kept latest.json + .sig must not reach the other update tests


@pytest.fixture(autouse=True)
def a_release_with_the_zip(monkeypatch):
    """The folders here are of a release up to 1.65.1, whose latest.json lists the Windows portable .zip: they are still read. Of today's, with
    the .7z: test_updates.py, test_a_windows_portable_updates_from_the_7z_the_release_lists."""
    monkeypatch.setitem(make_latest_json.PACKAGES, "windows-x64-portable", ZIP.replace("%s", "{v}"))


def sig_of(data: bytes, seed=SEED) -> str:
    return base64.b64encode(ed25519.sign(seed, data)).decode()


def release_folder(tmp_path, version="1.60.0", data=None, sign=True, seed=SEED, tamper_json=False):
    d = tmp_path / "share"
    d.mkdir(exist_ok=True)
    (d / (ZIP % version)).write_bytes(data if data is not None else zip_bytes(5))
    doc = make_latest_json.latest(str(d), version, partial=True)
    raw = json.dumps(doc, indent=2).encode()
    (d / "latest.json").write_bytes(raw)
    if sign:
        (d / "latest.json.sig").write_text(sig_of(raw, seed) + "\n")
    if tamper_json:
        (d / "latest.json").write_bytes(raw.replace(b'"required": false', b'"required": true'))
    prefs.update_ui_settings({"updatesFolder": str(d)})
    return d


def fetch(version="1.60.0"):
    r = client.post("/api/updates/fetch", json={"version": version})
    return r if r.status_code != 200 else wait_job(r.json()["id"])


def test_state_says_which_mode_this_copy_is_in(signed, monkeypatch):
    assert updates.state()["signature"] == "required"
    monkeypatch.setattr(update_key, "public_keys", lambda: [])
    assert updates.state()["signature"] == "none"


def test_a_signed_folder_installs(tmp_path, signed):
    _fresh_updates_dir()
    release_folder(tmp_path)
    r = updates.check(manual=True)
    assert r["offer"]["version"] == "1.60.0" and r["offer"]["signed"] is True, r
    j = fetch()
    assert j["state"] == "done", j
    kept = os.path.join(updates.updates_dir(), "1.60.0")
    assert sorted(os.listdir(kept)) == sorted([ZIP % "1.60.0", "latest.json", "latest.json.sig"])


@pytest.mark.parametrize("case,problem", [
    ("no files", "unsigned"), ("no signature", "unsigned"), ("tampered latest.json", "badsig"),
    ("wrong key", "badsig"), ("older latest.json", "unsigned"), ("file not listed", "mismatch"),
])
def test_a_folder_without_a_valid_signature_offers_nothing(tmp_path, signed, case, problem):
    if case == "no files":
        d = tmp_path / "share"
        d.mkdir()
        (d / (ZIP % "1.60.0")).write_bytes(zip_bytes())
        prefs.update_ui_settings({"updatesFolder": str(d)})
    elif case == "older latest.json":
        d = release_folder(tmp_path, "1.56.0")               # an old release's latest.json left in the folder
        (d / (ZIP % "1.60.0")).write_bytes(zip_bytes())      # a newer file the signed latest.json does not cover
    elif case == "file not listed":
        d = release_folder(tmp_path, "1.60.0")
        (d / (ZIP % "1.60.0")).write_bytes(zip_bytes(9))     # planted after signing: another size
    else:
        release_folder(tmp_path, sign=case != "no signature", seed=OTHER if case == "wrong key" else SEED,
                       tamper_json=case == "tampered latest.json")
    r = updates.check(manual=True)
    assert r["offer"] is None, r
    assert updates.state()["folderProblem"] == problem
    assert client.post("/api/updates/fetch", json={"version": "1.60.0"}).status_code == 409


def test_only_the_signed_version_is_offered(tmp_path, signed):
    d = release_folder(tmp_path, "1.59.0")
    (d / (ZIP % "1.60.0")).write_bytes(zip_bytes())          # newer, but no signed latest.json covers it
    o = updates.check(manual=True)["offer"]
    assert o["version"] == "1.59.0" and o["signed"] is True


def test_a_tampered_file_of_the_same_size_is_not_kept_or_run(tmp_path, signed):
    _fresh_updates_dir()
    good = zip_bytes(5)
    d = release_folder(tmp_path, data=good)
    assert updates.check(manual=True)["offer"]["signed"]
    evil = bytearray(good)
    evil[-30] ^= 0xFF                                         # same size, another file
    (d / (ZIP % "1.60.0")).write_bytes(bytes(evil))
    j = fetch()
    assert j["state"] == "error" and "checksum" in j["error"]
    assert ZIP % "1.60.0" not in os.listdir(os.path.join(updates.updates_dir(), "1.60.0"))


def _publish_signed(online, data, seed=SEED, sig=True, tamper=False):
    online.publish("1.60.0", "windows-x64-portable", ZIP % "1.60.0", data)
    raw = json.dumps(online.latest).encode()
    online.latest = raw.replace(b'"required": false', b'"required": true') if tamper else raw
    online.files.pop("latest.json.sig", None)
    if sig:
        online.files["latest.json.sig"] = (sig_of(raw, seed) + "\n").encode()
    prefs.update_ui_settings({"updatesMode": "folder+online"})


@pytest.mark.parametrize("case,why", [("no signature", "no signature"), ("tampered", "signature is not valid"),
                                      ("wrong key", "signature is not valid")])
def test_online_without_a_valid_signature_offers_nothing(online, signed, case, why):
    _publish_signed(online, zip_bytes(), seed=OTHER if case == "wrong key" else SEED, sig=case != "no signature",
                    tamper=case == "tampered")
    r = updates.check(manual=True)
    assert r["offer"] is None and why in r["why"]["online"], r


def test_online_signed_installs_and_a_swapped_download_is_refused(online, signed):
    _fresh_updates_dir()
    data = zip_bytes(5)
    _publish_signed(online, data)
    r = updates.check(manual=True)
    assert r["offer"]["source"] == "online" and r["offer"]["signed"] is True, r
    evil = bytearray(data)
    evil[-30] ^= 0xFF
    online.files[ZIP % "1.60.0"] = bytes(evil)               # the download swapped on the way
    j = fetch()
    assert j["state"] == "error" and "checksum" in j["error"]
    online.files[ZIP % "1.60.0"] = data
    assert fetch()["state"] == "done"


def test_try_again_and_a_pending_update_check_the_kept_signature(tmp_path, signed, monkeypatch):
    root = _fresh_updates_dir()
    release_folder(tmp_path)
    updates.check(manual=True)
    assert fetch()["state"] == "done"
    r = client.post("/api/updates/retry", json={"version": "1.60.0"})
    assert r.status_code == 200 and r.json()["offer"]["signed"] is True
    os.remove(os.path.join(root, "1.60.0", "latest.json.sig"))
    r = client.post("/api/updates/retry", json={"version": "1.60.0"})
    assert r.status_code == 409 and "signature" in r.json()["detail"]
    # a pending update: its kept package must still match the signed record
    appd = tmp_path / "SignalViewer"
    appd.mkdir()
    monkeypatch.setattr(updates, "app_dir", lambda kind=None: str(appd))
    monkeypatch.setattr(updates, "_pretended", lambda: False)
    calls = []
    monkeypatch.setattr(uh, "launch", lambda *a, **k: calls.append(a))
    pkg = os.path.join(root, "1.60.0", ZIP % "1.60.0")
    _pending(app_dir=str(appd), package=pkg)
    assert updates.apply_pending_at_start() is False and not calls      # no signature record: dropped
    updates.check(manual=True)
    assert fetch()["state"] == "done"                                     # the record is written again
    _pending(app_dir=str(appd), package=pkg)
    with open(pkg, "r+b") as f:                                           # the kept file changed since
        f.seek(-30, 2)
        f.write(b"\0" * 10)
    assert updates.apply_pending_at_start() is False and not calls
    _put(pkg, open(tmp_path / "share" / (ZIP % "1.60.0"), "rb").read())
    _pending(app_dir=str(appd), package=pkg)
    assert updates.apply_pending_at_start() is True and len(calls) == 1


def test_a_kept_offer_is_restored_only_with_its_signature(tmp_path, signed):
    d = release_folder(tmp_path)
    assert updates.check(manual=True)["offer"]["signed"]
    saved = prefs.ui_settings()["updatesLastOffer"]
    assert saved["manifest"] and saved["sig"]
    updates._restored, updates._last = False, None
    assert updates.state()["offer"]["version"] == "1.60.0"
    updates._restored, updates._last = False, None
    prefs.update_ui_settings({"updatesLastOffer": dict(saved, sha256="cd" * 32)})   # edited by hand
    assert updates.state()["offer"] is None
    assert d.exists()


# ------------------------------------------------------------------ the tools

def test_make_signing_key(tmp_path, monkeypatch, capsys):
    keys, priv = tmp_path / "k.json", tmp_path / "private.key"
    monkeypatch.setenv("CI", "true")
    assert make_signing_key.main(["--keys-file", str(keys)]) == 2           # never printed in CI
    assert make_signing_key.main(["--private-out", str(priv)]) == 2         # a file key never goes to the real list
    assert make_signing_key.main(["--keys-file", str(keys), "--private-out", str(priv)]) == 0
    seed = bytes.fromhex(priv.read_text().strip())
    assert update_key.read_keys(str(keys)) == [ed25519.public_key(seed)]
    monkeypatch.delenv("CI")
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    assert make_signing_key.main(["--keys-file", str(keys)]) == 0            # a second key: rotation keeps the first
    out = capsys.readouterr().out
    assert len(update_key.read_keys(str(keys))) == 2 and "SV_UPDATE_SIGNING_KEY" in out
    assert oct(os.stat(priv).st_mode & 0o777) == "0o600" or os.name == "nt"


def test_sign_latest(tmp_path, monkeypatch, capsys):
    lj = tmp_path / "latest.json"
    lj.write_bytes(b'{"version": "1.60.0", "packages": {}}\n')
    keys, nokeys, priv = tmp_path / "k.json", tmp_path / "none.json", tmp_path / "p.key"
    monkeypatch.delenv(sign_latest.ENV, raising=False)
    nokeys.write_text('{"keys": []}')
    assert sign_latest.main([str(lj), "--release", "--keys-file", str(nokeys)]) == 0 and not (tmp_path / "latest.json.sig").exists()
    keys.write_text(json.dumps({"keys": [PUB.hex()]}))
    assert sign_latest.main([str(lj), "--release", "--keys-file", str(keys)]) == 1       # keys, no secret: fails
    assert "SV_UPDATE_SIGNING_KEY" in capsys.readouterr().err
    monkeypatch.setenv(sign_latest.ENV, OTHER.hex())
    assert sign_latest.main([str(lj), "--release", "--keys-file", str(keys)]) == 1       # not the committed key
    monkeypatch.setenv(sign_latest.ENV, SEED.hex())
    assert sign_latest.main([str(lj), "--release", "--keys-file", str(keys)]) == 0
    out = capsys.readouterr()
    assert SEED.hex() not in out.out + out.err                                          # never printed
    sig = (tmp_path / "latest.json.sig").read_text()
    assert update_key.verify(lj.read_bytes(), sig, [PUB])
    assert not update_key.verify(lj.read_bytes().replace(b"1.60.0", b"9.9.9"), sig, [PUB])
    monkeypatch.delenv(sign_latest.ENV)
    priv.write_text(SEED.hex() + "\n")
    os.remove(tmp_path / "latest.json.sig")
    assert sign_latest.main([str(lj), "--key-file", str(priv), "--keys-file", str(keys)]) == 0
    assert update_key.verify(lj.read_bytes(), (tmp_path / "latest.json.sig").read_text(), [PUB])


def test_the_build_signs_releases_and_proves_the_signed_update():
    yml = build_workflow.all_text()
    assert "tools/sign_latest.py out/latest.json --release" in yml
    assert "secrets.SV_UPDATE_SIGNING_KEY" in yml
    assert yml.count("--expect-signed") == 3                                   # portable on 3 OS, installer x2 below
    assert "make_signing_key.py --keys-file" in yml and "--partial" in yml
    hashlib.sha256(yml.encode())


def test_make_latest_json_partial(tmp_path):
    (tmp_path / (ZIP % "1.60.0")).write_bytes(b"x")
    with pytest.raises(SystemExit):
        make_latest_json.latest(str(tmp_path), "1.60.0")
    doc = make_latest_json.latest(str(tmp_path), "1.60.0", partial=True)
    assert list(doc["packages"]) == ["windows-x64-portable"]


# ------------------------------------------------------------------ FINB: a required version from the folder

def _required_folder(tmp_path, required=True, version="1.60.0", sign=False, seed=SEED):
    d = tmp_path / "share"
    d.mkdir(parents=True, exist_ok=True)
    (d / (ZIP % version)).write_bytes(zip_bytes(5))
    raw = json.dumps(make_latest_json.latest(str(d), version, required=required, partial=True), indent=2).encode()
    (d / "latest.json").write_bytes(raw)
    if sign:
        (d / "latest.json.sig").write_text(sig_of(raw, seed) + "\n")
    return d


def test_a_required_version_from_the_folder_without_a_key(tmp_path, clean):
    d = _required_folder(tmp_path)
    o, why = updates.scan_folder(str(d), "windows-x64-portable", "1.57.0", settle=0)
    assert why == "ok" and o["required"] is True and o["sha256"]
    # latest.json of another version, or one that does not list the file: not required (nothing trusts it for this file)
    raw = json.loads((d / "latest.json").read_text())
    (d / "latest.json").write_text(json.dumps({**raw, "version": "1.59.0"}))
    assert updates.scan_folder(str(d), "windows-x64-portable", "1.57.0", settle=0)[0]["required"] is False
    (d / "latest.json").write_text(json.dumps({**raw, "packages": {}}))
    assert updates.scan_folder(str(d), "windows-x64-portable", "1.57.0", settle=0)[0]["required"] is False
    (d / "latest.json").unlink()
    assert updates.scan_folder(str(d), "windows-x64-portable", "1.57.0", settle=0)[0]["required"] is False


def test_a_required_version_from_the_folder_with_a_key(tmp_path, clean, signed):
    d = _required_folder(tmp_path, sign=True)
    o, why = updates.scan_folder(str(d), "windows-x64-portable", "1.57.0", settle=0)
    assert why == "ok" and o["required"] is True and o["signed"] is True
    d2 = _required_folder(tmp_path / "b", required=False, sign=True)
    assert updates.scan_folder(str(d2), "windows-x64-portable", "1.57.0", settle=0)[0]["required"] is False
    # "required" written into a signed latest.json afterwards breaks its signature: nothing is offered at all
    (d2 / "latest.json").write_bytes((d2 / "latest.json").read_bytes().replace(b'"required": false', b'"required": true'))
    assert updates.scan_folder(str(d2), "windows-x64-portable", "1.57.0", settle=0)[0] is None


def test_a_required_folder_offer_reaches_the_page(tmp_path, clean):
    _fresh_updates_dir()
    d = _required_folder(tmp_path)
    prefs.update_ui_settings({"updatesFolder": str(d)})
    r = updates.check(manual=True)
    assert r["offer"]["version"] == "1.60.0" and r["offer"]["required"] is True, r


def test_the_owner_marks_a_release_required_in_the_changelog(tmp_path):
    ch = tmp_path / "CHANGELOG.md"
    ch.write_text("# Changelog\n\n## 1.60.0 – 2027-01-01\n\n**Required update** - a fix every lab needs.\n\n- x\n\n"
                  "## 1.59.0\n\nRequired update\n", encoding="utf-8")
    assert make_latest_json.required_in_changelog(str(ch), "1.60.0") is True
    assert make_latest_json.required_in_changelog(str(ch), "1.59.0") is True
    ch.write_text("# Changelog\n\n## 1.60.0\n\n- not a required update, but mentions it\n\n## 1.59.0\n\nRequired update\n",
                  encoding="utf-8")
    assert make_latest_json.required_in_changelog(str(ch), "1.60.0") is False
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / (ZIP % "1.59.0")).write_bytes(b"x")
    assert make_latest_json.main([str(tmp_path / "out"), "--version", "1.59.0", "--partial", "--changelog", str(ch)]) == 0
    assert json.loads((tmp_path / "out" / "latest.json").read_text())["required"] is True
    yml = build_workflow.all_text()
    assert "--changelog CHANGELOG.md" in yml


def test_the_folder_says_required_beside_an_older_online_release(tmp_path, clean, online):
    _fresh_updates_dir()
    d = _required_folder(tmp_path)
    online.publish("1.59.0", "windows-x64-portable", ZIP % "1.59.0", zip_bytes())      # online: older, not required
    prefs.update_ui_settings({"updatesFolder": str(d), "updatesMode": "folder+online"})
    o = updates.check(manual=True)["offer"]
    assert o["version"] == "1.60.0" and o["source"] == "folder" and o["required"] is True


def test_the_tools_name_a_key_file_on_another_drive(monkeypatch):
    """Windows: a path on another drive than the repository has no relative form (relpath raises) - shown whole."""
    def other_drive(p, start=None):
        raise ValueError("path is on mount 'C:', start on mount 'D:'")
    monkeypatch.setattr(sign_latest.os.path, "relpath", other_drive)
    assert sign_latest.shown("/elsewhere/keys.json") == os.path.abspath("/elsewhere/keys.json")
    monkeypatch.undo()
    assert sign_latest.shown(update_key.KEYS_FILE) == os.path.join("backend", "svcore", "update_keys.json")
    assert sign_latest.shown(os.path.dirname(ROOT)) == os.path.dirname(ROOT)

