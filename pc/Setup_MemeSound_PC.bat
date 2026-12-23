@echo off
setlocal enabledelayedexpansion
title MemeSound PC 1-Click Installer (540 Sound Memes)

echo ============================================================
echo   MemeSound PC Soundboard - 1-Click Setup (540 Sound Memes)
echo ============================================================
echo.
echo NOTE: WhatsApp Desktop stores stickers in an encrypted app
echo package (no local drop-folder exists). This tool installs all
echo 540 meme clips WITH sound into Pictures\MemeSoundStickers and
echo opens an offline interactive Soundboard ready to drag into
echo WhatsApp Desktop / WhatsApp Web!
echo.

set "DEST=%USERPROFILE%\Pictures\MemeSoundStickers"
set "ZIPFILE=%TEMP%\MemeSound_PC_All540.zip"
set "URL=https://github.com/1BEASTFANG/whatsapp-meme-sound-stickers/releases/download/v1.0.0/MemeSound_PC_All540.zip"

if exist "%DEST%\MemeSound_Soundboard.html" (
    echo [OK] MemeSoundStickers already installed at:
    echo      %DEST%
    goto launch
)

echo [1/3] Downloading MemeSound_PC_All540.zip from GitHub...
curl.exe -L --progress-bar -o "%ZIPFILE%" "%URL%"
if errorlevel 1 (
    echo [ERROR] Download failed! Check your internet connection.
    pause
    exit /b 1
)

echo [2/3] Extracting 540 sound meme clips to %DEST% ...
powershell -NoProfile -Command "Expand-Archive -Path '%ZIPFILE%' -DestinationPath '%USERPROFILE%\Pictures' -Force"
if errorlevel 1 (
    echo [ERROR] Extraction failed!
    pause
    exit /b 1
)
del /f /q "%ZIPFILE%" >nul 2>&1

echo [3/3] Creating Desktop shortcut...
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\MemeSound PC Soundboard.lnk'); $s.TargetPath = '%DEST%\Open_MemeSound_PC.bat'; $s.WorkingDirectory = '%DEST%'; $s.Description = '540 WhatsApp Meme Sound Clips (Offline Soundboard)'; $s.Save()" >nul 2>&1

:launch
echo.
echo [DONE] Opening MemeSound PC Soundboard and clips folder...
start "" "%DEST%\MemeSound_Soundboard.html"
start "" "%DEST%\clips"
echo.
echo Drag any MP4 straight into a WhatsApp Desktop/Web chat to send with sound!
timeout /t 4 >nul
exit /b 0
