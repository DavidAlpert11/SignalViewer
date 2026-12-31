---
name: sv-release
description: Prepare a Signal Viewer release (the owner tags) - the version in five files, CHANGELOG with highlights, the README / docs review against the CHANGELOG, the validation page, pictures, the whole e2e suite, ci, the commands the owner runs to tag and to delete old branches, what the build does by itself (a preview, then the same files as the release), and his one step after it (copy the files into the updates folder). Use when the owner asks for a release or a new version.
---

# Preparing a release

The owner tags; an agent prepares. Never change the version unless the owner asks for a release. Rules: `/CLAUDE.md`
"Releasing". Steps:

0. **One full run on GitHub is green, of the last commit** (Actions -> nightly, by hand: the whole backend on three systems and on Python 3.9, the checks, the numbers, the whole
   e2e, the site). Commits after it: `gh workflow run nightly` once more (about half an hour). A red one is fixed before the tag: the tag's
   build would stay a preview for the same reason.
1. **Checks here** - `python tools/quick_check.py --all`, green; the e2e files of the last changes (skill `sv-checks`).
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
7. **TASKS.md / ROADMAP.md** - the released version in Current state, the log line (which e2e ran), finished lines removed.
8. **Commit** small ("Release X.Y.Z prepared: …"), the last message pushed with the night's run after it (step 0); push to main
   only when the owner says so (CLAUDE.md "Publishing").
9. **Give the owner the commands** (a cloud session cannot tag a release or delete remote branches for him):

```bash
git checkout main && git pull origin main
git tag vX.Y.Z && git push origin vX.Y.Z           # the build does the rest: a preview page, and when all is green the release
git push origin --delete <each old branch>          # first check: git rev-list --count origin/main..origin/<branch> is 0
```

   He may also make the tag on GitHub's site (*Draft a new release* > *Publish*, his usual way): the empty page becomes the preview by itself
   (since 1.65.1; the build of 1.65.0 refused it). Until then, ten minutes, that page is *Latest* with no files.

10. **What the tag's build does by itself (TST-1, owner 2026-12-27) - tell him:**
    - **After about 10 minutes: a preview.** The packages open and the core tests passed: the page *Signal Viewer X.Y.Z (preview)* stands on
      GitHub, marked *Pre-release*, with every file. He may share its link. No installed copy is offered it (no `latest.json`).
    - **After about 16 minutes (start no `ci` beside it: GitHub runs 20 jobs at once), all green: the release.** The same files - nothing is built again -, `latest.json` (and `.sig`) made then, the
      word preview gone, *Latest*, PyPI. **There is no draft to publish any more.** From that minute the online check offers the version.
    - **Red: it stays a preview**, and GitHub mails him. A job that failed by chance (the network, a runner): *Re-run failed jobs* on the run's
      page - the same files go on from there. A real fault: fix on main and a **new number** (X.Y.Z+1); never move the tag: the page
      refuses the files of another commit. A preview nobody should take: delete it on its page.

11. **The owner's steps (UP, owner 2026-12-16) - one, once the page no longer says *preview*:**
    1. Nothing to publish; look that the release page says *Latest*. PyPI: if the repository's environment `pypi` asks for an approval
       (Settings ▸ Environments), the run waits for his press on *Review deployments*; without that rule it goes by itself (1.64.0 went up 40 minutes after its
       build: it waited). It is on only while the
       repository variable `PYPI_PUBLISH` is `true`.
    2. **Copy the new file(s) for his machines into the lab's updates folder** (the network share), as they are on the
       release page - e.g. `SignalViewer-Setup-X.Y.Z.exe` (Windows installs), the Windows portable's `-Windows-x64-portable.7z`
       (no .zip since 2026-12-31), or the Linux / macOS `-portable.7z`. Old files may stay: the app takes the highest version from the file names. Copy the release's `latest.json` **and `latest.json.sig`** beside them too (they replace the old ones; a release made before the key existed has no `.sig`): a folder file `latest.json` describes must match its checksum, and a copy with the release key installs nothing without a valid `.sig`. **Never from a preview**: it has no `latest.json`, and a folder offers what lies in it. No script. These are the steps of docs/updates.md *At every release* (the one place they are written; docs/install.md links there) - keep them in step.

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

## A preview without a tag

`gh workflow run build --ref BRANCH` builds and tests everything and publishes nothing; the packages are in the run's Artifacts (for whoever is
signed in to GitHub). With `-f preview=true` they also go on a public pre-release page of their own (tag `preview-<version>-<commit>`): it never
becomes the release, and is deleted with its tag when it is old (`gh release delete TAG --cleanup-tag`). Sharing is the owner's step: ask first.

## What it costs

Standard runners are free for a public repository; at most 20 jobs run at once (5 of them macOS). A night: about 270 runner minutes, half an
hour by the clock (an estimate from the runs of December 2026: the backend 70 - 85 minutes a system in one process; e2e 125) - only when main moved.
A build: about 200 minutes.
