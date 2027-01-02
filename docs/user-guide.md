# User guide

- [Scanning](#scanning)
- [Manual review](#manual-review)
- [Dashboard and build viewer](#dashboard-and-build-viewer)
- [Settings](#settings)
- [Updating](#updating)
- [Files](#files)
- [Speed and timing](#speed-and-timing)
- [Troubleshooting](#troubleshooting)

For installation, see the [README](../README.md).

## Scanning

| Mode | What it does |
| --- | --- |
| **New scan** | Scans the roster in order into a new timestamped folder. Leave the limit blank for all visible agents. |
| **Retry flagged** | Rechecks flagged readings in an existing export. Confirmed empty slots are skipped. It cannot find wrong values that were never flagged. |
| **Update by name** | Refreshes the agents you check. An incomplete result needs your approval before it replaces the saved build. |
| **Manual review** | Corrects flagged values using saved screenshots, without a browser or OCR. |

The first time you enter your UID and region, a browser opens your agent list. If HoYoLAB asks you to log in, do so there, then click **OK** in the app. The browser closes and the app tells you it is ready to scan. If your login expires later, the next scan asks you to sign in again.

Use the unfiltered English roster in the default desktop layout, and sign in directly in the browser when prompted. If the app is behind the browser, use Alt+Tab.

Pick a mode in the bar along the bottom of the dashboard, then press the start button beside it. For a **New scan**, you can type an **Agent limit** in the same bar to scan only the first few agents. Leave it blank for all of them. In **Update by name**, check the box on each agent you want to refresh, or click **Select all**. While you are searching or filtering, the button becomes **Select shown** and leaves the other agents as they were. To refresh just one, open their build and click **Update**.

### Pause, stop and close

- **Pause** takes effect once the current agent is saved. You can then review flags and resume. Keep the browser on its current page. A long pause can let the login expire.
- **Stop safely** ends the scan between operations and keeps saved progress.
- **Closing the window** also stops the scan, then waits for the browser and OCR to exit.

If you edit an agent that is still waiting for an update, the scanner skips its refresh to protect your changes.

## Manual review

Review opens after a scan if anything is flagged. Pick a flag from the list and compare the values with the screenshot. The values that need checking are highlighted and ready to edit.

- **Correct a value**: type over it. Values that passed every check are locked until you click them. In Cover Story, click **Show the other values** first.
- **Fix a stat's name**: open its menu to choose the right stat, or to remove the row. Use **Add a stat** or **Add a skin** for one the scan missed. Include the `%` on equipment stats that have one, so `ATK 3%` is not saved as `ATK 3`.
- **Look closer**: click the screenshot to zoom in, drag to move around, and click again to zoom out. If there are several screenshots, the button beside **Open** lists them. **Open** shows the file in your image viewer.
- **Save and next**: save this item and move on. Edits you have not saved are kept, and marked with a dot (or **Edited** in Olive Drab), while you look at other flags. Leaving review asks before discarding them.
- **Skip**: leave the item flagged for now. **Finish later** closes review and keeps the remaining flags.
- **Slot is empty**: confirm that nothing is equipped there.
- **Edit as JSON**: edit the item as text, keeping its field names. Your edits carry over when you switch back.
- **New build**: compares an incomplete refresh with the saved build, with changes highlighted. Resolve the agent's other flags first, then save to replace it, or click **Keep old build** to discard the update.

A `card_N` name means the agent could not be identified. Enter the correct name when editing its details. Leave Potential Vision blank if the agent does not have it, and use 0 for `0/6`.

## Dashboard and build viewer

The dashboard opens with your last scan. To see another one, click **Import** at the top:

- **Your scans** lists every scan on this PC, newest first, with its agents and how many items need review. Click **Open** to show one. In Olive Drab, you can also double-click it.
- **Choose file** brings in an Agent Scanner JSON from anywhere, such as a backup or an older export. It is copied into a new scan folder and the original file is not changed. Anything missing is flagged for review. If you pick a file from one of your own scan folders, that scan is opened instead of copied. Files made by other scanners are not supported.
- **Open scan folder** shows the current scan's files.

Click **Export** at the top of any page to save a copy of the scan on screen as `data.json`, wherever you like. Scans from older versions are saved in the current layout. Flagged values are included as they are, so review them first. Export is locked during a scan.

If any agents are flagged, click **Flagged** by the search box to list only those.

Click an agent to pick them, then click **Open build**, or click them again. Click the stats area for full stats and skills, or any W-Engine or disc for its details. In Olive Drab, these are tabs, and Ctrl+Tab moves between them. Escape goes back.

The art across the top is the agent's Mindscape art. It changes to the full-color version once all six Mindscapes are unlocked.

To change an agent's art, open their build and click **Change** under the portrait. In Olive Drab, this is also the **Art** tab. Pick a skin, or click **Your own picture** to use an image from your computer. The left and right arrow keys go through the choices, and **Done** goes back to the build.

Your pick is remembered and used on the dashboard, on the build and in **Save image**. It is never written to your scan or export. Locked skins have a padlock, and skins that came out after your scan are marked **Not in this scan**. You can still pick either. Your picture is copied into the app's private folder, so you can move or delete the original.

In Olive Drab, the dashboard is one list. Click a column heading to sort by it, or a group's heading, such as **Saved**, to hide or show its agents.

In the W-Engine view, press 1–5 to preview an Overclock level, or left and right to cycle through them. Previews never change the build. A question mark marks an unknown value.

Click **Save image** (or press Ctrl+S) on a build, then choose **Landscape**, or **Portrait** for phones. This saves the build as a PNG or JPEG in the dashboard style you have selected. Olive Drab pictures are always dark. The picture shows the agent's full stats, the W-Engine and all six Drive Discs with their substats. It leaves out the buttons and never includes your UID.

Click **Activity** to see how long a scan took and why, the full log and the latest screenshot. You can start, pause or stop a scan there too. **Copy** copies the lines you have selected, or the whole log. Escape goes back.

While a scan runs, the dashboard shows the agent being read, the latest screenshot and the agents just saved. Night Signal shows the whole roster as a map instead. The Stage keeps its dashboard: a line passes behind the agent being read, the ring on the floor fills up, and agents still to come are gray. Click a saved agent to open their build. In Random Play, the cassette reels turn until the scan ends, and stop while it is paused.

Agent statuses are shown as words or colors. Random Play marks agents that need review in pink. Cover Story leaves out **Saved**.

| Status | Meaning |
| --- | --- |
| Saved (green) | Complete |
| Live | Scanning now |
| Waiting (gray) | Not scanned yet |
| Review (red, or orange in Olive Drab) | Something needs checking. Open the build and click **Review** to go to that agent's flags. |
| Failed (red, or orange in Olive Drab) | Could not be scanned |

## Settings

**Settings** opens in the main window. Changes apply and save straight away. The links at the top take you to any other page, and Escape returns to the dashboard. In Cover Story, pick a section from the contents on the left.

- **Style**: click **Change Style** to see every style as a small dashboard, and click one to use it. Each has light and dark modes and optional artwork. New installs start in Cover Story. You can also [make your own](#your-own-styles).
- **Portrait folder**: use your own images. Name each file after its agent, such as `Soldier 11.png` or `Jane Doe/portrait.png`. PNG, JPG, WebP and BMP work, and wide face crops look best. Restart after adding images to the same folder.
- **HoYoLAB account**: the UID and region to scan. They are saved on your PC, not in exports or packages. **Sign in** opens your agent list to log in or check that your login still works. Settings shows when it last worked.
- **Sign out**: remove your HoYoLAB login, UID and region from this PC, and optionally your settings, custom styles and cached files. Your scans are kept. Do this before giving the PC to someone else. Uninstalling the app does not remove this data.
- **Background browser**: scan without a visible window. On by default. The app opens one if you need to sign in.
- **Save new scans in**: the folder for new scans. Scans you already have are not moved.
- **Updates**: see [Updating](#updating).
- **OCR threads**: 1–16. More threads use more memory and are not always faster.

The account, sign out, background browser and OCR threads are locked during a scan.

### Your own styles

In **Settings**, click **Change Style**, pick the style you want to start from and click **Style Editor…**. A built-in style is copied first, so the original stays as it is. Nothing changes in the app until you click **Save Style**.

**Point and edit**

- Click anything in the preview, or pick it from the list on the left. Click the same spot again to reach the part behind it.
- Change its color, font, size, background, border and spacing on the right. Some parts also have layouts to choose from, shown as pictures.
- Agents and buttons can look different when they are picked, flagged or under the mouse. Choose the state above the fields first.
- The small previews show the same style before a scan, while scanning and with agents to review.
- The button beside **Redo** chooses the page to change: **Dashboard**, **Activity**, **Import**, **Settings**, **Styles**, **Review**, **Build**, something a build opens or a saved picture. The pages show made-up scans, and nothing in them is yours. On **Settings** and **Review**, backgrounds are plain colors and corners are square. **Export** has no page to change, as it only asks where to save. Its link is part of the header.
- **Build**, **Saved picture** and **Phone picture** are a build and the pictures that **Save image** makes of it. Click their parts to change them as well. Saved pictures follow the build, but what you change on a saved picture stays there. Where things go is fixed.
- **Stats + Skills**, **W-Engine**, **Drive Disc** and **Choose art** are what a build opens. The first three share their parts, so a change to one shows on all of them. Their font, text color, section titles and stat boxes follow the build until you change them here. The plain text behind **Details +** uses the same fonts and colors, but has no preview.
- **Updates**, **Report a problem**, **HoYoLAB account** and **Sign out** are the small windows. They share their parts, so a change to one shows on all four. They have plain colors and square corners, and nothing on them can be hidden. The bar along their top belongs to Windows.
- **Dark** and **Light** switch modes. Page colors are set separately for each.
- ↺ beside a field goes back to the style you started from. **Undo** (Ctrl+Z) takes back anything.

**Write the CSS**

The box under the preview holds the CSS of the part you chose. **Open full stylesheet** shows all of it, with checks for mistakes, missing files and text that is hard to read. Your pictures and fonts are listed there too.

Styles use a part of CSS that the app reads itself. Click the book button at the top for everything it supports, with examples to copy. Here is a small one:

```css
:root {
  --accent: #4c9dff;
}
.agent.picked {
  background: linear-gradient(90deg, var(--accent), transparent);
}
.roster {
  --layout: cards;
}
```

After you save a style, **Open folder** lets you edit it in any other program. The editor picks up the changes.

**Share**

Click **Share…** to save the style as one `.agentstyle` file. To add one, click **Change Style** in Settings, then **Import style…**. The file holds the stylesheet, its pictures and fonts, and your name if you add it. It has nothing about your account or scans, and it cannot run code or go online. Nothing is uploaded.

To add equipment artwork when running from source, put square images named after the item in `src/equipment`, such as `Catty Luck.png`.

## Updating

When the app opens, it checks GitHub for a new version. If there is one, **Update** appears beside the page links (**Update app** in Olive Drab). You can also check from **Settings**. Nothing is downloaded until you click **Download**, and each download is checked against GitHub's checksum before you can use it.

- **Windows installer**: click **Install**. The app closes and Setup opens. Your scans and settings are kept.
- **ZIP or tarball**: the file is saved in your Downloads folder. Extract it to a new folder and copy your `scans` folder across.
- **From source**: the app opens the download page. Update your copy of the code instead.

The check only receives. It never sends your account, scans, settings or app version, though GitHub can see your IP address, as any website can. Clear **Check when the app opens** in the Updates window to check only when you ask.

## Files

Each new scan gets its own folder in `scans`, named by date and time, such as `scan_2026-12-24_15-59`. Imported files start with `import` instead. The folder is beside the application (or in `src/scans` when running from source). The other modes open the last export you used, or your newest scan if there isn't one. Use **Import** to open a different one, and Settings to save new scans elsewhere.

| File | Purpose |
| --- | --- |
| `data.json` | Your export |
| `data.json.<number>.bak` | Copy of an existing export from before its first change |
| `data.json.review.json` | Pending flags and builds. Keep it beside the export. |
| `data-timing-*.json` | Timing report for one run |
| Numbered and `review-*` folders | Screenshots kept for review |

In scans from before 0.10.2, these names start with `characters` instead of `data`. They keep their names. The first change you save moves the agents under `account`, after making the `.bak` copy.

Private data is stored in `%LOCALAPPDATA%\AgentScanner` on Windows and `~/AgentScanner` on Linux:

| Item | Purpose |
| --- | --- |
| `BrowserProfile` | HoYoLAB login. Never share it. |
| `dashboard.json` | Preferences, including your UID, region and chosen art. Delete it while the app is closed to reset them. |
| `Portraits` | Cached portraits |
| `Art` | Copies of the pictures you chose for your agents |
| `Styles` | Your custom styles, one folder each |
| `Updates` | A downloaded installer. Removed once you have updated. |
| `last-full-<count>.seconds` | Previous full-scan time, for comparison |

With the Windows installer, the app is in `%LOCALAPPDATA%\Programs\AgentScanner`, and **My scans** in the Start menu opens your scans. Updating or uninstalling keeps them. If you edited W-Engines in the catalog, which was removed in 1.0.0, updating from an older version saves your `w_engine_lookup.json` in `backups`.

With the ZIP or tarball, extract each new version to its own folder and copy your `scans` folder across.

## Speed and timing

The estimate appears after the first agent and adjusts as the scan continues. Sign-in and manual pauses are excluded.

**Activity** shows where the time went. When no scan has run since the app opened, it shows the last timing report saved with the scan on screen.

- **By agent**: a bar for each agent. Point at one to see its numbers. **Retries** is all the time spent on second attempts, and is only shown for scans made with 0.10.1 or later.
- **By step**: a bar for each kind of work, with the number of times it ran.

In the timing report, only `seconds` and `percent` add up to the total. The `overlap` values describe work that ran at the same time and are already included. To see whether more OCR threads might help, check **Waiting for equipment OCR**.

## Troubleshooting

To report a problem, click **Report bug** in the title bar. It is there on every page, and during a scan. **Report a problem** in Settings opens the same window. The app also offers this when a scan fails. It gathers the app version, system details, flagged items and activity log. Your UID, login, user name, screenshots and builds are left out. Nothing is sent: check the text, then copy or save it and share it yourself.

- **The app does not start**: check `AgentScanner-startup.log` in your home folder (packaged builds only).
- **Tesseract is not found when running from source**: install Tesseract 5 with English data. The app can offer to install it through winget or let you locate it.
- **The log says "Using standard Tesseract"**: the faster OCR library could not load. Scanning still works. On Windows, use a Tesseract build that includes its DLL and matches Python's architecture.
- **The roster is not detected**: check your UID and region in Settings. Also check that the page is in English, unfiltered and fully visible.
- **A scan was interrupted**: saved agents are kept. Open the export in **Manual review**, or use **Update by name** for the affected agents.
