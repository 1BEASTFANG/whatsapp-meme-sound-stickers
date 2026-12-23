import json
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed

YTDLP = r"yt-dlp.exe"
FFMPEG_DIR = r""
FFPROBE = os.path.join(FFMPEG_DIR, "ffprobe.exe")
OLD_DIR = r"./_work\yt_memes"
OUT_DIR = r"./_work\yt_memes_av"
os.makedirs(OUT_DIR, exist_ok=True)

QUERIES = [
    ("homelander_im_better", "homelander I am better meme template short"),
    ("homelander_violin", "homelander staring disappointed meme template"),
    ("homelander_alright", "homelander it was perfect meme template"),
    ("bateman_headphones", "patrick bateman walking headphones meme template"),
    ("bateman_ooo", "patrick bateman ooo face meme template"),
    ("bateman_stare", "patrick bateman staring sigma meme template"),
    ("walter_falling", "walter white falling down crying meme template"),
    ("walter_say_my_name", "say my name breaking bad short clip"),
    ("walter_cook", "we need to cook jesse meme template"),
    ("jesse_science", "yeah science bitch breaking bad meme short"),
    ("gus_fring_tie", "gus fring fixing tie meme template"),
    ("saul_goodman_3d", "better call saul 3d meme template"),
    ("thomas_shelby_smoke", "thomas shelby smoking sigma meme template"),
    ("oppenheimer_stare", "cillian murphy oppenheimer stare meme template"),
    ("joker_society", "you get what you fucking deserve joker short clip"),
    ("thanos_impossible", "thanos impossible meme template"),
    ("thanos_do_it_myself", "fine Ill do it myself thanos meme template"),
    ("rock_eyebrow", "the rock eyebrow raise vine boom meme"),
    ("coffin_dance", "coffin dance meme short clip"),
    ("fbi_open_up", "fbi open up meme clip"),
    ("robert_weide", "directed by robert b weide meme template"),
    ("gta_wasted", "gta wasted meme short clip"),
    ("pedro_pascal_cry", "pedro pascal laughing then crying meme"),
    ("bully_maguire", "bully maguire dance meme short"),
    ("gordon_idiot_sandwich", "gordon ramsay idiot sandwich meme short"),
    ("gigachad_theme", "gigachad meme template short"),
    ("huh_cat", "huh cat meme template"),
    ("sad_violin", "sad violin meme short"),
    ("curb_end", "to be continued jojo meme template"),
    ("mirzapur_jalwa", "jalwa hai hamara mirzapur meme template"),
    ("mirzapur_munna", "mirzapur munna bhaiya meme template"),
    ("wasseypur_goli", "gangs of wasseypur meme template short"),
    ("wasseypur_hazrat", "hazrat hazrat wasseypur meme template"),
    ("wasseypur_chaabi", "chabi kaha hai gangs of wasseypur meme"),
    ("ashneer_doglapan", "bhai kya kar raha hai tu ashneer grover meme"),
    ("puneet_lord", "lord puneet superstar laughing meme template"),
    ("troll_face_sigma", "troll face dark sigma meme template"),
    ("andrew_tate_tourner", "tourner dans le vide meme template"),
    ("mr_incredible_uncanny", "mr incredible uncanny meme short"),
    ("kermit_tea", "but thats none of my business kermit meme"),
    ("michael_scott_no", "no god please no the office meme"),
    ("jonah_jameson_laugh", "j jonah jameson laughing meme short"),
    ("john_cena_sure", "are you sure about that john cena meme"),
    ("speed_bark", "ishowspeed meme funny screaming short"),
    ("ksi_laugh", "ksi laugh meme template short"),
    ("ryan_gosling_drive", "literally me ryan gosling drive meme"),
    ("batman_stare", "robert pattinson batman stare meme"),
    ("vine_boom_meme", "vine boom sound effect meme clip"),
    ("bruh_sound_meme", "bruh sound effect meme video"),
    ("directed_meme", "oh no no no laugh meme template"),
]

def has_both_streams(path):
    res = subprocess.run(
        [FFPROBE, "-v", "error", "-show_entries", "stream=codec_type", "-of", "json", path],
        capture_output=True, text=True, timeout=15
    )
    if res.returncode != 0:
        return False
    types = {s.get("codec_type") for s in json.loads(res.stdout or "{}").get("streams", [])}
    return "video" in types and "audio" in types

def dl_one(item):
    slug, query = item
    target = os.path.join(OUT_DIR, f"{slug}.mp4")
    if os.path.exists(target) and has_both_streams(target):
        return (slug, query, target, "cached")
    out_tpl = os.path.join(OUT_DIR, f"{slug}.%(ext)s")
    cmd = [
        YTDLP,
        f"ytsearch3:{query}",
        "--match-filter", "duration >= 1 & duration <= 20",
        "--max-downloads", "1",
        "--playlist-items", "1-3",
        "-f", "bestvideo[height<=480]+bestaudio/best[height<=480][acodec!=none]/18",
        "--merge-output-format", "mp4",
        "--no-warnings",
        "--quiet",
        "--no-playlist",
        "--socket-timeout", "12",
        "-o", out_tpl,
    ]
    try:
        subprocess.run(cmd, capture_output=True, text=True, timeout=50)
        for fn in os.listdir(OUT_DIR):
            if fn.startswith(slug + "."):
                full = os.path.join(OUT_DIR, fn)
                if os.path.getsize(full) > 10000 and has_both_streams(full):
                    return (slug, query, full, "ok")
                os.remove(full)
        return (slug, query, None, "no_av")
    except Exception as e:
        return (slug, query, None, f"err")

results = []
with ThreadPoolExecutor(max_workers=5) as ex:
    futs = [ex.submit(dl_one, it) for it in QUERIES]
    for f in as_completed(futs):
        r = f.result()
        results.append(r)
        print(f"[{r[3]}] {r[0]}", flush=True)

ok = [{"source": "youtube", "slug": f"yt_{s}", "title": s.replace("_", " ").title(), "local_path": p, "query": q} for s, q, p, st in results if p]
with open(os.path.join(OUT_DIR, "yt_manifest.json"), "w", encoding="utf-8") as f:
    json.dump(ok, f, indent=2)
print(f"\nDONE YouTube AV dark/sigma/global: {len(ok)}/{len(QUERIES)} WITH VIDEO+AUDIO")
shutil.rmtree(OLD_DIR, ignore_errors=True)
