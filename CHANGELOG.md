# Changelog

Notable changes to Agent Scanner, condensed from the original release notes.

## 0.10.1

- Added a fourth style, **Olive Drab**, inspired by the green game clients of the early 2000s. Its dashboard is one list of your agents that you can sort by column, and a build opens as a window with tabs.
- Redesigned the dashboard in every style. The mode, agent limit and start button now sit together along the bottom, and the dashboard changes while a scan runs to follow the agent being read.
- Click an agent on the dashboard to pick them, then click again or use **Open build** to see their build.
- Random Play shows your agents as tapes on a shelf. Its cassette reels turn for the whole scan and stop while it is paused.
- Settings open in the main window instead of a second one, with a new layout for each style. Each change saves straight away.
- Redesigned Manual review in every style. It says what went wrong in plain words, highlights the values to check and leaves the rest locked until you click them.
- In Manual review, click a screenshot to zoom in, choose stats from a menu, and look at other flags without losing unsaved edits. A refreshed build is now shown beside the saved one.
- Every page has the same links at the top. They are off in Manual review, so you cannot lose an edit by accident.
- Settings shows when your HoYoLAB login last worked.
- Edit your UID and region directly in Settings.
- Set the agent limit for a new scan from the dashboard, in every style.
- Signing in is now its own step. After you enter your UID, the app opens your agent list, waits for you to log in if needed, then closes the browser and tells you it is ready to scan.
- The dashboard shows your last scan when the app opens.
- Open a saved scan, or its folder, from **Scans** on the dashboard. You can also import a JSON from elsewhere, including older exports, as a new scan.
- Filter the dashboard to flagged agents, and select or clear every agent at once in Update by name.
- **Activity** shows how long a scan took and why, with a bar for each agent, beside the full log and latest screenshot. It has its own layout in each style, replaces the separate timing window, and keeps showing the last run after you reopen the app.
- Removed **Scan setup** and its work tree. Its scan options are now on the dashboard, in Activity or in Settings. The separate list of disc sets is gone: open a disc to see its set bonuses.
- Go straight to one agent's flags from their build.
- **Save image** and **Update** on a build now sit together under the portrait, drawn to match each style.
- Choose where new scans are saved in Settings. The app now remembers it.
- Fixed **Review flags** saying nothing was flagged after switching back to New scan.
- Sign in again at any time from Settings.
- New installs scan with the background browser by default.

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
