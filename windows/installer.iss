; Inno Setup 6 script для сборки установщика Пульт TL-X1 (Windows 10/11)
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
AppId={{7B2E9A44-4E53-4B8F-9C22-4D9E610C7A11}
AppName=Пульт TL-X1
AppVersion={#AppVersion}
AppVerName=Пульт TL-X1 {#AppVersion}
AppPublisher=TL-X1 Ring Remote Contributors
DefaultDirName={autopf}\TL-X1-RingRemote
DefaultGroupName=Пульт TL-X1
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
CloseApplications=force
RestartApplications=no
OutputDir=dist
OutputBaseFilename=TL-X1-RingRemote-Setup-Windows
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Ярлыки:"; Flags: unchecked
Name: "autostart"; Description: "Запускать вместе с Windows (в системном трее)"; GroupDescription: "Автозапуск:"; Flags: unchecked

[Files]
Source: "dist\TL-X1-RingRemote-Windows.exe"; DestDir: "{app}"; DestName: "TL-X1-RingRemote.exe"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Пульт TL-X1"; Filename: "{app}\TL-X1-RingRemote.exe"
Name: "{group}\Запуск в трее (Пульт TL-X1)"; Filename: "{app}\TL-X1-RingRemote.exe"; Parameters: "--tray"
Name: "{group}\Удалить Пульт TL-X1"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Пульт TL-X1"; Filename: "{app}\TL-X1-RingRemote.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "TL-X1-RingRemote"; ValueData: """{app}\TL-X1-RingRemote.exe"" --tray"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\TL-X1-RingRemote.exe"; Description: "Запустить Пульт TL-X1 сейчас"; Flags: nowait postinstall skipifsilent
