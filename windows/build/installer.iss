; Inno Setup script for NerdDictation-Setup-<version>.exe, after PyInstaller has built dist\Nerd Dictation\:
;   iscc /DAppVersion=1.0 windows\build\installer.iss
; Installs for the current user only (no administrator rights needed).

#ifndef AppVersion
  #define AppVersion "0.0"
#endif

[Setup]
AppId={{6F1D2C4B-8E3A-4C7B-9A51-2B7D0E9C4F18}
AppName=Nerd Dictation
AppVersion={#AppVersion}
AppPublisher=YCLA Academy
AppPublisherURL=https://github.com/YCLAAcademy/nerd-dictation-tray
AppSupportURL=https://github.com/YCLAAcademy/nerd-dictation-tray/issues
DefaultDirName={localappdata}\Programs\Nerd Dictation
DefaultGroupName=Nerd Dictation
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\dist
OutputBaseFilename=NerdDictation-Setup-{#AppVersion}
SetupIconFile=nerd-dictation.ico
UninstallDisplayIcon={app}\Nerd Dictation.exe
LicenseFile=..\..\LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes

[Tasks]
Name: "startup"; Description: "Start Nerd Dictation when I log in"; Flags: unchecked
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "..\..\dist\Nerd Dictation\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; The same shortcut names the app's own "Start when I log in" setting uses.
Name: "{userprograms}\Nerd Dictation"; Filename: "{app}\Nerd Dictation.exe"; Comment: "Offline voice typing from the system tray"
Name: "{userstartup}\Nerd Dictation"; Filename: "{app}\Nerd Dictation.exe"; Tasks: startup
Name: "{userdesktop}\Nerd Dictation"; Filename: "{app}\Nerd Dictation.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Nerd Dictation.exe"; Description: "Start Nerd Dictation now"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Turned on later from Settings, so it isn't in [Icons].
Type: files; Name: "{userstartup}\Nerd Dictation.lnk"

[Code]
// Speech models are downloaded on first use to %LOCALAPPDATA%\nerd-dictation\models, often 0.5 to 1.6 GB:
// offer to delete them (keeping them makes a reinstall start without downloading).
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Models: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    Models := ExpandConstant('{localappdata}\nerd-dictation\models');
    if DirExists(Models) then
      // Suppressible: a silent uninstall keeps them (IDNO).
      if SuppressibleMsgBox('Also delete the downloaded speech models?' + #13#10 + Models + #13#10#13#10 +
                'Keep them if you will install Nerd Dictation again, so they aren''t downloaded again.',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
      begin
        DelTree(Models, True, True, True);
        RemoveDir(ExpandConstant('{localappdata}\nerd-dictation'));
      end;
  end;
end;
