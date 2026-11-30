#!/usr/bin/env python3
"""
Erzeugt für alle Psychery-Editionen druckfertige Dateien ohne Schnittmarken/Druckränder,
bei denen Vorder- und Rückseite immer exakt zusammenpassen und alle Hauptbegriffe
über sämtliche Editionen hinweg in exakt derselben großen Display-Schriftgröße gesetzt sind.
Jede Edition erhält zudem ihre eigene Varianten-Startkarte mit QR-Code `https://psychery.alegro.ag/?v=<id>`,
mit der sich der Scanner automatisch auf die jeweilige Spielvariante (`cardsPerSet`, z. B. 2er-, 3er- oder 4er-Sets) einstellt.

Pro Edition unter public/druckdaten/<id>/:
1. <id>-einzelkarten-duplex-60x60mm.pdf (+ -unsymmetrisch)
2. <id>-sammelbogen-a4-duplex.pdf (+ -unsymmetrisch)
3. <id>-startkarte-variante-60x60mm.pdf (+ -unsymmetrisch)
4. <id>-einzelbilder-1200px.zip (beide Cover + Varianten-Startkarte + alle Vorderseiten in 1200x1200 px)
5. einzelkarten-png/ & sammelboegen-a4-png/
"""

import base64
import html
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
import qrcode
from PIL import Image, ImageDraw, ImageFont

PX_SIZE = 1200  # 1200x1200 px = 508 DPI bei 60x60 mm!


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def compute_uniform_word_font_size(words: list[str], font_path: str, max_width_px: int) -> int:
    """Bestimmt die größte Schriftgröße, in der JEDES Wort einzeilig innerhalb max_width_px passt."""
    best_size = 40
    for sz in range(40, 220):
        fnt = ImageFont.truetype(font_path, sz)
        widest = 0
        for w in words:
            bbox = fnt.getbbox(w)
            width = bbox[2] - bbox[0]
            if width > widest:
                widest = width
        if widest <= max_width_px:
            best_size = sz
        else:
            break
    return best_size


def wrap_explanation(text: str, fnt: ImageFont.FreeTypeFont, max_width_px: int) -> list[str]:
    words = text.split()
    lines = []
    curr = ""
    for w in words:
        test = f"{curr} {w}".strip()
        bbox = fnt.getbbox(test)
        if (bbox[2] - bbox[0]) <= max_width_px or not curr:
            curr = test
        else:
            lines.append(curr)
            curr = w
    if curr:
        lines.append(curr)
    return lines


def make_qr_matrix(url: str) -> list[list[bool]]:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=1,
        border=0,
    )
    qr.add_data(url)
    qr.make(fit=True)
    return qr.get_matrix()


def qr_matrix_to_svg_data_uri(matrix: list[list[bool]], ink_hex: str) -> str:
    n = len(matrix)
    rects = []
    for r, row in enumerate(matrix):
        c = 0
        while c < n:
            if row[c]:
                start = c
                while c < n and row[c]:
                    c += 1
                rects.append(f'<rect x="{start}" y="{r}" width="{c - start}" height="1"/>')
            else:
                c += 1
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n} {n}" shape-rendering="crispEdges">'
        f'<g fill="{ink_hex}">{"".join(rects)}</g></svg>'
    )
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def render_front_png(
    word: str,
    explanation: str,
    qr_url: str,
    bg_hex: str,
    ink_hex: str,
    accent_hex: str,
    gold_hex: str,
    word_font: ImageFont.FreeTypeFont,
    expl_font: ImageFont.FreeTypeFont,
    is_rule_card: bool = False,
) -> Image.Image:
    bg_rgb = hex_to_rgb(bg_hex)
    ink_rgb = hex_to_rgb(ink_hex)
    accent_rgb = hex_to_rgb(accent_hex)
    gold_rgb = hex_to_rgb(gold_hex)

    img = Image.new("RGB", (PX_SIZE, PX_SIZE), bg_rgb)
    draw = ImageDraw.Draw(img)

    # Edler Doppelrahmen ohne Schnittmarken
    m1 = int(PX_SIZE * 0.065)
    m2 = int(PX_SIZE * 0.080)
    draw.rectangle([m1, m1, PX_SIZE - 1 - m1, PX_SIZE - 1 - m1], outline=accent_rgb, width=3)
    draw.rectangle([m2, m2, PX_SIZE - 1 - m2, PX_SIZE - 1 - m2], outline=gold_rgb, width=2)

    # Eck-Rauten
    d = 12
    for cx_c, cy_c in [(m1, m1), (PX_SIZE - 1 - m1, m1), (PX_SIZE - 1 - m1, PX_SIZE - 1 - m1), (m1, PX_SIZE - 1 - m1)]:
        draw.polygon([(cx_c, cy_c - d), (cx_c + d, cy_c), (cx_c, cy_c + d), (cx_c - d, cy_c)], fill=gold_rgb)

    # Zeitloses Psychery-Ornament oben
    top_y = int(PX_SIZE * 0.142)
    cx = PX_SIZE // 2
    draw.line([(cx - 82, top_y), (cx - 22, top_y)], fill=gold_rgb, width=2)
    draw.line([(cx + 22, top_y), (cx + 82, top_y)], fill=gold_rgb, width=2)
    draw.polygon([(cx, top_y - 10), (cx + 10, top_y), (cx, top_y + 10), (cx - 10, top_y)], fill=accent_rgb)

    # Hauptbegriff in einheitlicher Schriftgröße
    word_center_y = int(PX_SIZE * 0.305)
    draw.text((cx, word_center_y), word, font=word_font, fill=accent_rgb if is_rule_card else ink_rgb, anchor="mm")

    # Feiner Trenner unter dem Begriff
    div_y = int(PX_SIZE * 0.422)
    draw.line([(cx - 110, div_y), (cx + 110, div_y)], fill=gold_rgb, width=2)
    draw.ellipse([cx - 4, div_y - 4, cx + 4, div_y + 4], fill=accent_rgb)

    # Kurze Erklärung darunter
    lines = wrap_explanation(explanation, expl_font, int(PX_SIZE * 0.76))
    line_h = int(expl_font.size * 1.34)
    total_h = (len(lines) - 1) * line_h
    start_y = int(PX_SIZE * 0.540) - total_h // 2
    for i, ln in enumerate(lines):
        draw.text((cx, start_y + i * line_h), ln, font=expl_font, fill=accent_rgb, anchor="mm")

    # Scharfer QR-Code unten mittig
    matrix = make_qr_matrix(qr_url)
    mods = len(matrix)
    scale = 228 // mods
    qr_px = mods * scale
    qx0 = (PX_SIZE - qr_px) // 2
    qy0 = int(PX_SIZE * 0.862) - qr_px
    for r, row in enumerate(matrix):
        for c, val in enumerate(row):
            if val:
                x1 = qx0 + c * scale
                y1 = qy0 + r * scale
                draw.rectangle([x1, y1, x1 + scale - 1, y1 + scale - 1], fill=ink_rgb)

    return img


def font_file_to_data_uri(path: str, mime: str = "font/ttf") -> str:
    b64 = base64.b64encode(open(path, "rb").read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def image_file_to_data_uri(path: str, mime: str = "image/png") -> str:
    b64 = base64.b64encode(open(path, "rb").read()).decode("ascii")
    return f"data:{mime};base64,{b64}"


def chrome_html_to_pdf(html_str: str, out_pdf_path: str):
    os.makedirs(os.path.dirname(out_pdf_path), exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".html", mode="w", encoding="utf-8", delete=False) as tf:
        tf.write(html_str)
        html_path = tf.name
    tmp_pdf = out_pdf_path + ".tmp.pdf"
    try:
        subprocess.run(
            [
                "/usr/bin/google-chrome",
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--no-pdf-header-footer",
                f"--print-to-pdf={tmp_pdf}",
                f"file://{html_path}",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        os.replace(tmp_pdf, out_pdf_path)
    finally:
        if os.path.exists(html_path):
            os.remove(html_path)


def build_card_front_svg_snippet(
    word: str,
    explanation: str,
    qr_svg_uri: str,
    bg_hex: str,
    ink_hex: str,
    accent_hex: str,
    gold_hex: str,
    word_pt_mm: float,
    expl_pt_mm: float,
    is_rule_card: bool = False,
) -> str:
    word_color = accent_hex if is_rule_card else ink_hex
    return f"""
    <div class="card-face card-front" style="background:{bg_hex}; color:{ink_hex}; --accent:{accent_hex}; --gold:{gold_hex};">
      <div class="frame-outer"></div>
      <div class="frame-inner"></div>
      <span class="corner tl"></span><span class="corner tr"></span><span class="corner br"></span><span class="corner bl"></span>
      <div class="top-ornament"><span class="line"></span><span class="gem"></span><span class="line"></span></div>
      <div class="word-zone" style="font-size:{word_pt_mm:.3f}mm; color:{word_color};">{html.escape(word)}</div>
      <div class="mid-divider"><span class="dot"></span></div>
      <div class="expl-zone" style="font-size:{expl_pt_mm:.3f}mm; color:{accent_hex};">{html.escape(explanation)}</div>
      <div class="qr-zone"><img src="{qr_svg_uri}" alt="" /></div>
    </div>
    """


COMMON_CARD_CSS = """
  * { box-sizing: border-box; margin: 0; padding: 0; -webkit-print-color-adjust: exact !important; print-color-adjust: exact !important; }
  .card-face {
    width: 60mm;
    height: 60mm;
    position: relative;
    overflow: hidden;
  }
  .card-back img {
    width: 60mm;
    height: 60mm;
    display: block;
    object-fit: cover;
  }
  .frame-outer {
    position: absolute;
    inset: 3.9mm;
    border: 0.22mm solid var(--accent);
    pointer-events: none;
  }
  .frame-inner {
    position: absolute;
    inset: 4.8mm;
    border: 0.14mm solid var(--gold);
    pointer-events: none;
  }
  .corner {
    position: absolute;
    width: 1.1mm;
    height: 1.1mm;
    background: var(--gold);
    transform: translate(-50%, -50%) rotate(45deg);
  }
  .corner.tl { top: 3.9mm; left: 3.9mm; }
  .corner.tr { top: 3.9mm; left: 56.1mm; }
  .corner.br { top: 56.1mm; left: 56.1mm; }
  .corner.bl { top: 56.1mm; left: 3.9mm; }
  .top-ornament {
    position: absolute;
    top: 8.4mm;
    left: 0;
    right: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 1.4mm;
  }
  .top-ornament .line {
    width: 3.2mm;
    height: 0.15mm;
    background: var(--gold);
  }
  .top-ornament .gem {
    width: 0.95mm;
    height: 0.95mm;
    background: var(--accent);
    transform: rotate(45deg);
  }
  .word-zone {
    position: absolute;
    top: 13.5mm;
    left: 5.5mm;
    right: 5.5mm;
    height: 11.5mm;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    font-family: 'PsycheryDisplay', serif;
    font-weight: 700;
    letter-spacing: 0.01em;
    white-space: nowrap;
    line-height: 1;
  }
  .mid-divider {
    position: absolute;
    top: 25.6mm;
    left: 50%;
    transform: translateX(-50%);
    width: 11.5mm;
    height: 0.16mm;
    background: var(--gold);
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .mid-divider .dot {
    width: 0.6mm;
    height: 0.6mm;
    border-radius: 50%;
    background: var(--accent);
  }
  .expl-zone {
    position: absolute;
    top: 27.6mm;
    left: 6.8mm;
    right: 6.8mm;
    height: 12.2mm;
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    font-family: 'PsycherySub', serif;
    font-style: normal;
    line-height: 1.32;
  }
  .qr-zone {
    position: absolute;
    bottom: 7.2mm;
    left: 50%;
    transform: translateX(-50%);
    width: 11.4mm;
    height: 11.4mm;
  }
  .qr-zone img {
    width: 100%;
    height: 100%;
    display: block;
    image-rendering: pixelated;
  }
"""


def main():
    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    catalog_path = os.path.join(base_dir, "src", "data", "editions.json")
    fonts_dir = os.path.join(base_dir, "public", "fonts")
    editions_dir = os.path.join(base_dir, "public", "editions")
    druck_root = os.path.join(base_dir, "public", "druckdaten")
    os.makedirs(druck_root, exist_ok=True)

    with open(catalog_path, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    base_url = catalog["baseUrl"].rstrip("/")
    bold_font_path = os.path.join(fonts_dir, "NotoSerifDisplay-Bold.ttf")
    sub_font_path = os.path.join(fonts_dir, "Lora.ttf")

    all_words = []
    for ed in catalog["editions"]:
        for grp in ed["groups"]:
            for c in grp["cards"]:
                all_words.append(c["word"])
        if ed.get("variantCard"):
            all_words.append(ed["variantCard"]["word"])

    word_px = compute_uniform_word_font_size(all_words, bold_font_path, int(PX_SIZE * 0.78))
    expl_px = 41

    word_mm = (word_px / 20.0) * 0.96
    expl_mm = expl_px / 20.0

    print(
        f"Einheitliche Hauptwort-Schriftgröße über alle {len(all_words)} Karten: "
        f"{word_px}px (1200px-Canvas) = {word_mm:.2f}mm ({word_mm * 2.83465:.1f}pt bei 60x60mm)!"
    )

    word_font = ImageFont.truetype(bold_font_path, word_px)
    expl_font = ImageFont.truetype(sub_font_path, expl_px)

    bold_uri = font_file_to_data_uri(bold_font_path)
    sub_uri = font_file_to_data_uri(sub_font_path)

    font_face_css = f"""
      @font-face {{ font-family: 'PsycheryDisplay'; src: url('{bold_uri}') format('truetype'); font-weight: 700; font-style: normal; }}
      @font-face {{ font-family: 'PsycherySub'; src: url('{sub_uri}') format('truetype'); font-weight: 400; font-style: normal; }}
    """

    manifest = []

    for ed in catalog["editions"]:
        ed_id = ed["id"]
        ed_out_dir = os.path.join(druck_root, ed_id)
        os.makedirs(ed_out_dir, exist_ok=True)

        back_png_path = os.path.join(editions_dir, f"{ed_id}-back.png")
        free_back_png_path = os.path.join(editions_dir, f"{ed_id}-back-unsymmetrisch.png")
        if not os.path.exists(back_png_path):
            raise FileNotFoundError(f"Symmetrisches Cover fehlt: {back_png_path}")
        if not os.path.exists(free_back_png_path):
            raise FileNotFoundError(f"Unsymmetrisches Cover fehlt: {free_back_png_path}")

        back_uri = image_file_to_data_uri(back_png_path, "image/png")
        free_back_uri = image_file_to_data_uri(free_back_png_path, "image/png")

        cards = []
        for grp in ed["groups"]:
            for c in grp["cards"]:
                cards.append({**c, "isRule": False, "qrUrl": f"{base_url}/?c={c['code']}"})

        vc = ed.get("variantCard")
        include_vc_in_sheets = bool(ed.get("includeVariantCardInSheets", False))
        if vc and include_vc_in_sheets:
            cards.append({
                "word": vc["word"],
                "explanation": vc["explanation"],
                "isRule": True,
                "qrUrl": vc["qrUrl"],
            })

        single_png_dir = os.path.join(ed_out_dir, "einzelkarten-png")
        a4_png_dir = os.path.join(ed_out_dir, "sammelboegen-a4-png")
        if os.path.exists(single_png_dir):
            shutil.rmtree(single_png_dir)
        if os.path.exists(a4_png_dir):
            shutil.rmtree(a4_png_dir)
        os.makedirs(single_png_dir, exist_ok=True)
        os.makedirs(a4_png_dir, exist_ok=True)

        zip_name = f"{ed_id}-einzelbilder-1200px.zip"
        zip_path = os.path.join(ed_out_dir, zip_name)
        back_img_1200 = Image.open(back_png_path).convert("RGB").resize((PX_SIZE, PX_SIZE), Image.Resampling.LANCZOS)
        free_back_img_1200 = Image.open(free_back_png_path).convert("RGB").resize((PX_SIZE, PX_SIZE), Image.Resampling.LANCZOS)

        back_img_1200.save(os.path.join(single_png_dir, "00_cover_symmetrisch.png"), format="PNG", optimize=True)
        free_back_img_1200.save(os.path.join(single_png_dir, "00_cover_unsymmetrisch.png"), format="PNG", optimize=True)

        variant_front_snippet = None
        if vc:
            vc_png = render_front_png(
                word=vc["word"],
                explanation=vc["explanation"],
                qr_url=vc["qrUrl"],
                bg_hex=ed["cardBg"],
                ink_hex=ed["cardInk"],
                accent_hex=ed["accentColor"],
                gold_hex=ed["accentGold"],
                word_font=word_font,
                expl_font=expl_font,
                is_rule_card=True,
            )
            vc_png_path = os.path.join(single_png_dir, "00_startkarte_variante.png")
            vc_png.save(vc_png_path, format="PNG", optimize=True)
            vc_qr_svg = qr_matrix_to_svg_data_uri(make_qr_matrix(vc["qrUrl"]), ed["cardInk"])
            variant_front_snippet = build_card_front_svg_snippet(
                word=vc["word"],
                explanation=vc["explanation"],
                qr_svg_uri=vc_qr_svg,
                bg_hex=ed["cardBg"],
                ink_hex=ed["cardInk"],
                accent_hex=ed["accentColor"],
                gold_hex=ed["accentGold"],
                word_pt_mm=word_mm,
                expl_pt_mm=expl_mm,
                is_rule_card=True,
            )

        front_snippets = []
        front_png_images: list[Image.Image] = []

        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.write(os.path.join(single_png_dir, "00_cover_symmetrisch.png"), arcname="00_cover_symmetrisch.png")
            zf.write(os.path.join(single_png_dir, "00_cover_unsymmetrisch.png"), arcname="00_cover_unsymmetrisch.png")
            if vc:
                zf.write(os.path.join(single_png_dir, "00_startkarte_variante.png"), arcname="00_startkarte_variante.png")

            for idx, c in enumerate(cards, start=1):
                qr_url = c["qrUrl"]
                png_img = render_front_png(
                    word=c["word"],
                    explanation=c["explanation"],
                    qr_url=qr_url,
                    bg_hex=ed["cardBg"],
                    ink_hex=ed["cardInk"],
                    accent_hex=ed["accentColor"],
                    gold_hex=ed["accentGold"],
                    word_font=word_font,
                    expl_font=expl_font,
                    is_rule_card=c["isRule"],
                )
                front_png_images.append(png_img)
                safe_word = (
                    "startkarte_variante"
                    if c["isRule"]
                    else c["word"].lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss")
                )
                card_png_name = f"{idx:02d}_{safe_word}.png"
                card_png_path = os.path.join(single_png_dir, card_png_name)
                png_img.save(card_png_path, format="PNG", optimize=True)
                zf.write(card_png_path, arcname=card_png_name)

                qr_svg_uri = qr_matrix_to_svg_data_uri(make_qr_matrix(qr_url), ed["cardInk"])
                front_snippets.append(
                    build_card_front_svg_snippet(
                        word=c["word"],
                        explanation=c["explanation"],
                        qr_svg_uri=qr_svg_uri,
                        bg_hex=ed["cardBg"],
                        ink_hex=ed["cardInk"],
                        accent_hex=ed["accentColor"],
                        gold_hex=ed["accentGold"],
                        word_pt_mm=word_mm,
                        expl_pt_mm=expl_mm,
                        is_rule_card=c["isRule"],
                    )
                )

        # DIN-A4-Sammelbögen (2480 x 3508 px = 300 DPI)
        A4_W, A4_H = 2480, 3508
        CARD_A4 = 708  # 60 mm bei 300 DPI
        X0 = (A4_W - 2 * CARD_A4) // 2
        Y0 = (A4_H - 4 * CARD_A4) // 2

        for sheet_idx, chunk_start in enumerate(range(0, len(front_png_images), 8), start=1):
            sheet_img = Image.new("RGB", (A4_W, A4_H), (255, 255, 255))
            for pos, card_img in enumerate(front_png_images[chunk_start:chunk_start + 8]):
                col = pos % 2
                row = pos // 2
                resized = card_img.resize((CARD_A4, CARD_A4), Image.Resampling.LANCZOS)
                sheet_img.paste(resized, (X0 + col * CARD_A4, Y0 + row * CARD_A4))
            sheet_img.save(os.path.join(a4_png_dir, f"bogen_{sheet_idx:02d}_vorderseite_qr.png"), format="PNG", optimize=True)

        for b_label, b_src in [("symmetrisch", back_img_1200), ("unsymmetrisch", free_back_img_1200)]:
            back_sheet = Image.new("RGB", (A4_W, A4_H), (255, 255, 255))
            b_tile = b_src.resize((CARD_A4, CARD_A4), Image.Resampling.LANCZOS)
            for pos in range(8):
                col = pos % 2
                row = pos // 2
                back_sheet.paste(b_tile, (X0 + col * CARD_A4, Y0 + row * CARD_A4))
            back_sheet.save(os.path.join(a4_png_dir, f"bogen_00_cover_{b_label}.png"), format="PNG", optimize=True)

        def write_variant_pdfs(variant_back_uri: str, suffix: str) -> tuple[str, str, str | None]:
            s_pdf_name = f"{ed_id}-einzelkarten-duplex{suffix}-60x60mm.pdf"
            s_pdf_path = os.path.join(ed_out_dir, s_pdf_name)
            s_pages_html = []
            b_face_html = f'<div class="card-face card-back"><img src="{variant_back_uri}" alt="" /></div>'
            for snip in front_snippets:
                s_pages_html.append(f'<div class="single-page">{snip}</div>')
                s_pages_html.append(f'<div class="single-page">{b_face_html}</div>')

            s_doc = f"""<!doctype html><html lang="de"><head><meta charset="utf-8"><style>
              {font_face_css}
              @page {{ size: 60mm 60mm; margin: 0; }}
              html, body {{ width: 60mm; margin: 0; padding: 0; }}
              {COMMON_CARD_CSS}
              .single-page {{ width: 60mm; height: 60mm; page-break-after: always; break-after: page; overflow: hidden; }}
              .single-page:last-child {{ page-break-after: auto; break-after: auto; }}
            </style></head><body>{"".join(s_pages_html)}</body></html>"""
            chrome_html_to_pdf(s_doc, s_pdf_path)

            vc_pdf_name = None
            if variant_front_snippet:
                vc_pdf_name = f"{ed_id}-startkarte-variante{suffix}-60x60mm.pdf"
                vc_pdf_path = os.path.join(ed_out_dir, vc_pdf_name)
                vc_doc = f"""<!doctype html><html lang="de"><head><meta charset="utf-8"><style>
                  {font_face_css}
                  @page {{ size: 60mm 60mm; margin: 0; }}
                  html, body {{ width: 60mm; margin: 0; padding: 0; }}
                  {COMMON_CARD_CSS}
                  .single-page {{ width: 60mm; height: 60mm; page-break-after: always; break-after: page; overflow: hidden; }}
                  .single-page:last-child {{ page-break-after: auto; break-after: auto; }}
                </style></head><body>
                  <div class="single-page">{variant_front_snippet}</div>
                  <div class="single-page">{b_face_html}</div>
                </body></html>"""
                chrome_html_to_pdf(vc_doc, vc_pdf_path)

            a4_pdf_name = f"{ed_id}-sammelbogen-a4-duplex{suffix}.pdf"
            a4_pdf_path = os.path.join(ed_out_dir, a4_pdf_name)
            a4_pages_html = []
            for chunk_start in range(0, len(front_snippets), 8):
                chunk = front_snippets[chunk_start:chunk_start + 8]
                front_grid = "".join(chunk)
                padded_back_count = ((len(chunk) + 1) // 2) * 2
                back_grid = "".join(b_face_html for _ in range(padded_back_count))
                a4_pages_html.append(f'<div class="a4-page"><div class="grid">{front_grid}</div></div>')
                a4_pages_html.append(f'<div class="a4-page"><div class="grid">{back_grid}</div></div>')

            a4_doc = f"""<!doctype html><html lang="de"><head><meta charset="utf-8"><style>
              {font_face_css}
              @page {{ size: 210mm 297mm; margin: 0; }}
              html, body {{ width: 210mm; margin: 0; padding: 0; background: #ffffff; }}
              {COMMON_CARD_CSS}
              .a4-page {{
                width: 210mm;
                height: 297mm;
                display: flex;
                align-items: center;
                justify-content: center;
                page-break-after: always;
                break-after: page;
              }}
              .a4-page:last-child {{ page-break-after: auto; break-after: auto; }}
              .grid {{
                width: 120mm;
                height: 240mm;
                display: grid;
                grid-template-columns: repeat(2, 60mm);
                grid-template-rows: repeat(4, 60mm);
                gap: 0mm;
              }}
            </style></head><body>{"".join(a4_pages_html)}</body></html>"""
            chrome_html_to_pdf(a4_doc, a4_pdf_path)
            return s_pdf_name, a4_pdf_name, vc_pdf_name

        single_pdf_name, sheet_pdf_name, vc_pdf_name = write_variant_pdfs(back_uri, "")
        single_free_name, sheet_free_name, vc_free_name = write_variant_pdfs(free_back_uri, "-unsymmetrisch")

        game_card_count = sum(len(g["cards"]) for g in ed["groups"])
        manifest.append({
            "editionId": ed_id,
            "title": ed["title"],
            "cardsPerSet": ed["cardsPerSet"],
            "gameCardCount": game_card_count,
            "printCardCount": len(cards),
            "wordFontMm": round(word_mm, 2),
            "singleCardDuplexPdf": f"/druckdaten/{ed_id}/{single_pdf_name}",
            "a4SheetDuplexPdf": f"/druckdaten/{ed_id}/{sheet_pdf_name}",
            "variantCardDuplexPdf": f"/druckdaten/{ed_id}/{vc_pdf_name}" if vc_pdf_name else None,
            "singleCardDuplexFreePdf": f"/druckdaten/{ed_id}/{single_free_name}",
            "a4SheetDuplexFreePdf": f"/druckdaten/{ed_id}/{sheet_free_name}",
            "variantCardDuplexFreePdf": f"/druckdaten/{ed_id}/{vc_free_name}" if vc_free_name else None,
            "pngZip": f"/druckdaten/{ed_id}/{zip_name}",
        })
        print(
            f"[OK] Psychery-Druckdaten fertig für '{ed['title']}' "
            f"({ed['cardsPerSet']}er-Variante, {len(cards)} Bogen-Karten + Varianten-Startkarte auf {base_url})!"
        )

    if manifest:
        with open(os.path.join(druck_root, "manifest.json"), "w", encoding="utf-8") as mf:
            json.dump(manifest, mf, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
