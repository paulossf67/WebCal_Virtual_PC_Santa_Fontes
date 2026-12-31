; WebCal_Virtual_PC_Santa_Fontes.iss - Instalador do WebCal_Virtual_PC_Santa_Fontes 2026.12.31.17.24
; Inno Setup 6.
; Conferido na ajuda oficial do Inno Setup 6 (jrsoftware.org/ishelp/)
; e na pagina "[Setup] section" da documentacao do Inno Setup.
; Secoes e flags conferidas: [Setup] AppId, AppName, AppVersion,
; DefaultDirName ({autopf}), DefaultGroupName, OutputDir,
; OutputBaseFilename, Compression (lzma), SolidCompression,
; ArchitecturesAllowed (x64compatible),
; ArchitecturesInstallIn64BitMode (x64compatible),
; PrivilegesRequired, DisableProgramGroupPage, UninstallDisplayIcon;
; [Languages] BrazilianPortuguese; [Tasks] Flags: unchecked;
; [Files] Flags: ignoreversion recursesubdirs createallsubdirs;
; [Icons] Tasks: desktopicon; [Run] Flags: nowait postinstall skipifsilent.
; Gere o exe primeiro com o gerar_exe.bat. Depois compile este .iss
; no Inno Setup 6. O instalador sai na pasta instalador\.

[Setup]
AppId={{664AC62A-56DD-438E-AB04-60AABB7EFF49}
AppName=WebCal_Virtual_PC_Santa_Fontes
AppVersion=2026.12.31.17.24
AppPublisher=Paulo Sergio dos Santos Fontes
DefaultDirName={autopf}\WebCal_Virtual_PC_Santa_Fontes
DefaultGroupName=WebCal_Virtual_PC_Santa_Fontes
DisableProgramGroupPage=yes
OutputDir=instalador
OutputBaseFilename=WebCal_Virtual_PC_Santa_Fontes-2026.12.31.17.24-setup
Compression=lzma
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
UninstallDisplayIcon={app}\WebCal_Virtual_PC_Santa_Fontes.exe

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "dist\WebCal_Virtual_PC_Santa_Fontes\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\WebCal_Virtual_PC_Santa_Fontes"; Filename: "{app}\WebCal_Virtual_PC_Santa_Fontes.exe"
Name: "{commondesktop}\WebCal_Virtual_PC_Santa_Fontes"; Filename: "{app}\WebCal_Virtual_PC_Santa_Fontes.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\WebCal_Virtual_PC_Santa_Fontes.exe"; Description: "{cm:LaunchProgram,WebCal_Virtual_PC_Santa_Fontes}"; Flags: nowait postinstall skipifsilent
