; Makes First-Back-Setup.exe with Inno Setup. GitHub runs this for every new version, see .github/workflows/release.yml.
; ISCC.exe /DVersion=1.0 /DFrom=OUT_FOLDER_OF_BUILD_PY installer\first_back.iss
; Everything goes into the folder of the user, so nobody needs to be the administrator of the PC.

[Setup]
AppId={{FB53E1C7-32DE-4E01-9B87-F70D2DAFEB3B}
AppName=First Back
AppVersion={#Version}
AppPublisher=First Back
AppPublisherURL=https://github.com/Nejc602/First-Back
AppSupportURL=https://github.com/Nejc602/First-Back
DefaultDirName={localappdata}\Programs\First Back
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyMemo=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern dark hidebevels
WizardBackColor=#101d24
WizardImageFile=left.png
WizardSmallImageFile=small.png
WizardImageBackColor=#0b151b
SetupIconFile=..\first_back.ico
UninstallDisplayIcon={app}\app\first_back.ico
UninstallDisplayName=First Back
OutputDir={#From}
OutputBaseFilename=First-Back-Setup
Compression=lzma2/max
SolidCompression=yes
CloseApplications=force
RestartApplications=no

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "sl"; MessagesFile: "compiler:Languages\Slovenian.isl"

[CustomMessages]
en.CloseFirst=First Back is open. Close it, then click OK.
sl.CloseFirst=First Back je odprt. Zaprite ga in kliknite V redu.
en.DeleteGames=Do you also want to delete your games and settings of First Back?
sl.DeleteGames=Ali želite izbrisati tudi svoje igre in nastavitve v First Back?

[InstallDelete]
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\app\__pycache__"

[Files]
Source: "{#From}\python\*"; DestDir: "{app}\python"; Flags: ignoreversion recursesubdirs
Source: "{#From}\app\*"; DestDir: "{app}\app"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{autodesktop}\First Back"; Filename: "{app}\python\pythonw.exe"; Parameters: "-E -s ""{app}\app\first_back.py"""; WorkingDir: "{app}\app"; IconFilename: "{app}\app\first_back.ico"; AppUserModelID: "First.Back"
Name: "{autoprograms}\First Back"; Filename: "{app}\python\pythonw.exe"; Parameters: "-E -s ""{app}\app\first_back.py"""; WorkingDir: "{app}\app"; IconFilename: "{app}\app\first_back.ico"; AppUserModelID: "First.Back"

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: "-E -s ""{app}\app\first_back.py"""; WorkingDir: "{app}\app"; Description: "{cm:LaunchProgram,First Back}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\app\__pycache__"
Type: filesandordirs; Name: "{app}\app\pictures"
Type: filesandordirs; Name: "{app}\app\update"
Type: files; Name: "{app}\app\*.py"
Type: files; Name: "{app}\app\items_cache.json"

[Code]
function InitializeUninstall(): Boolean;
begin
  Result := True;
  while Result and CheckForMutexes('First.Back') do
    Result := SuppressibleMsgBox(CustomMessage('CloseFirst'), mbInformation, MB_OKCANCEL, IDCANCEL) = IDOK;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usPostUninstall) and DirExists(ExpandConstant('{app}\app')) then
    if SuppressibleMsgBox(CustomMessage('DeleteGames'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES then
      DelTree(ExpandConstant('{app}'), True, True, True);
end;
