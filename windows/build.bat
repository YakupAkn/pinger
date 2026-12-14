@echo off
rem Pinger - Windows: iki tek-dosya exe (Nuitka) + tek kurulum dosyasi (Inno Setup, varsa)
rem Kullanim: build.bat        -> dist\windows\pinger.exe + pinger-manager.exe + dist\pinger-setup.exe
rem           build.bat /exe   -> sadece exe'ler
setlocal
chcp 65001 >nul
cd /d "%~dp0..\src"

where py >nul 2>nul
if %errorlevel%==0 (
    set "PY=py -3"
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        echo [HATA] Python bulunamadi.
        goto :hata
    )
    set "PY=python"
)

for /f %%v in ('%PY% -c "import surum;print(surum.SURUM)"') do set "SURUM=%%v"
echo Surum: %SURUM%
echo [1/2] Paketler kontrol ediliyor...
%PY% -m pip install --upgrade nuitka ordered-set zstandard PySide6
if errorlevel 1 goto :hata

echo [2/2] pinger.exe derleniyor (birkac dakika surebilir)...
if exist "..\dist\windows" rmdir /s /q "..\dist\windows"
%PY% -m nuitka ^
    --onefile ^
    --enable-plugin=pyside6 ^
    --windows-console-mode=disable ^
    --assume-yes-for-downloads ^
    --noinclude-qt-translations ^
    --remove-output ^
    --output-dir=..\dist\windows ^
    --output-filename=pinger.exe ^
    --company-name=Pinger ^
    --product-name=Pinger ^
    --file-description="Pinger - ag gecikme ve kesinti izleyici" ^
    --file-version=%SURUM%.0 ^
    --product-version=%SURUM%.0 ^
    main.py
if errorlevel 1 goto :hata
echo  Tamam: dist\windows\pinger.exe

echo pinger-manager.exe derleniyor...
%PY% -m nuitka ^
    --onefile ^
    --enable-plugin=pyside6 ^
    --windows-console-mode=disable ^
    --assume-yes-for-downloads ^
    --noinclude-qt-translations ^
    --remove-output ^
    --output-dir=..\dist\windows ^
    --output-filename=pinger-manager.exe ^
    --company-name=Pinger ^
    --product-name=Pinger for Manager ^
    --file-description="Pinger for Manager - agdaki cihazlari izler" ^
    --file-version=%SURUM%.0 ^
    --product-version=%SURUM%.0 ^
    manager.py
if errorlevel 1 goto :hata
echo  Tamam: dist\windows\pinger-manager.exe

if /i "%~1"=="/exe" goto :bitti

set "ISCC="
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe") do (
    if exist %%P set "ISCC=%%~P"
)
if defined ISCC (
    echo [+] Kurulum dosyasi olusturuluyor...
    cd /d "%~dp0"
    "%ISCC%" /DAppSurum=%SURUM% setup.iss
    if errorlevel 1 goto :hata
    echo  Tamam: dist\pinger-setup.exe
) else (
    echo  Not: Inno Setup 6 kurulu degil, kurulum dosyasi atlandi. https://jrsoftware.org/isdl.php
)

:bitti
if /i not "%~1"=="/exe" pause
exit /b 0

:hata
echo.
echo [HATA] Islem basarisiz oldu.
pause
exit /b 1
