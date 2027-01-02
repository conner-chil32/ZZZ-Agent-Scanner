# Changelog

Notable changes to Agent Scanner, condensed from the original release notes.

## 1.0.1

- **A Style Editor.** Make a style by clicking any part of the app and changing its colors, fonts, borders and layout, or by writing its CSS. Everything shows in a live preview before, during and after a scan. Open it from **Settings** > **Change Style**.
- **Style builds and saved pictures too.** Click any part of a build or a **Save image** picture to change its colors, fonts, background and border, or hide it. Saved pictures follow the build unless you change them on their own. **Stats + Skills**, W-Engines, Drive Discs and **Choose art** can be changed the same way.
- **A page for styles.** **Change Style** in Settings shows every style as a small dashboard. Click one to use it.
- **Style Activity, Import, Settings, Styles and Review.** Choose the page at the top of the Style Editor, then click its parts to change them. The colors of the Activity chart are in **Colors and pages**.
- **Style the small windows.** Updates, Report a problem, HoYoLAB account, and Sign out and clear data share their parts, so one change shows on all four.
- **Mix the layouts.** Put the tape shelf beside a cover portrait, or the sortable table under the key art. Every header, portrait, agent list and scan view from the four styles can be combined.
- **Styles can hold pictures and fonts**, and one file shares them all. Styles you made or exported with 1.0.0 still work.
- **A new style: The Stage.** The agent you pick stands on the edge of a planet under the stars, with a shadow and a reflection on the floor and everyone else in round portraits beside them. Settings, Activity, Import, Review, builds and **Save image** have see-through panels under the same sky.
- **New Save image layouts.** Choose **Landscape**, or **Portrait** for phones. Both show the agent's full stats, and each Drive Disc now appears once, with its substats.
- **Updated W-Engines:** Requiem Araneae.

## 1.0.0

Agent Scanner reaches 1.0, with styles you can make your own, full Mindscape art and a new icon.

- **New app icon.** The orange AS replaces the film frame on the program, the installer and every window.
- **Make your own style.** Start from any of the four styles in **Settings**, then change its colors for light and dark mode and add a background picture. It is used on the dashboard, on builds and in **Save image**. The built-in styles stay as they are.
- **Share styles.** Export a style as a small file and send it to anyone, or import one of theirs.
- **Full Mindscape art.** An agent with all six Mindscapes now shows their full-color art on their build and in **Save image**. Everyone else keeps the partial art.
- **The W-Engine catalog is gone.** New W-Engines now come with app updates, along with agents and Drive Discs, so there is nothing to scan or edit yourself. Your builds look the same.
- **A website.** [Download the app](https://conner-chil32.github.io/ZZZ-Agent-Scanner/) and see all four styles in one place. The [UI breakdowns](https://conner-chil32.github.io/ZZZ-Agent-Scanner/ui-breakdowns/) are linked from it, at the same address as before.

### Updating from 0.10.3

- **Installer:** click **Update** in the app, or run the new Setup file. Your scans and settings are kept.
- **ZIP or tarball:** extract to a new folder, then copy your `scans` folder across.
- **Edited the W-Engine catalog?** Your changes are not carried over. The installer saves a copy of your `w_engine_lookup.json` in the `backups` folder.
- **Still seeing the old icon?** Windows can hold on to it for a while. Restarting your PC usually clears it.

## 0.10.3

Show your agents in the skins you like, find older scans without digging through folders, and report a bug from anywhere in the app.

![Choosing one of Remielle's skins](https://raw.githubusercontent.com/conner-chil32/ZZZ-Agent-Scanner/v0.10.3/docs/images/choose-art.jpg)

### Art for your agents

- **Choose the art for each agent.** Open an agent's build and click **Change** under their portrait. Your pick is remembered and used on the dashboard, on their build and in **Save image**.
- **29 skins to start with**, including both versions of Remielle's Moonlight Whispers, with and without the veil.
- **Use your own picture.** Add any image as an agent's art, and change or remove it whenever you like.
- **Your export stays the same.** The art you choose is never written to your scan or `data.json`.

### Scans

- **Import has its own page.** It replaces the **Scans** menu. Pick any scan on this PC from a list with its date, agents and flags, or choose a file. The app works out whether to open it or copy it in as a new scan.
- **Readable scan names.** New scan folders are named by date and time, such as `scan_2026-12-24_15-59`. Your older folders keep their names, and the app shows them the same way.

### Around the app

- **Report bug is always in reach.** The button is in the title bar on every page, including during a scan. It gathers the details for you, and nothing is sent until you share it.
- **A shorter top bar.** **Review** only appears when the scan on screen has something to review.
- **Tidier Olive Drab.** The tabs and title bar buttons sit closer together, like the old game clients it is based on.

### Updating from 0.10.2

- **Installer:** click **Update** in the app, or run the new Setup file. Your scans and settings are kept.
- **ZIP or tarball:** extract to a new folder, then copy your `scans` folder across.

## 0.10.2

- **Updates in the app.** When there is a new version, **Update** appears at the top. Click it to download, and to install if you used the Windows Setup file. You can also check from Settings.
- **The update check only receives.** It reads the public release list on GitHub and never sends your account, scans, settings or app version. GitHub can see your IP address, as any website can. You can turn off the check at startup.
- **Easy export.** Click **Export** at the top of any page to save your roster wherever you like.
- **New installs start in Cover Story.** If you already use the app, your style stays as it is.

### If you use the JSON in other tools

- The export is now called `data.json` instead of `characters.json`.
- Agents have moved from `characters` to `account` → `characters`. `disc_sets` stays at the top level, and nothing inside an agent has changed. Tools that read the old layout need updating.
- Older scans still open and import. To convert one, open it and click **Export**.

### Updating from 0.10.1

- **Installer:** run the new Setup file. Your scans are kept.
- **ZIP or tarball:** extract to a new folder, then copy your `scans` folder across.

## 0.10.1

This is the biggest visual update so far: a fourth style, a redesign of every page in the other three, and a simpler path from opening the app to finishing a scan.

![The Olive Drab dashboard](https://raw.githubusercontent.com/conner-chil32/ZZZ-Agent-Scanner/v0.10.1/docs/images/dashboard-olive-drab.jpg)

### Highlights

- **New style: Olive Drab.** Inspired by the green game clients of the early 2000s, with a sortable list of your agents and builds that open in a tabbed window.
- **Everything starts from the dashboard.** Pick a mode, set an agent limit and start. The dashboard then follows the scan as each agent is read. Scan setup is gone.
- **Signing in is its own step.** Enter your UID, log in to HoYoLAB if asked, and the app tells you when it's ready to scan.
- **Clearer Manual review.** It says what went wrong in plain words, highlights the values to check, and lets you click a screenshot to zoom in.
- **New Activity page.** See how long a scan took and why, with a time bar for each agent beside the full log.

### Also new

- Your last scan loads when the app opens. Use **Scans** to open another one or import a JSON, including older exports.
- Settings open in the main window and save as you change them. You can now edit your UID and region, sign in again and choose where new scans are saved.
- Filter the dashboard to flagged agents, and select or clear every agent at once in Update by name.
- Go straight to an agent's flags from their build.
- **Save image** and **Update** sit together on a build, drawn to match each style.
- In Random Play, the cassette reels turn for the whole scan and stop while it's paused.

### Changed and fixed

- New installs scan with the background browser by default.
- The separate list of disc sets is gone. Open a disc to see its set bonuses.
- Fixed **Review flags** saying nothing was flagged after switching back to New scan.

### Updating from 0.10.0

- **Installer:** run the new Setup file. Your scans are kept.
- **ZIP or tarball:** extract to a new folder, then copy your `scans` folder across.

If you edited the W-Engine catalog, read [the user guide](https://github.com/conner-chil32/ZZZ-Agent-Scanner/blob/v0.10.1/docs/user-guide.md) first.

Like the new look? See [how all four styles are built](https://conner-chil32.github.io/ZZZ-Agent-Scanner/ui-breakdowns/).

## 0.10.0

- Save a build card as a PNG or JPEG picture from the build viewer, with every Drive Disc substat.
- Choose a scan mode from the dashboard, and check the agents to update there.
- Update a single agent from their build.
- Report a problem: collects the details for a bug report, without your UID, for you to check and share.
- Sign out of HoYoLAB and clear your UID, settings and cached files from Settings.

## 0.9.0

First public beta. Version numbers restart here, so 0.9.0 is newer than the private 4.x builds below.

- Reorganized the source into the `agent_scanner` package. Exports are unchanged.
- The scanner no longer opens a fixed HoYoLAB account. The app asks for your UID and region on first launch, and Settings can change them.
- New scans go in a `scans` folder, and the other modes open your newest scan automatically.
- Added a Windows installer.
- Added an app icon.
- Released the source code under the MIT License.
- Rewrote the README and added a user guide and build guide.

## 4.26

- Remielle no longer needs an elemental damage bonus to pass checks.

## 4.25

- Equipment capture waits for a stable popup and skips redundant frames.
- Sheer Force needs a matching label. Impossible PEN ratios and missing damage bonuses are flagged.
- Ye Shunguang has no Potential Vision field.

## 4.20–4.24

- Added detail views for W-Engines, Drive Discs, and stats and skills, with Overclock previews.
- Added a catalog alias for Dreamilit Hearth.
- Improved Mindscape artwork, including framing for Miyabi, and dashboard spacing.

## 4.10–4.19

- Added the build viewer and shared W-Engine catalog.
- Added local Drive Disc data, which shortens OCR for known sets.
- Added themed window controls, artwork for all known agents, and rotating covers and slides.
- Reworked scan setup with task instructions and a searchable agent list.

## 4.0–4.4

- Reduced screenshot work by capturing only the area needed.
- Added the work tree, dashboard styles, background browser and saved preferences.
- Added Mindscapes, Potential Vision and skins to exports.
- Improved dashboard responsiveness during scans.

## 3.3–3.9

- Added name search, parallel OCR and persistent OCR workers.
- Added elapsed time, estimates and timing reports.
- Added pause and resume, and safe shutdown.
- Added Wind DMG Bonus.
