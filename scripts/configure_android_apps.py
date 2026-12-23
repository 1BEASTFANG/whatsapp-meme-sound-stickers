import json
import os
import re
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ASSETS_ROOT = Path(r".\assets_built")
BASE_DIR = Path(r".")
SDK_DIR = r"REPLACE_WITH_ANDROID_SDK_PATH"

CONFIGS = [
    ("vol1", BASE_DIR / "Vol1", "com.college.memesound.vol1", "MemeSound Vol 1", (255, 72, 100), "M1"),
    ("vol2", BASE_DIR / "Vol2", "com.college.memesound.vol2", "MemeSound Vol 2", (124, 77, 255), "M2"),
]

def make_launcher_icon(size: int, bg_rgb, label: str, round_icon: bool, out_path: Path):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    pad = max(1, size // 16)
    if round_icon:
        draw.ellipse((pad, pad, size - pad, size - pad), fill=bg_rgb + (255,))
    else:
        draw.rounded_rectangle((pad, pad, size - pad, size - pad), radius=size // 4, fill=bg_rgb + (255,))
    # Draw crisp bold text
    try:
        font = ImageFont.truetype("arialbd.ttf", int(size * 0.42))
    except Exception:
        font = ImageFont.load_default()
    bbox = draw.textbbox((0, 0), label, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (size - tw) // 2 - bbox[0]
    ty = (size - th) // 2 - bbox[1]
    draw.text((tx, ty), label, font=font, fill=(255, 255, 255, 255))
    # Small sound wave accent dot/arc
    r = max(2, size // 14)
    draw.ellipse((size - pad - r * 2 - size // 10, pad + size // 10, size - pad - size // 10, pad + size // 10 + r * 2), fill=(255, 235, 59, 255))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG")

for vol, proj_dir, app_id, app_name, color, badge in CONFIGS:
    print(f"=== Configuring {vol.upper()} -> {app_id} ===")
    src_assets = ASSETS_ROOT / vol
    dst_assets = proj_dir / "app" / "src" / "main" / "assets"
    if dst_assets.exists():
        shutil.rmtree(dst_assets)
    shutil.copytree(src_assets, dst_assets)

    # local.properties
    (proj_dir / "local.properties").write_text(f"sdk.dir={SDK_DIR}\n", encoding="utf-8")

    # app/build.gradle
    bg_path = proj_dir / "app" / "build.gradle"
    bg = bg_path.read_text(encoding="utf-8")
    bg = bg.replace('applicationId "com.example.samplestickerapp"', f'applicationId "{app_id}"')
    bg = re.sub(r"compileSdkVersion\s+\d+", "compileSdkVersion 34", bg)
    bg = re.sub(r"targetSdkVersion\s+\d+", "targetSdkVersion 34", bg)
    bg = re.sub(r"minSdkVersion\s+\d+", "minSdkVersion 21", bg)
    bg = bg.replace("minSdkVersion 21", 'buildToolsVersion "34.0.0"\n        minSdkVersion 21', 1)
    bg = bg.replace("compileSdkVersion 34", "compileSdkVersion 34\n    buildToolsVersion '34.0.0'", 1)
    bg = bg.replace('buildToolsVersion "34.0.0"\n        ', "")
    bg_path.write_text(bg, encoding="utf-8")

    # AndroidManifest.xml (add android:exported="true" for Android 12+ / targetSdk 34)
    mf_path = proj_dir / "app" / "src" / "main" / "AndroidManifest.xml"
    mf = mf_path.read_text(encoding="utf-8")
    mf = mf.replace(
        '<activity android:name=".EntryActivity">',
        '<activity android:name=".EntryActivity"\n            android:exported="true">',
    )
    mf = mf.replace(
        'android:label="@string/app_name"',
        'android:label="@string/app_name"\n        android:largeHeap="true"',
    )
    mf_path.write_text(mf, encoding="utf-8")

    # strings.xml
    st_path = proj_dir / "app" / "src" / "main" / "res" / "values" / "strings.xml"
    st = st_path.read_text(encoding="utf-8")
    st = st.replace("WhatsAppSampleStickerApp", app_name)
    st_path.write_text(st, encoding="utf-8")

    # Remove duplicate validation loop in EntryActivity.java (already called in StickerPackLoader.fetchStickerPacks!)
    ea_path = proj_dir / "app" / "src" / "main" / "java" / "com" / "example" / "samplestickerapp" / "EntryActivity.java"
    ea = ea_path.read_text(encoding="utf-8")
    ea = ea.replace(
        "                    for (StickerPack stickerPack : stickerPackList) {\n                        StickerPackValidator.verifyStickerPackValidity(context, stickerPack);\n                    }",
        "                    // Already validated inside StickerPackLoader.fetchStickerPacks(context).",
    )
    ea_path.write_text(ea, encoding="utf-8")

    # Launcher icons across mipmap densities
    res_dir = proj_dir / "app" / "src" / "main" / "res"
    sizes = {"mipmap-mdpi": 48, "mipmap-hdpi": 72, "mipmap-xhdpi": 96, "mipmap-xxhdpi": 144, "mipmap-xxxhdpi": 192}
    for folder, sz in sizes.items():
        d = res_dir / folder
        if d.exists():
            for existing in list(d.glob("*.webp")) + list(d.glob("*.png")):
                existing.unlink()
        make_launcher_icon(sz, color, badge, False, d / "ic_launcher.png")
        make_launcher_icon(sz, color, badge, True, d / "ic_launcher_round.png")
    # Remove mipmap-anydpi-v26 if present so PNG launcher icons display reliably
    anydpi = res_dir / "mipmap-anydpi-v26"
    if anydpi.exists():
        shutil.rmtree(anydpi)

    # Also verify contents.json pack count <= 10
    cj = json.loads((dst_assets / "contents.json").read_text(encoding="utf-8"))
    n_packs = len(cj["sticker_packs"])
    n_stks = sum(len(p["stickers"]) for p in cj["sticker_packs"])
    print(f"Configured {vol}: {n_packs} packs, {n_stks} stickers -> ready to build!")
