"""Build clean PC clips pack (540 H.264+AAC 512x512 MP4 clips + thumbnails + catalog.json) for MemeSoundPopup.exe."""
import json
import re
import shutil
import struct
import subprocess
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from PIL import Image

REPO_DIR = Path(__file__).resolve().parent.parent
PC_DIST = REPO_DIR / "pc_dist" / "MemeSoundStickers"
ZIP_OUT = REPO_DIR / "APKs" / "MemeSound_PC_All540.zip"
FF = shutil.which("ffmpeg") or "ffmpeg"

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

    catalog = []
    with ThreadPoolExecutor(max_workers=6) as ex:
        for f in as_completed([ex.submit(convert_one, t) for t in tasks]):
            res = f.result()
            if res:
                catalog.append(res)

    catalog.sort(key=lambda x: x["rel"])
    (PC_DIST / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")

    ZIP_OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ZIP_OUT, "w", compression=zipfile.ZIP_STORED) as z:
        for p in sorted(PC_DIST.rglob("*")):
            if p.is_file():
                z.write(p, p.relative_to(PC_DIST.parent))
    print(f"DONE! {len(catalog)} clips packaged into {ZIP_OUT.name} ({ZIP_OUT.stat().st_size/1024/1024:.2f} MB) in {time.time()-t0:.0f}s")

if __name__ == "__main__":
    main()
