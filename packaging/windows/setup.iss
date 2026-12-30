; The installer for Windows, for Inno Setup 6. scripts/build-setup.ps1 gives it the version, the publisher and where the files are.
; It is for one user and asks for no administrator. It changes nothing about which program opens mail: it tells Windows that this one can, and the
; owner chooses in the settings of Windows. See docs/adr/0035-installing.md.

#define Title "Blood Mail"
; These two are in program/program.blood too, and packaging is compared with it by scripts/build-setup.ps1.
#define Identity "io.github.mahope.blood-mail"
#define Kind "BloodMail"

[Setup]
AppId={{6F0B6E0E-6E0F-4E53-9F7C-2D8B0D3B7A41}
AppName={#Title}
AppVersion={#Version}
AppVerName={#Title} {#Version}
AppPublisher={#Publisher}
VersionInfoVersion={#Version}
DefaultDirName={autopf}\{#Title}
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DisableDirPage=auto
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
WizardStyle=modern
SetupIconFile={#Icon}
UninstallDisplayIcon={app}\mail-app.exe
UninstallDisplayName={#Title}
OutputDir={#OutDir}
OutputBaseFilename={#OutName}
Compression=lzma2
SolidCompression=yes
ChangesAssociations=yes
; A program that is ended from outside can have a message that is not sent yet. So the owner is asked to quit it: see below.
CloseApplications=no
RestartApplications=no

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "da"; MessagesFile: "compiler:Languages\Danish.isl"

[CustomMessages]
en.Running={#Title} is running. Quit it first, also beside the clock (right-click the icon and choose Quit), so that nothing you just wrote or sent is lost.
da.Running={#Title} er i gang. Afslut det først, også ved uret (højreklik på ikonet og vælg Quit), så intet, du lige har skrevet eller sendt, går tabt.
en.Desktop=Put a shortcut on the desktop
da.Desktop=Læg en genvej på skrivebordet
en.Start=Start {#Title}
da.Start=Start {#Title}
en.Kept=Your mail is still on this device, in%n%n%1%n%nand the key for the passwords is in%n%n%2%n%nRemove both folders yourself if you do not want them any more. What is only here, such as drafts, is gone then.
da.Kept=Din mail ligger stadig på denne enhed, i%n%n%1%n%nog nøglen til adgangskoderne ligger i%n%n%2%n%nSlet selv begge mapper, hvis du ikke vil have dem mere. Det, der kun er her, fx kladder, er så væk.
en.Links=Link to write to somebody
da.Links=Link til at skrive til nogen
en.Message=Link to a message
da.Message=Link til en besked
en.Saved=Saved message
da.Saved=Gemt mail

[Tasks]
Name: "desktop"; Description: "{cm:Desktop}"; Flags: unchecked

[Files]
Source: "{#From}\mail.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#From}\mail-app.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#From}\LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#From}\LICENSE-libsodium.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#From}\LICENSE-engine.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#From}\fonts\*"; DestDir: "{app}\fonts"; Flags: ignoreversion

[UninstallDelete]
; What the program has put beside itself: newer versions of itself.
Type: filesandordirs; Name: "{app}\versions"

[Icons]
; Messages with buttons need a shortcut with this name. See tray/toast_win.c.
Name: "{autoprograms}\{#Title}"; Filename: "{app}\mail-app.exe"; WorkingDir: "{app}"; AppUserModelID: "{#Identity}"
Name: "{autodesktop}\{#Title}"; Filename: "{app}\mail-app.exe"; WorkingDir: "{app}"; AppUserModelID: "{#Identity}"; Tasks: desktop

[Registry]
; The kinds of thing that it opens.
Root: HKCU; Subkey: "Software\Classes\{#Kind}.mailto"; ValueType: string; ValueData: "{cm:Links}"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\{#Kind}.mailto"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKCU; Subkey: "Software\Classes\{#Kind}.mailto\DefaultIcon"; ValueType: string; ValueData: "{app}\mail-app.exe,0"
Root: HKCU; Subkey: "Software\Classes\{#Kind}.mailto\shell\open\command"; ValueType: string; ValueData: """{app}\mail-app.exe"" ""%1"""
Root: HKCU; Subkey: "Software\Classes\{#Kind}.mid"; ValueType: string; ValueData: "{cm:Message}"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\{#Kind}.mid"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKCU; Subkey: "Software\Classes\{#Kind}.mid\DefaultIcon"; ValueType: string; ValueData: "{app}\mail-app.exe,0"
Root: HKCU; Subkey: "Software\Classes\{#Kind}.mid\shell\open\command"; ValueType: string; ValueData: """{app}\mail-app.exe"" ""%1"""
Root: HKCU; Subkey: "Software\Classes\{#Kind}.eml"; ValueType: string; ValueData: "{cm:Saved}"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\{#Kind}.eml\DefaultIcon"; ValueType: string; ValueData: "{app}\mail-app.exe,0"
Root: HKCU; Subkey: "Software\Classes\{#Kind}.eml\shell\open\command"; ValueType: string; ValueData: """{app}\mail-app.exe"" ""%1"""
Root: HKCU; Subkey: "Software\Classes\.eml\OpenWithProgids"; ValueType: string; ValueName: "{#Kind}.eml"; ValueData: ""; Flags: uninsdeletevalue
; That it is a program for mail, so that Windows offers it.
Root: HKCU; Subkey: "Software\Clients\Mail\{#Title}"; ValueType: string; ValueData: "{#Title}"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Clients\Mail\{#Title}\DefaultIcon"; ValueType: string; ValueData: "{app}\mail-app.exe,0"
Root: HKCU; Subkey: "Software\Clients\Mail\{#Title}\shell\open\command"; ValueType: string; ValueData: """{app}\mail-app.exe"""
Root: HKCU; Subkey: "Software\Clients\Mail\{#Title}\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "{#Title}"
Root: HKCU; Subkey: "Software\Clients\Mail\{#Title}\Capabilities"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "A mail client"
Root: HKCU; Subkey: "Software\Clients\Mail\{#Title}\Capabilities"; ValueType: string; ValueName: "ApplicationIcon"; ValueData: "{app}\mail-app.exe,0"
Root: HKCU; Subkey: "Software\Clients\Mail\{#Title}\Capabilities\URLAssociations"; ValueType: string; ValueName: "mailto"; ValueData: "{#Kind}.mailto"
Root: HKCU; Subkey: "Software\Clients\Mail\{#Title}\Capabilities\URLAssociations"; ValueType: string; ValueName: "mid"; ValueData: "{#Kind}.mid"
Root: HKCU; Subkey: "Software\Clients\Mail\{#Title}\Capabilities\FileAssociations"; ValueType: string; ValueName: ".eml"; ValueData: "{#Kind}.eml"
; The program looks for this one to know that it was installed. See tray/known_win.c.
Root: HKCU; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "{#Title}"; ValueData: "Software\Clients\Mail\{#Title}\Capabilities"; Flags: uninsdeletevalue
; The owner can have had it start with Windows, in the program. That goes with it.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "{#Title}"; Flags: dontcreatekey uninsdeletevalue
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"; ValueType: none; ValueName: "{#Title}"; Flags: dontcreatekey uninsdeletevalue

[Run]
Filename: "{app}\mail-app.exe"; Description: "{cm:Start}"; Flags: nowait postinstall skipifsilent

[Code]
{ Windows lets nobody write to a program that runs. }
function IsUsed(const Name: String): Boolean;
var
  F: TFileStream;
begin
  Result := False;
  if not FileExists(Name) then exit;
  try
    F := TFileStream.Create(Name, fmOpenReadWrite);
    F.Free;
  except
    Result := True;
  end;
end;

{ The one that was installed, and the versions that it has put beside itself. }
function IsRunning(const Folder: String): Boolean;
var
  R: TFindRec;
begin
  Result := IsUsed(Folder + '\mail-app.exe') or IsUsed(Folder + '\mail.exe');
  if Result or not FindFirst(Folder + '\versions\*', R) then exit;
  try
    repeat
      if (R.Attributes and FILE_ATTRIBUTE_DIRECTORY <> 0) and (R.Name <> '.') and (R.Name <> '..') then
        Result := Result or IsUsed(Folder + '\versions\' + R.Name + '\mail-app.exe') or IsUsed(Folder + '\versions\' + R.Name + '\mail.exe');
    until not FindNext(R);
  finally
    FindClose(R);
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if IsRunning(ExpandConstant('{app}')) then Result := CustomMessage('Running');
end;

function InitializeUninstall(): Boolean;
begin
  Result := True;
  while Result and IsRunning(ExpandConstant('{app}')) do
    if UninstallSilent() then Result := False
    else Result := MsgBox(CustomMessage('Running'), mbError, MB_RETRYCANCEL) = IDRETRY;
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  Mail, Key: String;
begin
  if (Step <> usPostUninstall) or UninstallSilent() then exit;
  Mail := ExpandConstant('{localappdata}\mail');
  Key := ExpandConstant('{userappdata}\mail');
  if DirExists(Mail) then MsgBox(FmtMessage(CustomMessage('Kept'), [Mail, Key]), mbInformation, MB_OK);
end;
