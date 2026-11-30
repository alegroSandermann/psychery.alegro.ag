# psychery.alegro.ag

**Psychery** – Das Psychologie-Memory zum spielerischen Einstudieren unter **`https://psychery.alegro.ag`** (für junge Erwachsene und Alte Junggebliebene).

> **Stand (29.11.2026):** Vollständiges System aus haptischem Kartenspiel (feste Set-Größe `cardsPerSet` pro Spielvariante – aktuell 3er-Sets, über Varianten-QR-Codes jederzeit erweiterbar auf 2er-, 4er-Sets usw., druckfertig für Flyeralarm & Duplex inkl. C4-symmetrischer und freier Cover), QR-Spielbegleiter mit automatischer Varianten-Anpassung und sofortiger Auswertung nach der letzten Karte eines Sets, 42 verifizierten Studio-Sprachaufnahmen (weiblich & männlich), interaktiven Sofort-Übungen und digitalem Online-Psychery umgesetzt.

## Spielkonzept & Varianten-Steuerung

Gute psychologische Werkzeuge und Erkenntnisse einmal zu lesen klingt einleuchtend – im Alltag setzt sie jedoch kaum jemand dauerhaft um. **Psychery** macht aus psychologischen Impulsen ein haptisches und digitales Kartenspiel zum echten Einstudieren, das den Menschen hilft, ohne sie vor unnötige Zusatzaufgaben zu stellen:

1. **Reine Spielsprache – keinerlei Vorlagen-Jargon auf der Webseite oder den Karten:**
   - Begriffe wie „Pfeile“, „Punkte“ oder „LinkedIn-Post“ gehören ausschließlich zur internen Textvorlage und dürfen **niemals** auf der Webseite, im Scanner oder auf den Spielkarten erwähnt werden. Im Spiel selbst sprechen wir ausschließlich von **Karten**, **Sets**, **Werkzeugen** und **Übungen**.
2. **Klare Set-Größe pro Spielvariante (`cardsPerSet`) & sofortiger Abschluss:**
   - Jede Edition / Spielvariante definiert über `cardsPerSet` eindeutig, wie viele Karten zusammengehören (in den drei aktuellen Neuroplastizitäts-Editionen jeweils **3 zusammengehörige Karten**; künftige Editionen aus weiteren Beiträgen können z. B. `cardsPerSet = 2` für 2er-Paare oder `cardsPerSet = 4` für 4er-Sets haben).
   - Im **QR-Begleiter** werden exakt `cardsPerSet` Karten-Plätze angezeigt. Sobald die letzte Karte des Sets gescannt ist (bei einer 3er-Variante also nach der **3. Karte**), ist **sofort Schluss**: Es öffnet sich kein weiterer Scanner-Slot und keine unnötige Zwischenfrage, sondern das Set wird direkt ausgewertet.
3. **Varianten-QR-Code (`https://psychery.alegro.ag/?v=<id>` & `?n=<size>`):**
   - Jede Edition besitzt eine eigene **Varianten-Startkarte** mit dem QR-Code `https://psychery.alegro.ag/?v=<id>` (z. B. `?v=werkzeuge`, `?v=neuro`, `?v=alltag`), über die sich der Scanner vor Spielbeginn automatisch auf die jeweilige Spielvariante (`cardsPerSet`) einstellt.
   - Zusätzlich erkennt der Scanner auch beim direkten Scannen der 1. Spielkarte automatisch die zugehörige Edition und passt die Karten-Plätze entsprechend an (und unterstützt generische Varianten-QR-Codes wie `?n=2` oder `?n=4`).
4. **Vorlesen per Studio-Stimme & Direkt-Einstudieren:**
   - Bei einem passenden Set erscheint der vollständige Text auf `psychery.alegro.ag`, wird sofort über eine warme Studio-Stimme (**`gemini-3.8-flash-tts`**, wahlweise weiblich oder männlich) vorgelesen und lädt mit interaktiven Werkzeugen (60-Sekunden-Fokus-Timer, 3er-Varianten-Check, Sprach-Entschärfer, lokales Lichtblick- & Klanganker-Feld) zum sofortigen Mitmachen ein.

## Aktuelle Editionen (Themenreihe #1: Neuroplastizität & Negativity Bias)

- **Inhaltlicher Ursprung:** Die Idee und fachliche Grundlage der ersten Themenreihe basieren auf den Beiträgen von **[Dr. Selina Hehl](https://www.linkedin.com/in/selina-hehl/)** auf LinkedIn.
- **Single Source of Truth:** [`src/data/editions.json`](src/data/editions.json) (erzeugt über [`scripts/build_catalog.py`](scripts/build_catalog.py)).

1. **Die 5 Werkzeuge** (`werkzeuge`, `cardsPerSet: 3`, **15 Spielkarten = 5 × 3er-Sets** + 1 Varianten-Startkarte = 16 Druckkarten):
   - *60-Sekunden-Gedankenfokus* (`Gedankenwahl` · `Fokusminute` · `Relevanz`)
   - *Variationen wiederholen* (`Kernsatz` · `Variation` · `Spurentiefe`)
   - *Gedanken sprachlich entschärfen* (`Extremwort` · `Wortwechsel` · `Entschärfung`)
   - *Positive Gedanken sichtbar machen* (`Handschrift` · `Erfolgssatz` · `Verankerung`)
   - *Musikkonditionierung* (`Stimmung` · `Musikstück` · `Klanganker`)
2. **Neuro & Fokus** (`neuro`, `cardsPerSet: 3`, **24 Spielkarten = 8 × 3er-Sets** + eigene Varianten-Startkarte):
   - Drei psychologische Grundlagen-Sets (*Neuroplastizität statt Schönreden*, *Zwei Menschen, dieselbe Situation*, *70 % Negativity Bias überwinden*) plus die fünf vertieften Alltags-Werkzeuge.
3. **Alltags-Praxis** (`alltag`, `cardsPerSet: 3`, **24 Spielkarten = 8 × 3er-Sets** + eigene Varianten-Startkarte):
   - Acht lebensnahe Alltagssituationen für junge Erwachsene und Alte Junggebliebene.

### Neue Editionen / Spielvarianten hinzufügen

Für weitere Themenbeiträge wird in [`scripts/build_catalog.py`](scripts/build_catalog.py) einfach ein neuer Eintrag in `RAW_EDITIONS` mit der gewünschten Set-Größe `"cardsPerSet": 2` (oder `3`, `4` usw.) und `"variantCard": {"qrUrl": "https://psychery.alegro.ag/?v=<id>", ...}` ergänzt. Anschließend nacheinander ausführen:
1. `python3 scripts/build_catalog.py`
2. `python3 scripts/generate_edition_backs.py`
3. `python3 scripts/generate_tts_audio.py && python3 scripts/generate_tts_audio.py --verify-and-fix`
4. `python3 scripts/generate_print_files.py`
5. `npm run deploy`

## Haptisches Kartendesign & Druckdaten

- **Zwei Cover-Varianten je Edition (`public/editions/`):**
  1. **Exakt 90°-drehsymmetrisches Cover ($C_4$-Invarianz):** `<id>-back.png` (`.jpg`), generiert mit **`gemini-nano-banana-2.1`** und bytegenau identisch bei 0°, 90°, 180° und 270°.
  2. **Freies Atelier-Gemälde (Unsymmetrisch):** `<id>-back-unsymmetrisch.png` (`.jpg`).
- **Vorderseite (`60 × 60 mm`):**
  - Einheitliche große Display-Schriftgröße (`NotoSerifDisplay-Bold`, `5,90 mm` / `16,7 pt`), klare Erklärung in `Lora` und kompakter Vektor-QR-Code (`https://psychery.alegro.ag/?c=<code>` bzw. `?v=<id>` auf der Varianten-Startkarte).
- **Druckfertige Dateien ohne Schnittmarken (`public/druckdaten/<id>/`):**
  - `<id>-einzelkarten-duplex-60x60mm.pdf` & `-unsymmetrisch-60x60mm.pdf`
  - `<id>-sammelbogen-a4-duplex.pdf` & `-unsymmetrisch.pdf`
  - `<id>-startkarte-variante-60x60mm.pdf` & `-unsymmetrisch-60x60mm.pdf`
  - `<id>-einzelbilder-1200px.zip` sowie entpackt in `einzelkarten-png/` (inkl. `00_startkarte_variante.png`) und `sammelboegen-a4-png/`

## Technik, Datenschutz & Hosting

- **Stack:** Vite 6 + TypeScript (`qrcode`, `jsqr`, 100 % lokal gebündelt)
- **Lizenz:** Open Source unter [MIT-Lizenz](LICENSE)
- **100 % Selbstgehostet & Tracking-frei:** Lokale Schriften (`public/fonts/`), lokale Sprachaufnahmen (`public/audio/`), keinerlei externe Requests zur Laufzeit.
- **Deployment:** Über eine lokale, nicht eingecheckte `.env.deploy` (Vorlage in `.env.deploy.example`) per `npm run deploy` (`rsync` des `dist/`-Ordners auf den Webspace).

## Entwicklungs- & Beitragsleitlinien

1. **Sprache im Projekt:** UI-Texte, Karteninhalte und Dokumentation sind auf Deutsch gehalten.
2. **Versionsverwaltung (Git / GitHub):**
   - Keine API-Schlüssel, `.env`-Dateien oder privaten Deployment-Ziele einchecken (siehe `.gitignore`, `.env.example` und `.env.deploy.example`).
   - Vor jedem Commit prüfen, dass `npm run build` fehlerfrei durchläuft.
