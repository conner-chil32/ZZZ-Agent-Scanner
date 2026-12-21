AGENT SCANNER 4.26  |  Windows desktop

Remielle does not require an elemental damage bonus. New scans, targeted updates and review scans skip the extra bonus search for her. Other missing rows are still flagged. Existing exports are not changed on launch.

AGENT SCANNER 4.25  |  Windows desktop

Extract into a fresh folder and run Start.bat. Keep your previous scan and customized catalog files. Use Update by Name on a copy of the original characters.json for a targeted test of Ye Shunguang, Manato, Yixuan and Remielle. Rescan Flagged alone will miss incorrect values that the previous scanner did not flag.

Equipment capture waits for stable geometry and pixels. A verified close allows the next item to skip the redundant pre-click frame. Slow or changed layouts retain additional polling and retries. Stat panel screenshots are taken for missing rows. The scanner rechecks the bottom if no damage bonus was found.

Sheer Force requires label evidence. Impossible PEN ratios and unresolved missing damage bonuses are flagged for review. Ye Shunguang has no Potential Vision field. Other uncertain STR readings keep a close-up for review. This release does not modify existing exports on launch.

Compare full runs using elapsed time, popup open/close pauses, screenshot count, retries and review flags. The faster settings have only been tested offline.

AGENT SCANNER 4.24  |  Windows desktop

Centered the dashboard page count across styles. Reduced blank space on both Miyabi cassette labels. Added a catalog alias for Dreamilit Hearth. Existing account files are unchanged.

AGENT SCANNER 4.23  |  Windows desktop

Miyabi has dedicated framing for Cover Story and Night Signal. Night Signal now uses outlined title boxes in the agent build banner.

AGENT SCANNER 4.22  |  Windows desktop

Random Play now frames Mindscape artwork with a taped paper label in Build and Stats + Skills. Cover Story has dark outlines around its title and issue number.

AGENT SCANNER 4.21  |  Windows desktop

Click the stats area of an agent build for Stats + Skills. Cover Story uses Feature Spread, Random Play uses Side B, and Night Signal uses Field Terminal. Open Details for saved Mindscapes, Potential Vision, skins and set effects. Escape returns to the build. Scroll longer views using the wheel or arrow keys.
Random Play now displays original-resolution Mindscape assets without the edge fade. The art stays between the reels.
Extract to a fresh folder and run Start.bat. Keep customized lookups and account data separate from the bundled files.

AGENT SCANNER 4.20  |  Windows desktop

Select an agent, then click the center W-Engine or any of the six Drive Discs.
Cover Story uses Spine Label, Random Play uses Cassette Shell, and Night Signal uses Viewfinder.
Use 1–5 to preview an Overclock, or use left/right to cycle through available effects including Saved. Previewing never changes the build. The equipped level is shown only for a saved level or a unique matching effect. A question mark marks an unknown value.
Scroll long sheets using the wheel, Up/Down or Page Up/Page Down. Escape returns to the build.
Disc bonuses show the active piece count and how many more pieces are needed.
Extract into a new folder to keep customized lookups safe. Start with Start.bat.

AGENT SCANNER 4.19  |  Windows desktop

Portrait labels removed across styles. Random Play uses a separate Work Tree button, divided dashboard panels and a contained Mindscape banner. Equipment designs are supplied for selection separately. The live detail dialogs are unchanged.

AGENT SCANNER 4.18  |  Windows desktop

Extract to a fresh folder. Keep your existing account data and any customized lookup files backed up separately.
Launch Start.bat. Open Settings and select W-Engine Catalog. Choose Edit JSON to browse or update entries. Start Catalog.bat also works independently. No catalog scan is required.
Click an agent and select the W-Engine in the build viewer for level 60 reference stats and all five Overclock effects. Reopen the build after editing. A question mark means the amount is unknown.
The included catalog and scanner share w_engine_lookup.json and w_engines. Personal scan results remain separate.
See Catalog-README.txt for range markers, backup behavior and scan controls.


NEW IN 4.17
The build viewer renders at triple resolution before resizing, including a centered close mark and smooth reels. The dashboard caches antialiased reel frames.

Run Start Catalog.bat for the browser-based W-Engine catalog. See Catalog-README.txt for instructions.

NEW IN 4.14
Keep disc_drive_lookup.json and disc_drives beside scanner.py. The local lookup maps set names to 2_piece, 4_piece, icon and ranks (S, A, B). The build viewer uses the circular icon. Open any disc to read both bonuses. Known sets use a shorter stats crop and cached bonuses. Unknown names retain full OCR. Scanned builds keep their existing disc_sets schema.

NEW IN 4.13
The title strip uses graphics and window controls matched to each style. Drag the graphics to move the window.

NEW IN 4.12
Drag the themed top strip to move the main window. Drag any edge or corner to resize. The minus button minimizes without stopping the scan. The close button and Alt+F4 request safe shutdown and wait for active work to finish. Secondary dialogs retain their system controls.

NEW IN 4.11
Click an agent in the queue or directory to view their build. The selected style determines the layout. Random Play samples the portrait for its accent and uses amber as a fallback. The viewer refreshes as the work tree receives data. Choose All Stats for skills, skins and set effects, the gear heading for every item, or any disc or engine for its details. Work Tree opens the selected record in setup. Press Escape to go back or click the dimmed area to close the viewer.

Optional artwork goes in equipment beside desktop.py. Use the saved item or disc set name as the filename, such as Catty Luck.png or Woodpecker Electro.webp. Spaces, punctuation and case are ignored. PNG and WebP take priority over the three bundled JPG samples. Square transparent images of 256 or 512 pixels work well. GIFs display their first frame. Missing artwork uses a numbered disc or W marker. Reopen the viewer after adding files.

NEW IN 4.10
Scan setup shows task-specific instructions and a primary action at the bottom right. Activity opens the log and latest capture. During a run, Scan setup opens the active scan controls. Night Signal shows each complete cover beside the live feed.
Scan Setup and Manual Review follow the selected dashboard style. Update by Name shows a character icon beside each name and keeps checked agents selected while filtering.
Night Signal rotates five covers every 15 seconds while artwork is enabled, independently of the active character. Random Play slides between three images every 15 seconds on the dashboard. Drag across the banner or use the arrows to change slides. The reels spin during a scan and stop on pause or stop. Keep the slides folder beside desktop.py. Only Cover Story follows the active agent or hover preview. Keep the covers folder beside desktop.py.

The agents folder includes icons and full portraits for all 65 known agents. Keep it beside desktop.py. Agent rows and cards use icons. In Cover Story with dashboard artwork enabled the current scan features a full portrait. When idle, hover over a saved character to preview their art. Clicking opens the build viewer. Sunbringer defaults to the base icon and portrait.

OUTPUT AND APPEARANCE
New scans default to the folder containing desktop.py each time you launch. Browse changes the output folder for this session. Update and review modes use the JSON path you select.
Keep the fonts folder beside desktop.py. Windows loads the bundled Barlow Condensed, Montserrat and DM Mono for this process only.
New scans cache the larger portrait from the existing details capture. Bundled art takes priority over screenshots. Custom overrides take priority over bundled art.
Place optional character images here or choose Settings > Portrait folder. The app checks subfolders. Use PNG, JPG, WebP or BMP named for the character, such as Soldier 11.png, soldier_11.webp or Jane Doe/portrait.png. Capitalization and punctuation are ignored. Wide face crops work best. Restart after adding images to the same folder. Reset uses this folder again. Your files are read only.

SETTINGS
Open Settings in the header and choose Cover Story, Random Play or Night Signal (default). Each supports light and dark modes, optional artwork and its own dashboard layout. Save settings applies the style and remembers your choices. OCR threads (1–16) and background browser are locked during scans. Finish manual review to reopen Settings.

DASHBOARDS
Night Signal puts the agent index, live capture, saved values and event log in three columns. Values are from the latest saved character record and can lag the current capture.
Cover Story shows a poster, two-column directory and a review strip. Turn off artwork for a live capture in the poster area. Try light mode for the cream paper palette.
Random Play shows a cassette progress meter, portrait grid and live capture. Search or page through the queue with the arrow buttons. Click a saved agent in any layout for its work tree entry.
Use the top task button or Scan setup to choose a mode, change paths, select agents, view the full activity log or inspect the work tree. Dashboard returns to the chosen layout. Pause before opening review during a scan. To switch layouts, open Settings and save your choice. The selected style also applies to setup and review.

GET STARTED
Extract all files to a writable folder and double-click Start.bat. The first launch installs dependencies and Chromium. Use Python 3.12 or 3.13 with Tk and the py launcher. For scanning, install Tesseract OCR 5 with English language data. The app can locate the executable or offer winget installation. If the app window is behind the login browser, use Alt+Tab to return to it.

CHOOSE A TASK
New scan creates a timestamped folder in the selected output folder. Leave the count blank for all visible roster cards.
Retry flagged opens an existing scanner export and revisits flagged entries. Missing slots are skipped.
Update by name loads a scrollable checklist from your selected JSON. Check individual names or use Select shown and Clear shown. Switching files clears the selection. It checks all seven slots and updates the build. An incomplete candidate needs manual approval before replacing the old build.
Manual review opens an existing v2.8+ scanner export without launching the browser. Choose the JSON file, not the .bak or .review.json.

DURING A SCAN
Use the unfiltered English HoYoLAB roster. Sign in directly in the browser when prompted. The persistent profile lives under %LOCALAPPDATA%\AgentScanner\BrowserProfile. Keep it private. scanner.py contains your configured HoYoLAB role ID.
The progress bar counts requested characters, including skipped ones. Stop safely takes effect between operations. Normal full scans follow the portrait strip. On a stalled screen the scanner flags the affected entry and tries the next roster card. Timers limit page polling and OCR retries. A closed browser or unavailable roster can still interrupt the run. Reopen Manual review for saved entries.
Use the default desktop layout. Only cards detected in the initial viewport are counted. The stats panel scrolls independently.

MANUAL REVIEW
After scanning, any pending flags open in a review window. Select a row on the left. Use the image dropdown or double-click a screenshot. The editor has two independent tabs. Save & next uses the ACTIVE tab. Save before switching items.
- Edit fields: type values directly. For character stats use hp = 25682 or crit_rate = 14.6. Use percentage points. For equipment use one row per stat such as DEF = 30 or DEF = 4.8%. A new disc set may prompt for its shared descriptions.
- Paste / edit JSON: supply only the displayed section as a JSON object. Preserve its field names. Equipment percentages use a numeric value and a boolean percent.
- Mark missing: confirms an empty slot.
- Keep flagged: leave the issue for later. Finish later closes the queue without clearing pending items.
- Build preview: first resolve the candidate's individual issues, then Save & next to commit the whole build, or Keep old build to discard it.
- A card_N placeholder means the character could not be identified. Enter the correct unique character name when editing its details.

FILES
The app writes characters.json or updates your selected export. An existing JSON gets a timestamped .bak before its first change. A companion .review.json stores unresolved notes, pending builds and screenshot locations. Keep it alongside the export. Review screenshots remain in numbered folders, with separate review-* folders for rescans. Successful temporary captures are cleaned after a completed run. No automatic cleanup of earlier review evidence.

Version 3.3
Search in Update by name filters display names and JSON keys without changing the selection. Reset or Escape clears the filter. Select shown and Clear shown affect only visible names. The selected count includes hidden names. Changing JSON files clears selections.
Local OCR defaults to up to four workers, depending on CPU count. Choose 1–16 using OCR threads before starting. Character stat and skill crops are processed in parallel. Each equipment screenshot is queued for local OCR immediately while the browser captures the remaining slots. Results are matched to their original slots. The scanner waits for all reads for this character before retries and navigation. Uncertain reads retry before moving on. Browser actions, review and JSON writes remain serial.

Timing (3.4)
Elapsed runs from roster detection through saving and cleanup. Setup, sign-in, browser shutdown and manual review are excluded. The estimate starts after one processed character, counting time spent on retries and skipped characters. It recalculates as more characters finish. A stopped run never replaces the comparison time.
Leave New scan count blank to compare full runs with the same number of visible characters. The previous duration is saved locally in %LOCALAPPDATA%\AgentScanner\last-full-<count>.seconds. The comparison uses count only, so keep roster filters and scan conditions consistent. Earlier releases did not save durations. No timing fields are added to the character JSON.

Timing breakdown (3.5)
Click Timing breakdown while scanning or after a run. The activity table ranks elapsed time, share, calls and mean milliseconds per call. The second tab ranks characters and setup/cleanup phases. Each character includes navigation to the next portrait in a full scan. In targeted modes, reopening the roster belongs to the incoming character.
The three largest activities are logged. A timestamped <export>-timing-*.json is saved beside the character JSON for each run that starts the timer, including stopped or interrupted runs. It contains character keys and timing data, not screenshot contents. Share that file for bottleneck analysis. Initial launch, login and manual review are excluded.

Interpretation
The seconds categories are mutually exclusive elapsed time on the scan thread. Page navigation measures explicit URL opens during scanning. Page/layout, popup, scrolling and retry pauses are programmed delays, including polling gaps. These do not measure network speed. Screenshot capture measures the Playwright screenshot call, including browser encoding and transfer. Image decoding measures local PNG loading and conversion to RGB. Both include polling screenshots. Disk writes are separate.
OCR processing / waiting includes foreground OCR, parallel detail work and the time spent waiting for it. Calls count all Tesseract invocations. Waiting for equipment OCR measures the remaining wait after popup captures. Check this value before assuming extra workers would help. Image analysis includes layout detection and comparisons. Other scan work includes coordination and uncategorized processing.
Overlap values are diagnostic, not additional elapsed time. ocr_active_seconds counts time with any OCR invocation active, ocr_summed_seconds sums all invocation durations across threads, and ocr_concurrent_with_other_work_seconds counts OCR activity during another foreground category. Equipment retry duration includes retry capture, waits and processing within the retry pass. Retry counts are affected slots, not individual clicks.

Closing the scanner (3.6)
Close the main scanner window and let it exit. It cancels OCR, waits for active operations and closes its browser before exiting. A pending browser call or an approved winget installation may take time. Leave the console open until it exits. Saved progress remains available. The current unfinished item may need another scan. Use Stop safely to stay in the app for review.

Pause and resume (3.7)
During scanning, click Pause. The current character finishes, including retries and saving. Once Paused appears you can choose Review flags. Save edits with Save & next, leave the editor with Finish later, and click Resume. Keep the browser on its current page. Resume works in the same open session. A long pause can allow the site login to expire.
Retry flagged rechecks outstanding flags before each character. In Update by name, editing a character that is still waiting for its refresh skips that refresh to protect your changes. Stop safely or close also works while paused.
Elapsed, estimated time and the timing breakdown exclude manual pauses. The timing JSON records user_paused_seconds separately. Faster lossless PNG encoding trades a little more temporary space for less local CPU work. Browser waits and worker count are unchanged.

Persistent OCR (3.8)
Use Start.bat and keep all extracted files together. Choose OCR threads before starting a scan. Start with the default and compare the same characters at two and four threads. Each thread has an isolated process with its own English Tesseract engine. More threads use more memory. Only local OCR runs in parallel. The browser delays and sequence are unchanged.
The log shows when persistent Tesseract is ready. Workers stay loaded through pauses and exit at scan completion, Stop safely or Close. For Windows use a Tesseract 5 installation with its matching DLL and English data alongside the executable, with the same architecture as Python. If the library cannot load, the scanner logs the reason and uses the original command-line OCR. Failed workers also fall back. Check ocr_config in the timing report for requested threads and worker counts at startup and before shutdown. Worker setup and shutdown are included in elapsed time.

Version 3.9 recognizes Wind DMG Bonus in equipment and shared stat parsing. Use Retry flagged for unresolved equipment or Update by name to refresh a previously saved build.

Screenshot optimization (4.0)
The scanner checks equipment popups using fresh images around the last detected popup bounds. It searches the viewport again when the position is uncertain. Stats scrolling captures just the stats pane. Character checks share the same frame for name and layout validation. Browser wait settings are unchanged.
Timing > Time by activity shows Screenshot capture and Image decoding separately. Characters and phases shows Capture and Decode in seconds. Add these two for comparison with Screenshots and decode in earlier timing reports. Write screenshots remains separate.

Work tree (4.1)
The main window shows saved character data on the left. Drag the divider to resize, or use Hide tree and Show tree. On narrow screens use Show tree to open it. Expand a character to see stats, skills, set effects and equipment. The Disc sets branch holds shared effects. Select a row to read its full value in the lower pane.
Find filters character and disc set names. Press Escape in Find to clear the search. Flagged shows entries that need review. Missing equipment is labeled separately. Collapse all closes the individual branches.
The tree displays saved data. New scan entries grow as the scanner saves sections. Update by name keeps the previous build visible until the replacement is accepted. Pause and use Review flags to correct entries. The tree itself is read-only.

Dashboard (4.2)
Use Settings to change the dashboard style. The left tree uses text and color for Complete (green), Scanning (blue), Pending (gray), Review (amber) and Failed (red). Names in a new scan appear when saved. Previously saved characters can show Pending before a targeted update. Latest capture displays scanner images, not an interactive browser or a continuous video.
Portraits come from the selected thumbnail on the character details screen. Older exports show portraits once scanned on this PC. The local portrait cache is in %LOCALAPPDATA%\AgentScanner\Portraits. Removing that folder while the app is closed clears thumbnails without changing any exports.
Pause and select Review flags, or open Manual review with an existing JSON. The editor replaces the scan workspace inside the main window. Save & next writes each correction. Finish later returns to the dashboard. Unsaved field edits are discarded on leaving the editor. Resume when ready.
On normal close, window size, tree width and visibility, theme, last mode, OCR threads, browser choice, portrait folder and JSON path are stored in %LOCALAPPDATA%\AgentScanner\dashboard.json. Remove this file while closed to reset preferences.
Background browser is optional and initially off. Enable it before a scan to use a windowless Chromium browser with the scanner's saved profile. If login or verification is needed during startup, the app switches to a visible window for that run. Leave it open through completion. Turn off Background browser if the page needs interaction. No interactive webpage is embedded. Closing Agent Scanner still stops the scan.

Character collection (4.3)
Extract the entire folder, including hanger.png, lock.png and str.png. These small reference templates come from the provided example screenshots.
Use New scan or Update by name to populate existing characters. Old JSON files remain readable. Retry flagged only revisits flagged data.
mindscapes counts the yellow circles from 0 to 6. potential_vision is the STR numerator from 0 to 6 and is omitted when STR is absent. skins maps full displayed outfit names to owned or locked, including the base outfit when the menu is available. An empty object means no menu was detected on a successful read. Review warnings take precedence over incomplete results.
The scanner opens Outfit Display, scrolls, and closes it without selecting an outfit. Duplicate titles are combined ignoring case and extra whitespace. Distinct titles such as a Veil variant remain separate. New outfit actions can increase scan time for characters with skins.
Review flagged character details to correct counts or outfit entries. Use one full name = owned or full name = locked per line. Blank Potential Vision means absent. Keep 0 for STR 0/6. Check the screenshot dropdown for outfit captures. The work tree shows these values inside the character.

Dashboard responsiveness (4.4)
The work tree creates detail rows when a character or disc set is first expanded. Collapse all releases those rows. Hidden entries continue to receive saved updates. Rapid saves can share one dashboard refresh. All individual JSON checkpoints remain in place. Live and review previews wait briefly for resize activity to settle. The on-screen activity log retains roughly the latest 500–600 lines. Scan output and timing reports are unaffected by log trimming.
