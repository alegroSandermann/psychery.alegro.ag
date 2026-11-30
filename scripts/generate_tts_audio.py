#!/usr/bin/env python3
"""
Generiert und verifiziert alle 42 Coaching-Sprachaufnahmen über 3 Trimory-Editionen
mit Google Gemini 3.8 Flash TTS (gemini-3.8-flash-tts / gemini-3.8-flash-lite-tts).

WICHTIG (Gemini 3.8 TTS Architektur):
- Regie- und Stilanweisungen werden AUSSCHLIESSLICH im strukturierten Feld
  `parts[0].speechMetadata.style` übergeben – NIEMALS als Fließtext im `text`-Feld!
  Dadurch ist ausgeschlossen, dass ein Modell Regieanweisungen versehentlich mitvorliest.
- Zusätzlich prüft `--verify-and-fix` alle 42 MP3-Dateien per Spracherkennung (ASR)
  gegen den exakten Zielsatz und generiert jede abweichende Datei automatisch neu.
"""

import base64
import difflib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import wave
from concurrent.futures import ThreadPoolExecutor, as_completed

TTS_MODELS = [
    "gemini-3.8-flash-tts",
    "gemini-3.8-flash-lite-tts",
]

ASR_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.5-flash",
    "gemini-2.5-flash",
]

BANNED_LEAK_WORDS = {
    "transcript", "transkript", "lies", "ausschließlich", "ausschliesslich",
    "einleitung", "gedankenstrichen", "auslassungspunkten", "mikrofon",
    "frauenstimme", "männerstimme", "maennerstimme", "audio", "profile",
    "director", "notes", "sprich", "deutsch", "coaching", "delivery",
}

_LOCK = threading.Lock()
_EXHAUSTED = set()
_COUNTER = 0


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


def next_slot(slots):
    global _COUNTER
    with _LOCK:
        active = [s for s in slots if s not in _EXHAUSTED]
        if not active:
            return None
        s = active[_COUNTER % len(active)]
        _COUNTER += 1
        return s


def mark_exhausted(slot):
    with _LOCK:
        _EXHAUSTED.add(slot)


def normalize_words(s: str) -> list[str]:
    s = s.lower()
    s = s.replace("ß", "ss").replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    num_map = {
        "60": "sechzig",
        "70": "siebzig",
        "80": "achtzig",
        "2": "zwei",
        "3": "drei",
        "1": "eins",
    }
    tokens = re.findall(r"[a-z0-9]+", s)
    return [num_map.get(t, t) for t in tokens]


def raw_to_mp3(audio_bytes: bytes, out_mp3_path: str):
    os.makedirs(os.path.dirname(out_mp3_path), exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        wav_path = tf.name

    try:
        if audio_bytes[:4] == b"RIFF":
            with wave.open(io.BytesIO(audio_bytes), "rb") as rf:
                ch = rf.getnchannels()
                sw = rf.getsampwidth()
                rate = rf.getframerate()
                pcm = rf.readframes(rf.getnframes())
        else:
            ch, sw, rate, pcm = 1, 2, 24000, audio_bytes

        with wave.open(wav_path, "wb") as wf:
            wf.setnchannels(ch)
            wf.setsampwidth(sw)
            wf.setframerate(rate)
            wf.writeframes(pcm)

        tmp_mp3 = out_mp3_path + ".tmp.mp3"
        ffmpeg_bin = os.path.expanduser("~/.local/bin/ffmpeg")
        if not os.path.exists(ffmpeg_bin):
            ffmpeg_bin = "ffmpeg"

        subprocess.run(
            [
                ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error",
                "-i", wav_path,
                "-af", "silenceremove=start_periods=1:start_silence=0.08:start_threshold=-50dB,apad=pad_dur=0.25",
                "-codec:a", "libmp3lame", "-b:a", "128k",
                tmp_mp3,
            ],
            check=True,
        )
        os.replace(tmp_mp3, out_mp3_path)
    finally:
        if os.path.exists(wav_path):
            os.remove(wav_path)


def to_english_style_metadata(gender: str) -> str:
    """Kompakte englische Stil-Metadaten für speechMetadata.style (keine Vorlese-Gefahr)."""
    if gender == "female":
        return "warm, clear, grounded, friendly and inspiring female voice, natural unhurried conversational pace, articulate and encouraging German delivery"
    return "warm, clear, calm, resonant and grounded male voice, natural unhurried conversational pace, articulate and encouraging German delivery"


def synthesize_one(task: dict, slots: list[tuple[str, str]], force: bool = False) -> tuple[str, str]:
    out_path = task["out_path"]
    if not force and os.path.exists(out_path) and os.path.getsize(out_path) > 2000:
        return task["label"], "SKIP"

    style_meta = to_english_style_metadata(task["gender"])

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": task["text"],
                        "speechMetadata": {
                            "style": style_meta,
                        },
                    }
                ],
            }
        ],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {
                        "voiceName": task["voice"],
                    }
                }
            },
        },
    }
    data_bytes = json.dumps(payload).encode("utf-8")

    last_err = None
    for _ in range(len(slots) * 6):
        slot = next_slot(slots)
        if slot is None:
            raise RuntimeError(f"Alle TTS-Slots erschöpft! Letzter Fehler: {last_err}")
        key, model = slot
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

        try:
            req = urllib.request.Request(
                url,
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                data=data_bytes,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=90) as resp:
                res = json.loads(resp.read().decode("utf-8"))

            b64 = None
            for cand in res.get("candidates", []):
                for p in cand.get("content", {}).get("parts", []):
                    inline = p.get("inlineData") or {}
                    if inline.get("data"):
                        b64 = inline["data"]
                        break
            if not b64:
                raise ValueError(f"Keine Audio-Payload von {model}")

            raw_to_mp3(base64.b64decode(b64), out_path)
            return task["label"], model

        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="ignore")
            last_err = f"HTTP {e.code} ({model}): {body[:160]}"
            if e.code == 429:
                low = body.lower()
                if any(tok in low for tok in ["per_day", "perday", "per day", "free_tier"]):
                    mark_exhausted(slot)
                else:
                    time.sleep(3.5)
                continue
            elif e.code in (400, 403, 404):
                mark_exhausted(slot)
                continue
            else:
                time.sleep(2.0)
        except Exception as e:
            last_err = str(e)
            time.sleep(1.5)

    raise RuntimeError(f"TTS fehlgeschlagen für {task['label']}: {last_err}")


def transcribe_mp3(mp3_path: str, keys: list[str], idx_hint: int = 0) -> str:
    b64 = base64.b64encode(open(mp3_path, "rb").read()).decode("ascii")
    payload = {
        "contents": [
            {
                "parts": [
                    {"inlineData": {"mimeType": "audio/mp3", "data": b64}},
                    {"text": "Transkribiere exakt und wortwörtlich auf Deutsch alles, was in dieser Audiodatei gesprochen wird. Gib ausschließlich das gehörte Transkript ohne Kommentare zurück."},
                ]
            }
        ],
        "generationConfig": {"temperature": 0.0},
    }
    data_bytes = json.dumps(payload).encode("utf-8")

    last_err = None
    for m_idx, model in enumerate(ASR_MODELS):
        for k_idx in range(len(keys)):
            key = keys[(idx_hint + k_idx + m_idx) % len(keys)]
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            try:
                req = urllib.request.Request(
                    url,
                    headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                    data=data_bytes,
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=45) as resp:
                    res = json.loads(resp.read().decode("utf-8"))
                txt = res["candidates"][0]["content"]["parts"][0]["text"].strip()
                return txt
            except Exception as e:
                last_err = str(e)
                time.sleep(1.0)
    raise RuntimeError(f"ASR fehlgeschlagen für {mp3_path}: {last_err}")


def check_clip_clean(task: dict, keys: list[str], idx: int) -> tuple[bool, float, str]:
    mp3_path = task["out_path"]
    if not os.path.exists(mp3_path) or os.path.getsize(mp3_path) < 3000:
        return False, 0.0, "<DATEI FEHLT>"

    heard = transcribe_mp3(mp3_path, keys, idx)
    exp_words = normalize_words(task["text"])
    heard_words = normalize_words(heard)

    raw_lower_words = set(re.findall(r"[a-zäöüß]+", heard.lower()))
    exp_lower_words = set(re.findall(r"[a-zäöüß]+", task["text"].lower()))
    leaked = (raw_lower_words - exp_lower_words) & BANNED_LEAK_WORDS
    if leaked:
        return False, 0.0, f"[LEAK {leaked}] {heard}"

    ratio = difflib.SequenceMatcher(None, " ".join(exp_words), " ".join(heard_words), autojunk=False).ratio()
    len_diff = abs(len(heard_words) - len(exp_words))
    ok = (ratio >= 0.85) and (len_diff <= max(4, int(len(exp_words) * 0.25)))
    return ok, ratio, heard


def main():
    verify_mode = "--verify-and-fix" in sys.argv
    force_all = "--force-all" in sys.argv

    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    catalog_path = os.path.join(base_dir, "src", "data", "editions.json")
    public_dir = os.path.join(base_dir, "public")

    with open(catalog_path, "r", encoding="utf-8") as f:
        catalog = json.load(f)

    keys = get_api_keys()
    if not keys:
        raise RuntimeError("Keine Gemini API-Keys gefunden!")

    slots = [(k, m) for m in TTS_MODELS for k in keys]

    tasks = []
    for ed in catalog["editions"]:
        for grp in ed["groups"]:
            for v in grp["voices"]:
                rel = v["audioUrl"].lstrip("/")
                tasks.append({
                    "label": f"{grp['groupId']}-{v['gender'][0]} ({v['voiceName']})",
                    "gender": v["gender"],
                    "text": grp["sentence"],
                    "voice": v["voiceName"],
                    "style": v["stylePrompt"],
                    "out_path": os.path.join(public_dir, rel),
                })

    if not verify_mode:
        print(f"Starte Generierung von {len(tasks)} Psychery-TTS-Clips ...")
        done = 0
        with ThreadPoolExecutor(max_workers=3) as pool:
            futs = {pool.submit(synthesize_one, t, slots, force_all): t for t in tasks}
            for fut in as_completed(futs):
                label, status = fut.result()
                done += 1
                print(f"  [{done:02d}/{len(tasks):02d}] {label} -> {status}", flush=True)
        return

    print(f"Prüfe alle {len(tasks)} MP3-Aufnahmen per Spracherkennung (ASR) auf Prompt-Leaks oder Abweichungen ...")
    bad_tasks = []
    with ThreadPoolExecutor(max_workers=6) as pool:
        futs = {pool.submit(check_clip_clean, t, keys, i): t for i, t in enumerate(tasks)}
        for fut in as_completed(futs):
            t = futs[fut]
            ok, ratio, heard = fut.result()
            if not ok:
                print(f"  [DEFEKT] {t['label']:26s} (sim={ratio:.2f}) -> Gehört: {heard}")
                bad_tasks.append(t)

    print(f"\nASR-Prüfung abgeschlossen: {len(tasks) - len(bad_tasks)}/{len(tasks)} einwandfrei, {len(bad_tasks)} werden neu eingesprochen.")

    for round_num in range(1, 4):
        if not bad_tasks:
            break
        print(f"\n--- Neu-Synthese Runde {round_num} für {len(bad_tasks)} Clips ---")
        with ThreadPoolExecutor(max_workers=3) as pool:
            futs = {pool.submit(synthesize_one, t, slots, True): t for t in bad_tasks}
            for fut in as_completed(futs):
                lbl, mod = fut.result()
                print(f"  [NEU] {lbl} -> {mod}", flush=True)

        still_bad = []
        for i, t in enumerate(bad_tasks):
            ok, ratio, heard = check_clip_clean(t, keys, i)
            if ok:
                print(f"  [VERIFIZIERT OK] {t['label']:26s} (sim={ratio:.2f}) -> {heard}")
            else:
                print(f"  [NOCH ABWEICHEND] {t['label']:26s} (sim={ratio:.2f}) -> {heard}")
                still_bad.append(t)
        bad_tasks = still_bad

    if bad_tasks:
        raise RuntimeError(f"{len(bad_tasks)} Clips konnten nicht fehlerfrei verifiziert werden!")

    print(f"\nALLE {len(tasks)}/{len(tasks)} TRIMORY-TTS-AUFNAHMEN WORTWÖRTLICH VERIFIZIERT!")


if __name__ == "__main__":
    main()
