; Windows installer. Packages dist\AgentScanner, so run build.py first.
; ISCC.exe /DAppVersion=<version> installer\AgentScanner.iss
#ifndef AppVersion
  #error Pass the version, for example /DAppVersion=<version>
#endif

[Setup]
; Never change AppId. Windows uses it to recognize upgrades.
AppId={{9B0E6B0C-6C55-4F0E-9A43-2D1B7C1F5E84}
AppName=Agent Scanner
AppVersion={#AppVersion}
AppPublisher=ZZZ Agent Scanner
AppPublisherURL=https://github.com/conner-chil32/ZZZ-Agent-Scanner
; Per-user install: no administrator prompt, and the app can write scans and
; catalog edits to its own folder.
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\AgentScanner
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
SourceDir=..
OutputDir=installer\output
OutputBaseFilename=AgentScanner-{#AppVersion}-Windows-x64-Setup
SetupIconFile=src\icon.ico
UninstallDisplayIcon={app}\AgentScanner.exe
Compression=lzma2/fast
LZMANumBlockThreads=4
SolidCompression=no
WizardStyle=modern

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked

[InstallDelete]
; Drop the previous version's browser and OCR. The user's files are elsewhere.
Type: filesandordirs; Name: "{app}\runtime"

[Dirs]
Name: "{app}\scans"; Flags: uninsneveruninstall

[Files]
Source: "dist\AgentScanner\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Agent Scanner\Agent Scanner"; Filename: "{app}\AgentScanner.exe"
Name: "{autoprograms}\Agent Scanner\W-Engine Catalog"; Filename: "{app}\AgentScanner.exe"; Parameters: "--catalog"
Name: "{autoprograms}\Agent Scanner\My scans"; Filename: "{app}\scans"
Name: "{autodesktop}\Agent Scanner"; Filename: "{app}\AgentScanner.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\AgentScanner.exe"; Description: "Open Agent Scanner"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  Lookup: String;
begin
  { An update replaces the W-Engine catalog. Keep a copy of the user's edits. }
  Lookup := ExpandConstant('{app}\w_engine_lookup.json');
  if (CurStep = ssInstall) and FileExists(Lookup) then
  begin
    ForceDirectories(ExpandConstant('{app}\backups'));
    CopyFile(Lookup, ExpandConstant('{app}\backups\w_engine_lookup-before-update.json'), False);
  end;
end;
