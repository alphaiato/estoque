
; Inno Setup script for InventoryApp
[Setup]
AppName=InventoryApp
AppVersion=1.0
DefaultDirName={pf}\InventoryApp
DefaultGroupName=InventoryApp
OutputBaseFilename=InventoryApp-Setup
Compression=lzma
SolidCompression=yes
DisableDirPage=yes
DisableProgramGroupPage=no
LicenseFile=License.txt
; Icon path is provided by build script as /DIcon="fullpath"
SetupIconFile={#Icon}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
; MyAppExe is passed from build script
Source: "{#MyAppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Icon}"; DestDir: "{app}"; Flags: ignoreversion
Source: "License.txt"; DestDir: "{app}"; Flags: isreadme

[Icons]
Name: "{group}\InventoryApp"; Filename: "{app}\InventoryApp.exe"
Name: "{userdesktop}\InventoryApp"; Filename: "{app}\InventoryApp.exe"; Tasks: desktopicon

[Tasks]
Name: desktopicon; Description: "Create a &desktop icon"; GroupDescription: "Additional icons:";

