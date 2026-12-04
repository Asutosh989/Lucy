"""Encrypt the website's photos so the GitHub repo only ever holds unreadable files.

Reads every photo in final-photos/ (.webp, .jpg or .png), makes a 640px thumbnail of each,
encrypts both with AES-256-GCM, and writes them to site/photos/ as small script
files that the page decrypts in the browser. The key is the PHOTO_KEY line in
site/index.html; on the first run, a random key is generated and written there.

Usage (from the Lucy folder):
    python3 tools/encrypt_photos.py
Needs: pip install pillow cryptography
"""
import base64, io, os, re, secrets, shutil
from PIL import Image, ImageOps
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "final-photos")
OUT = os.path.join(ROOT, "site", "photos")
PAGE = os.path.join(ROOT, "site", "index.html")
THUMB, THUMB_Q = 640, 70

page = open(PAGE, encoding="utf-8").read()
m = re.search(r'const PHOTO_KEY = "([A-Za-z0-9+/=]*)";', page)
assert m, "PHOTO_KEY line not found in site/index.html"
if not m.group(1):
    key = secrets.token_bytes(32)
    page = page.replace(m.group(0), f'const PHOTO_KEY = "{base64.b64encode(key).decode()}";')
    open(PAGE, "w", encoding="utf-8").write(page)
    print("generated a new key and saved it into site/index.html")
else:
    key = base64.b64decode(m.group(1))
aes = AESGCM(key)

def write(name, data):
    iv = secrets.token_bytes(12)
    blob = base64.b64encode(iv + aes.encrypt(iv, data, None)).decode()
    with open(os.path.join(OUT, name + ".js"), "w") as f:
        f.write(f'__P("{name}","{blob}")')

shutil.rmtree(OUT, ignore_errors=True)
os.makedirs(OUT)
count = 0
for fn in sorted(os.listdir(SRC)):
    name, ext = os.path.splitext(fn)
    if ext.lower() not in (".webp", ".jpg", ".jpeg", ".png"):
        continue
    full = Image.open(os.path.join(SRC, fn))
    full = ImageOps.exif_transpose(full).convert("RGB")  # pixels only: drops EXIF/GPS from new photos
    full.thumbnail((1600, 1600), Image.LANCZOS)
    buf = io.BytesIO()
    full.save(buf, "WEBP", quality=74, method=6)
    raw = buf.getvalue() if ext.lower() != ".webp" else open(os.path.join(SRC, fn), "rb").read()
    im = full.copy()
    im.thumbnail((THUMB, THUMB), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "WEBP", quality=THUMB_Q, method=6)
    write(name, raw)
    write(name + ".t", buf.getvalue())
    count += 1
size = sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT))
print(f"encrypted {count} photos -> site/photos ({size / 1e6:.1f} MB)")
