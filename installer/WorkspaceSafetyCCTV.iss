; Inno Setup 6 script. Compile after scripts/build_cctv_connector.ps1 has produced build\\cctv_connector\\WorkspaceSafetyCCTV.
#define AppName "Workspace Safety Auditor CCTV Connector"
#define AppVersion "1.0.0"
#define SourceDir "..\\build\\cctv_connector\\WorkspaceSafetyCCTV"

[Setup]
AppId={{7F3D7E6A-DAF2-4B61-91B7-5E7F0D8B9A11}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=SadiaQuantix
DefaultDirName={localappdata}\\Programs\\Workspace Safety Auditor CCTV Connector
DefaultGroupName=Workspace Safety Auditor CCTV Connector
OutputDir=..\\dist
OutputBaseFilename=WorkspaceSafetyCCTV-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\\WorkspaceSafetyCCTV.exe
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "{#SourceDir}\\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\\Workspace Safety Auditor CCTV Connector"; Filename: "{app}\\Start-CCTV-Connector.cmd"
Name: "{autodesktop}\\Workspace Safety Auditor CCTV Connector"; Filename: "{app}\\Start-CCTV-Connector.cmd"; Tasks: desktopicon
Name: "{group}\\Discover ONVIF cameras"; Filename: "{app}\\Discover-CCTV-Cameras.cmd"
Name: "{group}\\First-run instructions"; Filename: "{app}\\FIRST_RUN.txt"

[Run]
Filename: "{app}\\FIRST_RUN.txt"; Description: "Open first-run setup instructions"; Flags: postinstall shellexec skipifsilent unchecked

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  ExamplePath: string;
  SecretsPath: string;
begin
  if CurStep = ssPostInstall then
  begin
    ExamplePath := ExpandConstant('{app}\\.streamlit\\secrets.example.toml');
    SecretsPath := ExpandConstant('{app}\\.streamlit\\secrets.toml');
    if (not FileExists(SecretsPath)) and FileExists(ExamplePath) then
    begin
      if not FileCopy(ExamplePath, SecretsPath, False) then
        MsgBox('Could not create .streamlit\\secrets.toml. Copy secrets.example.toml manually.', mbError, MB_OK);
    end;
  end;
end;
