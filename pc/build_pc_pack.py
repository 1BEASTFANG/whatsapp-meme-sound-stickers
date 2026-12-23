import json
import os
import re
import shutil
import struct
import subprocess
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from PIL import Image

REPO_DIR = Path(r"C:\Users\lenovo\.gemini\antigravity\scratch\MemeSoundStickers")
PC_DIR = REPO_DIR / "pc"
PC_DIST = REPO_DIR / "pc_dist" / "MemeSoundStickers"
ZIP_OUT = REPO_DIR / "APKs" / "MemeSound_PC_All540.zip"
FF = r"C:\Users\lenovo\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin\ffmpeg.exe"

def safe_name(s: str, max_len: int = 44) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", s).strip("_")
    return (s[:max_len].strip("_")) or "meme"

def convert_one(task):
    wp, op, mp4_out, meta = task
    if mp4_out.exists() and mp4_out.stat().st_size > 2000:
        return meta
    try:
        b = wp.read_bytes()
        pos = 12
        durs = []
        while pos + 8 <= len(b):
            fc = b[pos:pos+4]
            sz = struct.unpack("<I", b[pos+4:pos+8])[0]
            if fc == b"ANMF" and sz >= 16:
                durs.append(int.from_bytes(b[pos+20:pos+23], "little"))
            pos += 8 + sz + (sz & 1)
        avg_fps = max(4.0, min(20.0, round(len(durs) * 1000.0 / max(1, sum(durs)), 2)))

        im = Image.open(wp)
        bg = Image.new("RGBA", (512, 512), (18, 22, 26, 255))
        mp4_out.parent.mkdir(parents=True, exist_ok=True)
        p = subprocess.Popen(
            [
                FF, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "512x512", "-r", str(avg_fps),
                "-i", "-", "-i", str(op),
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "28", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "64k", "-ar", "48000", "-ac", "1",
                "-shortest", "-movflags", "+faststart", str(mp4_out),
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for i in range(im.n_frames):
            im.seek(i)
            fr = Image.alpha_composite(bg, im.convert("RGBA")).convert("RGB")
            p.stdin.write(fr.tobytes())
        p.stdin.close()
        rc = p.wait(timeout=30)
        if rc == 0 and mp4_out.exists() and mp4_out.stat().st_size > 1000:
            return meta
        mp4_out.unlink(missing_ok=True)
        return None
    except Exception:
        mp4_out.unlink(missing_ok=True)
        return None

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MemeSound PC Soundboard (540 Memes with Sound)</title>
<style>
  :root {
    --bg: #0b141a;
    --panel: #111b21;
    --card: #1f2c34;
    --card-hover: #263640;
    --accent: #00a884;
    --accent2: #ff4864;
    --text: #e9edef;
    --muted: #8696a0;
    --border: #2a3942;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    min-height: 100vh;
  }
  header {
    position: sticky; top: 0; z-index: 50;
    background: rgba(17, 27, 33, 0.96);
    backdrop-filter: blur(10px);
    border-bottom: 1px solid var(--border);
    padding: 14px 20px;
  }
  .top-row {
    display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between;
    max-width: 1400px; margin: 0 auto;
  }
  .brand { display: flex; align-items: center; gap: 10px; }
  .badge {
    width: 40px; height: 40px; border-radius: 12px;
    background: linear-gradient(135deg, #ff4864, #7c4dff);
    display: grid; place-items: center; font-weight: 800; font-size: 16px;
  }
  h1 { font-size: 18px; font-weight: 700; }
  .sub { font-size: 12px; color: var(--muted); }
  .controls { display: flex; gap: 8px; flex: 1; max-width: 560px; }
  input[type="search"] {
    flex: 1; background: #202c33; border: 1px solid var(--border);
    color: var(--text); padding: 10px 14px; border-radius: 20px; font-size: 14px; outline: none;
  }
  input[type="search"]:focus { border-color: var(--accent); }
  .btn {
    background: #202c33; border: 1px solid var(--border); color: var(--text);
    padding: 8px 13px; border-radius: 18px; font-size: 13px; cursor: pointer;
    text-decoration: none; display: inline-flex; align-items: center; gap: 5px;
    transition: background .15s;
  }
  .btn:hover { background: #2f404a; }
  .btn.primary { background: var(--accent); color: #071915; border-color: var(--accent); font-weight: 600; }
  .btn.primary:hover { background: #06cf9c; }
  .notice {
    max-width: 1400px; margin: 12px auto 0; padding: 10px 14px;
    background: #17252d; border: 1px solid var(--border); border-radius: 12px;
    font-size: 12.5px; color: #cfd8dc; line-height: 1.5;
  }
  .notice strong { color: #06cf9c; }
  .chips {
    max-width: 1400px; margin: 12px auto 0; padding: 0 20px;
    display: flex; flex-wrap: wrap; gap: 7px;
  }
  .chip {
    background: #1f2c34; border: 1px solid var(--border); color: var(--muted);
    padding: 6px 12px; border-radius: 16px; font-size: 12px; cursor: pointer;
  }
  .chip.active { background: var(--accent); color: #061813; border-color: var(--accent); font-weight: 600; }
  main { max-width: 1400px; margin: 16px auto 40px; padding: 0 20px; }
  .stats { font-size: 13px; color: var(--muted); margin-bottom: 12px; }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
    gap: 14px;
  }
  .card {
    background: var(--card); border: 1px solid var(--border); border-radius: 14px;
    overflow: hidden; display: flex; flex-direction: column;
    transition: transform .12s, border-color .12s, background .15s;
  }
  .card:hover { transform: translateY(-2px); border-color: var(--accent); background: var(--card-hover); }
  .media {
    position: relative; width: 100%; aspect-ratio: 1 / 1; background: #12161a; cursor: pointer;
  }
  .media video { width: 100%; height: 100%; object-fit: contain; display: block; }
  .sound-pill {
    position: absolute; right: 8px; bottom: 8px;
    background: rgba(0,0,0,0.72); color: #fff; font-size: 11px;
    padding: 4px 8px; border-radius: 12px; pointer-events: none;
  }
  .body { padding: 10px; display: flex; flex-direction: column; gap: 6px; flex: 1; }
  .title { font-size: 13px; font-weight: 600; line-height: 1.3; }
  .meta { font-size: 11px; color: var(--muted); }
  .actions { display: flex; gap: 6px; margin-top: auto; }
  .actions .btn { flex: 1; justify-content: center; padding: 6px 8px; font-size: 11.5px; border-radius: 10px; }
  .toast {
    position: fixed; bottom: 20px; left: 50%; transform: translateX(-50%);
    background: var(--accent); color: #051814; font-weight: 700;
    padding: 10px 18px; border-radius: 20px; font-size: 13px;
    display: none; z-index: 99; box-shadow: 0 6px 24px rgba(0,0,0,0.5);
  }
</style>
</head>
<body>
<header>
  <div class="top-row">
    <div class="brand">
      <div class="badge">MS</div>
      <div>
        <h1>MemeSound PC Soundboard</h1>
        <div class="sub">540 Animated Memes with Sound • 18 Packs • 100% Offline</div>
      </div>
    </div>
    <div class="controls">
      <input type="search" id="q" placeholder="Search meme (e.g. hera pheri, homelander, mirzapur, puneet)...">
      <button class="btn" id="stopBtn" title="Stop all playing sounds">⏹ Stop</button>
      <a class="btn primary" href="https://web.whatsapp.com" target="_blank" rel="noopener">WhatsApp Web ↗</a>
    </div>
  </div>
  <div class="notice">
    <strong>PC Tip:</strong> WhatsApp Desktop doesn't have a local sticker drop-folder (it stores stickers encrypted). Click any meme below to <strong>preview with sound</strong>, or click <strong>Save / Drag MP4</strong> straight into any WhatsApp Desktop / Web chat — it plays with full audio! To sync <em>native</em> Sound Stickers to PC Favorites, simply star (⭐) them on your phone.
  </div>
</header>

<div class="chips" id="chips"></div>

<main>
  <div class="stats" id="stats"></div>
  <div class="grid" id="grid"></div>
</main>
<div class="toast" id="toast"></div>

<script src="catalog.js"></script>
<script>
  const ITEMS = window.MEMESOUND_CATALOG || [];
  const chipsEl = document.getElementById("chips");
  const gridEl = document.getElementById("grid");
  const qEl = document.getElementById("q");
  const statsEl = document.getElementById("stats");
  const toastEl = document.getElementById("toast");

  let activePack = "ALL";
  let currentVid = null;

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.style.display = "block";
    clearTimeout(window._t);
    window._t = setTimeout(() => { toastEl.style.display = "none"; }, 2200);
  }

  function stopCurrent() {
    if (currentVid) {
      currentVid.pause();
      currentVid.muted = true;
      currentVid = null;
    }
  }
  document.getElementById("stopBtn").onclick = stopCurrent;

  const packSet = new Map();
  ITEMS.forEach(it => {
    const key = `${it.vol.toUpperCase()} • ${it.pack}`;
    packSet.set(key, (packSet.get(key) || 0) + 1);
  });

  function renderChips() {
    chipsEl.innerHTML = "";
    const allChip = document.createElement("button");
    allChip.className = "chip" + (activePack === "ALL" ? " active" : "");
    allChip.textContent = `All (${ITEMS.length})`;
    allChip.onclick = () => { activePack = "ALL"; renderChips(); render(); };
    chipsEl.appendChild(allChip);

    for (const [k, cnt] of packSet.entries()) {
      const b = document.createElement("button");
      b.className = "chip" + (activePack === k ? " active" : "");
      b.textContent = `${k} (${cnt})`;
      b.onclick = () => { activePack = k; renderChips(); render(); };
      chipsEl.appendChild(b);
    }
  }

  function render() {
    stopCurrent();
    const term = qEl.value.trim().toLowerCase();
    const filtered = ITEMS.filter(it => {
      const pk = `${it.vol.toUpperCase()} • ${it.pack}`;
      if (activePack !== "ALL" && pk !== activePack) return false;
      if (!term) return true;
      return (it.title + " " + it.pack + " " + it.emojis + " " + it.file).toLowerCase().includes(term);
    });
    statsEl.textContent = `Showing ${filtered.length} of ${ITEMS.length} sound memes — click a video to play sound, or drag the MP4 file from its folder directly into WhatsApp Desktop.`;
    gridEl.innerHTML = "";

    const frag = document.createDocumentFragment();
    for (const it of filtered) {
      const card = document.createElement("div");
      card.className = "card";

      const media = document.createElement("div");
      media.className = "media";
      const vid = document.createElement("video");
      vid.src = it.rel;
      vid.loop = true;
      vid.muted = true;
      vid.preload = "none";
      vid.playsInline = true;
      if (it.thumb) vid.poster = it.thumb;

      const pill = document.createElement("div");
      pill.className = "sound-pill";
      pill.textContent = "🔊 Tap to play";

      media.onmouseenter = () => { if (vid !== currentVid) vid.play().catch(()=>{}); };
      media.onmouseleave = () => { if (vid !== currentVid) vid.pause(); };
      media.onclick = () => {
        if (currentVid === vid && !vid.muted) {
          stopCurrent();
          pill.textContent = "🔊 Tap to play";
        } else {
          stopCurrent();
          currentVid = vid;
          vid.currentTime = 0;
          vid.muted = false;
          vid.play().catch(()=>{});
          pill.textContent = "🔊 Playing";
        }
      };

      media.appendChild(vid);
      media.appendChild(pill);

      const body = document.createElement("div");
      body.className = "body";
      const title = document.createElement("div");
      title.className = "title";
      title.textContent = `${it.title} ${it.emojis}`;
      const meta = document.createElement("div");
      meta.className = "meta";
      meta.textContent = `${it.vol.toUpperCase()} • ${it.pack}`;

      const actions = document.createElement("div");
      actions.className = "actions";
      const dl = document.createElement("a");
      dl.className = "btn primary";
      dl.href = it.rel;
      dl.download = it.file;
      dl.textContent = "⬇ MP4";

      const cp = document.createElement("button");
      cp.className = "btn";
      cp.textContent = "📋 Path";
      cp.onclick = () => {
        navigator.clipboard?.writeText(it.rel.replace(/\//g, "\\"));
        showToast("Copied: " + it.file);
      };

      actions.appendChild(dl);
      actions.appendChild(cp);
      body.appendChild(title);
      body.appendChild(meta);
      body.appendChild(actions);
      card.appendChild(media);
      card.appendChild(body);
      frag.appendChild(card);
    }
    gridEl.appendChild(frag);
  }

  qEl.addEventListener("input", render);
  renderChips();
  render();
</script>
</body>
</html>
"""

def main():
    t0 = time.time()
    if PC_DIST.exists():
        shutil.rmtree(PC_DIST)
    (PC_DIST / "clips").mkdir(parents=True, exist_ok=True)
    (PC_DIST / "thumbs").mkdir(parents=True, exist_ok=True)

    tasks = []
    pack_num = 0
    for vol in ("Vol1", "Vol2"):
        assets = REPO_DIR / vol / "app" / "src" / "main" / "assets"
        cj = json.loads((assets / "contents.json").read_text(encoding="utf-8"))
        for p in cj["sticker_packs"]:
            pack_num += 1
            pid = p["identifier"]
            pname = p["name"]
            folder_name = f"{pack_num:02d}_{safe_name(pname, 30)}"
            out_dir = PC_DIST / "clips" / folder_name
            thumb_dir = PC_DIST / "thumbs" / folder_name
            thumb_dir.mkdir(parents=True, exist_ok=True)
            for idx, s in enumerate(p["stickers"], 1):
                wp = assets / pid / s["image_file"]
                op = assets / pid / s["sound_file"]
                title = (s.get("accessibility_text") or s["image_file"]).strip()
                fname = f"{idx:02d}_{safe_name(title, 40)}.mp4"
                tname = f"{idx:02d}_{safe_name(title, 40)}.jpg"
                mp4_out = out_dir / fname
                thumb_out = thumb_dir / tname
                # Save lightweight JPG poster frame synchronously (super fast!)
                if not thumb_out.exists():
                    im = Image.open(wp)
                    im.seek(0)
                    bg = Image.new("RGBA", (512, 512), (18, 22, 26, 255))
                    Image.alpha_composite(bg, im.convert("RGBA")).convert("RGB").resize((256, 256), Image.Resampling.LANCZOS).save(thumb_out, "JPEG", quality=78)
                meta = {
                    "vol": vol.lower(),
                    "pack": pname,
                    "title": title,
                    "emojis": "".join(s.get("emojis", [])),
                    "file": fname,
                    "rel": f"clips/{folder_name}/{fname}",
                    "thumb": f"thumbs/{folder_name}/{tname}",
                }
                tasks.append((wp, op, mp4_out, meta))

    print(f"Converting {len(tasks)} stickers -> 512x512 H.264+AAC MP4 clips...", flush=True)
    catalog = []
    done = 0
    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = [ex.submit(convert_one, t) for t in tasks]
        for f in as_completed(futs):
            done += 1
            res = f.result()
            if res:
                catalog.append(res)
            if done % 60 == 0 or done == len(tasks):
                print(f"  {done}/{len(tasks)} | ok={len(catalog)} | elapsed={time.time()-t0:.0f}s", flush=True)

    # Sort catalog cleanly by rel path
    catalog.sort(key=lambda x: x["rel"])
    catalog_js = "window.MEMESOUND_CATALOG = " + json.dumps(catalog, ensure_ascii=False) + ";\n"
    (PC_DIST / "catalog.js").write_text(catalog_js, encoding="utf-8")
    (PC_DIST / "MemeSound_Soundboard.html").write_text(HTML_TEMPLATE, encoding="utf-8")

    # Add convenient local launcher inside the extracted folder
    launcher = (
        "@echo off\r\n"
        "title MemeSound PC Soundboard\r\n"
        "start \"\" \"%~dp0MemeSound_Soundboard.html\"\r\n"
        "start \"\" \"%~dp0clips\"\r\n"
    )
    (PC_DIST / "Open_MemeSound_PC.bat").write_text(launcher, encoding="utf-8")

    # Copy HTML + catalog.js into repo pc/ folder too so source is open & inspectable
    PC_DIR.mkdir(exist_ok=True)
    (PC_DIR / "MemeSound_Soundboard.html").write_text(HTML_TEMPLATE, encoding="utf-8")
    (PC_DIR / "catalog.js").write_text(catalog_js, encoding="utf-8")

    # Zip into APKs/MemeSound_PC_All540.zip (store MP4/JPG directly for blazing speed & small overhead)
    print(f"Zipping {len(catalog)} clips into {ZIP_OUT}...", flush=True)
    ZIP_OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP_OUT, "w", compression=zipfile.ZIP_STORED) as z:
        for p in sorted(PC_DIST.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(PC_DIST.parent))
    sz_mb = ZIP_OUT.stat().st_size / 1024 / 1024
    print(f"DONE! {len(catalog)}/540 MP4 clips packaged into {ZIP_OUT.name} ({sz_mb:.2f} MB) in {time.time()-t0:.0f}s")

if __name__ == "__main__":
    main()
