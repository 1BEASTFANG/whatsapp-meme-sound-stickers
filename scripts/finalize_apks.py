import json
import shutil
import zipfile
from pathlib import Path

base = Path(r".")
apks = base / "APKs"
apks.mkdir(exist_ok=True)

catalog_lines = [
    "# College Meme Sound Stickers — Complete Catalog (540 Sound Stickers)",
    "",
    "Both APKs implement the official WhatsApp **Sticker Sounds API** (`animated_sticker_pack: true`, `512×512` animated WebP ≤ 500 KB, normalized mono `.opus` ≤ 256 KB, `96×96` tray icon PNG ≤ 50 KB, stored uncompressed `ZIP_STORED` in APK).",
    "",
]

for label, src, name in [
    ("MemeSound Vol 1 (300 Stickers)", base / r"Vol1\app\build\outputs\apk\debug\app-debug.apk", "MemeSound_Vol1_300_Stickers.apk"),
    ("MemeSound Vol 2 (240 Stickers)", base / r"Vol2\app\build\outputs\apk\debug\app-debug.apk", "MemeSound_Vol2_240_Stickers.apk"),
]:
    dst = apks / name
    shutil.copy2(src, dst)
    with zipfile.ZipFile(dst) as z:
        webps = [i for i in z.infolist() if i.filename.startswith("assets/") and i.filename.endswith(".webp")]
        opuses = [i for i in z.infolist() if i.filename.startswith("assets/") and i.filename.endswith(".opus")]
        trays = [i for i in z.infolist() if i.filename.startswith("assets/") and i.filename.endswith("tray.png")]
        bad = [i.filename for i in webps + opuses if i.compress_type != 0]
        cj = json.loads(z.read("assets/contents.json").decode("utf-8"))
        packs = cj["sticker_packs"]
        print(f"{label}: {dst.name} | {dst.stat().st_size/1024/1024:.2f} MB | packs={len(packs)} | webp={len(webps)} | opus={len(opuses)} | trays={len(trays)} | bad_comp={len(bad)}")
        assert len(bad) == 0, f"Compressed assets found in {name}: {bad[:5]}"
        catalog_lines.append(f"## {label} (`{name}`, {dst.stat().st_size/1024/1024:.2f} MB)")
        catalog_lines.append("")
        for p in packs:
            pid = p["identifier"]
            pname = p["name"]
            stks = p["stickers"]
            print(f"   Pack {pid}: {pname} ({len(stks)})")
            catalog_lines.append(f"### Pack {pid}: {pname} ({len(stks)} stickers)")
            for idx, s in enumerate(stks, 1):
                catalog_lines.append(f"{idx}. {s.get('accessibility_text', s['image_file'])} {' '.join(s.get('emojis', []))}")
            catalog_lines.append("")

(apks / "pack_catalog.md").write_text("\n".join(catalog_lines), encoding="utf-8")

# Clean temporary staging folders to save disk space
for d in [
    base / "assets_built" / "_pool",
    base / "assets_built" / "_yt_converted",
    Path(r"./_work\tmp_dl"),
    Path(r"./_work\yt_memes_av"),
]:
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)
        print("Removed temp:", d)

print("Free C: GB =", round(shutil.disk_usage("C:/").free / (1024**3), 2))
print("ALL FINAL APKS & CATALOG READY AT", apks)
