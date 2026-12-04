[Setup]
AppId=AIArcade
AppName=AI Arcade
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\AI Arcade
DefaultGroupName=AI Arcade
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
OutputDir=..\dist
OutputBaseFilename=AI-Arcade-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes

[Files]
Source: "..\dist\AIArcade\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\AI Arcade"; Filename: "{app}\AIArcade.exe"
Name: "{userdesktop}\AI Arcade"; Filename: "{app}\AIArcade.exe"

[Run]
Filename: "{app}\AIArcade.exe"; Description: "Open AI Arcade"; Flags: nowait postinstall skipifsilent
