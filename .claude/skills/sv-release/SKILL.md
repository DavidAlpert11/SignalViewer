---
name: sv-release
description: Prepare a Signal Viewer release (the owner tags) - the version in five files, CHANGELOG with highlights, the README / docs review against the CHANGELOG, the validation page, pictures, the whole e2e suite, ci, the commands the owner runs to tag and to delete old branches, and his two steps after the build (publish the release, copy the file into the updates folder). Use when the owner asks for a release or a new version.
---

# Preparing a release

The owner tags; an agent prepares. Never change the version unless the owner asks for a release. Rules: `/CLAUDE.md`
"Releasing". Steps:

0. **ci by hand first** (Actions -> ci -> Run workflow, or `[ci]` in the last commit message).
1. **Checks** - the whole e2e suite one file at a time (skill `sv-checks` §4) and `tools/quick_check.py`, green.
2. **The version** (X.Y.Z) in: `build.bat` (`set VERSION=`), `backend/app/version.py`, `CITATION.cff` (`version`,
   `date-released`), `installer/SignalViewer.iss` (`AppVersion`), `server.json` (the MCP Registry entry: `version`, `packages[].version`), `installer/version_info.txt` (four places: the two
   tuples `(X, Y, Z, 0)` and two strings), `docs/install.md` (the installer's file name).
   Tests keep `build.bat` = `version.py`, and check `CITATION.cff` and `server.json`; the build workflow takes the
   version from the tag. The tag's build makes the UI and every package (nothing built is committed).
   `grep -rn "<old version>" build.bat backend/app/version.py CITATION.cff installer docs/install.md` must find nothing.
3. **CHANGELOG.md** - rename `## Next – unreleased` to `## X.Y.Z – <date>` (keep an empty `## Next – unreleased`
   above), a `**Highlights:**` line, user-facing wording.
   **What's new (DS1)** - the same release in `frontend/src/whatsNew.ts`: an entry `{ version: "X.Y.Z", items }` at the
   top, every new ability a user should try, the most useful first (keys `wn_XYZ_n` in `i18n/commands.ts` +
   `he/commands.ts`, each with the command id that does it when there is one - a new ability is a registry command first). Help ▸ What's new shows it, and it opens once after the update;
   `commands.test.ts` fails when the version in `backend/app/version.py` has no entry.
4. **README review (the owner's rule, every release)** - each CHANGELOG item against: README (why / tour / send the
   answer / formats / highlights / the Hebrew section - short and structured, in line with the English, no `~` outside
   code: GitHub strikes the text between two), `docs/features.md`,
   `docs/limitations.md` (remove what was fixed, add what is new), `docs/install.md` (file names with the version, test counts), `docs/command-line.md`, the pictures, and
   the user page of the feature.
5. **The validation page** - `python tools/make_validation_doc.py` (a test checks the page names this version).
6. **Pictures** when the interface changed - skill `sv-media`; the live reports on the site: `python tools/make_live_reports.py` (FD).
7. **TASKS.md / ROADMAP.md** - the release row, the log line (which e2e ran), tasks ticked.
8. **Commit** small ("Release X.Y.Z prepared: …"), the last message with `[ci]` so ci runs on the push; push to main
   only when the owner says so (CLAUDE.md "Publishing").
9. **Give the owner the commands** (a cloud session cannot tag a release or delete remote branches for him):

```bash
git checkout main && git pull origin main
git tag vX.Y.Z && git push origin vX.Y.Z           # the build workflow makes every package; then publish the Release on GitHub
git push origin --delete <each old branch>          # first check: git rev-list --count origin/main..origin/<branch> is 0
```

If the tag's build fails (Windows / macOS only, typically), fix on main and tell the owner to move the tag.

10. **The owner's routine once the tag's build is green (UP, owner 2026-12-16) - tell him these two steps, in this
    order, nothing else:**
    1. **Publish the GitHub release** (the draft the build made). The build already attached every file and
       `latest.json` (tools/make_latest_json.py: the four packages' names, sizes and sha256) - never write or edit
       `latest.json` by hand. The app's online check reads `releases/latest/download/latest.json`, so a draft is never
       offered; publishing is what offers the version online.
    2. **Copy the new file(s) for his machines into the lab's updates folder** (the network share), as they are on the
       release page - e.g. `SignalViewer-Setup-X.Y.Z.exe` (Windows installs), the Windows portable's `-Windows-x64-portable.zip`
       (the zip, not its .7z twin), or the Linux / macOS `-portable.7z`. Old files may stay: the app takes the highest version from the file names. Copy the release's `latest.json` **and `latest.json.sig`** beside them too (they replace the old ones; a release made before the key existed has no `.sig`): a folder file `latest.json` describes must match its checksum, and a copy with the release key installs nothing without a valid `.sig`. No script. These are the three steps of docs/updates.md *At every release* (the one place they are written; docs/install.md links there) - keep the three in step.

    **A required update (FINB):** only if the owner asks for one - a line starting with `**Required update**` in the
    version's CHANGELOG section before the tag; the release job (`make_latest_json.py --changelog CHANGELOG.md`) then
    writes `"required": true`, honoured online and from the folder's `latest.json` (docs/updates.md *A required update*).

    **The release signing key (SEC2) - once, by the owner, never by an agent:** on his own computer,
    `python tools/make_signing_key.py` adds the public key to `backend/svcore/update_keys.json` and prints the private
    key once; he pastes it into the repository secret `SV_UPDATE_SIGNING_KEY` (GitHub ▸ Settings ▸ Secrets and variables
    ▸ Actions), keeps a copy offline (a password manager), and commits `update_keys.json`. The private key is never
    written into the repo or printed in CI. From then on every tag build signs `latest.json` (release job,
    `tools/sign_latest.py`) and **fails** if the secret is missing; manual runs stay green without it. Before that, every
    copy is *not signed* and behaves as before. Rotation: run the tool again (it adds a key, the old one stays), set the
    secret to the new key, release; remove the old public key from the file a few releases later. A leaked key: same,
    and remove the old key at once. The *Update test* steps prove the signed path on every OS with a throw-away key
    made in the job - they never touch `update_keys.json`.

    The build itself proves the update: each OS updates the built package to a copy of itself one version higher, and
    on Windows the installer upgrades the installed app (build.yml, *Update test* steps). A red *Update test* is a
    release blocker like any other test.
