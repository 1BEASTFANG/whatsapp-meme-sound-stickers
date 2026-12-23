import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import requests

SCRATCH = Path(r"./_work")
OUT_ROOT = Path(r".\assets_built")
TMP_DL = SCRATCH / "tmp_dl"
TMP_DL.mkdir(parents=True, exist_ok=True)
OUT_ROOT.mkdir(parents=True, exist_ok=True)

FFMPEG = r"ffmpeg.exe"
FFPROBE = r"ffprobe.exe"

HDR = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
}

# Skip placeholders, compilation dumps, graphic violence, self-harm, severe slurs, or NSFW titles
BLOCK_RE = re.compile(
    r"(memeswala\.in|memescollection|cops thrashing|nas kaat|abuse cji|r\*\*di|"
    r"bhen ke l\*\*d|mulla ji dancing|f\*\*k modi|gelchod|teri maa ki|"
    r"subhashree sahu|double meaning song|kissing scene|bikini|girl in white dress)",
    re.I,
)

# ------------------------------------------------------------------
# Pack definitions (Vol 1: 10 packs, Vol 2: 8 packs -> 18 x 30 = 540)
# ------------------------------------------------------------------
PACK_DEFS = [
    # Vol 1 (Indian & College Legends)
    ("vol1", "1", "Desi OG Legends", r"(hera pheri|baburao|babu bhaiya|25 din|150 rupiya|khopdi|utha le|50 rupay|gunda banega|aurat ka chakkar|aali re aali|raju|shyam|panvel|paisa hi paisa|scheme bata|tu samjha|line pe|ram nikla|kya karega jaan|chup bilkul|main kya karu|dhoti khol|ek aur kaam|tu ram)"),
    ("vol1", "2", "Welcome & Majnu Chaos", r"(welcome|majnu|uday|nana|miracle|golmaal|bhagam bhag|chup chup ke|hungama|khatta meetha|seh lenge|mandir ka ghanta|ja puch|bholi hai|lomdi|dhoti|beizzati|chabi kaha|raha nahi jata|do lana|bandya|aida samjha|film shooting|kon bhonk)"),
    ("vol1", "3", "Panchayat, CID & TV", r"(panchayat|binod|pradhan|sarpanch|gazab bezzati|cid|daya|gadbad|rapta|sahi pakde|anupama|big boss|bigboss|kapil|shark tank|ashneer|lallantop|3 idiots|chatur|jahanpanah|ashleel|explain|farhan|kuch baat thi|all is well|munna bhai|gandhi|sooryavansham)"),
    ("vol1", "4", "College Roast Mode", r"(abey saale|arey saale|tumse na ho|padhai|baap ko mat sikha|overacting|kharcha|baap dega|job chhod|upsc|chup kar|nikal yahan|kya kar raha hai|tujhe thakan|bak rahe ho|kya bola|matlab kuch bhi|dimag|bewakoof|idiot|stupid|noob|tharki|bholi|sambhal|tujhe|tera toh game|tu toh gaya|ab tu gaya|gaya kaam se)"),
    ("vol1", "5", "Sarcasm & Bezzati", r"(acting|hypocrisy|tejaswi|doglapan|chronology|mast joke|kya joke|kaisa laga|wah kya|waah|kya baat|baat to sahi|kuch jyada|bade khatarnak|alag hi level|kaise kaise log|kaun hai|kon hai|kaha se aate|kuch bhi|yahi nahi|abhi aur|mujhe fark|kaisi lagi|kya scene|are you comedy|sachai chupai|afwah|baat kuch)"),
    ("vol1", "6", "Lord Puneet & Viral", r"(puneet|arpit|carryminati|ayein|baigan|rajiv talwar|rajeev talwar|abhinav arora|upmanyu|zakir|pighal gaya|danish bhai|rj praveen|deepak sharma|technologia|technoloia|aura farming|no cap|pols aa|tadban|sheru|sahu viral|chaddi|100 rupya|2 lakh|ghee khatam|gelchod|dharam parivartan|sonam wangchuk|khali beating)"),
    ("vol1", "7", "Bollywood Reactions", r"(akshay|rajpal|paresh rawal|amrish puri|salman|srk|shahid|varun|emraan|emran|govinda|sanjay dutt|arjun kapoor|arjun rampal|katrina|ravi kishan|bobby|boddy|rajinikanth|fahad|aavesham|vijay|balakrishna|sunil shetty|sohail|johnny lever|anu malik|aag laga|manoj tiwari|kader|jackie|pookie|dcp|pankaj tripathi)"),
    ("vol1", "8", "Dark Desi & Edgy", r"(mirzapur|wasseypur|shabbash|gormint|ganja|heroine|cocaine|bawasir|per ghante|mujhe drugs|gali nahi|khatarnak|crime|apradh|neech|bhosdi|chala ja bdk|haat thari|chutiya|thappad|zinda pakadna|khud toh marega|maar re|saali|badi jawani|bechare ko|takleef|saala|bhai bahut|chup kuch keh|yaha nahi karte|bach gaya|dushman)"),
    ("vol1", "9", "Shock, Pain & Mood", r"(depression|chakkar|dhak dhak|thak gaya|ro nahi raha|dukh|mood nahi|mayus|toot gaya|crying|cry|kya julm|kya dekhna|savere savere|mujhe apni ghar|kya kar sakta|mujhse|bezzati|sharam|itni khushi|arey baap re|he bhagwan|hey bhagwan|hey prabhu|oh god|shock|paani pila|gareeb|gareebi|fakeer|fakir|pata nahi|data khatam|khel khatam)"),
    ("vol1", "10", "Desi Savage & Boss", r"(apun hi bhagwan|paisa hi paisa|paisa|money|rich|mai aa jau|hum alag|hila dala|aaiye dekhte|dekho ab mai|climax|shuru hote|majboori|aaj jeetenge|jeetenge|maza ayega|maza aayega|aaj ke zamane|hakikat|khatam tata|bye bye|sabar karo|ruko jara|abhi pata chalega|aaya na|naam ya daam|chalo boy|donny|savage|swag|gangsta|boss|banger|flex)"),

    # Vol 2 (Dark/Sigma, Global, Politics, Laughs, Animals, Squad, Klipy, Bonus)
    ("vol2", "1", "Sigma & Dark Villain", r"(homelander|bateman|walter|jesse|gus fring|saul|thomas shelby|oppenheimer|joker|thanos|gigachad|ryan gosling|batman stare|uncanny|troll face|andrew tate|tourner|rick and shane|ghost rider|tony stark|henry cavill|ben affleck|jake gyllenhaal|vegeta|ravan|raavan|evil|villain|monster|dark|sigma|bale|zombie)"),
    ("vol2", "2", "Global Meme Classics", r"(emotional damage|here we go again|coffin dance|fbi open up|robert weide|gta wasted|pedro pascal|bully maguire|gordon|idiot sandwich|huh cat|sad violin|to be continued|jojo|kermit|michael scott|the office|john cena|rick roll|rock eyebrow|vine boom|kevin hart|mr bean|few moments later|first half|hell nah|grandpa|brick wall|chinese guy|pizza bender|r kelly|nicki|james mcavoy|peter griffin|women$|nice$|noob|oh my god|bro what|gta 6|gta6|messi|ronaldo|nvidia)"),
    ("vol2", "3", "Netaji & News Memes", r"(modi|rahul gandhi|kejriwal|amit shah|nadda|yogi|jaishankar|meloni|gadkari|bjp|cjp|politician|parliament|election|media|bartan|lavanena|sab changa|jhoot bolo|jhooth|kirtan|tamil nadu|indonesia|under the water|melody|tanav|dhruv rathee|bharat|surakshit|news|arnab|lallantop|pakistani|amirliaquat|amir liaquat|maro mujhe maro|waqt badal|jazbaat|bhagwan kasam|program)"),
    ("vol2", "4", "Laughs & Chaos Sounds", r"(laugh|laughing|scream|yell|yelling|cry|crying|roar|clap|clapping|gasp|mad|rage|angry|shock|terrified|zias|baba ramdev|african|oprah|ksi|ishowspeed|speed|streamer|maza nahi|maza aaya|aaha|uff|wow|wah wah)"),
    ("vol2", "5", "Animals & Cursed Clips", r"(cat|dog|dogesh|monkey|gorilla|gorila|cow|donkey|horse|chicken|kangaroo|seal|dolphin|parrot|owl|chihuahua|buffalo|bhains|bull|naagin|skeleton|crocodile|kirby|beast|animal)"),
    ("vol2", "6", "Friends & Squad Chaos", r"(wedding|baraat|train|metro|highway|school|assembly|street food|paani puri|parkour|bomberman|ninja|hrithik|bruce lee|michael jackson|garba|dance|dancing|dancer|uncle|chacha|aunty|chachi|husband|wife|reelbaaj|birthday|cake|blast|fight|beating|slipper|tooth|eno|zomato|chapri|winter|diwali|kfc|macd|vpn|telegram|coffee|tea|chai|cereal|diljit|bhojpuria|jet spray|last seat|wheel chair|one legged|desi ilaj|security|drop)"),
    ("vol2", "7", "Klipy Sound Reactions", r"__KLIPY__"),
    ("vol2", "8", "College Bonus Legends", r".*"),
]

def emoji_for_title(title: str):
    t = title.lower()
    pairs = [
        (r"laugh|joke|majak|comedy|funny|hasi", ["😂", "🤣"]),
        (r"cry|dukh|depress|sad|ro |pain|toot|mayus|thak|tierd", ["😭", "💀"]),
        (r"angry|rage|gussa|thappad|khopdi|maar|slap|beat|fight|rapta|axe|knife", ["😡", "💥"]),
        (r"sigma|bateman|shelby|oppenheimer|homelander|walter|gus|thanos|boss|savage|attitude|bhagwan|gangsta|flex", ["🗿", "😎"]),
        (r"paisa|money|rich|25 din|150|100 rupya|2 lakh|rate", ["💸", "🤑"]),
        (r"shock|omg|oh my god|julm|baap re|gadbad|kya dekh|what|ayein|huh|confused", ["😱", "😳"]),
        (r"love|kiss|heart|pookie|pyar|pighal|lovely|thanks|melody", ["❤️", "😍"]),
        (r"dance|garba|baraat|vibing|party|dj|wedding|banger", ["🕺", "🔥"]),
        (r"cat|meow|dog|dogesh|monkey|gorilla|cow|chicken|owl|parrot|chihuahua|horse|buffalo", ["😹", "🐾"]),
        (r"dark|evil|villain|joker|ravan|skeleton|cocaine|ganja|drugs|bawasir|zombie|wasted|coffin", ["💀", "😈"]),
        (r"clap|wah|waah|shabbash|congrat|great|nice|yes|genius|tejaswi", ["👏", "🔥"]),
        (r"bye|khatam|tata|nikal|chala ja|goodbye|waving|here we go|moment", ["👋", "😂"]),
        (r"modi|rahul|kejriwal|amit|yogi|politician|gormint|chronology|doglapan", ["🇮🇳", "😂"]),
        (r"college|padhai|upsc|job|school|exam|class", ["📚", "💀"]),
    ]
    for pat, ems in pairs:
        if re.search(pat, t):
            return ems
    return ["😂", "🔥"]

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
    if w != 512 or h != 512:
        return False, f"dims={w}x{h}"
    if len(durs) <= 1:
        return False, f"frames={len(durs)}"
    if min(durs) < 8:
        return False, f"min_dur={min(durs)}"
    if sum(durs) > 10000:
        return False, f"total_dur={sum(durs)}"
    return True, f"{len(b)//1024}KB {len(durs)}f {sum(durs)}ms"

def validate_opus(path: Path):
    b = path.read_bytes()
    if len(b) == 0 or len(b) > 256 * 1024:
        return False, f"size={len(b)}"
    if not is_ogg_opus(b):
        return False, "not opus"
    dur = ogg_opus_duration_ms(b)
    if dur <= 0 or dur > 10000:
        return False, f"dur={dur}"
    return True, f"{len(b)//1024}KB {dur}ms"

def probe_media(path: Path):
    res = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "stream=codec_type,duration", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, timeout=20
    )
    if res.returncode != 0:
        return False, False, 0.0
    info = json.loads(res.stdout or "{}")
    streams = info.get("streams", [])
    has_v = any(s.get("codec_type") == "video" for s in streams)
    has_a = any(s.get("codec_type") == "audio" for s in streams)
    dur = 0.0
    try:
        dur = float(info.get("format", {}).get("duration", 0.0) or 0.0)
    except Exception:
        pass
    return has_v, has_a, dur

def check_audio_loudness(path: Path):
    # Ensure audio isn't dead silence
    res = subprocess.run(
        [FFMPEG, "-hide_banner", "-i", str(path), "-t", "9.5", "-af", "volumedetect", "-f", "null", "NUL"],
        capture_output=True, text=True, timeout=20
    )
    m = re.search(r"max_volume:\s*(-?\d+(?:\.\d+)?)\s*dB", res.stderr)
    if not m:
        return False
    return float(m.group(1)) > -55.0

def make_tray_icon(webp_path: Path, out_png: Path):
    im = Image.open(webp_path)
    im.seek(0)
    rgba = im.convert("RGBA")
    # Crop non-transparent bounding box to fill tray nicely
    bbox = rgba.getbbox()
    if bbox:
        cropped = rgba.crop(bbox)
    else:
        cropped = rgba
    # Center square crop
    cw, ch = cropped.size
    side = max(1, min(cw, ch))
    x0 = (cw - side) // 2
    y0 = (ch - side) // 2
    sq = cropped.crop((x0, y0, x0 + side, y0 + side)).resize((96, 96), Image.Resampling.LANCZOS)
    # Rounded mask
    mask = Image.new("L", (96, 96), 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle((2, 2, 93, 93), radius=18, fill=255)
    out = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    out.paste(sq, (0, 0), mask)
    draw2 = ImageDraw.Draw(out)
    draw2.rounded_rectangle((2, 2, 93, 93), radius=18, outline=(255, 255, 255, 220), width=3)
    out.save(out_png, "PNG", optimize=True)

def load_candidates():
    raw = json.load(open(SCRATCH / "catalog_raw.json", "r", encoding="utf-8"))
    yt_manifest = SCRATCH / "yt_memes" / "yt_manifest.json"
    if yt_manifest.exists():
        yt_items = json.load(open(yt_manifest, "r", encoding="utf-8"))
        # Prefer YouTube dark/sigma items at top
        raw = yt_items + raw

    # Extra dedup + safety filter
    STOP = {
        "meme", "memes", "template", "templates", "video", "free", "download",
        "funny", "hindi", "indian", "viral", "reel", "reels", "shorts", "youtube",
        "whatsapp", "status", "comedy", "reaction", "clip", "clips", "no",
        "watermark", "hd", "for", "editing", "with", "audio", "sound", "by",
        "the", "in", "of", "on", "to", "a", "and", "is", "ka", "ki", "ke", "ko",
        "hai", "ho", "raha", "rahe", "se", "me", "mein", "bhi", "ye", "yeh", "wo",
        "toh", "kya", "green", "screen", "greenscreen", "edit", "best", "trending",
        "popular", "copyright", "original", "full", "dialogue", "scene", "part", "new",
    }
    prio = {"youtube": 0, "memekosh": 1, "memeswala": 2, "memestube": 3, "klipy": 4}
    raw.sort(key=lambda x: (prio.get(x["source"], 9), len(x.get("title", ""))))

    out = []
    seen_k = set()
    for it in raw:
        t = (it.get("title") or "").strip()
        if not t or len(t) < 2 or BLOCK_RE.search(t) or BLOCK_RE.search(it.get("slug", "")):
            continue
        words = re.findall(r"[a-z0-9]+", t.lower())
        core = [w for w in words if w not in STOP]
        k = " ".join(core[:5]) if core else " ".join(words[:4])
        if len(k) < 3 or k in seen_k:
            continue
        seen_k.add(k)
        out.append(it)
    return out

def process_one(idx: int, item: dict):
    slug_clean = re.sub(r"[^a-z0-9]+", "_", item["slug"].lower()).strip("_")[:48]
    uid = f"s{idx:03d}_{slug_clean}"
    stage_dir = OUT_ROOT / "_pool"
    stage_dir.mkdir(parents=True, exist_ok=True)
    webp_out = stage_dir / f"{uid}.webp"
    opus_out = stage_dir / f"{uid}.opus"
    src_tmp = TMP_DL / f"{uid}.mp4"
    cleanup_src = False

    if webp_out.exists() and opus_out.exists():
        okw, _ = validate_anim_webp(webp_out)
        oko, _ = validate_opus(opus_out)
        if okw and oko:
            return {"ok": True, "item": item, "uid": uid, "webp": str(webp_out), "opus": str(opus_out), "cached": True, "md5": "cached"}

    try:
        if item.get("local_path") and os.path.exists(item["local_path"]):
            src_path = Path(item["local_path"])
        else:
            headers = dict(HDR)
            if item.get("referer"):
                headers["Referer"] = item["referer"]
            r = requests.get(item["url"], headers=headers, timeout=25, stream=True)
            if r.status_code != 200:
                return {"ok": False, "item": item, "reason": f"http_{r.status_code}"}
            ct = r.headers.get("content-type", "")
            total = 0
            with open(src_tmp, "wb") as f:
                for chunk in r.iter_content(chunk_size=65536):
                    if chunk:
                        total += len(chunk)
                        if total > 25 * 1024 * 1024:
                            return {"ok": False, "item": item, "reason": "too_large"}
                        f.write(chunk)
            if total < 8000:
                return {"ok": False, "item": item, "reason": "too_small"}
            src_path = src_tmp
            cleanup_src = True

        # Check md5 of first 128KB + filesize for fast exact dedup
        raw_sz = src_path.stat().st_size
        h = hashlib.md5()
        with open(src_path, "rb") as f:
            h.update(f.read(131072))
        h.update(str(raw_sz).encode())
        vhash = h.hexdigest()

        has_v, has_a, dur = probe_media(src_path)
        if not has_v or not has_a or dur < 0.35:
            return {"ok": False, "item": item, "reason": f"streams_v{has_v}_a{has_a}_d{dur:.2f}"}

        if not check_audio_loudness(src_path):
            return {"ok": False, "item": item, "reason": "silent_audio"}

        # Skip ultra-long compilations (> 35s) except maybe take first 8s? Better skip > 45s
        if dur > 45.0:
            return {"ok": False, "item": item, "reason": f"too_long_{dur:.1f}s"}

        # 1. Encode Opus audio (exact WhatsApp recommended filter chain, capped at 9.2s)
        aud_dur = min(dur, 9.2)
        af = "loudnorm,aresample=48000:async=1:first_pts=0"
        if dur > 9.2:
            af = f"afade=t=out:st={aud_dur-0.2:.2f}:d=0.2," + af
        r_aud = subprocess.run([
            FFMPEG, "-y", "-i", str(src_path), "-t", f"{aud_dur:.2f}", "-vn", "-ac", "1",
            "-af", af, "-c:a", "libopus", "-b:a", "32k", "-map_metadata", "-1", str(opus_out)
        ], capture_output=True, text=True, timeout=35)
        if r_aud.returncode != 0 or not opus_out.exists():
            return {"ok": False, "item": item, "reason": "opus_fail"}
        oko, omsg = validate_opus(opus_out)
        if not oko:
            opus_out.unlink(missing_ok=True)
            return {"ok": False, "item": item, "reason": f"opus_val_{omsg}"}

        # 2. Encode Animated WebP with adaptive quality/fps/duration <= 490 KB
        attempts = [
            (10, 48, 7.5),
            (10, 34, 7.5),
            (8, 32, 6.5),
            (8, 22, 5.5),
            (6, 20, 4.5),
            (5, 16, 4.0),
            (4, 12, 3.0),
        ]
        okw = False
        wmsg = ""
        for fps, q, max_d in attempts:
            vdur = min(dur, max_d)
            vf = f"fps={fps},scale=500:500:force_original_aspect_ratio=decrease,format=rgba,pad=512:512:(ow-iw)/2:(oh-ih)/2:color=0x00000000,setsar=1"
            r_vid = subprocess.run([
                FFMPEG, "-y", "-i", str(src_path), "-t", f"{vdur:.2f}",
                "-vf", vf, "-c:v", "libwebp_anim", "-lossless", "0", "-q:v", str(q),
                "-preset", "picture", "-loop", "0", "-an", "-fps_mode", "vfr", str(webp_out)
            ], capture_output=True, text=True, timeout=45)
            if r_vid.returncode == 0 and webp_out.exists():
                okw, wmsg = validate_anim_webp(webp_out)
                if okw and webp_out.stat().st_size <= 490 * 1024:
                    break
                okw = False
        if not okw:
            webp_out.unlink(missing_ok=True)
            opus_out.unlink(missing_ok=True)
            return {"ok": False, "item": item, "reason": f"webp_val_{wmsg}"}

        return {
            "ok": True, "item": item, "uid": uid,
            "webp": str(webp_out), "opus": str(opus_out),
            "md5": vhash, "wmsg": wmsg, "omsg": omsg,
        }
    except Exception as e:
        webp_out.unlink(missing_ok=True)
        opus_out.unlink(missing_ok=True)
        return {"ok": False, "item": item, "reason": f"exc_{str(e)[:40]}"}
    finally:
        if cleanup_src and src_tmp.exists():
            src_tmp.unlink(missing_ok=True)

def assign_packs(results):
    # Organize into 18 packs x 30 stickers = 540
    # First assign natural best-fit pack, then rebalance so every pack has exactly 30
    buckets = {f"{v}_{pid}": [] for v, pid, _, _ in PACK_DEFS}
    unassigned = []

    for r in results:
        it = r["item"]
        title = it["title"].lower()
        src = it["source"]
        placed = False
        if src == "klipy":
            if len(buckets["vol2_7"]) < 30:
                buckets["vol2_7"].append(r)
                placed = True
        if not placed:
            for v, pid, pname, pat in PACK_DEFS:
                if pat == "__KLIPY__" or pat == ".*":
                    continue
                if re.search(pat, title):
                    key = f"{v}_{pid}"
                    if len(buckets[key]) < 30:
                        buckets[key].append(r)
                        placed = True
                        break
        if not placed:
            unassigned.append(r)

    # Fill any pack under 30 from unassigned (preferring source-matching or leftover)
    for v, pid, pname, _ in PACK_DEFS:
        key = f"{v}_{pid}"
        while len(buckets[key]) < 30 and unassigned:
            buckets[key].append(unassigned.pop(0))

    # Build final packs manifest (only packs with 30 stickers; if last pack has <30, keep if >=3!)
    manifest = {"vol1": [], "vol2": []}
    for v, pid, pname, _ in PACK_DEFS:
        key = f"{v}_{pid}"
        stks = buckets[key][:30]
        if len(stks) < 3:
            continue
        pack_dir = OUT_ROOT / v / pid
        if pack_dir.exists():
            shutil.rmtree(pack_dir)
        pack_dir.mkdir(parents=True, exist_ok=True)

        entries = []
        for s_idx, r in enumerate(stks, 1):
            w_name = f"s{s_idx:02d}.webp"
            o_name = f"s{s_idx:02d}.opus"
            shutil.copy2(r["webp"], pack_dir / w_name)
            shutil.copy2(r["opus"], pack_dir / o_name)
            a11y = re.sub(r"\s+", " ", r["item"]["title"]).strip()[:200]
            entries.append({
                "image_file": w_name,
                "emojis": emoji_for_title(r["item"]["title"]),
                "accessibility_text": a11y,
                "sound_file": o_name,
            })
        make_tray_icon(pack_dir / "s01.webp", pack_dir / "tray.png")
        manifest[v].append({
            "identifier": pid,
            "name": pname,
            "publisher": "College Meme Sound Studio",
            "tray_image_file": "tray.png",
            "image_data_version": "1",
            "animated_sticker_pack": True,
            "publisher_email": "",
            "publisher_website": "",
            "privacy_policy_website": "",
            "license_agreement_website": "",
            "stickers": entries,
        })
    return manifest

def main():
    t0 = time.time()
    cands = load_candidates()
    print(f"Loaded {len(cands)} filtered, deduplicated candidate meme clips")

    ok_results = []
    seen_md5 = set()
    fails = {}

    with ThreadPoolExecutor(max_workers=6) as ex:
        futs = {ex.submit(process_one, i, it): i for i, it in enumerate(cands)}
        done = 0
        for f in as_completed(futs):
            done += 1
            res = f.result()
            if res["ok"]:
                md5 = res["md5"]
                if md5 != "cached" and md5 in seen_md5:
                    fails["dup_md5"] = fails.get("dup_md5", 0) + 1
                else:
                    if md5 != "cached":
                        seen_md5.add(md5)
                    ok_results.append(res)
            else:
                rk = res["reason"].split("_")[0]
                fails[rk] = fails.get(rk, 0) + 1
            if done % 25 == 0 or done == len(cands):
                print(f"Progress {done}/{len(cands)} | OK={len(ok_results)} | fails={fails} | elapsed={time.time()-t0:.0f}s", flush=True)
            # Stop early? No, process all to get the richest 540+! Actually cap at 560 good ones if we want speed.
            # Actually let's process ALL candidates so we have zero shortage of 540!

    print(f"\nCONVERSION DONE: {len(ok_results)} valid animated WebP+Opus sound stickers in {time.time()-t0:.0f}s")
    manifest = assign_packs(ok_results)

    for vol in ("vol1", "vol2"):
        cj = {
            "android_play_store_link": "",
            "ios_app_store_link": "",
            "sticker_packs": manifest[vol],
        }
        vdir = OUT_ROOT / vol
        vdir.mkdir(parents=True, exist_ok=True)
        with open(vdir / "contents.json", "w", encoding="utf-8") as f:
            json.dump(cj, f, indent=2, ensure_ascii=False)
        total_stks = sum(len(p["stickers"]) for p in manifest[vol])
        print(f"{vol.upper()}: {len(manifest[vol])} packs, {total_stks} sound stickers")
        for p in manifest[vol]:
            print(f"  Pack {p['identifier']}: {p['name']} ({len(p['stickers'])} stickers)")

    # Write final human-readable summary
    with open(OUT_ROOT / "summary.json", "w", encoding="utf-8") as f:
        json.dump({
            "total_converted": len(ok_results),
            "vol1_packs": len(manifest["vol1"]),
            "vol1_stickers": sum(len(p["stickers"]) for p in manifest["vol1"]),
            "vol2_packs": len(manifest["vol2"]),
            "vol2_stickers": sum(len(p["stickers"]) for p in manifest["vol2"]),
            "fails": fails,
        }, f, indent=2)

    # Clean pool dir? Keep until APK builds succeed!
    print("ALL ASSETS READY AT", OUT_ROOT)

if __name__ == "__main__":
    main()
