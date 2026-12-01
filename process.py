#!/usr/bin/env python3
"""Make web copies of the photos: photos/*.jpg (1600px) and photos/mid/*.jpg (1200px, for phones) and photos/thumbs/*.jpg (600px).
All metadata (EXIF, GPS) is stripped. Originals are only read. Needs Pillow; HEIC and CR2 use macOS sips.
Run: python3 process.py
"""
import io, json, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageCms, ImageOps

ROOT = Path(__file__).parent
OUT = ROOT / "photos"
(OUT / "thumbs").mkdir(parents=True, exist_ok=True)
(OUT / "mid").mkdir(parents=True, exist_ok=True)
EXT = {".jpg", ".jpeg", ".png", ".heic", ".tif", ".tiff", ".cr2"}

def load(path):
    if path.suffix.lower() in {".heic", ".cr2"}:
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t) / "c.tif"
            subprocess.run(["sips", "-s", "format", "tiff", str(path), "--out", str(tmp)], check=True, capture_output=True)
            im = Image.open(tmp); im.load()
    else:
        im = Image.open(path); im.load()
    icc = im.info.get("icc_profile")
    im = ImageOps.exif_transpose(im)
    if im.mode != "RGB":
        im = im.convert("RGB")
    if icc:  # convert wide-gamut to sRGB before dropping the profile
        im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), ImageCms.createProfile("sRGB"), outputMode="RGB")
    if path.suffix.lower() == ".cr2":  # raw files render dim: lift them a little
        im = ImageOps.autocontrast(im, cutoff=0.5, preserve_tone=True).point([round(255 * (v / 255) ** 0.85) for v in range(256)] * 3)
    return im

def save(im, size, dest):
    im = im.copy(); im.thumbnail((size, size), Image.LANCZOS)
    clean = Image.new("RGB", im.size); clean.paste(im)  # fresh image carries no metadata
    clean.save(dest, "JPEG", quality=80, optimize=True, progressive=True)
    return clean.size

manifest = {}
for src in sorted(p for p in ROOT.iterdir() if p.is_file() and p.suffix.lower() in EXT):
    im = load(src)
    w, h = save(im, 1600, OUT / f"{src.stem}.jpg")
    save(im, 1200, OUT / "mid" / f"{src.stem}.jpg")
    save(im, 600, OUT / "thumbs" / f"{src.stem}.jpg")
    manifest[src.stem] = [w, h]
    print(src.name, w, h)
(OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))
print(len(manifest), "photos done")

# videos: 720p silent MP4 with metadata filtered out, plus a poster still (macOS avconvert and qlmanage)
VID = OUT / "video"
for src in sorted(p for p in ROOT.iterdir() if p.is_file() and p.suffix.lower() in {".mov", ".mp4", ".m4v"}):
    VID.mkdir(exist_ok=True)
    name = src.stem.lower().replace(" ", "-")
    dest = VID / f"{name}.mp4"
    if dest.exists() and dest.stat().st_mtime > src.stat().st_mtime:
        continue
    subprocess.run(["avconvert", "--preset", "Preset1280x720", "--source", str(src), "--output", str(dest), "--replace"], check=True, capture_output=True)
    # drop the sound track (tools/mute is built from tools/mute.swift: swiftc -O -o tools/mute tools/mute.swift)
    mute = ROOT / "tools" / "mute"
    if not mute.exists():
        subprocess.run(["swiftc", "-O", "-o", str(mute), str(ROOT / "tools" / "mute.swift")], check=True, capture_output=True)
    tmp = dest.with_suffix(".tmp.mp4")
    subprocess.run([str(mute), str(dest), str(tmp)], check=True, capture_output=True)
    tmp.replace(dest)
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(["qlmanage", "-t", "-s", "1280", "-o", t, str(dest)], check=True, capture_output=True)
        save(Image.open(Path(t) / f"{dest.name}.png").convert("RGB"), 1280, VID / f"{name}.jpg")
    print(src.name, "->", dest.name, round(dest.stat().st_size / 1e6, 1), "MB")
