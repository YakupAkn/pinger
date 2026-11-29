@echo off
rem Pinger - Windows portable paket: dist\pinger-portable-windows.zip
rem Icinde pinger.exe + portable.txt var; veriler exe'nin yanindaki "pinger-veri" klasorunde tutulur.
setlocal
chcp 65001 >nul
cd /d "%~dp0.."
if not exist "dist\windows\pinger.exe" (
    call "%~dp0..\windows\build.bat" /exe
    if errorlevel 1 exit /b 1
)
cd /d "%~dp0.."
if exist "dist\portable-windows" rmdir /s /q "dist\portable-windows"
mkdir "dist\portable-windows\Pinger"
copy /y "dist\windows\pinger.exe" "dist\portable-windows\Pinger\" >nul
echo Portable mod: veriler bu klasorde tutulur.> "dist\portable-windows\Pinger\portable.txt"
if exist "dist\pinger-portable-windows.zip" del "dist\pinger-portable-windows.zip"
powershell -NoProfile -Command "Compress-Archive -Path 'dist\portable-windows\Pinger' -DestinationPath 'dist\pinger-portable-windows.zip'"
echo Tamam: dist\pinger-portable-windows.zip
pause
