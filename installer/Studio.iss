[Setup]
AppId=WebMisja.TranscriptionStudio
AppName=WebMisja Transcription Studio
AppVersion=1.0.0-rc1
VersionInfoVersion=1.0.0.0
AppPublisher=WebMisja.pl
AppPublisherURL=https://webmisja.pl
DefaultDirName={localappdata}\Programs\WebMisja\TranscriptionStudio
DefaultGroupName=WebMisja Transcription Studio
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.22000
OutputDir=..\installer-output
OutputBaseFilename=WebMisja-Transcription-Studio-1.0.0-rc1-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\WebMisja-Transcription-Studio.exe
[Languages]
Name: "polish"; MessagesFile: "compiler:Languages\Polish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"
[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
[Files]
Source: "..\dist\WebMisja-Transcription-Studio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\STAGE16.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\Install-Speakers.cmd"; DestDir: "{app}\speakers"; Flags: ignoreversion
Source: "..\requirements-speakers.txt"; DestDir: "{app}\speakers"; Flags: ignoreversion
Source: "..\*.py"; DestDir: "{app}\speakers"; Flags: ignoreversion
[Icons]
Name: "{group}\WebMisja Transcription Studio"; Filename: "{app}\WebMisja-Transcription-Studio.exe"
Name: "{autodesktop}\WebMisja Transcription Studio"; Filename: "{app}\WebMisja-Transcription-Studio.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\WebMisja-Transcription-Studio.exe"; Description: "WebMisja Transcription Studio"; Flags: nowait postinstall skipifsilent
