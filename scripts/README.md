# Pipeline Scripts

These Python scripts document and reproduce the pipeline used to gather, deduplicate, convert, validate, and package all **540 animated WhatsApp Sound Stickers** (`Vol 1`: 300, `Vol 2`: 240).

## Requirements
- Python 3.10+ (`requests`, `Pillow`)
- `ffmpeg` and `ffprobe` on `PATH` (with `libwebp_anim` and `libopus`)
- `yt-dlp` (optional, for the dark/sigma/global clips script)
- JDK 17 + Android SDK (`platforms;android-34`, `build-tools;34.0.0`)

## Scripts
1. `crawl_catalogs.py` — Crawls clean, watermark-free meme template metadata (title + MP4 URL) from MemeKosh, Klipy, MemesWala, and MemesTube into `catalog_raw.json`.
2. `fetch_yt_dark_memes_av.py` — Fetches short (`1–20 s`) iconic dark/sigma/villain/global meme clips via `yt-dlp` while strictly verifying **both** video and audio streams exist.
3. `build_stickers.py` — Filters, deduplicates (title + MD5), downloads clips transiently, encodes normalized mono `.opus` audio (`aresample=48000:async=1:first_pts=0`) + transparent-padded `512×512` animated `.webp` (`≤ 490 KB`), generates `96×96` rounded tray PNGs, assigns themed packs, and writes `contents.json`.
4. `merge_yt_and_repack.py` — Converts the YouTube AV clips, injects them into `Dark Desi & Edgy`, `Sigma & Dark Villain`, and `Global Meme Classics`, updates tray icons, and performs a full byte-level WhatsApp spec audit of all 540 stickers.
5. `configure_android_apps.py` — Copies validated assets into `Vol1/` and `Vol2/`, patches `build.gradle` / `AndroidManifest.xml` / `strings.xml` / `EntryActivity.java`, and generates launcher icons.
6. `finalize_apks.py` — Audits built APKs (`ZIP_STORED` uncompressed check for `.webp`/`.opus`), copies release APKs, and generates `pack_catalog.md`.

> Note: Set `WORK_DIR`, `ANDROID_SDK_DIR`, or ensure `ffmpeg`, `ffprobe`, and `yt-dlp` are on your `PATH` before running locally.
