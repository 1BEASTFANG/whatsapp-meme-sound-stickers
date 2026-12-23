# MemeSoundPopup.exe — Windows Background Hotkey Popup (540 Sound Memes)

One tiny native Windows `.exe` (`~40 KB`, **zero installs, zero Python/Node/Electron**). It sits quietly in your System Tray and opens a sleek dark meme picker popup over **any** app (WhatsApp Desktop, WhatsApp Web, Discord, Telegram) when you press your hotkey!

## Quick Start (1 File!)
1. Download **[`MemeSoundPopup.exe`](https://github.com/1BEASTFANG/whatsapp-meme-sound-stickers/releases/download/v1.0.0/MemeSoundPopup.exe)** from Releases.
2. Double-click **`MemeSoundPopup.exe`**.
   - On first run, it automatically downloads `MemeSound_PC_All540.zip` (`~103 MB`, 540 `512×512` H.264+AAC MP4 clips with sound) into `%LOCALAPPDATA%\MemeSoundPopup\`.
3. It hides into the **System Tray** (`M` icon).
4. Inside any WhatsApp chat:
   - Press **`Ctrl + Shift + 8`** (default — keeps `*` working when typing!)
   - Type a meme name (`hera`, `homelander`, `mirzapur`, `puneet`, `cat`, ...)
   - Press **`Enter`** (or click) → popup closes, returns straight to your chat, pastes the MP4 with sound!
   - Enable **`Auto-Send (Enter)`** inside the popup to send automatically after paste!

## Tray Menu Features
- **Global Hotkey switcher:** `Ctrl+Shift+8` *(Recommended)*, `Alt+8`, `Ctrl+Shift+M`, or `Shift+8` *(note: blocks typing `*` while active)*
- **Auto-Send (Enter)** toggle (saved across restarts)
- **Start with Windows** toggle (`HKCU\...\Run`)
- **Open Clips Folder** & **Exit**

## Why Not a Local WhatsApp Folder?
WhatsApp Desktop for Windows stores stickers inside an encrypted app package (`5319275A.WhatsAppDesktop_*`) with no user drop-folder. To sync *native* Sound Stickers from your Android phone to PC, send just **1 sticker from each of the 18 packs** to *"Message Yourself"* and restart WhatsApp Desktop.

## Build From Source
Run `pc\build_exe.bat` — compiles `MemeSoundPopup.cs` using Windows' built-in `.NET Framework 4.x csc.exe` (no Visual Studio or NuGet required).
