; Pinger kurulum betigi (Inno Setup 6) - once build.bat ile dist\windows\pinger.exe uretilmeli
#define AppAdi "Pinger"
; Surum disaridan verilir: ISCC /DAppSurum=1.2.3 (build.bat ve build.yml bunu yapar)
#ifndef AppSurum
  #define AppSurum "1.0.0"
#endif
#define AppExe "pinger.exe"
#define AppURL "https://github.com/YakupAkn/pinger"

[Setup]
AppId={{B7E1C2A4-5D3F-4F0B-9A55-6F2D1C7E9A10}
AppName={#AppAdi}
AppVersion={#AppSurum}
AppVerName={#AppAdi} {#AppSurum}
AppPublisher=Pinger
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}/releases/latest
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
WizardResizable=no
DisableWelcomePage=no
WizardImageFile=wizard.bmp
WizardSmallImageFile=wizard_small.bmp
SetupIconFile=pinger.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppAdi}
CloseApplications=yes
RestartApplications=no
SetupLogging=yes
UsePreviousAppDir=yes
ArchitecturesInstallIn64BitMode=x64compatible
VersionInfoCompany=Pinger
VersionInfoDescription={#AppAdi} kurulumu
VersionInfoProductName={#AppAdi}
VersionInfoProductVersion={#AppSurum}
VersionInfoVersion={#AppSurum}.0

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "baslangic"; Description: "Windows başlangıcında otomatik çalıştır"; GroupDescription: "Seçenekler:"
Name: "masaustu"; Description: "Masaüstüne kısayol oluştur"; GroupDescription: "Seçenekler:"; Flags: unchecked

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
var
  Guncelleme: Boolean;

function GuncellemeMi: Boolean;
begin
  Result := Guncelleme;
end;

function InitializeSetup: Boolean;
begin
  Guncelleme := ExpandConstant('{param:GUNCELLEME|0}') = '1';
  Result := True;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpFinished then
  begin
    if Guncelleme then
    begin
      WizardForm.FinishedHeadingLabel.Caption := 'Güncelleme tamamlandı';
      WizardForm.FinishedLabel.Caption :=
        'Pinger güncellendi. Uygulama şimdi tepside yeniden açılıyor.';
    end
    else
    begin
      WizardForm.FinishedHeadingLabel.Caption := 'Pinger kuruldu';
      WizardForm.FinishedLabel.Caption :=
        'Pinger artık kullanıma hazır. Ayarlar ve geçmiş verileriniz korundu.';
    end;
  end;
end;
