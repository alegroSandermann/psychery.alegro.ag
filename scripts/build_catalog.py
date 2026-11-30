#!/usr/bin/env python3
"""
Erzeugt den verbindlichen Editions- und Gruppen-Katalog (src/data/editions.json)
für Psychery (psychery.alegro.ag):
- Jede Edition definiert über `cardsPerSet`, wie viele Karten im Spiel zusammengehören
  (in den drei Auftakt-Editionen jeweils 3 Karten pro Set; künftige Editionen anderer Themen
  können z. B. `cardsPerSet = 2` oder `cardsPerSet = 4` nutzen).
- Jede Edition besitzt eine eigene Varianten-Startkarte (`variantCard`) mit QR-Code
  `https://psychery.alegro.ag/?v=<id>`, über den sich der Scanner automatisch auf die
  jeweilige Spielvariante einstellt.
- Kurze, nicht erratbare 4-Zeichen-Kartencodes für kompakte QR-Codes auf https://psychery.alegro.ag/?c=<code>
"""

import hashlib
import json
import os

ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # ohne 0, 1, i, l, o


def make_code(seed_str: str, used: set[str]) -> str:
    salt = 0
    while True:
        digest = hashlib.sha256(f"psychery:{seed_str}:{salt}".encode("utf-8")).digest()
        code = "".join(ALPHABET[b % len(ALPHABET)] for b in digest[:4])
        if code not in used:
            used.add(code)
            return code
        salt += 1


FEMALE_VOICES = [
    ("Aoede", "Warm, klar, freundlich und geerdet – wie eine kluge, zugewandte Gesprächspartnerin auf Augenhöhe."),
    ("Kore", "Kultiviert, ruhig, ermutigend und glasklar artikuliert für entspanntes Zuhören und Mitmachen."),
    ("Leda", "Herzlich, lebendig, motivierend und sympathisch ohne künstliche Übertreibung."),
    ("Sulafat", "Ruhig, samtig-warm und vertrauensvoll für fokussierte Achtsamkeits- und Gedankenübungen."),
    ("Callirrhoe", "Frisch, freundlich, klar und einladend für spielerisches Alltagstraining."),
]

MALE_VOICES = [
    ("Schedar", "Warm, souverän, ruhig und ermutigend – angenehm klar verständlich für jedes Alter."),
    ("Orus", "Tief, entspannt, geerdet und wohlwollend mit ruhigem Coaching-Puls."),
    ("Sadaltager", "Fein nuanciert, freundlich, klug und inspirierend im natürlichen Gesprächstempo."),
    ("Charon", "Ruhig, präsent, gelassen und klar strukturiert für Fokus- und Entschärfungsübungen."),
    ("Fenrir", "Markant, herzlich, tatkräftig und motivierend für aktive Alltagsverankerung."),
]


RAW_EDITIONS = [
    {
        "id": "werkzeuge",
        "title": "Die 5 Werkzeuge",
        "cardsPerSet": 3,
        "subtitle": "Neuroplastizität · 5 × 3er-Sets (15 Spielkarten)",
        "description": "Die fünf psychologisch fundierten Alltags-Werkzeuge zum Umverdrahten deines Gehirns: Je drei zusammengehörige Karten finden, per Studio-Stimme anhören und direkt im Alltag einstudieren.",
        "accentColor": "#1E463B",
        "accentGold": "#C8963E",
        "cardBg": "#FAF7F0",
        "cardInk": "#152620",
        "includeVariantCardInSheets": True,
        "variantCard": {
            "word": "Psychery",
            "explanation": "Die 5 Werkzeuge (3er-Sets) · Vor Spielbeginn scannen, um den Scanner einzustellen!",
            "qrUrl": "https://psychery.alegro.ag/?v=werkzeuge",
        },
        "imagePrompt": (
            "Square luxury ornamental playing card back illustration, luminous botanical neuroplasticity theme, "
            "golden neural pathways blossoming into delicate ginkgo leaves, warm amber light sparks, "
            "harmonious botanical vines and fine gold filigree on deep forest sage emerald linen background. "
            "Centered 4-fold mandala-inspired composition, timeless museum-grade fine-art illustration, uplifting and sophisticated, no text, no letters, no numbers, no borders."
        ),
        "imagePromptFree": (
            "Square luxury fine-art illustration for a playing card back, asymmetric sunlit botanical and neuroscience atelier composition: "
            "a graceful branch of golden-green ginkgo leaves intertwining with glowing warm amber neural light threads, "
            "morning sunbeams filtering diagonally across deep forest sage emerald velvet and natural linen texture. "
            "Warm painterly fine-art style, inspiring and grounded for all generations, organic asymmetric layout, no mandala, not symmetric, no text, no letters, no borders."
        ),
        "groups": [
            {
                "title": "60-Sekunden-Gedankenfokus",
                "badge": "Werkzeug 1 · 3er-Set",
                "practiceType": "timer60",
                "practicePrompt": "Wählt jetzt gemeinsam einen echten guten Gedanken von heute und haltet ihn mit dem 60-Sekunden-Timer bewusst fest.",
                "practiceExamples": [
                    "„Dieses Gespräch heute tat mir richtig gut.“",
                    "„Ich habe heute eine Sache ruhig und sauber gelöst.“",
                    "„Gerade jetzt sitze ich im Warmen und habe Zeit zum Spielen.“",
                ],
                "cards": [
                    ("Gedankenwahl", "Einen positiven Gedanken bewusst auswählen"),
                    ("Fokusminute", "Mindestens 60 Sekunden bei diesem Gedanken bleiben"),
                    ("Relevanz", "So lernt das Gehirn: Dieser Gedanke ist relevant"),
                ],
                "sentence": (
                    "Sechzig-Sekunden-Gedankenfokus: Wähle jetzt bewusst einen einzigen guten Gedanken aus deinem Tag "
                    "und bleib eine volle Minute mit deiner Aufmerksamkeit genau dort. Erst durch dieses ruhige Dranbleiben "
                    "lernt dein Gehirn, dass dieser Gedanke wirklich relevant ist und künftig leichter wahrgenommen wird."
                ),
                "voiceIdx": 0,
            },
            {
                "title": "Variationen wiederholen",
                "badge": "Werkzeug 2 · 3er-Set",
                "practiceType": "variations3",
                "practicePrompt": "Formuliere etwas Gelungenes von heute laut in drei verschiedenen, stimmigen Varianten.",
                "practiceExamples": [
                    "Variante 1: „Das lief heute wirklich gut.“",
                    "Variante 2: „Das war rundum stimmig für mich.“",
                    "Variante 3: „Das habe ich richtig stark hinbekommen.“",
                ],
                "cards": [
                    ("Kernsatz", "Einen positiven Gedanken variiert formulieren"),
                    ("Variation", "z. B. „Das lief gut · War stimmig · War super“"),
                    ("Spurentiefe", "Wiederholung plus Variation ergibt stärkere Spur"),
                ],
                "sentence": (
                    "Variationen wiederholen: Nimm etwas Gelungenes aus deinem Alltag und formuliere es bewusst in drei "
                    "verschiedenen Sätzen, zum Beispiel: Das lief gut, das war stimmig, das war richtig super. "
                    "Wiederholung kombiniert mit sprachlicher Variation legt im Gehirn eine deutlich tiefere neuronale Spur an."
                ),
                "voiceIdx": 1,
            },
            {
                "title": "Gedanken sprachlich entschärfen",
                "badge": "Werkzeug 3 · 3er-Set",
                "practiceType": "reframe",
                "practicePrompt": "Ersetzt gemeinsam ein typisches Extremwort aus eurem Alltag durch eine präzise, faire Formulierung.",
                "practiceExamples": [
                    "Statt „Immer klappt nichts!“ lieber: „Diesmal hat es gehakt.“",
                    "Statt „Nie höre ich zu!“ lieber: „Teilweise war ich abgelenkt.“",
                    "Statt „Totale Katastrophe!“ lieber: „Das ist gerade herausfordernd.“",
                ],
                "cards": [
                    ("Extremwort", "Extreme Formulierungen erkennen: „immer, nie, Katastrophe“"),
                    ("Wortwechsel", "Gezielt ersetzen: „diesmal, teilweise, herausfordernd“"),
                    ("Entschärfung", "Präzise Sprache senkt sofort den inneren Alarm"),
                ],
                "sentence": (
                    "Gedanken sprachlich entschärfen: Erkenne extreme Formulierungen wie immer, nie oder Katastrophe sofort "
                    "und ersetze sie nüchtern durch diesmal, teilweise oder herausfordernd. Das hat nichts mit Schönreden zu tun, "
                    "sondern nimmt deinem Nervensystem den falschen Alarm und gibt dir klaren Handlungsspielraum."
                ),
                "voiceIdx": 2,
            },
            {
                "title": "Positive Gedanken sichtbar machen",
                "badge": "Werkzeug 4 · 3er-Set",
                "practiceType": "write_note",
                "practicePrompt": "Schreibe jetzt einen konkreten positiven Satz auf Papier oder direkt hier in dein Lichtblick-Feld.",
                "practiceExamples": [
                    "„Ich habe das heute aus eigener Kraft geschafft.“",
                    "„Ich bin drangeblieben, obwohl es unbequem war.“",
                    "„Heute gab es einen echten Grund zum Lächeln.“",
                ],
                "cards": [
                    ("Handschrift", "Positive Gedanken bewusst sichtbar aufschreiben"),
                    ("Erfolgssatz", "Zum Beispiel klar notieren: „Ich habe das geschafft.“"),
                    ("Verankerung", "Sichtbares Aufschreiben stärkt die Verankerung"),
                ],
                "sentence": (
                    "Positive Gedanken sichtbar machen: Schreib einen echten Lichtblick wie Ich habe das geschafft bewusst auf – "
                    "auf eine Karte, ins Notizbuch oder gut sichtbar an deinen Platz. Sobald Hand und Auge zusammenarbeiten, "
                    "verankert dein Gehirn den Gedanken weitaus kräftiger als beim bloßen Vorbeidenken."
                ),
                "voiceIdx": 3,
            },
            {
                "title": "Musikkonditionierung",
                "badge": "Werkzeug 5 · 3er-Set",
                "practiceType": "music_anchor",
                "practicePrompt": "Wähle ein neues oder unverbrauchtes Lied aus, das du heute mit einem starken Gedanken verknüpfst.",
                "practiceExamples": [
                    "Neues Instrumentalstück + Gedanke: „Ich gehe ruhig in meinen Tag.“",
                    "Frischer Lieblingssong + Gefühl: „Ich vertraue auf meine Erfahrung.“",
                    "Aufbruch-Melodie + Satz: „Ich freue mich auf das, was kommt.“",
                ],
                "cards": [
                    ("Stimmung", "Einen positiven Gedanken ganz bewusst denken"),
                    ("Musikstück", "Gleichzeitig ein neues Lied aufmerksam hören"),
                    ("Klanganker", "Verknüpft Gedanke & Gefühl – beim Lied sofort abrufbar"),
                ],
                "sentence": (
                    "Musikkonditionierung: Denke bewusst einen stärkenden positiven Gedanken und höre gleichzeitig ein neues, "
                    "unverbrauchtes Lied mit voller Aufmerksamkeit. Dein Gehirn verknüpft Gedanke, Melodie und Gefühl – "
                    "und später genügt schon das Erklingen des Liedes, um diese Zuversicht wieder abzurufen."
                ),
                "voiceIdx": 4,
            },
        ],
    },
    {
        "id": "neuro",
        "title": "Neuro & Fokus",
        "cardsPerSet": 3,
        "subtitle": "Wissenschaft & Denktraining · 8 × 3er-Sets (24 Spielkarten)",
        "description": "Das große Wissens- und Übungs-Deck: Warum rund 70 Prozent unserer täglichen Gedanken kritisch sind – und wie Neuroplastizität dein Gehirn ohne Schönreden neu verdrahtet.",
        "accentColor": "#1B3B4B",
        "accentGold": "#CF8D46",
        "cardBg": "#FAF7F0",
        "cardInk": "#14222A",
        "includeVariantCardInSheets": False,
        "variantCard": {
            "word": "Psychery",
            "explanation": "Neuro & Fokus (3er-Sets) · Vor Spielbeginn scannen, um den Scanner einzustellen!",
            "qrUrl": "https://psychery.alegro.ag/?v=neuro",
        },
        "imagePrompt": (
            "Square luxury ornamental playing card back illustration, clarity of mind and neural prism theme, "
            "warm copper-gold light prism, delicate celestial compass arcs, glowing synaptic stars, gentle water ripples "
            "and fine geometric botanical filigree on deep midnight ocean teal velvet background. "
            "Centered 4-fold mandala-inspired composition, refined fine-art illustration, no text, no letters, no numbers, no borders."
        ),
        "imagePromptFree": (
            "Square luxury fine-art illustration for a playing card back, asymmetric atmospheric composition: "
            "a cut crystal prism resting on deep ocean teal linen, splitting a single beam of warm sunlight into golden copper neural threads "
            "and delicate floating light motes beside an antique brass compass needle. "
            "Rich painterly fine-art aesthetic, inspiring clarity and depth, asymmetric layout, no mandala, not symmetric, no text, no letters, no borders."
        ),
        "groups": [
            {
                "title": "Neuroplastizität statt Schönreden",
                "badge": "Grundlage · 3er-Set",
                "practiceType": "reflection",
                "practicePrompt": "Erinnert euch kurz: Welche Fähigkeit habt ihr im Leben nur durch Wiederholung gemeistert? Genau so lernt auch die Wahrnehmung.",
                "practiceExamples": [
                    "Kein Schönreden: Probleme bleiben sichtbar, aber Gutes geht nicht mehr unter.",
                    "Dein Gehirn verstärkt zuverlässig jede Bahn, die du häufig benutzt.",
                ],
                "cards": [
                    ("Ausrichtung", "Sich im Alltag bewusst auf das Gute richten"),
                    ("Verdrahtung", "Das Gehirn knüpft durch Wiederholung neue Pfade"),
                    ("Wahrnehmung", "Trainierte Sinne bemerken von selbst mehr Gutes"),
                ],
                "sentence": (
                    "Das hat nichts mit Schönreden und nichts mit toxischer Positivität zu tun – das ist Neuroplastizität: "
                    "Wenn du deine Aufmerksamkeit bewusst auf reale gute Dinge richtest, verdrahtet sich dein Gehirn Stück für Stück neu, "
                    "weil es genau die Bahnen verstärkt, die du regelmäßig wiederholst."
                ),
                "voiceIdx": 0,
            },
            {
                "title": "Zwei Menschen, dieselbe Situation",
                "badge": "Grundlage · 3er-Set",
                "practiceType": "reflection",
                "practicePrompt": "Tauscht euch kurz aus: Wann habt ihr dieselbe Situation wie jemand anderes erlebt – aber völlig unterschiedlich bewertet?",
                "practiceExamples": [
                    "Regenguss beim Ausflug: „Alles ruiniert!“ vs. „Endlich gemütlich ins Café!“",
                    "Ungeplante Planänderung: „Katastrophe!“ vs. „Spannende Abkürzung!“",
                ],
                "cards": [
                    ("Erlebnis", "Zwei Menschen teilen exakt dieselbe Situation"),
                    ("Blickwinkel", "Einer sagt Katastrophe, der andere sagt Super"),
                    ("Denkmuster", "Keiner lügt: Beide Gehirne sind anders trainiert"),
                ],
                "sentence": (
                    "Unsere Gehirne bewerten niemals rein objektiv: Zwei Menschen erleben exakt dieselbe Situation, "
                    "und der eine berichtet von einer Katastrophe, während der andere sagt, es war super. "
                    "Nicht weil einer lügt, sondern weil beide Gehirne über Jahre unterschiedlich trainiert wurden."
                ),
                "voiceIdx": 1,
            },
            {
                "title": "70 % Negativity Bias überwinden",
                "badge": "Grundlage · 3er-Set",
                "practiceType": "reflection",
                "practicePrompt": "Mach dir klar: Wenn ein kritischer Gedanke auftaucht, ist das kein persönlicher Fehler, sondern ein uralter Schutzreflex.",
                "practiceExamples": [
                    "60.000–80.000 Gedanken täglich – rund 70 % prüfen automatisch Risiken.",
                    "Positive Gedanken entstehen nicht durch Abwarten, sondern durch Training.",
                ],
                "cards": [
                    ("Gedankenflut", "Sechzig- bis achtzigtausend Gedanken jeden Tag"),
                    ("Warnmodus", "Siebzig Prozent sind evolutionär negativ gefärbt"),
                    ("Denktraining", "Gute Bahnen entstehen durch Übung statt Hoffnung"),
                ],
                "sentence": (
                    "Wir denken täglich etwa sechzig- bis achtzigtausend Gedanken, und wegen unseres evolutionären Negativity Bias "
                    "sind rund siebzig Prozent davon automatisch kritisch oder sorgenvoll. Positive Gedanken entstehen deshalb "
                    "nicht durch bloße Hoffnung, sondern durch freundliches, bewusstes Training."
                ),
                "voiceIdx": 2,
            },
            {
                "title": "Die 60-Sekunden-Gedächtnisschwelle",
                "badge": "Werkzeug 1 · 3er-Set",
                "practiceType": "timer60",
                "practicePrompt": "Starte den 60-Sekunden-Timer und koste einen kleinen Lichtblick der letzten Tage ohne Ablenkung aus.",
                "practiceExamples": [
                    "Ein ehrliches Lachen mit einem lieben Menschen.",
                    "Ein Moment an der frischen Luft, in dem Ruhe spürbar war.",
                ],
                "cards": [
                    ("Lichtblick", "Einen echten schönen Augenblick bewusst wählen"),
                    ("Verweildauer", "Nicht weiterhetzen, sondern eine Minute halten"),
                    ("Langzeitspur", "Aus flüchtigem Eindruck wird fester Speicher"),
                ],
                "sentence": (
                    "Im hektischen Alltag streifen wir gute Momente oft nur für zwei Sekunden, bevor wir zum nächsten Punkt eilen. "
                    "Schenkst du einem Lichtblick volle sechzig Sekunden ruhige Verweildauer, überschreitet er die Gedächtnisschwelle "
                    "und legt eine stabile Langzeitspur an."
                ),
                "voiceIdx": 3,
            },
            {
                "title": "Das neuronale Dreifach-Echo",
                "badge": "Werkzeug 2 · 3er-Set",
                "practiceType": "variations3",
                "practicePrompt": "Sprich einen positiven Satz in drei leicht veränderten Wortlauten aus und spüre, welcher am besten resoniert.",
                "practiceExamples": [
                    "1. „Ich habe heute Ruhe bewahrt.“",
                    "2. „Ich bin souverän bei mir geblieben.“",
                    "3. „Auf meine Gelassenheit war heute Verlass.“",
                ],
                "cards": [
                    ("Anerkennung", "Einen eigenen guten Schritt bewusst würdigen"),
                    ("Dreiklang", "Denselben Gedanken in drei Varianten kleiden"),
                    ("Netzwerk", "Verschiedene Worte vernetzen mehr Hirnareale"),
                ],
                "sentence": (
                    "Warum wirkt Variation stärker als stures Nachsprechen? Jede frische Formulierung aktiviert zusätzliche Sprach- "
                    "und Erinnerungsnetze in deinem Gehirn. Mit einem lebendigen Dreiklang aus drei stimmigen Sätzen "
                    "knüpfst du ein viel tragfähigeres positives Netzwerk."
                ),
                "voiceIdx": 4,
            },
            {
                "title": "Raus aus der Pauschal-Falle",
                "badge": "Werkzeug 3 · 3er-Set",
                "practiceType": "reframe",
                "practicePrompt": "Prüfe deinen letzten Ärger-Gedanken: Steckte darin ein heimliches „immer“, „nie“ oder „alles“?",
                "practiceExamples": [
                    "Statt „Alles bleibt an mir hängen“ lieber: „Heute war es viel auf einmal.“",
                    "Statt „Ich lerne das nie“ lieber: „Diesmal brauche ich noch Übung.“",
                ],
                "cards": [
                    ("Pauschalwort", "Absolute Urteile im eigenen Kopf entlarven"),
                    ("Feinschliff", "Aus „immer schief“ wird „heute knifflig“"),
                    ("Gelassenheit", "Differenzierte Worte öffnen wieder Lösungen"),
                ],
                "sentence": (
                    "Pauschalwörter wie alles kaputt oder das klappt nie versperren dem Gehirn den Blick auf Lösungen. "
                    "Schon ein kleiner sprachlicher Feinschliff hin zu diesmal war es knifflig senkt die innere Anspannung "
                    "und bringt spürbare Gelassenheit zurück."
                ),
                "voiceIdx": 0,
            },
            {
                "title": "Sichtbare Beweiskraft schaffen",
                "badge": "Werkzeug 4 · 3er-Set",
                "practiceType": "write_note",
                "practicePrompt": "Halte einen gelungenen Schritt von heute schriftlich fest – als ehrliches Beweisstück für dein Gehirn.",
                "practiceExamples": [
                    "„Heute habe ich mir Zeit für Bewegung genommen.“",
                    "„Ich habe ein aufgeschobenes Gespräch freundlich geführt.“",
                ],
                "cards": [
                    ("Tageserfolg", "Gelungenes nicht als selbstverständlich abtun"),
                    ("Notizblatt", "Den positiven Satz schwarz auf weiß notieren"),
                    ("Beweiskraft", "Sichtbare Worte wirken auch an grauen Tagen"),
                ],
                "sentence": (
                    "Während Kritik sich ungefragt einbrennt, brauchen kleine Tageserfolge einen sichtbaren Platz. "
                    "Ein einziger handgeschriebener Satz auf deinem Notizblatt entfaltet erstaunliche Beweiskraft "
                    "und trainiert dein Gehirn darauf, eigene Fortschritte ernst zu nehmen."
                ),
                "voiceIdx": 1,
            },
            {
                "title": "Dein akustischer Abrufreiz",
                "badge": "Werkzeug 5 · 3er-Set",
                "practiceType": "music_anchor",
                "practicePrompt": "Überlege dir: Bei welcher Gelegenheit möchtest du künftig per Musik sofort Zuversicht einschalten können?",
                "practiceExamples": [
                    "Vor Prüfungen, Vorträgen oder wichtigen Gesprächen.",
                    "Auf dem Heimweg, um den Kopf freundlich umzuschalten.",
                ],
                "cards": [
                    ("Zuversicht", "Einen klaren Gedanken innerer Stärke wählen"),
                    ("Wunschlied", "Ein frisches Musikstück aufmerksam dazu hören"),
                    ("Abrufreiz", "Verknüpft Gefühl & Klang – beim ersten Takt sofort da"),
                ],
                "sentence": (
                    "Klassische Konditionierung funktioniert im Guten ganz genauso zuverlässig wie im Stress: "
                    "Verbindest du echte Zuversicht ein paar Mal konzentriert mit einem frischen Wunschlied, "
                    "werden schon die ersten Takte zum direkten Abrufreiz für gute Energie."
                ),
                "voiceIdx": 2,
            },
        ],
    },
    {
        "id": "alltag",
        "title": "Alltags-Praxis",
        "cardsPerSet": 3,
        "subtitle": "Jung & Junggeblieben · 8 × 3er-Sets (24 Spielkarten)",
        "description": "Acht lebensnahe Situationen von 18 bis 88 – vom Morgenkaffee über kleine Pannen bis zum Abendrückblick, damit psychologische Werkzeuge spielend zur Gewohnheit werden.",
        "accentColor": "#6B2D26",
        "accentGold": "#CFA058",
        "cardBg": "#FAF7F0",
        "cardInk": "#281613",
        "includeVariantCardInSheets": False,
        "variantCard": {
            "word": "Psychery",
            "explanation": "Alltags-Praxis (3er-Sets) · Vor Spielbeginn scannen, um den Scanner einzustellen!",
            "qrUrl": "https://psychery.alegro.ag/?v=alltag",
        },
        "imagePrompt": (
            "Square luxury ornamental playing card back illustration, joyful everyday mindfulness and musical warmth theme, "
            "flowing golden soundwaves, a classic fountain pen nib, blooming olive and sunflower botanicals, warm morning sunbeams "
            "and delicate honey-gold filigree on rich warm terracotta burgundy velvet background. "
            "Centered 4-fold mandala-inspired composition, warm museum-grade painterly illustration, no text, no letters, no numbers, no borders."
        ),
        "imagePromptFree": (
            "Square luxury fine-art illustration for a playing card back, asymmetric warm still-life composition: "
            "a ceramic cup with gentle golden steam rising into subtle musical wave lines beside an open linen notebook, brass fountain pen "
            "and sunlit olive twig on rich terracotta sienna velvet. "
            "Warm inviting painterly oil and gouache aesthetic for young adults and young-at-heart seniors, asymmetric layout, no mandala, not symmetric, no text, no letters, no borders."
        ),
        "groups": [
            {
                "title": "Der 60-Sekunden-Morgenkaffee",
                "badge": "Alltag · 3er-Set",
                "practiceType": "timer60",
                "practicePrompt": "Nimm dir für morgen früh fest vor: Die erste Minute beim Kaffee oder Tee gehört einem guten Gedanken – ohne Bildschirm.",
                "practiceExamples": [
                    "„Heute gehe ich meinen Tag Schritt für Schritt in Ruhe an.“",
                    "„Ich freue mich heute besonders auf eine konkrete Begegnung.“",
                ],
                "cards": [
                    ("Morgenkaffee", "Erster ruhiger Schluck Tee oder Kaffee am Tag"),
                    ("Innehalten", "Sechzig Sekunden Wärme und Vorfreude spüren"),
                    ("Tagesstart", "Der innere Filter steht früh auf Empfang"),
                ],
                "sentence": (
                    "Verknüpfe den Sechzig-Sekunden-Fokus mit einem festen Alltagsritual wie deinem ersten Morgenkaffee oder Tee: "
                    "Eine Minute lang kein Handy und keine To-do-Liste, sondern bewusst Wärme und einen guten Gedanken halten – "
                    "ein unschlagbarer Tagesstart für dein Gehirn."
                ),
                "voiceIdx": 3,
            },
            {
                "title": "Komplimente wirklich annehmen",
                "badge": "Alltag · 3er-Set",
                "practiceType": "variations3",
                "practicePrompt": "Erinnere dich an ein freundliches Wort, das dir jemand gesagt hat, und lass es in drei Sätzen nachklingen.",
                "practiceExamples": [
                    "„Das Lob tat mir wirklich gut.“",
                    "„Schön, dass mein Einsatz gesehen wurde.“",
                    "„Dieses freundliche Wort nehme ich heute gerne an.“",
                ],
                "cards": [
                    ("Kompliment", "Ein gutes Wort nicht abwehren oder kleinreden"),
                    ("Nachklingen", "Innerlich in drei freundlichen Sätzen variieren"),
                    ("Selbstbild", "Ehrliche Anerkennung darf endlich haften bleiben"),
                ],
                "sentence": (
                    "Wenn uns jemand lobt, winken wir oft reflexhaft ab mit Ach, war doch selbstverständlich. "
                    "Lass ein Kompliment beim nächsten Mal bewusst nachklingen und variiere es dreimal im Kopf – "
                    "so stärkst du auf ganz natürliche Weise dein eigenes Selbstbild."
                ),
                "voiceIdx": 4,
            },
            {
                "title": "Kleine Pannen sofort entschärfen",
                "badge": "Alltag · 3er-Set",
                "practiceType": "reframe",
                "practicePrompt": "Welche kleine Alltagspanne bringt dich schnell auf die Palme? Formuliere deinen Standardsatz jetzt um.",
                "practiceExamples": [
                    "Statt „Typisch, immer erwische ich die langsame Schlange!“ lieber: „Diesmal dauert es drei Minuten länger.“",
                    "Statt „Der ganze Tag ist gelaufen!“ lieber: „Die erste Stunde war holprig, der Rest ist offen.“",
                ],
                "cards": [
                    ("Missgeschick", "Verspätung, Stolpern oder Technik streikt kurz"),
                    ("Umdeutung", "Statt „immer ich“ ruhig sagen „diesmal holprig“"),
                    ("Ruhepol", "Der Kopf bleibt frei für den nächsten Schritt"),
                ],
                "sentence": (
                    "Bei einem Missgeschick im Alltag entscheidet dein erster Satz über die nächste Stunde: "
                    "Machst du aus immer passiert mir das sofort ein nüchternes diesmal lief es holprig, aber weiter geht’s, "
                    "wirst du für dich und andere zum echten Ruhepol."
                ),
                "voiceIdx": 0,
            },
            {
                "title": "Die sichtbare Haftnotiz",
                "badge": "Alltag · 3er-Set",
                "practiceType": "write_note",
                "practicePrompt": "Schreib deinen letzten Etappensieg kurz auf – egal ob groß oder scheinbar klein.",
                "practiceExamples": [
                    "„Unangenehmen Anruf erledigt – abgehakt!“",
                    "„Spaziergang trotz Regenwetter durchgezogen.“",
                ],
                "cards": [
                    ("Etappensieg", "Eine aufgeschobene Sache endlich erledigt haben"),
                    ("Haftnotiz", "Mit klaren Worten gut sichtbar anheften"),
                    ("Rückenwind", "Jeder Blick darauf stärkt die eigene Tatkraft"),
                ],
                "sentence": (
                    "Immer wenn dir ein kleiner oder großer Etappensieg gelingt, gönn ihm eine echte Haftnotiz am Spiegel, "
                    "Kühlschrank oder Schreibtisch. Jeder beiläufige Blick im Vorbeigehen schenkt deinem Gehirn "
                    "frischen Rückenwind für die nächste Aufgabe."
                ),
                "voiceIdx": 1,
            },
            {
                "title": "Dein Lied als Mutknopf",
                "badge": "Alltag · 3er-Set",
                "practiceType": "music_anchor",
                "practicePrompt": "Welcher Song gibt dir sofort aufrechte Haltung? Kopple ihn bewusst an deine stärkste Erinnerung.",
                "practiceExamples": [
                    "Vor einem neuen Kapitel, Auftritt oder Arzttermin kurz anspielen.",
                    "Beim Aufräumen oder Spazieren für frischen Schwung einschalten.",
                ],
                "cards": [
                    ("Stärkemoment", "Sich lebendig an eigene Kraft erinnern"),
                    ("Kopfhörer", "Ein energiegeladenes neues Lied dazu abspielen"),
                    ("Mutknopf", "Verknüpft Stärke & Ton – vor Wegen sofort abrufbar"),
                ],
                "sentence": (
                    "Verbinde einen echten Stärkemoment aus deinem Leben mehrmals bewusst mit einem frischen Lied auf den Kopfhörern "
                    "oder im Wohnzimmer. Schon bald besitzt du deinen persönlichen akustischen Mutknopf, "
                    "wann immer du eine Portion Zuversicht gebrauchen kannst."
                ),
                "voiceIdx": 2,
            },
            {
                "title": "Der Goldmoment vor dem Einschlafen",
                "badge": "Alltag · 3er-Set",
                "practiceType": "timer60",
                "practicePrompt": "Was war dein bisheriger Goldmoment heute? Halte ihn jetzt 60 Sekunden lang ruhig im Bewusstsein.",
                "practiceExamples": [
                    "Ein freundlicher Blick, eine gute Mahlzeit oder ein gelöster Knoten.",
                    "Das gute Gefühl, gemeinsam am Tisch zu spielen und zu lachen.",
                ],
                "cards": [
                    ("Abendstille", "Vor dem Schlafen den Tag freundlich abrunden"),
                    ("Goldmoment", "Einen schönen Augenblick eine Minute nachfühlen"),
                    ("Nachtruhe", "Das Gehirn festigt im Schlaf das zuletzt Betonte"),
                ],
                "sentence": (
                    "Was wir in der Abendstille kurz vor dem Einschlafen denken, verarbeitet unser Gehirn bevorzugt in der Nacht. "
                    "Schenkst du einem einzigen Goldmoment deines Tages noch einmal sechzig ruhige Sekunden, "
                    "nimmst du Dankbarkeit statt Grübelschleifen mit in die Nachtruhe."
                ),
                "voiceIdx": 3,
            },
            {
                "title": "Generationen-Brücke am Spieltisch",
                "badge": "Alltag · 3er-Set",
                "practiceType": "variations3",
                "practicePrompt": "Erzählt einander reihum einen schönen Moment dieser Woche und fasst ihn in drei positiven Worten zusammen.",
                "practiceExamples": [
                    "Jung & Junggeblieben: Frische Neugier trifft auf gelebte Erfahrung.",
                    "Gemeinsames Erzählen verdoppelt die Spur im Gedächtnis.",
                ],
                "cards": [
                    ("Lebensschatz", "Junge Neugier und reiche Erfahrung verbinden"),
                    ("Erzählfreude", "Gute Erlebnisse lebendig variiert weitergeben"),
                    ("Miteinander", "Geteilte Freude prägt sich doppelt stark ein"),
                ],
                "sentence": (
                    "Ob jung erwachsen oder jung geblieben mit reichem Lebensschatz: Wenn wir gute Erlebnisse miteinander teilen "
                    "und mit echter Erzählfreude ausmalen, trainieren wir unsere Gehirne gemeinsam. "
                    "Miteinander ausgesprochene Freude wirkt doppelt so stark wie stilles Denken allein."
                ),
                "voiceIdx": 4,
            },
            {
                "title": "Vom „Ich muss“ zur Eigenregie",
                "badge": "Alltag · 3er-Set",
                "practiceType": "reframe",
                "practicePrompt": "Wandle ein schweres „Ich muss heute noch…“ ehrlich um in „Ich entscheide mich heute für… – weil…“.",
                "practiceExamples": [
                    "Statt „Ich muss noch einkaufen“ lieber: „Ich sorge heute für gutes Essen im Haus.“",
                    "Statt „Ich muss noch üben“ lieber: „Ich gönne meinem Kopf heute frisches Training.“",
                ],
                "cards": [
                    ("Pflichtdruck", "Schwere Sätze mit „ich muss ständig“ bemerken"),
                    ("Sprachdreh", "Umformulieren in „ich entscheide mich heute für“"),
                    ("Eigenregie", "Aus innerem Widerstand wird spürbare Freiheit"),
                ],
                "sentence": (
                    "Das kleine Wort muss signalisiert deinem Gehirn Zwang und weckt sofort inneren Widerstand. "
                    "Mit dem ehrlichen Sprachdreh hin zu ich entscheide mich heute dafür oder ich gehe jetzt Schritt eins an "
                    "holst du dir im Handumdrehen das Gefühl echter Eigenregie zurück."
                ),
                "voiceIdx": 0,
            },
        ],
    },
]


def build():
    used_codes: set[str] = set()
    used_words: set[str] = set()
    editions_out = []
    max_word_len = 0

    for ed in RAW_EDITIONS:
        cards_per_set = int(ed["cardsPerSet"])
        if cards_per_set < 2:
            raise ValueError(f"Edition {ed['id']}: cardsPerSet muss mindestens 2 sein!")

        groups_out = []
        for idx, grp in enumerate(ed["groups"], start=1):
            group_id = f"{ed['id']}-{idx:02d}"
            cards_raw = grp["cards"]
            if len(cards_raw) != cards_per_set:
                raise ValueError(
                    f"Gruppe {group_id} hat {len(cards_raw)} Karten, erwartet wurden cardsPerSet={cards_per_set}!"
                )

            built_cards = []
            for pos_idx, (w, expl) in enumerate(cards_raw, start=1):
                if " " in w:
                    raise ValueError(f"Hauptbegriff muss ein Einzelwort sein: '{w}'")
                if w.lower() in used_words:
                    raise ValueError(f"Doppeltes Wort gefunden: {w}")
                used_words.add(w.lower())
                max_word_len = max(max_word_len, len(w))
                code = make_code(f"{group_id}:{pos_idx}:{w}", used_codes)
                built_cards.append({
                    "code": code,
                    "stepIndex": pos_idx,
                    "word": w,
                    "explanation": expl,
                })

            v_idx = grp["voiceIdx"]
            f_name, f_style = FEMALE_VOICES[v_idx % len(FEMALE_VOICES)]
            m_name, m_style = MALE_VOICES[v_idx % len(MALE_VOICES)]
            voices = [
                {
                    "gender": "female",
                    "voiceName": f_name,
                    "stylePrompt": f_style,
                    "audioUrl": f"/audio/{group_id}-f.mp3",
                },
                {
                    "gender": "male",
                    "voiceName": m_name,
                    "stylePrompt": m_style,
                    "audioUrl": f"/audio/{group_id}-m.mp3",
                },
            ]

            groups_out.append({
                "groupId": group_id,
                "index": idx,
                "title": grp["title"],
                "badge": grp["badge"],
                "setSize": len(built_cards),
                "practiceType": grp["practiceType"],
                "practicePrompt": grp["practicePrompt"],
                "practiceExamples": grp["practiceExamples"],
                "cards": built_cards,
                "sentence": grp["sentence"],
                "voices": voices,
            })

        variant_card = ed.get("variantCard")
        if variant_card:
            max_word_len = max(max_word_len, len(variant_card["word"]))

        editions_out.append({
            "id": ed["id"],
            "title": ed["title"],
            "cardsPerSet": cards_per_set,
            "subtitle": ed["subtitle"],
            "description": ed["description"],
            "accentColor": ed["accentColor"],
            "accentGold": ed["accentGold"],
            "cardBg": ed["cardBg"],
            "cardInk": ed["cardInk"],
            "backImageUrl": f"/editions/{ed['id']}-back.jpg",
            "backImageFreeUrl": f"/editions/{ed['id']}-back-unsymmetrisch.jpg",
            "imagePrompt": ed["imagePrompt"],
            "imagePromptFree": ed["imagePromptFree"],
            "includeVariantCardInSheets": bool(ed.get("includeVariantCardInSheets", False)),
            "variantCard": variant_card,
            "groups": groups_out,
        })

    catalog = {
        "baseUrl": "https://psychery.alegro.ag",
        "cardSizeMm": 60,
        "editions": editions_out,
    }

    out_path = os.path.join(os.path.dirname(__file__), "..", "src", "data", "editions.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(catalog, f, ensure_ascii=False, indent=2)

    total_groups = sum(len(e["groups"]) for e in editions_out)
    total_cards = sum(len(g["cards"]) for e in editions_out for g in e["groups"])
    total_audio = sum(len(g["voices"]) for e in editions_out for g in e["groups"])
    print(
        f"Psychery-Katalog erzeugt: {len(editions_out)} Editionen, {total_groups} Sets = {total_cards} Spielkarten "
        f"(alle Unikate!), {total_audio} Audio-Clips zugeordnet, max. Wortlänge = {max_word_len} Zeichen."
    )


if __name__ == "__main__":
    build()
