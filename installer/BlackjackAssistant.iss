; Blackjack Assistant RADMIR RP - Inno Setup 6 installer.
;
; Build with build_installer.bat from the project root, or run:
;   ISCC.exe installer\BlackjackAssistant.iss
;
; The installer is built from the PyInstaller --onedir output in
; dist\BlackjackAssistantOnedir. The launcher is installed as
; BlackjackAssistant.exe so shortcuts and upgrades have a stable name.
;
; User data lives in %LOCALAPPDATA%\BlackjackAssistant and is deliberately not
; touched by [Files], [InstallDelete] or [UninstallDelete]. Upgrades and
; uninstalls therefore preserve settings.json, blackjack.db, logs and exports.

#define MyAppName "Blackjack Assistant RADMIR RP"
#define MyAppShortName "Blackjack Assistant"
#define MyAppVersion "1.0.1"
#define MyAppPublisher "Flu337"
#define MyAppURL "https://github.com/Flu337/blackJack"
#define MyAppExeName "BlackjackAssistant.exe"
#define MyAppId "{{6D3F7B1A-7E2C-4B9E-9F1D-3A5C8E2B4D61}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
VersionInfoVersion=1.0.1.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppName} installer
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
DefaultDirName={autopf}\{#MyAppShortName}
DefaultGroupName={#MyAppShortName}
DisableDirPage=no
DisableProgramGroupPage=yes
UsePreviousAppDir=yes
UsePreviousTasks=yes
UsePreviousGroup=yes
OutputDir=..\dist
OutputBaseFilename=BlackjackAssistant-Setup
SetupIconFile=..\assets\app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=commandline dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LanguageDetectionMethod=uilanguage
ShowLanguageDialog=yes
UsePreviousLanguage=yes
CloseApplications=yes
RestartApplications=no
AllowNoIcons=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Messages]
english.WelcomeLabel2=This will install [name/ver] on your computer.%n%nYour settings and game history in %%LOCALAPPDATA%%\BlackjackAssistant are preserved during upgrades and uninstalls.%n%nIt is recommended that you close all other applications before continuing.
russian.WelcomeLabel2=На ваш компьютер будет установлен [name/ver].%n%nНастройки и история игр в %%LOCALAPPDATA%%\BlackjackAssistant сохраняются при обновлении и удалении программы.%n%nПеред продолжением рекомендуется закрыть все другие приложения.

[CustomMessages]
english.DataPreserved=Settings and game history are stored separately and are not removed by this installer.
russian.DataPreserved=Настройки и история игр хранятся отдельно и не удаляются этим установщиком.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Files]
; Copy the entire PyInstaller one-folder bundle. The launcher is copied below
; with a stable installed name.
Source: "..\dist\BlackjackAssistantOnedir\*"; DestDir: "{app}"; Excludes: "BlackjackAssistantOnedir.exe"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\dist\BlackjackAssistantOnedir\BlackjackAssistantOnedir.exe"; DestDir: "{app}"; DestName: "{#MyAppExeName}"; Flags: ignoreversion

[InstallDelete]
; Remove stale PyInstaller modules on upgrade, but never touch LocalAppData.
Type: filesandordirs; Name: "{app}\_internal"
Type: files; Name: "{app}\BlackjackAssistantOnedir.exe"

[Icons]
Name: "{group}\{#MyAppShortName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{group}\{cm:UninstallProgram,{#MyAppShortName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppShortName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Intentionally empty. Settings and the SQLite database under
; %LOCALAPPDATA%\BlackjackAssistant must survive uninstall.
