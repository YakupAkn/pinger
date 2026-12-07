; Pinger kurulum betigi (Inno Setup 6) - once build.bat ile dist\windows\pinger.exe uretilmeli
#define AppAdi "Pinger"
; Surum disaridan verilir: ISCC /DAppSurum=1.2.3 (build.bat ve build.yml bunu yapar)
#ifndef AppSurum
  #define AppSurum "1.0.0"
#endif
#define AppExe "pinger.exe"

[Setup]
AppId={{B7E1C2A4-5D3F-4F0B-9A55-6F2D1C7E9A10}
AppName={#AppAdi}
AppVersion={#AppSurum}
AppPublisher=Pinger
DefaultDirName={autopf}\{#AppAdi}
DefaultGroupName={#AppAdi}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=pinger-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#AppExe}
CloseApplications=yes
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "masaustu"; Description: "Masaüstüne kısayol oluştur"; Flags: unchecked
Name: "baslangic"; Description: "Windows başlangıcında otomatik çalıştır"

[Files]
Source: "..\dist\windows\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppAdi}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppAdi}"; Filename: "{app}\{#AppExe}"; Tasks: masaustu

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Pinger"; ValueData: """{app}\{#AppExe}"" --tray"; Tasks: baslangic; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#AppExe}"; Description: "Pinger'ı şimdi çalıştır"; Flags: nowait postinstall skipifsilent
; Uygulama içi güncelleme sessiz kurulumla gelir (/GUNCELLEME=1): kurulumdan sonra tepside yeniden başlat
Filename: "{app}\{#AppExe}"; Parameters: "--tray"; Flags: nowait runasoriginaluser; Check: GuncellemeMi

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /F /IM {#AppExe}"; Flags: runhidden; RunOnceId: "PingerKapat"

[UninstallDelete]
; Kullanıcı verisi (pinger.db, ayarlar.json, aglar\) burada DEĞİL:
; %LOCALAPPDATA%\Pinger. Kaldırma/güncelleme verileri silmemeli.

[Code]
function GuncellemeMi: Boolean;
begin
  Result := ExpandConstant('{param:GUNCELLEME|0}') = '1';
end;
