# Building portable packages

Packages include Python, Chromium and Tesseract, which makes them large. Recipients need no setup. Each package must be built on its target OS.

## GitHub Actions

1. Open **Actions → Build AgentScanner → Run workflow** and select your branch.
2. The two jobs build on Windows Server 2022 and Ubuntu 24.04 x64. Check that both passed.
3. Under **Artifacts**, download `AgentScanner-<version>-Windows-x64-Setup.exe` (installer), `AgentScanner-<version>-Windows-x64.zip` (portable) and `AgentScanner-<version>-Linux-x64.tar.gz`. Share them as they are. The tarball preserves Linux file permissions.

This workflow only builds. Before wider distribution, try a full scan on a clean desktop of each OS, since the automated checks never sign in to an account.

## Adding game data

Double-click `Add-Game-Data.bat` when the game gets new agents, W-Engines or Drive Discs. On Linux, run `PYTHONPATH=tools python3 -m game_data` with Pillow and Tk installed.

1. Pick an item under **New on the wiki**. Its details and pictures fill in from the Zenless Zone Zero wiki. For anything the wiki lacks, use **Add by hand**. To correct an item, open it from the lists below.
2. Check it, then click **Save to app**. An agent's first name must match HoYoLAB exactly, or its artwork will not show.
   Skins released later are under **New skins on the wiki**. Picking one opens its agent with the skin already added. You can also open any agent and use **Get skins from the wiki**, **Add a skin…** or **Remove**. In the app, they are under **Change** on an agent's build.
3. Click **Publish…** and confirm. This commits the game data and pushes it to GitHub, then opens the page to create a pull request. If the current version is already released, it also raises `VERSION`. New items are listed in `CHANGELOG.md` for you.
4. Merge the pull request, then publish a release as described below.

Only the artwork folders, the three lookup files, `VERSION` and `CHANGELOG.md` are committed. If your branch was already merged, a new one is started from `main`. Upcoming items can be saved, but the wiki may not have all their details yet.

## Publishing a release

1. Set `VERSION` in `src/agent_scanner/__init__.py`, and add a section with the same number to `CHANGELOG.md`. Merge both to `main`.
2. Open **Actions → Publish release → Run workflow** on `main`.

It builds and tests both systems, tags the commit (such as `v0.10.3`), and publishes the three files with the notes from `CHANGELOG.md`. If a build or test fails, or the version is already released, nothing is published.

To try the exact files first, tick **Save as a draft**. When you are happy with it, open the draft under **Releases** and click **Publish release**. To start over instead, delete the draft and run the workflow again.

## Local builds

You need x64 Python 3.12 with Tk, internet access and a short, writable path. A build replaces `dist/AgentScanner` and the matching archive in `release/`, so keep personal files elsewhere.

**Windows**: install Python with the `py` launcher and Tesseract 5 x64 with its DLLs, then double-click `Build-Windows.bat`. For a custom Tesseract location, set `TESSERACT_CMD` to the full path of `tesseract.exe` first. English OCR data is included as a fallback.

To make the installer as well, install [Inno Setup](https://jrsoftware.org/isinfo.php) 6.3 or later and run `ISCC.exe /DAppVersion=<version> installer\AgentScanner.iss` after the build. It is saved in `installer\output`.

**Ubuntu 24.04 desktop**:

```sh
sudo apt update
sudo apt install python3-venv python3-tk tesseract-ocr tesseract-ocr-eng xvfb xauth
bash build-linux.sh --install-browser-deps
```

`--install-browser-deps` asks for administrator access to install Chromium's system libraries. Later builds can run `bash build-linux.sh` alone.

## Checks

Every pull request runs the **Test** workflow: a check for coding mistakes, the unit tests in `tests/`, and the app's self-test on Windows and Linux. It also checks that `CHANGELOG.md` has notes for `VERSION`. Pull requests that change the packaging run **Build AgentScanner** too.

To run the unit tests yourself, install `requirements-build.txt` and run `python -m unittest` from the main folder.

Before creating the archive, the builder runs the packaged app with `--self-test`. This checks OCR, equipment icons, dashboard startup, and Chromium in visible and headless modes. If it fails, check the build log and `AgentScanner-startup.log` in your home folder. Share only the output of a successful build.

## Files the builder expects

`build.py` refers to these by path, so moving them means changing it too:

- `src/launch.py`, the entry point
- `src/icon.ico` for the program and installer, and `src/icon.png` for its windows. Both are made from `src/icon.svg`, which the builder does not use
- the asset folders and images directly under `src/`
- `src/w_engine_lookup.json`, `src/disc_drive_lookup.json` and `src/skin_lookup.json`
- `Read-Me.txt`, `Notices.txt` and `tools/`

PyInstaller finds the `agent_scanner` package through the imports in `launch.py`.

## Supported systems

Linux packages target Ubuntu 24.04 desktop x64 and rely on desktop system libraries. Older distributions, minimal installations, ARM and non-glibc systems are not supported. Windows binaries are unsigned. Read `Notices.txt` before redistributing.
