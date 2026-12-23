import json
import os
import re
import shutil
import struct
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from PIL import Image, ImageDraw

SCRATCH = Path(r"./_work")
OUT_ROOT = Path(r".\assets_built")
YT_MANIFEST = SCRATCH / "yt_memes_av" / "yt_manifest.json"
YT_CONV = OUT_ROOT / "_yt_converted"
YT_CONV.mkdir(parents=True, exist_ok=True)

FFMPEG = r"ffmpeg.exe"
FFPROBE = r"ffprobe.exe"

def is_ogg_opus(data: bytes) -> bool:
    return len(data) >= 47 and data[:4] == b"OggS" and data[28:36] == b"OpusHead"

def ogg_opus_duration_ms(data: bytes) -> int:
    if not is_ogg_opus(data):
        return -1
    pre_skip = data[38] | (data[39] << 8)
    for i in range(len(data) - 27, -1, -1):
        if data[i:i+4] == b"OggS":
            gp = int.from_bytes(data[i+6:i+14], "little", signed=False)
            if gp <= pre_skip:
                return -1
            return (gp - pre_skip) * 1000 // 48000
    return -1

def validate_anim_webp(path: Path):
    b = path.read_bytes()
    if len(b) == 0 or len(b) > 500 * 1024:
        return False, f"size={len(b)}"
    if len(b) < 30 or b[:4] != b"RIFF" or b[8:12] != b"WEBP":
        return False, "not webp"
    w = h = 0
    durs = []
    pos = 12
    while pos + 8 <= len(b):
        fourcc = b[pos:pos+4]
        sz = struct.unpack("<I", b[pos+4:pos+8])[0]
        if pos + 8 + sz > len(b):
            return False, "truncated"
        if fourcc == b"VP8X" and sz >= 10:
            w = 1 + int.from_bytes(b[pos+12:pos+15], "little")
            h = 1 + int.from_bytes(b[pos+15:pos+18], "little")
        elif fourcc == b"ANMF" and sz >= 16:
            durs.append(int.from_bytes(b[pos+20:pos+23], "little"))
        pos += 8 + sz + (sz & 1)
    if w != 512 or h != 512 or len(durs) <= 1 or min(durs) < 8 or sum(durs) > 10000:
        return False, f"{w}x{h} f={len(durs)} sum={sum(durs)}"
    return True, f"{len(b)//1024}KB {len(durs)}f"

def validate_opus(path: Path):
    b = path.read_bytes()
    if len(b) == 0 or len(b) > 256 * 1024 or not is_ogg_opus(b):
        return False, f"bad_opus_{len(b)}"
    dur = ogg_opus_duration_ms(b)
    if dur <= 0 or dur > 10000:
        return False, f"dur={dur}"
    return True, f"{len(b)//1024}KB {dur}ms"

def emoji_for_title(title: str):
    t = title.lower()
    for pat, ems in [
        (r"sigma|bateman|shelby|oppenheimer|homelander|walter|jesse|saul|thanos|batman|gosling|gigachad|tate", ["🗿", "😈"]),
        (r"joker|troll|skull|wasted|dark|evil|mirzapur|wasseypur|hazrat|goli", ["💀", "🔥"]),
        (r"laugh|doglapan|puneet|kermit|john cena|huh|vine|bruh", ["😂", "🤣"]),
        (r"cry|sad|violin|pedro|michael scott|no", ["😭", "💀"]),
        (r"speed|bark|rock|eyebrow|curb|robert weide|directed", ["😱", "🔥"]),
    ]:
        if re.search(pat, t):
            return ems
    return ["💀", "🔥"]

def make_tray_icon(webp_path: Path, out_png: Path):
    im = Image.open(webp_path)
    im.seek(0)
    rgba = im.convert("RGBA")
    bbox = rgba.getbbox()
    cropped = rgba.crop(bbox) if bbox else rgba
    cw, ch = cropped.size
    side = max(1, min(cw, ch))
    x0, y0 = (cw - side) // 2, (ch - side) // 2
    sq = cropped.crop((x0, y0, x0 + side, y0 + side)).resize((96, 96), Image.Resampling.LANCZOS)
    mask = Image.new("L", (96, 96), 0)
    ImageDraw.Draw(mask).rounded_rectangle((2, 2, 93, 93), radius=18, fill=255)
    out = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    out.paste(sq, (0, 0), mask)
    ImageDraw.Draw(out).rounded_rectangle((2, 2, 93, 93), radius=18, outline=(255, 255, 255, 220), width=3)
    out.save(out_png, "PNG", optimize=True)

def convert_yt_one(it):
    src = Path(it["local_path"])
    slug = re.sub(r"[^a-z0-9]+", "_", it["slug"].lower()).strip("_")[:48]
    webp_out = YT_CONV / f"{slug}.webp"
    opus_out = YT_CONV / f"{slug}.opus"
    if not src.exists():
        return None
    pr = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(src)], capture_output=True, text=True)
    try:
        dur = float(json.loads(pr.stdout or "{}").get("format", {}).get("duration", 0) or 0)
    except Exception:
        dur = 0
    if dur < 0.35:
        return None

    # Opus
    aud_dur = min(dur, 9.2)
    af = "loudnorm,aresample=48000:async=1:first_pts=0"
    if dur > 9.2:
        af = f"afade=t=out:st={aud_dur-0.2:.2f}:d=0.2," + af
    r_aud = subprocess.run([
        FFMPEG, "-y", "-i", str(src), "-t", f"{aud_dur:.2f}", "-vn", "-ac", "1",
        "-af", af, "-c:a", "libopus", "-b:a", "32k", "-map_metadata", "-1", str(opus_out)
    ], capture_output=True, text=True, timeout=35)
    if r_aud.returncode != 0 or not opus_out.exists() or not validate_opus(opus_out)[0]:
        opus_out.unlink(missing_ok=True)
        return None

    # Animated WebP
    for fps, q, max_d in [(10, 48, 7.5), (10, 34, 7.5), (8, 32, 6.5), (8, 22, 5.5), (6, 20, 4.5), (5, 16, 4.0), (4, 12, 3.0)]:
        vdur = min(dur, max_d)
        vf = f"fps={fps},scale=500:500:force_original_aspect_ratio=decrease,format=rgba,pad=512:512:(ow-iw)/2:(oh-ih)/2:color=0x00000000,setsar=1"
        r_vid = subprocess.run([
            FFMPEG, "-y", "-i", str(src), "-t", f"{vdur:.2f}",
            "-vf", vf, "-c:v", "libwebp_anim", "-lossless", "0", "-q:v", str(q),
            "-preset", "picture", "-loop", "0", "-an", "-fps_mode", "vfr", str(webp_out)
        ], capture_output=True, text=True, timeout=45)
        if r_vid.returncode == 0 and webp_out.exists() and validate_anim_webp(webp_out)[0] and webp_out.stat().st_size <= 490 * 1024:
            return {"slug": slug, "title": it["title"], "webp": webp_out, "opus": opus_out}
    webp_out.unlink(missing_ok=True)
    opus_out.unlink(missing_ok=True)
    return None

def main():
    yt_items = json.load(open(YT_MANIFEST, "r", encoding="utf-8"))
    print(f"Converting {len(yt_items)} YouTube AV dark/sigma/global clips...")
    yt_ok = []
    with ThreadPoolExecutor(max_workers=5) as ex:
        for res in as_completed([ex.submit(convert_yt_one, it) for it in yt_items]):
            r = res.result()
            if r:
                yt_ok.append(r)
                print(f"  [OK] {r['title']}", flush=True)
    print(f"YouTube converted: {len(yt_ok)}/{len(yt_items)}")

    # Split into Desi Dark (mirzapur/wasseypur/ashneer/puneet) vs Sigma/Dark Villain vs Global
    desi_dark = [r for r in yt_ok if re.search(r"mirzapur|wasseypur|ashneer|puneet", r["slug"])]
    sigma = [r for r in yt_ok if r not in desi_dark and re.search(r"homelander|bateman|walter|jesse|saul|shelby|oppenheimer|joker|thanos|gigachad|troll|andrew_tate|gosling|batman", r["slug"])]
    glob = [r for r in yt_ok if r not in desi_dark and r not in sigma]

    # Inject cleanly into existing packs (replacing the trailing entries so pack stays exactly 30!)
    injections = [
        ("vol1", "8", desi_dark),   # Dark Desi & Edgy
        ("vol2", "1", sigma),       # Sigma & Dark Villain
        ("vol2", "2", glob),        # Global Meme Classics
    ]

    for vol, pid, items in injections:
        if not items:
            continue
        cj_path = OUT_ROOT / vol / "contents.json"
        cj = json.loads(cj_path.read_text(encoding="utf-8"))
        pack = next((p for p in cj["sticker_packs"] if p["identifier"] == pid), None)
        if not pack:
            continue
        pack_dir = OUT_ROOT / vol / pid
        stks = pack["stickers"]
        # Replace from index 0..len(items)-1 so star memes appear FIRST + tray icon updates!
        # Wait: better keep pack size <= 30; overwrite slots 0..k-1 (only up to min(len(items), len(stks)))
        k = min(len(items), len(stks))
        for i in range(k):
            r = items[i]
            w_name = f"s{i+1:02d}.webp"
            o_name = f"s{i+1:02d}.opus"
            shutil.copy2(r["webp"], pack_dir / w_name)
            shutil.copy2(r["opus"], pack_dir / o_name)
            stks[i] = {
                "image_file": w_name,
                "emojis": emoji_for_title(r["title"]),
                "accessibility_text": r["title"],
                "sound_file": o_name,
            }
        make_tray_icon(pack_dir / "s01.webp", pack_dir / "tray.png")
        cj_path.write_text(json.dumps(cj, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"Injected {k} YouTube AV memes into {vol} Pack {pid} ({pack['name']})")

    # STRICT FULL AUDIT of EVERY single pack & sticker across Vol 1 & Vol 2
    grand_total = 0
    grand_bytes = 0
    errors = []
    for vol in ("vol1", "vol2"):
        cj = json.loads((OUT_ROOT / vol / "contents.json").read_text(encoding="utf-8"))
        packs = cj["sticker_packs"]
        assert 1 <= len(packs) <= 10, f"{vol} pack count {len(packs)} invalid!"
        v_stks = 0
        for p in packs:
            pid = p["identifier"]
            pdir = OUT_ROOT / vol / pid
            tray = pdir / p["tray_image_file"]
            if not tray.exists() or tray.stat().st_size > 50 * 1024:
                errors.append(f"{vol}/{pid} bad tray")
            assert 3 <= len(p["stickers"]) <= 30, f"{vol}/{pid} sticker count {len(p['stickers'])}"
            for s in p["stickers"]:
                wp = pdir / s["image_file"]
                op = pdir / s["sound_file"]
                okw, wm = validate_anim_webp(wp)
                oko, om = validate_opus(op)
                if not okw:
                    errors.append(f"{vol}/{pid}/{s['image_file']} WEBP: {wm}")
                if not oko:
                    errors.append(f"{vol}/{pid}/{s['sound_file']} OPUS: {om}")
                grand_bytes += wp.stat().st_size + op.stat().st_size
                v_stks += 1
        print(f"AUDIT {vol.upper()}: {len(packs)} packs, {v_stks} stickers")
        grand_total += v_stks

    print(f"\nGRAND TOTAL: {grand_total} stickers, {grand_bytes/1024/1024:.1f} MB assets, ERRORS={len(errors)}")
    if errors:
        print("\n".join(errors[:20]))
        raise SystemExit(1)

if __name__ == "__main__":
    main()
