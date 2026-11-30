# Psychery

**Psychery** – Das Psychologie-Memory zum spielerischen Einstudieren für junge Erwachsene und Alte Junggebliebene.

Live unter: **[https://psychery.alegro.ag](https://psychery.alegro.ag)**

---

## Idee & Funktionsweise

Gute psychologische Werkzeuge einmal zu lesen klingt einleuchtend – im Alltag verankern sie sich jedoch erst durch spielerisches Wiederholen und Ausprobieren. **Psychery** verbindet ein haptisches Kartenspiel zum Ausdrucken oder Druckenlassen mit einem digitalen Begleiter und einer Online-Spielvariante:

- **Flexible Karten-Sets (`cardsPerSet`):** Jede Edition bündelt zusammengehörige Impulse zu festen Karten-Sets (aktuell drei Editionen rund um *Neuroplastizität & Negativity Bias* im 3er-Set-Format; über Varianten-QR-Codes beliebig erweiterbar auf 2er-, 3er- oder 4er-Sets).
- **QR-Spielbegleiter im Browser:** Beim Aufdecken der physischen Karten prüft der integrierte Kamera-Scanner (`jsqr`), ob die gescannten Karten zusammengehören – und wertet das Set nach der letzten Karte sofort ohne Umwege aus.
- **Studio-Vorlesestimme & interaktive Mikro-Übungen:** Gefundene Sets werden über lokal eingebettete Sprachaufnahmen (wahlweise weibliche oder männliche Stimme, generiert mit *Gemini 3.8 Flash TTS*) vorgelesen und bieten kleine Direkt-Übungen direkt auf der Seite (z. B. 60-Sekunden-Fokus-Timer, Wort-Entschärfer, Varianten-Check).
- **Digitales Online-Psychery:** Alle Editionen lassen sich auch komplett ohne physische Karten direkt im Browser spielen.
- **Druckfertige Duplex-Karten (`public/druckdaten/`):** Enthält fertige PDF-Druckbögen (`60 × 60 mm` Einzelkarten sowie DIN-A4-Sammelbögen) mit wahlweise exakt 90°-drehsymmetrischer Rückseite ($C_4$-Invarianz) oder freiem Atelier-Motiv.
- **100 % selbstgehostet & datenschutzfreundlich:** Schriften, Icons und Sprachaufnahmen liegen lokal im Projekt – es finden zur Laufzeit keinerlei Aufrufe an externe CDNs oder Drittanbieter statt.

---

## Inhaltlicher Ursprung & Inspiration

Die inhaltliche Grundlage und den Anstoß für die Idee hinter **Psychery** lieferten die psychologischen Fachbeiträge der Autorin **[Dr. Selina Hehl](https://www.linkedin.com/in/selina-hehl/)** auf LinkedIn – insbesondere ihre praxisnahen Impulse zu Neuroplastizität, gedanklicher Neuausrichtung und dem Überwinden des *Negativity Bias*, auf denen die ersten Karten-Editionen aufbauen.

---

## Lokale Entwicklung & Build

Voraussetzungen: **Node.js** (ab v20 empfohlen) und `npm`.

```bash
# Abhängigkeiten installieren
npm install

# Lokalen Entwicklungsserver starten
npm run dev

# TypeScript-Prüfung & Produktions-Build nach dist/
npm run build
```

---

## Eigene Editionen generieren (Optional)

Die Kartendaten liegen zentral in [`src/data/editions.json`](src/data/editions.json) und werden über die Python-Skripte in [`scripts/`](scripts/) erzeugt:

1. `python3 scripts/build_catalog.py` – Erzeugt `src/data/editions.json` inkl. Kurz-Codes für kompakte QR-Codes.
2. `python3 scripts/generate_edition_backs.py` – Generiert $C_4$-drehsymmetrische und freie Kartenrückseiten via Gemini Image API (`GEMINI_API_KEY` in `.env`, siehe [`.env.example`](.env.example)).
3. `python3 scripts/generate_tts_audio.py --verify-and-fix` – Erzeugt und verifiziert die Sprachaufnahmen per Gemini TTS + ASR-Gegenprüfung (`ffmpeg` erforderlich).
4. `python3 scripts/generate_print_files.py` – Baut die druckfertigen Duplex-PDFs und PNG-Bögen unter `public/druckdaten/`.

Weitere Details zur Architektur und Varianten-Steuerung stehen in [`GEMINI.md`](GEMINI.md).

---

## Lizenz

Veröffentlicht als Open Source unter der [MIT-Lizenz](LICENSE).
