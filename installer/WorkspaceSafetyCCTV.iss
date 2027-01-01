; Inno Setup 6 script. Compile after scripts/build_cctv_connector.ps1 has produced build\cctv_connector\WorkspaceSafetyCCTV.
#define AppName "Workspace Safety Auditor CCTV Connector"
#define AppVersion "1.0.0"
#define SourceDir "..\build\cctv_connector\WorkspaceSafetyCCTV"

[Setup]
AppId={{7F3D7E6A-DAF2-4B61-91B7-5E7F0D8B9A11}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=SadiaQuantix
DefaultDirName={autopf}\Workspace Safety Auditor CCTV Connector
DefaultGroupName=Workspace Safety Auditor CCTV Connector
OutputDir=..\dist
OutputBaseFilename=WorkspaceSafetyCCTV-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
UninstallDisplayIcon={app}\WorkspaceSafetyCCTV.exe

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#SourceDir}\.streamlit\secrets.example.toml"; DestDir: "{app}\.streamlit"; Flags: ignoreversion

[Icons]
Name: "{group}\Workspace Safety Auditor CCTV Connector"; Filename: "{app}\Start-CCTV-Connector.cmd"
Name: "{autodesktop}\Workspace Safety Auditor CCTV Connector"; Filename: "{app}\Start-CCTV-Connector.cmd"; Tasks: desktopicon
Name: "{group}\Discover ONVIF cameras"; Filename: "{app}\Discover-CCTV-Cameras.cmd"
Name: "{group}\First-run instructions"; Filename: "{app}\FIRST_RUN.txt"

[Run]
Filename: "{cmd}"; Parameters: "/C if not exist ""{app}\.streamlit\secrets.toml"" copy ""{app}\.streamlit\secrets.example.toml"" ""{app}\.streamlit\secrets.toml"""; Flags: runhidden
Filename: "{app}\FIRST_RUN.txt"; Description: "Open first-run setup instructions"; Flags: postinstall shellexec skipifsilent unchecked
