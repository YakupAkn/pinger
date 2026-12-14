@echo off
rem Pinger / Pinger for Manager - Windows portable paketler
rem Normal:  dist\pinger-portable-windows.zip         (Pinger\pinger.exe)
rem Manager: dist\pinger-manager-windows.zip          (PingerManager\pinger-manager.exe)
setlocal
chcp 65001 >nul
cd /d "%~dp0.."
if not exist "dist\windows\pinger.exe" (
    call "%~dp0..\windows\build.bat" /exe
    if errorlevel 1 exit /b 1
)
if exist "dist\portable" rmdir /s /q "dist\portable"
if exist "dist\portable-manager" rmdir /s /q "dist\portable-manager"
mkdir "dist\portable\Pinger"
mkdir "dist\portable-manager\PingerManager"
copy /y "dist\windows\pinger.exe" "dist\portable\Pinger\" >nul
copy /y "dist\windows\pinger-manager.exe" "dist\portable-manager\PingerManager\" >nul
echo Portable mod: veriler bu klasorde tutulur.> "dist\portable\Pinger\portable.txt"
echo Portable mod: veriler bu klasorde tutulur.> "dist\portable-manager\PingerManager\portable.txt"
if exist "dist\pinger-portable-windows.zip" del "dist\pinger-portable-windows.zip"
if exist "dist\pinger-manager-windows.zip" del "dist\pinger-manager-windows.zip"
powershell -NoProfile -Command "Compress-Archive -Path 'dist\portable\Pinger' -DestinationPath 'dist\pinger-portable-windows.zip'"
powershell -NoProfile -Command "Compress-Archive -Path 'dist\portable-manager\PingerManager' -DestinationPath 'dist\pinger-manager-windows.zip'"
echo Tamam: dist\pinger-portable-windows.zip
echo Tamam: dist\pinger-manager-windows.zip
pause
