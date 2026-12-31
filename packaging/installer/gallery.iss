; Inno Setup 6 script for PySide6-Fluent-Kit Gallery (Windows x64)
; Build via: python packaging/build_gallery_installer.py

#ifndef MyAppName
  #define MyAppName "PySide6-Fluent-Kit Gallery"
#endif
#ifndef MyAppDisplayVersion
  #define MyAppDisplayVersion "2.1.1"
#endif
#ifndef MyAppNumericVersion
  #define MyAppNumericVersion "2.1.1.0"
#endif
#ifndef MyAppPublisher
  #define MyAppPublisher "PySide6-Fluent-Kit"
#endif
#ifndef MyAppURL
  #define MyAppURL "https://github.com/liberalchang/PySide6-Fluent-Kit"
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
  #define MyOutputBaseFilename "PySide6-Fluent-Kit-Gallery_Setup_2.1.1_x64"
#endif
#ifndef MyIconFile
  #define MyIconFile "..\..\examples\liber_gallery\assets\gallery_icon.ico"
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
DefaultDirName={autopf}\PySide6-Fluent-Kit Gallery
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
; Only remove empty directories; never recursively delete app/package folders
; that could contain user files in a custom install directory.
; Runtime bytecode (.pyc / __pycache__) is disabled in packaging/gallery_entry.py.
Type: dirifempty; Name: "{app}\app\download"
Type: dirifempty; Name: "{app}\app"
Type: dirifempty; Name: "{app}"
