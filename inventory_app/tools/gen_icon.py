from PIL import Image, ImageDraw, ImageFont
from pathlib import Path

OUT = Path(__file__).parent.parent / "assets"
OUT.mkdir(parents=True, exist_ok=True)
ICO = OUT / "inventory_icon.ico"

# create simple icon (multiple sizes)
sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
images = []
for s in sizes:
    img = Image.new("RGBA", s, (30, 144, 255, 255))
    d = ImageDraw.Draw(img)
    # draw box and text
    margin = int(s[0] * 0.12)
    d.rectangle(
        [margin, margin, s[0] - margin, s[1] - margin], fill=(255, 255, 255, 255)
    )
    # text
    try:
        f: ImageFont.FreeTypeFont = ImageFont.truetype("arial.ttf", int(s[0] * 0.5))
    except Exception:
        # fallback default font can be a different ImageFont type
        f = ImageFont.load_default()  # type: ignore[assignment]
    # compute text bbox
    try:
        bbox = d.textbbox((0, 0), "S", font=f)
        w = bbox[2] - bbox[0]
        h = bbox[3] - bbox[1]
    except Exception:
        # fallback: use font.getsize which is widely supported
        try:
            # Some font types may not expose a statically-known getsize method
            w_h = getattr(f, "getsize", None)
            if callable(w_h):
                w, h = w_h("S")
            else:
                # last resort: approximate using size
                w, h = (int(s[0] * 0.5), int(s[1] * 0.5))
        except Exception:
            w, h = (int(s[0] * 0.5), int(s[1] * 0.5))
    d.text(((s[0] - w) / 2, (s[1] - h) / 2), "S", font=f, fill=(30, 144, 255, 255))
    images.append(img)

images[0].save(ICO, sizes=[(x[0], x[1]) for x in sizes])
print("Wrote", ICO)
