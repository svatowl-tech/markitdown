; Inno Setup script for MarkItDown GUI. Build after PyInstaller:
;   iscc /DMyAppVersion=0.1.0 packaging\windows\installer.iss   (run from packages\markitdown-gui)
#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif

[Setup]
AppId={{8E4C6B1A-5C1E-4C4E-9E0B-2E6D2B7A9F31}
AppName=MarkItDown GUI
AppVersion={#MyAppVersion}
AppPublisher=svatowl-tech
DefaultDirName={autopf}\MarkItDown GUI
DefaultGroupName=MarkItDown GUI
DisableProgramGroupPage=yes
OutputDir=..\..\dist-installer
OutputBaseFilename=MarkItDownGUI-Setup-{#MyAppVersion}-x64
SetupIconFile=..\icon.ico
UninstallDisplayIcon={app}\MarkItDownGUI.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\..\dist\MarkItDownGUI\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\MarkItDown GUI"; Filename: "{app}\MarkItDownGUI.exe"
Name: "{autodesktop}\MarkItDown GUI"; Filename: "{app}\MarkItDownGUI.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\MarkItDownGUI.exe"; Description: "{cm:LaunchProgram,MarkItDown GUI}"; Flags: nowait postinstall skipifsilent
