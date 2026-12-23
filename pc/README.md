# MemeSound PC Soundboard (540 Memes with Sound)

## Why aren't Android Sticker Packs showing up automatically on Windows PC?
**WhatsApp Desktop for Windows** does **not** expose a local folder where you can copy/paste `.webp` or `.opus` files to import sticker packs. WhatsApp stores its desktop stickers inside an encrypted/indexed app package (`5319275A.WhatsAppDesktop_*`), and third-party Android sticker packs stay on the phone.

### Two Ways to Use All 540 Memes on PC:

#### 1. 1-Click QuickSend Soundboard (Zero drag-and-drop!)
1. Download just **1 file**: [`Setup_MemeSound_PC.bat`](https://github.com/1BEASTFANG/whatsapp-meme-sound-stickers/releases/download/v1.0.0/Setup_MemeSound_PC.bat).
2. Double-click **`Setup_MemeSound_PC.bat`**.
3. It automatically:
   - Downloads **`MemeSound_PC_All540.zip`** from GitHub Releases
   - Extracts all **540 `512×512` H.264+AAC MP4 clips with sound** (organized into 18 pack folders) into `%USERPROFILE%\Pictures\MemeSoundStickers\`
   - Creates a **Desktop shortcut** (`MemeSound PC Soundboard`)
   - Launches the **100% local QuickSend helper** (`MemeSound_QuickSend.ps1`, built-in Windows PowerShell — zero Python/Node needed!) + opens the Soundboard!
4. Keep your chat open in **WhatsApp Desktop** (or **WhatsApp Web**), search any meme, and click **`⚡ Paste to WA`** → it copies the actual MP4 file, switches focus to WhatsApp, and presses **Ctrl+V** automatically — just hit **Enter**!
   - **`📋`** copies the MP4 file to clipboard without switching windows (works in Discord, Telegram, Slack too).
   - **`📂`** reveals the exact MP4 file in Explorer.

#### 2. Sync Native Sound Stickers from Phone (No Starring All 540!)
WhatsApp Desktop often hides third-party Android sticker packs until synced:
1. Open WhatsApp on your phone (`Vol 1` + `Vol 2` installed).
2. Send just **1 sticker from each of the 18 packs** to **"Message Yourself"** (instead of starring all 540 individually!).
3. Restart **WhatsApp Desktop** while your phone is online to pull the updated sticker manifest into your linked device.
