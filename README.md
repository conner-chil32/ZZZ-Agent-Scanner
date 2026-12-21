# AgentScanner 4.26 portable builds

This is a builder project. Give recipients the platform archive produced in release/, keeping its contents together. No Python setup is needed on their machines. The browser and OCR runtime make these archives large.

## Build both releases without installing Python locally

1. Extract the builder ZIP. In GitHub Desktop create a new repository. Copy the contents of the extracted folder into its root. Check that .github/workflows/build.yml, src/, tools/ and build.py are at the top level. Commit the files and publish the repository privately. Only upload material you have permission to host.
2. On GitHub open Actions → Build AgentScanner → Run workflow. Select your default branch and run. The two jobs build on Windows Server 2022 and Ubuntu 24.04 x64.
3. Open the run and check both jobs passed. Under Artifacts download each ZIP and unzip it once. Share the inner AgentScanner-4.26-Windows-x64.zip or AgentScanner-4.26-Linux-x64.tar.gz. Keep the Linux tarball intact to preserve permissions.
4. Before wider distribution, try a full scan and catalog edit on a clean desktop of each target OS. The automated checks use a local page and do not sign into your account.

For updates, commit your revised source and rerun the workflow. Use a clean copy of src. Never commit account data, exports, captures or a browser profile. The workflow does not publish releases.

## Local alternative

Build on the target OS using x64 Python 3.12 with Tk and internet access. Use a short, writable build path. Local builds replace dist/AgentScanner and the matching release archive. Keep personal files elsewhere.

- Windows — Install Python with the py launcher and Tesseract 5 x64 with its DLLs. Double-click Build-Windows.bat. For a custom installation set TESSERACT_CMD to the full path of tesseract.exe before running. The kit includes English OCR data as a fallback.
- Ubuntu 24.04 desktop — Run the commands below from the project folder. The optional --install-browser-deps flag requests administrator access for Chromium system libraries. On later builds run bash build-linux.sh.

```sh
sudo apt update
sudo apt install python3-venv python3-tk tesseract-ocr tesseract-ocr-eng xvfb xauth
bash build-linux.sh --install-browser-deps
```

## Checks and limitations

The builder checks bundled OCR, equipment icons, dashboard and catalog startup, then Chromium in visible and headless modes before creating the archive. Check the build log and AgentScanner-startup.log in the home directory on failure. Use only the output of a successful build.

Linux targets Ubuntu 24.04 desktop x64. Older distributions, minimal installations, ARM and non-glibc systems are outside this build target. The package relies on desktop system libraries. Windows binaries are unsigned. See Read-Me.txt for user instructions and Notices.txt before redistribution. The original src/README.txt covers the legacy source launcher.
