; Inno Setup 6 script for PySide6-Fluent-Widgets-Liber Gallery (Windows x64)
; Build via: python packaging/build_gallery_installer.py

#ifndef MyAppName
  #define MyAppName "PySide6-Fluent-Widgets-Liber Gallery"
#endif
#ifndef MyAppDisplayVersion
  #define MyAppDisplayVersion "1.11.3.post3"
#endif
#ifndef MyAppNumericVersion
  #define MyAppNumericVersion "1.11.3.3"
#endif
#ifndef MyAppPublisher
  #define MyAppPublisher "PySide6-Fluent-Widgets-Liber"
#endif
#ifndef MyAppURL
  #define MyAppURL "https://github.com/liberalchang/PyQt-Fluent-Widgets/tree/PySide6"
#endif
#ifndef MyAppExeName
  #define MyAppExeName "LiberGallery.exe"
#endif
#ifndef MyDistDir
  #error "MyDistDir must be passed via /DMyDistDir=..."
#endif
#ifndef MyOutputDir
  #error "MyOutputDir must be passed via /DMyOutputDir=..."
#endif
#ifndef MyOutputBaseFilename
  #define MyOutputBaseFilename "PySide6-Fluent-Widgets-Liber-Gallery_Setup_1.11.3.post3_x64"
#endif
#ifndef MyIconFile
  #define MyIconFile "..\assets\gallery.ico"
#endif

[Setup]
AppId={{8E4B7C2D-5A91-4F3B-B6E0-2D9C41A8F735}
AppName={#MyAppName}
AppVersion={#MyAppDisplayVersion}
AppVerName={#MyAppName} {#MyAppDisplayVersion}
VersionInfoVersion={#MyAppNumericVersion}
VersionInfoProductVersion={#MyAppNumericVersion}
VersionInfoDescription={#MyAppName} Installer
VersionInfoCompany={#MyAppPublisher}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\PySide6-Fluent-Widgets-Liber Gallery
DefaultGroupName={#MyAppName}
UsePreviousAppDir=yes
UsePreviousGroup=yes
AllowNoIcons=yes
DisableProgramGroupPage=auto
OutputDir={#MyOutputDir}
OutputBaseFilename={#MyOutputBaseFilename}
SetupIconFile={#MyIconFile}
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} {#MyAppDisplayVersion}
Compression=lzma2/normal
SolidCompression=no
WizardStyle=modern
ShowLanguageDialog=auto
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
CloseApplications=yes
RestartApplications=no
ChangesAssociations=no

[Languages]
Name: "chinesesimplified"; MessagesFile: "ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#MyDistDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Remove runtime-generated __pycache__ / .pyc inside app-owned uncompiled package trees
Type: filesandordirs; Name: "{app}\examples"
Type: filesandordirs; Name: "{app}\qfluentwidgets"
Type: filesandordirs; Name: "{app}\qframelesswindow_liber"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: dirifempty; Name: "{app}\app\download"
Type: dirifempty; Name: "{app}\app"
Type: dirifempty; Name: "{app}"
