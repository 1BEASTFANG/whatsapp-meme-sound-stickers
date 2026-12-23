import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests

OUT = r"./_work\catalog_raw.json"
HDR = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
}

def clean_title(t):
    t = re.sub(r'\s+', ' ', t or '').strip()
    for suf in [
        "Free meme template download",
        "free meme template download",
        "Meme Template Download",
        "meme template download",
        "Meme Download",
        "meme download",
        "Video Meme Download",
        "video meme download",
        "Meme Template",
        "meme template",
        "Download",
    ]:
        if t.lower().endswith(suf.lower()):
            t = t[: -len(suf)].strip(" -|–—")
    return t

items = []

# 1. MemeKosh (183 clean MP4s)
print("=== Crawling MemeKosh ===")
try:
    mk_list = json.load(open(r"./_work\memekosh_list.json", "r", encoding="utf-8"))
    for url in mk_list:
        slug = url.split("/")[-1].replace(".mp4", "")
        title = slug.replace("-", " ").title()
        items.append({
            "source": "memekosh",
            "slug": slug,
            "title": title,
            "url": url,
            "referer": "https://memekosh.com/",
        })
    print(f"MemeKosh: {len(mk_list)} items")
except Exception as e:
    print("MemeKosh err:", e)

# 2. Klipy (50 clean MP4s)
print("=== Crawling Klipy ===")
try:
    rk = requests.get("https://klipy.com/clips", headers=HDR, timeout=20)
    tu = rk.text.replace('\\"', '"')
    clips = re.findall(r'"slug":"([^"]+)","title":"([^"]+)","file":\{"uuid":"[^"]+","url":"(https://static[0-9]*\.klipy\.com/[^"]+\.mp4)"', tu)
    seen_k = set()
    kc = 0
    for slug, title, url in clips:
        if slug not in seen_k:
            seen_k.add(slug)
            items.append({
                "source": "klipy",
                "slug": slug,
                "title": title,
                "url": url,
                "referer": "https://klipy.com/",
            })
            kc += 1
    print(f"Klipy: {kc} items")
except Exception as e:
    print("Klipy err:", e)

# 3. MemesWala (/meme/... pages from sitemap.xml)
print("=== Crawling MemesWala ===")
try:
    r_sm = requests.get("https://memeswala.in/sitemap.xml", headers=HDR, timeout=20)
    mw_meme_pages = sorted(set(re.findall(r"<loc>(https://www\.memeswala\.in/meme/\d+/[^<]+)</loc>", r_sm.text)))
    print(f"MemesWala meme pages found: {len(mw_meme_pages)}")

    def fetch_mw(page_url):
        try:
            r = requests.get(page_url, headers=HDR, timeout=15)
            tu = r.text.replace('\\"', '"')
            mp4s = re.findall(r'https://cdn\.memeswala\.in/meme-video/[^"\'\\<>]+\.mp4', tu)
            if not mp4s:
                return None
            # Prefer matching title inside og:title or JSON
            m_title = re.search(r'<title>([^<]+)</title>', r.text)
            title = m_title.group(1).split("|")[0].split("—")[0].strip() if m_title else page_url.split("/")[-1].replace("-", " ").title()
            # Make sure we grab the FIRST mediaUrl corresponding to this meme id
            meme_id = page_url.split("/meme/")[1].split("/")[0]
            m_obj = re.search(r'"id":' + meme_id + r',"title":"([^"]+)".{0,400}?"mediaUrl":"(https://cdn\.memeswala\.in/meme-video/[^"]+\.mp4)"', tu)
            if m_obj:
                title, mp4 = m_obj.group(1), m_obj.group(2)
            else:
                mp4 = mp4s[0]
            slug = page_url.split("/")[-1]
            return {
                "source": "memeswala",
                "slug": f"mw_{meme_id}_{slug[:40]}",
                "title": clean_title(title),
                "url": mp4,
                "referer": "https://www.memeswala.in/",
            }
        except Exception:
            return None

    mw_count = 0
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(fetch_mw, u) for u in mw_meme_pages]
        for fut in as_completed(futs):
            res = fut.result()
            if res:
                items.append(res)
                mw_count += 1
    print(f"MemesWala scraped: {mw_count} video items")
except Exception as e:
    print("MemesWala err:", e)

# 4. MemesTube (post-sitemap1.xml + post-sitemap2.xml)
print("=== Crawling MemesTube ===")
try:
    mt_pages = []
    for sm_url in ["https://memestube.co.in/post-sitemap1.xml", "https://memestube.co.in/post-sitemap2.xml"]:
        r_sm = requests.get(sm_url, headers=HDR, timeout=20)
        locs = re.findall(r"<loc>(https://memestube\.co\.in/[^<]+)</loc>", r_sm.text)
        mt_pages.extend([u for u in locs if u != "https://memestube.co.in/"])
    mt_pages = sorted(set(mt_pages))
    print(f"MemesTube post pages found: {len(mt_pages)}")

    def fetch_mt(page_url):
        try:
            r = requests.get(page_url, headers=HDR, timeout=15)
            mp4s = re.findall(r'(https?://memestube\.co\.in/wp-content/uploads/[^"\'\\<>?]+\.mp4)', r.text)
            if not mp4s:
                return None
            mp4 = mp4s[0].replace("http://", "https://")
            slug = page_url.rstrip("/").split("/")[-1]
            title = slug.replace("-meme-download", "").replace("-video-meme", "").replace("-download", "").replace("-", " ").title()
            return {
                "source": "memestube",
                "slug": f"mt_{slug[:45]}",
                "title": clean_title(title),
                "url": mp4,
                "referer": "https://memestube.co.in/",
            }
        except Exception:
            return None

    mt_count = 0
    with ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(fetch_mt, u) for u in mt_pages]
        for fut in as_completed(futs):
            res = fut.result()
            if res:
                items.append(res)
                mt_count += 1
    print(f"MemesTube scraped: {mt_count} video items")
except Exception as e:
    print("MemesTube err:", e)

# Deduplicate by exact URL
uniq = []
seen_url = set()
for it in items:
    if it["url"] not in seen_url:
        seen_url.add(it["url"])
        uniq.append(it)

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(uniq, f, indent=2, ensure_ascii=False)

by_src = {}
for it in uniq:
    by_src[it["source"]] = by_src.get(it["source"], 0) + 1
print(f"\nTOTAL UNIQUE CLEAN VIDEO MEMES: {len(uniq)} -> {by_src}")
print("Saved to", OUT)
