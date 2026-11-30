#!/usr/bin/env python3
"""
Generiert für jede Trimory-Edition in src/data/editions.json zwei Cover-Varianten
mit Google Gemini Nano Banana 2.1 (gemini-nano-banana-2.1, Fallback gemini-3-pro-image):
1. Exakt 90°-drehsymmetrisches Cover (C4-Invarianz, identisch auf das einzelne Byte bei 0°, 90°, 180°, 270°)
2. Freies, bewusst nicht-symmetrisches Gemälde-Motiv (ohne Drehfaltung)
"""

import base64
import io
import json
import os
import re
import urllib.request
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

IMAGE_MODELS = [
    "gemini-nano-banana-2.1",
    "gemini-3-pro-image",
    "gemini-3.1-flash-image",
]

TARGET_SIZE = 1600  # Gerade Kantenlänge -> exakte 4-Quadranten-Orbit-Partition (677 DPI bei 60 mm!)


def get_api_keys() -> list[str]:
    keys = []
    if os.environ.get("GEMINI_API_KEY"):
        keys.append(os.environ["GEMINI_API_KEY"].strip())
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for p in [
        os.path.join(repo_root, ".env"),
        os.path.expanduser("~/.env"),
    ]:
        if os.path.exists(p):
            txt = open(p, encoding="utf-8", errors="ignore").read()
            for m in re.findall(r"AQ\.[A-Za-z0-9_\-\.]{30,}", txt):
                if m not in keys:
                    keys.append(m)
            for m in re.findall(r"AIza[A-Za-z0-9_\-]{30,}", txt):
                if m not in keys:
                    keys.append(m)
    return keys


def generate_raw_image(prompt: str, keys: list[str]) -> tuple[Image.Image, str]:
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
        },
    }
    data_bytes = json.dumps(payload).encode("utf-8")
    last_err = None

    for model in IMAGE_MODELS:
        for key in keys:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            req = urllib.request.Request(
                url,
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                data=data_bytes,
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                parts = res["candidates"][0]["content"]["parts"]
                for p in parts:
                    inline = p.get("inlineData") or {}
                    if inline.get("data"):
                        raw = base64.b64decode(inline["data"])
                        img = Image.open(io.BytesIO(raw)).convert("RGB")
                        return img, model
            except Exception as e:
                body = e.read().decode("utf-8", errors="ignore")[:180] if hasattr(e, "read") else str(e)
                last_err = f"{model}: {body}"
                continue
    raise RuntimeError(f"Bildgenerierung fehlgeschlagen: {last_err}")


def crop_square(img: Image.Image, size: int) -> Image.Image:
    w, h = img.size
    side = min(w, h)
    inset = int(side * 0.04)
    side_cropped = side - 2 * inset
    left = (w - side_cropped) // 2
    top = (h - side_cropped) // 2
    cropped = img.crop((left, top, left + side_cropped, top + side_cropped))
    return cropped.resize((size, size), Image.Resampling.LANCZOS)


def hex_to_rgb(hex_str: str) -> tuple[int, int, int]:
    h = hex_str.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def make_exact_c4_symmetric(img: Image.Image, accent_hex: str, gold_hex: str) -> Image.Image:
    """
    Erzeugt mittels global glatter Rotations-Partition der Eins ein nahtloses,
    gestochen scharfes und auf das einzelne Byte exakt 90°/180°/270°-drehsymmetrisches Cover.
    """
    arr = np.asarray(img, dtype=np.float64)
    n = arr.shape[0]
    assert n % 2 == 0, "Kantenlänge muss gerade sein für exakte C4-Orbits."
    half = n // 2
    c = (n - 1) / 2.0

    ii, jj = np.meshgrid(np.arange(n, dtype=np.float64), np.arange(n, dtype=np.float64), indexing="ij")
    dy = c - ii
    dx = jj - c
    r = np.sqrt(dx * dx + dy * dy)
    theta = np.arctan2(dy, dx)

    half_span = 0.38 * np.pi
    diff = np.angle(np.exp(1j * (theta - 0.25 * np.pi)))
    u = np.clip(np.abs(diff) / half_span, 0.0, 1.0)
    w_ang = (0.5 * (1.0 + np.cos(np.pi * u))) ** 2

    t_center = np.clip(r / 90.0, 0.0, 1.0)
    t_center = t_center * t_center * (3.0 - 2.0 * t_center)
    w0 = t_center * w_ang + (1.0 - t_center) * 0.25

    num = np.zeros((n, n, 3), dtype=np.float64)
    den = np.zeros((n, n, 1), dtype=np.float64)
    for k in range(4):
        wk = np.rot90(w0, k)[:, :, None]
        ak = np.rot90(arr, k)
        num += wk * ak
        den += wk

    blended = num / (den + 1e-12)

    edge_dist = np.minimum(np.minimum(ii, n - 1 - ii), np.minimum(jj, n - 1 - jj)) / float(half)
    vignette = 0.78 + 0.22 * np.clip(edge_dist / 0.16, 0.0, 1.0) ** 0.7
    accent_rgb = np.array(hex_to_rgb(accent_hex), dtype=np.float64)[None, None, :]
    blended = blended * vignette[:, :, None] + accent_rgb * (1.0 - vignette[:, :, None]) * 0.45

    u8 = np.clip(np.rint(blended), 0, 255).astype(np.uint8)
    overlay_img = Image.fromarray(u8)
    overlay_img = ImageEnhance.Contrast(overlay_img).enhance(1.05)

    draw = ImageDraw.Draw(overlay_img)
    gold_rgb = hex_to_rgb(gold_hex)
    m1 = int(n * 0.055)
    m2 = int(n * 0.072)
    draw.rectangle([m1, m1, n - 1 - m1, n - 1 - m1], outline=gold_rgb, width=4)
    draw.rectangle([m2, m2, n - 1 - m2, n - 1 - m2], outline=gold_rgb, width=2)

    d = int(n * 0.016)
    for cx, cy in [(m1, m1), (n - 1 - m1, m1), (n - 1 - m1, n - 1 - m1), (m1, n - 1 - m1)]:
        draw.polygon([(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)], fill=gold_rgb)

    chk = np.asarray(overlay_img, dtype=np.uint8).copy()
    q0 = chk[:half, :half].copy()
    chk[half:, :half] = np.rot90(q0, 1)
    chk[half:, half:] = np.rot90(q0, 2)
    chk[:half, half:] = np.rot90(q0, 3)

    for k in (1, 2, 3):
        if not np.array_equal(chk, np.rot90(chk, k)):
            raise AssertionError(f"C4-Symmetrie-Prüfung bei {k * 90}° fehlgeschlagen!")

    return Image.fromarray(chk)


def polish_free_back(img: Image.Image, accent_hex: str, gold_hex: str) -> Image.Image:
    arr = np.asarray(img, dtype=np.float64)
    n = arr.shape[0]
    half = n // 2
    ii, jj = np.meshgrid(np.arange(n, dtype=np.float64), np.arange(n, dtype=np.float64), indexing="ij")
    edge_dist = np.minimum(np.minimum(ii, n - 1 - ii), np.minimum(jj, n - 1 - jj)) / float(half)
    vignette = 0.80 + 0.20 * np.clip(edge_dist / 0.15, 0.0, 1.0) ** 0.7
    accent_rgb = np.array(hex_to_rgb(accent_hex), dtype=np.float64)[None, None, :]
    toned = arr * vignette[:, :, None] + accent_rgb * (1.0 - vignette[:, :, None]) * 0.42

    out_img = Image.fromarray(np.clip(np.rint(toned), 0, 255).astype(np.uint8))
    out_img = ImageEnhance.Contrast(out_img).enhance(1.05)

    draw = ImageDraw.Draw(out_img)
    gold_rgb = hex_to_rgb(gold_hex)
    m1 = int(n * 0.055)
    m2 = int(n * 0.072)
    draw.rectangle([m1, m1, n - 1 - m1, n - 1 - m1], outline=gold_rgb, width=4)
    draw.rectangle([m2, m2, n - 1 - m2, n - 1 - m2], outline=gold_rgb, width=2)

    d = int(n * 0.016)
    for cx, cy in [(m1, m1), (n - 1 - m1, m1), (n - 1 - m1, n - 1 - m1), (m1, n - 1 - m1)]:
        draw.polygon([(cx, cy - d), (cx + d, cy), (cx, cy + d), (cx - d, cy)], fill=gold_rgb)

    return out_img


def main():
    import sys
    force = "--force" in sys.argv
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    catalog_path = os.path.join(base_dir, "src", "data", "editions.json")
    editions_dir = os.path.join(base_dir, "public", "editions")
    os.makedirs(editions_dir, exist_ok=True)

    with open(catalog_path, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    keys = get_api_keys()
    if not keys:
        raise RuntimeError("Keine Gemini API-Keys gefunden!")

    for ed in catalog["editions"]:
        ed_id = ed["id"]

        png_path = os.path.join(editions_dir, f"{ed_id}-back.png")
        jpg_path = os.path.join(editions_dir, f"{ed_id}-back.jpg")
        if os.path.exists(png_path) and os.path.exists(jpg_path) and not force:
            print(f"[SKIP] Symmetrisches Cover {ed_id} existiert bereits.")
        else:
            print(f"[GEN] Erzeuge symmetrisches Cover für '{ed['title']}' ({ed_id}) ...")
            raw_img, used_model = generate_raw_image(ed["imagePrompt"], keys)
            sq_img = crop_square(raw_img, TARGET_SIZE)
            sym_img = make_exact_c4_symmetric(sq_img, ed["accentColor"], ed["accentGold"])
            sym_img.save(png_path, format="PNG", optimize=True)
            sym_img.save(jpg_path, format="JPEG", quality=94, subsampling=0)
            print(f"  -> Symmetrisch gespeichert ({used_model}): {png_path}")

        free_png_path = os.path.join(editions_dir, f"{ed_id}-back-unsymmetrisch.png")
        free_jpg_path = os.path.join(editions_dir, f"{ed_id}-back-unsymmetrisch.jpg")
        if os.path.exists(free_png_path) and os.path.exists(free_jpg_path) and not force:
            print(f"[SKIP] Unsymmetrisches Cover {ed_id} existiert bereits.")
        else:
            print(f"[GEN] Erzeuge nicht-symmetrisches Cover für '{ed['title']}' ({ed_id}) ...")
            raw_free, used_model = generate_raw_image(ed["imagePromptFree"], keys)
            sq_free = crop_square(raw_free, TARGET_SIZE)
            free_img = polish_free_back(sq_free, ed["accentColor"], ed["accentGold"])
            free_img.save(free_png_path, format="PNG", optimize=True)
            free_img.save(free_jpg_path, format="JPEG", quality=94, subsampling=0)
            print(f"  -> Unsymmetrisch gespeichert ({used_model}): {free_png_path}")


if __name__ == "__main__":
    main()
