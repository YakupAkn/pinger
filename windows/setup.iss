; Pinger kurulum betigi (Inno Setup 6)
; Once build.bat ile dist\windows\pinger.exe ve dist\windows\pinger-manager.exe uretilmeli.
; Kurulum tek dosyadir; iki programi da kurar ve hangisinin varsayilan olacagini sorar.
#define AppAdi "Pinger"
; Surum disaridan verilir: ISCC /DAppSurum=1.2.3 (build.bat ve build.yml bunu yapar)
#ifndef AppSurum
  #define AppSurum "1.0.0"
#endif
#define AppExe "pinger.exe"
#define ManagerExe "pinger-manager.exe"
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
Source: "..\dist\windows\{#ManagerExe}"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppAdi}"; Filename: "{app}\{#AppExe}"; Check: SurumNormal
Name: "{autoprograms}\Pinger for Manager"; Filename: "{app}\{#ManagerExe}"; Check: SurumManager
Name: "{autodesktop}\{#AppAdi}"; Filename: "{app}\{#AppExe}"; Tasks: masaustu; Check: SurumNormal
Name: "{autodesktop}\Pinger for Manager"; Filename: "{app}\{#ManagerExe}"; Tasks: masaustu; Check: SurumManager

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Pinger"; ValueData: """{app}\{#AppExe}"" --tray"; Tasks: baslangic; Flags: uninsdeletevalue; Check: SurumNormal
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Pinger for Manager"; ValueData: """{app}\{#ManagerExe}"" --tray"; Tasks: baslangic; Flags: uninsdeletevalue; Check: SurumManager

[Run]
Filename: "{app}\{#AppExe}"; Description: "Pinger'ı şimdi çalıştır"; Flags: nowait postinstall skipifsilent; Check: SurumNormal
Filename: "{app}\{#ManagerExe}"; Description: "Pinger for Manager'ı şimdi çalıştır"; Flags: nowait postinstall skipifsilent; Check: SurumManager
; Uygulama içi güncelleme sessiz kurulumla gelir (/GUNCELLEME=1): kurulumdan sonra tepside yeniden başlat
Filename: "{app}\{#AppExe}"; Parameters: "--tray"; Flags: nowait runasoriginaluser; Check: GuncellemeNormal
Filename: "{app}\{#ManagerExe}"; Parameters: "--tray"; Flags: nowait runasoriginaluser; Check: GuncellemeManager

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /F /IM {#AppExe}"; Flags: runhidden; RunOnceId: "PingerKapat"
Filename: "{cmd}"; Parameters: "/C taskkill /F /IM {#ManagerExe}"; Flags: runhidden; RunOnceId: "ManagerKapat"

[UninstallDelete]
; Kullanıcı verisi (pinger.db, ayarlar.json, aglar\, cihazlar.db) burada DEĞİL:
; %LOCALAPPDATA%\Pinger ve %LOCALAPPDATA%\PingerManager.
; Kaldırma/güncelleme verileri silmemeli.

[Code]
var
  Guncelleme: Boolean;
  SecimSayfasi: TInputOptionWizardPage;
  Secim: String;              { 'normal' veya 'manager' }

function SurumNormal: Boolean;
begin
  Result := Secim <> 'manager';
end;

function SurumManager: Boolean;
begin
  Result := Secim = 'manager';
end;

function GuncellemeNormal: Boolean;
begin
  Result := Guncelleme and SurumNormal;
end;

function GuncellemeManager: Boolean;
begin
  Result := Guncelleme and SurumManager;
end;

procedure SecimOku;
var
  Param: String;
begin
  Param := Lowercase(ExpandConstant('{param:SURUM|}'));
  if (Param = 'manager') or (Param = 'm') then
    Secim := 'manager'
  else if (Param = 'normal') or (Param = 'n') or (Param = 'pinger') then
    Secim := 'normal'
  else
    Secim := '';
end;

function InitializeSetup: Boolean;
begin
  Guncelleme := ExpandConstant('{param:GUNCELLEME|0}') = '1';
  SecimOku;
  Result := True;
end;

procedure InitializeWizard;
begin
  SecimSayfasi := CreateInputOptionPage(wpSelectTasks,
    'Sürüm seçimi', 'Hangi sürümü kullanacaksınız?',
    'İki program birlikte kurulur. Seçtiğiniz sürümün kısayolu ve otomatik ' +
    'başlatma ayarı oluşturulur; diğerini daha sonra başlat menüsünden açabilirsiniz.',
    True, False);
  SecimSayfasi.Add('Pinger — normal sürüm (ping, kesinti, puanlama, hız testi)');
  SecimSayfasi.Add('Pinger for Manager — ağdaki cihazları izler');
  if Secim = 'manager' then
    SecimSayfasi.SelectedValueIndex := 1
  else
    SecimSayfasi.SelectedValueIndex := 0;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := Guncelleme and (PageID = SecimSayfasi.ID);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  if (not Guncelleme) and (CurPageID = SecimSayfasi.ID) then
  begin
    if SecimSayfasi.SelectedValueIndex = 1 then
      Secim := 'manager'
    else
      Secim := 'normal';
    { Otomatik başlatma kaydı önceki sürümden kalmasın diye karşıt kaydı temizle }
    if Secim = 'manager' then
      RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Pinger')
    else
      RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Pinger for Manager');
  end;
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
