#define AppName "MTA Bus RPC"
#define AppVersion "0.1.0"
#define AppPublisher "MTA Bus Time Info"
#define AppExeName "MtaBusRpc.exe"

[Setup]
AppId={{D2B1B4B4-AD20-4F9A-8B1A-5A1A0A0A44C1}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\MtaBusRpc
DefaultGroupName={#AppName}
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=MtaBusRpc-Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName={#AppName}
CloseApplications=yes

[Files]
Source: "..\dist\MtaBusRpc.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\MTA Bus RPC"; Filename: "{app}\{#AppExeName}"
Name: "{autodesktop}\MTA Bus RPC"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Run]
Filename: "{app}\{#AppExeName}"; Description: "Launch MTA Bus RPC"; Flags: postinstall nowait skipifsilent
