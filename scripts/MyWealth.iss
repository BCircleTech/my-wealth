#define MyWealthName "MyWealth"
#define VersionFileHandle FileOpen(AddBackslash(SourcePath) + "..\VERSION")
#if VersionFileHandle == 0
  #error Could not open VERSION to read the application version
#endif
#define MyWealthVersion Trim(FileRead(VersionFileHandle))
#expr FileClose(VersionFileHandle)

[Setup]
; Resolve relative inputs and output paths from the project root.
SourceDir=..
AppId={{A0D06C78-0D81-4B29-9F59-74F0B67E20F1}
AppName={#MyWealthName}
AppVersion={#MyWealthVersion}
AppPublisher=BCircleTech
AppCopyright=Copyright (c) 2026 BCircleTech
VersionInfoCompany=BCircleTech
VersionInfoCopyright=Copyright (c) 2026 BCircleTech
VersionInfoVersion={#MyWealthVersion}.0
VersionInfoTextVersion={#MyWealthVersion}
VersionInfoProductVersion={#MyWealthVersion}
LicenseFile=LICENSE
DefaultDirName={localappdata}\Programs\{#MyWealthName}
DefaultGroupName={#MyWealthName}
PrivilegesRequired=lowest
OutputDir=installer-output
OutputBaseFilename=MyWealth-Setup-{#MyWealthVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
Uninstallable=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "startmenushortcut"; Description: "Create a Start Menu shortcut"; GroupDescription: "Optional shortcuts:"; Flags: unchecked
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Optional shortcuts:"; Flags: unchecked
Name: "autostart"; Description: "Start MyWealth automatically when I sign in to Windows"; GroupDescription: "Optional startup settings:"; Flags: unchecked

[Files]
Source: "dist\MyWealth.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\Migrate.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "VERSION"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "app\static\favicon.png"; DestDir: "{app}\static"; Flags: ignoreversion
Source: "app\data\config.default.json"; DestDir: "{app}\data"; Flags: ignoreversion uninsneveruninstall
Source: "app\data\ai_agent.default.json"; DestDir: "{app}\data"; Flags: ignoreversion uninsneveruninstall
Source: "VERSION"; DestDir: "{app}\data"; Flags: onlyifdoesntexist uninsneveruninstall

[Dirs]
Name: "{app}\data"; Flags: uninsneveruninstall

[Icons]
Name: "{autoprograms}\{#MyWealthName}"; Filename: "{app}\MyWealth.exe"; WorkingDir: "{app}"; Tasks: startmenushortcut
Name: "{autodesktop}\{#MyWealthName}"; Filename: "{app}\MyWealth.exe"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{userstartup}\{#MyWealthName}"; Filename: "{app}\MyWealth.exe"; WorkingDir: "{app}"; Tasks: autostart

[Run]
Filename: "{app}\Migrate.exe"; Description: "Initialize or migrate MyWealth data"; WorkingDir: "{app}"; Flags: waituntilterminated
Filename: "{app}\MyWealth.exe"; Description: "Launch {#MyWealthName} now"; WorkingDir: "{app}"; Flags: postinstall nowait skipifsilent
