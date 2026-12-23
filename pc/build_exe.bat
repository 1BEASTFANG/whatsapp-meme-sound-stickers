@echo off
set "CSC=C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" (
    echo [ERROR] Built-in .NET Framework 4.x csc.exe not found!
    exit /b 1
)
"%CSC%" /nologo /target:winexe /optimize+ /out:"%~dp0MemeSoundPopup.exe" ^
    /r:System.dll /r:System.Core.dll /r:System.Drawing.dll /r:System.Windows.Forms.dll ^
    /r:System.Web.Extensions.dll /r:System.IO.Compression.FileSystem.dll ^
    "%~dp0MemeSoundPopup.cs"
if errorlevel 1 exit /b 1
echo [OK] Built %~dp0MemeSoundPopup.exe
