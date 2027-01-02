# ZZZ Agent Scanner

![Agent Scanner banner with three saved build cards](docs/images/banner.jpg)

**Export your Zenless Zone Zero roster to JSON, and show it off.** [Download it from the website](https://conner-chil32.github.io/ZZZ-Agent-Scanner/), or [read the wiki](https://github.com/conner-chil32/ZZZ-Agent-Scanner/wiki).

> This project is meant to give the ZZZ Community a more universal solution to showcase their accounts. Since Hoyoverse refuses to provide a public API for us, we must do it ourselves.

Agent Scanner opens your HoYoLAB Battle Records page in a real browser, visits each agent, and reads the page using its text and local OCR. The result is one structured `data.json` file, plus a desktop dashboard for browsing your builds. You sign in to HoYoLAB yourself in the browser window. OCR and exports stay on your computer.

This is an unofficial fan project. It is not affiliated with or endorsed by HoYoverse.

## Screenshots

Save any build as a picture, in the style you choose:

![Miyabi build card in the Cover Story style, with stats, W-Engine and Drive Disc substats](docs/images/card-cover-story.jpg)

| Random Play | Night Signal | Olive Drab |
| --- | --- | --- |
| ![Jane build card in the Random Play style](docs/images/card-random-play.jpg) | ![Ellen build card in the Night Signal style](docs/images/card-night-signal.jpg) | ![Evelyn build card in the Olive Drab style](docs/images/card-olive-drab.jpg) |

Or choose the portrait layout, made for phones:

<img src="docs/images/card-cover-story-portrait.jpg" width="440" alt="Miyabi build card in the Cover Story style, in portrait">

<details>
<summary><b>Dashboard, build details and activity</b></summary>

| | |
| --- | --- |
| ![Cover Story dashboard](docs/images/dashboard-cover-story.jpg) | ![Random Play dashboard](docs/images/dashboard-random-play.jpg) |
| ![Night Signal dashboard](docs/images/dashboard-night-signal.jpg) | ![Olive Drab dashboard](docs/images/dashboard-olive-drab.jpg) |
| ![Stats and skill levels for Jane](docs/images/stats-and-skills.jpg) | ![Drive Discs tab of a build in the Olive Drab style](docs/images/drive-discs.jpg) |
| ![Choosing one of Remielle's skins, or your own picture](docs/images/choose-art.jpg) | ![Import page with a list of saved scans](docs/images/import.jpg) |
| ![W-Engine details with an Overclock preview](docs/images/w-engine.jpg) | ![Activity page with a time bar for each agent and the event log](docs/images/activity.jpg) |

</details>

The builds and timings shown are examples.

Like one of these styles? The [interactive UI breakdowns](https://conner-chil32.github.io/ZZZ-Agent-Scanner/ui-breakdowns/) show how all four are built, with working controls, colors and a stylesheet to copy. There is also a [short version](docs/ui-breakdowns/README.md) to read on GitHub.

## What it captures

- **Agents**: level, stats, skill levels, Mindscapes, Potential Vision and owned or locked skins
- **W-Engines**: name, level, stats, effect and Overclock level
- **Drive Discs**: set, slot, level, main stat, substats and active set bonuses

The app recognizes 65 agents, 106 W-Engines and 32 Drive Disc sets, and includes artwork for them, along with 29 agent skins.

## Features

- **Four modes**: scan the whole roster, retry flagged readings, update selected agents, or review by hand
- **Checks its own work**: uncertain readings are retried, then flagged with a screenshot so you can correct them
- **Safe to interrupt**: progress is saved as it goes, and you can pause or stop a scan
- **Build viewer**: agent cards with stats, gear and Overclock previews in the style you picked (Cover Story, Random Play, Night Signal, Olive Drab or The Stage)
- **Style Editor**: make your own style with colors, fonts, pictures, layouts and CSS, and share it as a file
- **Your choice of art**: show each agent in one of their skins, or in a picture of your own
- **Shareable cards**: save any build as a picture
- **Easy export**: save your whole roster as `data.json` from any page
- **Saved scans**: every scan is kept and listed by date, so you can go back to an older one
- **Built-in updates**: the app tells you when there is a new version, and downloads it if you want it

## Getting started

Download the latest version from the **[website](https://conner-chil32.github.io/ZZZ-Agent-Scanner/)** or from [Releases](https://github.com/conner-chil32/ZZZ-Agent-Scanner/releases):

| System | File |
| --- | --- |
| Windows 10/11 x64 | `…-Windows-x64-Setup.exe` (installer, recommended) |
| Windows 10/11 x64, portable | `…-Windows-x64.zip` |
| Ubuntu 24.04 desktop x64 | `…-Linux-x64.tar.gz` |

Each one includes Python, Chromium and Tesseract, so there is nothing else to install. You can also [build them yourself](docs/building.md).

### Windows installer

Run the Setup file. It needs no administrator access. The installer is unsigned, so Windows may show a warning.

### Portable build

1. Extract the whole archive to a new folder you can write to.
2. Run `AgentScanner.exe` on Windows or `./AgentScanner` on Linux. The Windows build is unsigned, so Windows may show a warning.

### From source on Windows

Install [Python](https://www.python.org/downloads/) 3.12 or 3.13 with Tk and the `py` launcher, and Tesseract OCR 5 with English data. Then double-click `src/Start.bat`. The first launch installs the remaining dependencies and Chromium.

### Your first scan

1. Enter your UID and region when the app first opens. A browser opens your agent list: sign in to your own HoYoLAB account if asked. It closes when you are ready to scan. You can change them later in **Settings**.
2. Choose **New scan**. Enter a small agent limit for a quick test.
3. Start the scan. If your login has expired, sign in again when asked. Keep the site in English with the roster unfiltered.
4. Review anything the scanner flagged. Click **Export** on the dashboard to save your `data.json` anywhere. The original stays in a new folder inside `scans`.

The [wiki](https://github.com/conner-chil32/ZZZ-Agent-Scanner/wiki) covers the basics. The [user guide](docs/user-guide.md) covers every mode, manual review, settings and troubleshooting.

## Export format

Exports are plain JSON, ready for use in showcase sites, build calculators and spreadsheets. This shortened example uses made-up values:

```json
{
  "account": {
    "characters": {
      "ellen": {
        "level": 60,
        "stats": { "hp": 11000, "atk": 2900, "crit_rate": 60.2 },
        "skills": { "basic_attack": 11, "core_skill": 6 },
        "mindscapes": 0,
        "skins": {},
        "set_effects": { "Woodpecker Electro": { "pieces": 4, "active": [2, 4] } },
        "equipment": {
          "engine": { "name": "Deep Sea Visitor", "level": 60, "overclock": 1 },
          "upper_left": {
            "name": "Woodpecker Electro",
            "slot": 1,
            "level": 15,
            "base_stats": [{ "name": "HP", "value": 2200, "percent": false }]
          }
        }
      }
    }
  },
  "disc_sets": {
    "Woodpecker Electro": { "2_piece": "…", "4_piece": "…" }
  }
}
```

Agents are under `account`, then `characters`. The set descriptions in `disc_sets` are game text, so they sit outside your account. Before 0.10.2, `characters` was at the top level and the file was called `characters.json`. The app still opens those files, and exporting one saves it in the new layout.

An empty slot is `{"status": "missing"}`. Entries with `unread_fields` or a `status` of `review` still need checking.

## Known limitations

- Only the English HoYoLAB page is supported.
- Only agents visible when the roster first opens are counted.
- The scanner depends on HoYoLAB's page layout, so a site redesign can break it until it is updated.

## Privacy

Your browser profile, preferences and portrait cache are stored in `%LOCALAPPDATA%\AgentScanner` on Windows and `~/AgentScanner` on Linux. The browser profile contains your HoYoLAB login. **Never share or commit it.** Exports can contain account details, so check them before posting.

The update check only receives. When the app opens, it asks GitHub for the public list of releases, and it downloads a file only when you click **Download**. The request is the same on every PC and leaves out your account, scans, settings and app version. As with any website, GitHub can see your IP address. To turn it off, open **Settings**, click **Check** beside Updates (**Updates** in Olive Drab), and clear **Check when the app opens**.

## Project layout

```text
build.py                 Portable package builder
installer/               Windows installer script
docs/                    Website (GitHub Pages), user guide, build instructions and UI breakdowns
Add-Game-Data.bat        Adds agents, W-Engines and Drive Discs
tools/                   Game data tool, release notes and OCR data for Windows builds
src/
  launch.py              Entry point for the app and self-test
  agent_scanner/
    paths.py             Every file and folder location
    updates.py           Update check and download
    self_test.py         Offline check run on each packaged build
    gamedata/            Agent, W-Engine and Drive Disc lookups
    scanning/            Browser control, OCR, parsing, review and export
    ui/                  Tkinter dashboard, build viewer and dialogs
  agents/, disc_drives/, w_engines/, …   Artwork and reference data
```

Asset folders stay directly under `src/` because `build.py` copies them from there.

## Contributing

Bug reports and pull requests are welcome, especially for new agents, W-Engines and layout changes on HoYoLAB. A few conventions:

- `gamedata` and `scanning` must not import from `ui`.
- Get file locations from `paths.py`. Use `ASSETS` for bundled files, `ROOT` for files kept beside the app and `USER_DATA` for private state.
- To add an agent, W-Engine or Drive Disc set, run `Add-Game-Data.bat`. See [Adding game data](docs/building.md#adding-game-data).
- When releasing, update `VERSION` in `src/agent_scanner/__init__.py` and add the changes to `CHANGELOG.md`.

Run the self-test from `src/` before opening a pull request. It needs Tesseract, and does not sign in or scan an account:

```sh
python launch.py --self-test
```

Never commit exports, captures or browser profiles.

## AI disclosure

Parts of this project's code and documentation were written with the help of AI tools, including Anthropic's Claude. The maintainer directs the project and decides what goes into each release.

The app itself does not use generative AI or send your data to an AI service. It reads pages with ordinary code and Tesseract OCR, which runs on your computer.

## License and credits

The source code is available under the [MIT License](LICENSE). The license does not cover game artwork, names or text, which are bundled for non-commercial fan use only. Please don't sell packages that include them.

> © All rights reserved by miHoYo. Other properties and any right, title, and interest thereof and therein (intellectual property rights included) not derived from Zenless Zone Zero belong to their respective owners.

Zenless Zone Zero names, artwork and game text belong to miHoYo / HoYoverse. Artwork and reference data were gathered from:

- [Zenless Zone Zero Wiki](https://zenless-zone-zero.fandom.com/) on Fandom, and its contributors
- [Prydwen Institute](https://www.prydwen.gg/zenless/)

Neither site is affiliated with this project. See [Notices.txt](Notices.txt) for third-party software. Past changes are in the [changelog](CHANGELOG.md).
