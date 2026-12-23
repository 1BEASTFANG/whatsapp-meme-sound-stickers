# MemeSound QuickSend - Localhost-only helper for 1-click MP4 copy & paste into WhatsApp Desktop / Web.
# Zero external dependencies (uses built-in Windows PowerShell 5.1 STA).
param(
    [int]$Port = 47890,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Windows.Forms

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ClipsRoot = [System.IO.Path]::GetFullPath((Join-Path $RootDir "clips"))
$ClipsPrefix = $ClipsRoot.TrimEnd('\') + '\'
$HtmlPath = Join-Path $RootDir "MemeSound_Soundboard.html"
$CfgPath = Join-Path $RootDir "quicksend_cfg.js"

# Generate random per-session token to prevent untrusted websites from touching clipboard
$TokenBytes = New-Object byte[] 16
[System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($TokenBytes)
$Token = -join ($TokenBytes | ForEach-Object { $_.ToString("x2") })
$CfgContent = "window.MEMESOUND_QS = { url: 'http://127.0.0.1:$Port', token: '$Token' };`r`n"
[System.IO.File]::WriteAllText($CfgPath, $CfgContent, [System.Text.UTF8Encoding]::new($false))

# Win32 helper to reliably bring WhatsApp Desktop (or browser WhatsApp Web) to foreground
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class WinFocus {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
    [DllImport("user32.dll")] public static extern bool IsIconic(IntPtr hWnd);
}
"@

function Resolve-SafeClip([string]$RelPath) {
    if ([string]::IsNullOrWhiteSpace($RelPath)) { return $null }
    $clean = $RelPath.Replace('/', '\').TrimStart('\')
    if ($clean.StartsWith("clips\", [System.StringComparison]::OrdinalIgnoreCase)) {
        $clean = $clean.Substring(6)
    }
    $full = [System.IO.Path]::GetFullPath((Join-Path $ClipsRoot $clean))
    if (-not $full.StartsWith($ClipsPrefix, [System.StringComparison]::OrdinalIgnoreCase)) { return $null }
    if (-not $full.EndsWith(".mp4", [System.StringComparison]::OrdinalIgnoreCase)) { return $null }
    if (-not (Test-Path -LiteralPath $full -PathType Leaf)) { return $null }
    return $full
}

function Copy-FileToClipboard([string]$FullPath) {
    $col = New-Object System.Collections.Specialized.StringCollection
    [void]$col.Add($FullPath)
    [System.Windows.Forms.Clipboard]::SetFileDropList($col)
}

function Focus-WhatsAppAndPaste {
    $targetProc = $null
    # 1. Prefer native WhatsApp Desktop window
    $procs = Get-Process | Where-Object { $_.MainWindowHandle -ne [IntPtr]::Zero -and $_.MainWindowTitle -match "WhatsApp" }
    if ($procs) {
        $targetProc = $procs | Select-Object -First 1
    }
    if (-not $targetProc) {
        return $false
    }
    $hwnd = $targetProc.MainWindowHandle
    if ([WinFocus]::IsIconic($hwnd)) {
        [void][WinFocus]::ShowWindow($hwnd, 9) # SW_RESTORE
    }
    [void][WinFocus]::SetForegroundWindow($hwnd)
    Start-Sleep -Milliseconds 350
    [System.Windows.Forms.SendKeys]::SendWait("^v")
    return $true
}

$Listener = New-Object System.Net.HttpListener
$Prefix = "http://127.0.0.1:$Port/"
$Listener.Prefixes.Add($Prefix)
try {
    $Listener.Start()
} catch {
    # Already running -> just open Soundboard and exit cleanly
    if (-not $NoBrowser) {
        Start-Process $HtmlPath
    }
    exit 0
}

Write-Host "============================================================" -ForegroundColor Green
Write-Host "  MemeSound QuickSend Active on http://127.0.0.1:$Port" -ForegroundColor Green
Write-Host "  Keep this window open while using 1-Click Send to WhatsApp." -ForegroundColor Gray
Write-Host "  Close this window (or Ctrl+C) anytime to stop." -ForegroundColor Gray
Write-Host "============================================================" -ForegroundColor Green

if (-not $NoBrowser) {
    Start-Process $HtmlPath
}

function Send-Json($Resp, [int]$Status, $Obj) {
    $Resp.StatusCode = $Status
    $Resp.ContentType = "application/json; charset=utf-8"
    $Resp.Headers.Add("Access-Control-Allow-Origin", "*")
    $Resp.Headers.Add("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
    $Resp.Headers.Add("Access-Control-Allow-Headers", "Content-Type, X-MemeSound-Token")
    $Resp.Headers.Add("Access-Control-Allow-Private-Network", "true")
    $bytes = [System.Text.Encoding]::UTF8.GetBytes(($Obj | ConvertTo-Json -Compress))
    $Resp.ContentLength64 = $bytes.Length
    $Resp.OutputStream.Write($bytes, 0, $bytes.Length)
    $Resp.Close()
}

try {
    while ($Listener.IsListening) {
        $Ctx = $Listener.GetContext()
        $Req = $Ctx.Request
        $Resp = $Ctx.Response
        try {
            if ($Req.HttpMethod -eq "OPTIONS") {
                $Resp.StatusCode = 204
                $Resp.Headers.Add("Access-Control-Allow-Origin", "*")
                $Resp.Headers.Add("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                $Resp.Headers.Add("Access-Control-Allow-Headers", "Content-Type, X-MemeSound-Token")
                $Resp.Headers.Add("Access-Control-Allow-Private-Network", "true")
                $Resp.Close()
                continue
            }

            $Path = $Req.Url.AbsolutePath
            if ($Path -eq "/ping") {
                $tok = $Req.Headers["X-MemeSound-Token"]
                Send-Json $Resp 200 @{ ok = $true; auth = ($tok -eq $Token) }
                continue
            }

            if ($Req.HttpMethod -ne "POST") {
                Send-Json $Resp 405 @{ ok = $false; error = "method_not_allowed" }
                continue
            }

            $tok = $Req.Headers["X-MemeSound-Token"]
            if ($tok -ne $Token) {
                Send-Json $Resp 403 @{ ok = $false; error = "invalid_token" }
                continue
            }

            $reader = New-Object System.IO.StreamReader($Req.InputStream, [System.Text.Encoding]::UTF8)
            $body = $reader.ReadToEnd()
            $reader.Close()
            $data = $body | ConvertFrom-Json
            $full = Resolve-SafeClip $data.rel
            if (-not $full) {
                Send-Json $Resp 400 @{ ok = $false; error = "invalid_clip_path" }
                continue
            }

            if ($Path -eq "/copy") {
                Copy-FileToClipboard $full
                Send-Json $Resp 200 @{ ok = $true; action = "copied"; file = [System.IO.Path]::GetFileName($full) }
            }
            elseif ($Path -eq "/send") {
                Copy-FileToClipboard $full
                $pasted = Focus-WhatsAppAndPaste
                Send-Json $Resp 200 @{ ok = $true; action = "sent"; pasted = $pasted; file = [System.IO.Path]::GetFileName($full) }
            }
            elseif ($Path -eq "/reveal") {
                Start-Process explorer.exe -ArgumentList "/select,`"$full`""
                Send-Json $Resp 200 @{ ok = $true; action = "revealed" }
            }
            elseif ($Path -eq "/shutdown") {
                Send-Json $Resp 200 @{ ok = $true; action = "bye" }
                break
            }
            else {
                Send-Json $Resp 404 @{ ok = $false; error = "not_found" }
            }
        } catch {
            try { Send-Json $Resp 500 @{ ok = $false; error = $_.Exception.Message } } catch {}
        }
    }
} finally {
    $Listener.Stop()
    $Listener.Close()
}
