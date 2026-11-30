import './style.css';
import jsQR from 'jsqr';
import catalogData from './data/editions.json';

type PracticeType = 'timer60' | 'variations3' | 'reframe' | 'write_note' | 'music_anchor' | 'reflection';

interface CardEntry {
  code: string;
  stepIndex: number;
  word: string;
  explanation: string;
}

interface VoiceEntry {
  gender: 'female' | 'male';
  voiceName: string;
  stylePrompt: string;
  audioUrl: string;
}

interface GroupEntry {
  groupId: string;
  index: number;
  title: string;
  badge: string;
  setSize: number;
  practiceType: PracticeType;
  practicePrompt: string;
  practiceExamples: string[];
  cards: CardEntry[];
  sentence: string;
  voices: VoiceEntry[];
}

interface VariantCard {
  word: string;
  explanation: string;
  qrUrl: string;
}

interface EditionEntry {
  id: string;
  title: string;
  cardsPerSet: number;
  subtitle: string;
  description: string;
  accentColor: string;
  accentGold: string;
  cardBg: string;
  cardInk: string;
  backImageUrl: string;
  backImageFreeUrl: string;
  includeVariantCardInSheets: boolean;
  variantCard: VariantCard | null;
  groups: GroupEntry[];
}

interface Catalog {
  baseUrl: string;
  cardSizeMm: number;
  editions: EditionEntry[];
}

interface ResolvedCard {
  code: string;
  stepIndex: number;
  word: string;
  explanation: string;
  group: GroupEntry;
  edition: EditionEntry;
}

interface StoredScanSelection {
  codes: string[];
  ts: number;
}

interface StoredVariantConfig {
  editionId: string;
  customSetSize: number | null;
}

interface SavedAnchorEntry {
  id: string;
  kind: 'note' | 'song';
  text: string;
  dateLabel: string;
}

interface SetEvaluation {
  matched: boolean;
  group: GroupEntry | null;
  feedbackHint: string;
}

type ParsedQrPayload =
  | { kind: 'card'; code: string }
  | { kind: 'variant_edition'; editionId: string }
  | { kind: 'variant_size'; setSize: number }
  | { kind: 'reset' };

interface DetectedBarcode {
  rawValue: string;
}
interface BarcodeDetectorLike {
  detect(source: ImageBitmapSource): Promise<DetectedBarcode[]>;
}
declare const BarcodeDetector:
  | {
      new (options?: { formats: string[] }): BarcodeDetectorLike;
    }
  | undefined;

type AppTab = 'scanner' | 'play' | 'science' | 'print';
type BackStyle = 'symmetric' | 'free';
type ScanOutcome =
  | 'idle'
  | 'collecting'
  | 'same_card'
  | 'matched'
  | 'mismatched'
  | 'unknown_code';

const catalog = catalogData as unknown as Catalog;
const STORAGE_SCANS_KEY = 'psychery_scanned_cards_v2';
const STORAGE_VARIANT_KEY = 'psychery_active_variant_v2';
const STORAGE_ANCHORS_KEY = 'psychery_personal_anchors_v1';
const SCAN_EXPIRY_MS = 25 * 60 * 1000;

const RETICLE_INSET = 0.18;
const SCAN_CANVAS_SIZE = 360;
const QUIET_ZONE_PAD = 10;

const SILENT_WAV_DATA_URI =
  'data:audio/wav;base64,UklGRigAAABXQVZFZm10IBIAAAABAAEARKwAAIhYAQACABAAAABkYXRhAgAAAAEA';

// Index aller Spielkarten über ihren 4-stelligen QR-Code
const cardByCode = new Map<string, ResolvedCard>();
for (const edition of catalog.editions) {
  for (const group of edition.groups) {
    for (const card of group.cards) {
      cardByCode.set(card.code.toLowerCase(), {
        ...card,
        group,
        edition,
      });
    }
  }
}

// Globaler App-Zustand
let activeTab: AppTab = 'scanner';
let selectedEditionId: string = catalog.editions[0].id;
let customSetSizeOverride: number | null = null;
let variantActivatedNotice = '';
let backStyle: BackStyle = 'symmetric';

// Scanner-Zustand (passt sich automatisch der aktiven Spielvariante an!)
let scannedCards: ResolvedCard[] = [];
let scanOutcome: ScanOutcome = 'idle';
let duplicateCardWord = '';
let mismatchHintText = '';
let activeVoice: VoiceEntry | null = null;
let autoplayBlocked = false;

// Interaktiver 60-Sekunden-Fokus-Timer & Übungs-Helfer
let focusSecondsLeft = 60;
let focusTimerRunning = false;
let focusIntervalId: number | null = null;
let checkedVariations = new Set<number>();

// Audio-Player
const audioPlayer = new Audio();
audioPlayer.preload = 'auto';
let audioUnlocked = false;

// Live-Kamera-Zustand
let cameraStream: MediaStream | null = null;
let scanTimerId: number | null = null;
let scanInFlight = false;
let lastAcceptedToken = '';
let lastAcceptedTs = 0;
let cardRemovedSinceLastAccept = true;
let emptyFramesCount = 0;
let reticleHitTimeout: number | null = null;

// Digitales Psychery Zustand
interface MemoryTile {
  uid: string;
  card: ResolvedCard;
  rotDeg: number;
  flipped: boolean;
  matched: boolean;
}
let playGroupLimit: 5 | 8 = 5;
let memoryTiles: MemoryTile[] = [];
let activeRoundSetSize = 3;
let activeRoundGroupCount = 5;
let flippedIndices: number[] = [];
let digitalMismatchHint: string | null = null;
let movesCount = 0;
let matchedGroupsCount = 0;
let latestGameMatch: GroupEntry | null = null;

// Druckstudio Drehwinkel pro Edition
const backRotationByEdition: Record<string, number> = {};
for (const ed of catalog.editions) {
  backRotationByEdition[ed.id] = 0;
}

function getActiveEdition(): EditionEntry {
  return catalog.editions.find((e) => e.id === selectedEditionId) ?? catalog.editions[0];
}

function getTargetSetSize(): number {
  if (customSetSizeOverride !== null && customSetSizeOverride >= 2 && customSetSizeOverride <= 6) {
    return customSetSizeOverride;
  }
  return getActiveEdition().cardsPerSet;
}

function formatSetLabel(n: number): string {
  if (n === 2) return '2er-Paare (je 2 Karten)';
  if (n === 3) return '3er-Sets (je 3 Karten)';
  return `${n}er-Sets (je ${n} Karten)`;
}

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function unlockAudioFromGesture(): void {
  if (audioUnlocked) return;
  try {
    audioPlayer.src = SILENT_WAV_DATA_URI;
    const p = audioPlayer.play();
    if (p !== undefined) {
      p.then(() => {
        audioPlayer.pause();
        audioPlayer.currentTime = 0;
        audioUnlocked = true;
      }).catch(() => {});
    }
  } catch {
    // Ignorieren
  }
}

function loadSavedAnchors(): SavedAnchorEntry[] {
  try {
    const raw = localStorage.getItem(STORAGE_ANCHORS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as SavedAnchorEntry[];
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function addSavedAnchor(kind: 'note' | 'song', text: string): void {
  const cleaned = text.trim();
  if (!cleaned) return;
  const list = loadSavedAnchors();
  const now = new Date();
  const dateLabel = now.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit', year: 'numeric' });
  list.unshift({
    id: `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    kind,
    text: cleaned,
    dateLabel,
  });
  try {
    localStorage.setItem(STORAGE_ANCHORS_KEY, JSON.stringify(list.slice(0, 30)));
  } catch {
    // Ignorieren
  }
}

function deleteSavedAnchor(id: string): void {
  const list = loadSavedAnchors().filter((item) => item.id !== id);
  try {
    localStorage.setItem(STORAGE_ANCHORS_KEY, JSON.stringify(list));
  } catch {
    // Ignorieren
  }
}

function loadStoredVariant(): void {
  try {
    const raw = localStorage.getItem(STORAGE_VARIANT_KEY);
    if (!raw) return;
    const parsed = JSON.parse(raw) as StoredVariantConfig;
    if (parsed.editionId && catalog.editions.some((e) => e.id === parsed.editionId)) {
      selectedEditionId = parsed.editionId;
    }
    if (typeof parsed.customSetSize === 'number' && parsed.customSetSize >= 2 && parsed.customSetSize <= 6) {
      customSetSizeOverride = parsed.customSetSize;
    }
  } catch {
    // Ignorieren
  }
}

function saveStoredVariant(): void {
  try {
    const payload: StoredVariantConfig = {
      editionId: selectedEditionId,
      customSetSize: customSetSizeOverride,
    };
    localStorage.setItem(STORAGE_VARIANT_KEY, JSON.stringify(payload));
  } catch {
    // Ignorieren
  }
}

function loadStoredScans(): ResolvedCard[] {
  try {
    const raw = localStorage.getItem(STORAGE_SCANS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as StoredScanSelection;
    if (Date.now() - parsed.ts > SCAN_EXPIRY_MS || !Array.isArray(parsed.codes)) {
      localStorage.removeItem(STORAGE_SCANS_KEY);
      return [];
    }
    const maxLen = getTargetSetSize();
    const out: ResolvedCard[] = [];
    for (const c of parsed.codes.slice(0, maxLen)) {
      const found = cardByCode.get(String(c).toLowerCase());
      if (found && !out.some((x) => x.code === found.code)) {
        out.push(found);
      }
    }
    return out;
  } catch {
    return [];
  }
}

function saveStoredScans(cards: ResolvedCard[]): void {
  try {
    if (cards.length === 0) {
      localStorage.removeItem(STORAGE_SCANS_KEY);
    } else {
      const payload: StoredScanSelection = {
        codes: cards.map((c) => c.code),
        ts: Date.now(),
      };
      localStorage.setItem(STORAGE_SCANS_KEY, JSON.stringify(payload));
    }
  } catch {
    // Ignorieren
  }
}

function stopFocusTimer(resetTo60 = true): void {
  if (focusIntervalId !== null) {
    window.clearInterval(focusIntervalId);
    focusIntervalId = null;
  }
  focusTimerRunning = false;
  if (resetTo60) {
    focusSecondsLeft = 60;
  }
}

function toggleFocusTimer(): void {
  if (focusTimerRunning) {
    stopFocusTimer(false);
    updateFocusTimerDom();
    return;
  }
  if (focusSecondsLeft <= 0) {
    focusSecondsLeft = 60;
  }
  focusTimerRunning = true;
  updateFocusTimerDom();
  focusIntervalId = window.setInterval(() => {
    focusSecondsLeft = Math.max(0, focusSecondsLeft - 1);
    if (focusSecondsLeft <= 0) {
      stopFocusTimer(false);
      playSoftTone('match');
    }
    updateFocusTimerDom();
  }, 1000);
}

function updateFocusTimerDom(): void {
  const readout = document.getElementById('focus-timer-readout');
  const fill = document.getElementById('focus-timer-fill');
  const toggleBtn = document.getElementById('btn-focus-toggle');
  if (readout) {
    readout.textContent = focusSecondsLeft === 0 ? '✓ 60s geschafft!' : `${focusSecondsLeft} Sek.`;
  }
  if (fill) {
    const pct = Math.round(((60 - focusSecondsLeft) / 60) * 100);
    fill.style.width = `${pct}%`;
  }
  if (toggleBtn) {
    toggleBtn.textContent = focusTimerRunning
      ? '⏸ Kurz pausieren'
      : focusSecondsLeft === 0
        ? '↻ Noch eine Minute starten'
        : focusSecondsLeft < 60
          ? '▶ Weiterlaufen lassen'
          : '⏱️ 60-Sekunden-Fokus starten';
  }
}

function flashReticleHit(): void {
  const el = document.getElementById('scan-reticle');
  if (el) {
    el.classList.add('hit');
    if (reticleHitTimeout !== null) window.clearTimeout(reticleHitTimeout);
    reticleHitTimeout = window.setTimeout(() => {
      el.classList.remove('hit');
    }, 450);
  }
  try {
    navigator.vibrate?.(35);
  } catch {
    // Kein Vibrationsmotor
  }
}

function playSoftTone(kind: 'card' | 'match' | 'mismatch'): void {
  try {
    const AudioCtx =
      window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.connect(gain);
    gain.connect(ctx.destination);

    const now = ctx.currentTime;
    if (kind === 'card') {
      osc.type = 'sine';
      osc.frequency.setValueAtTime(530, now);
      gain.gain.setValueAtTime(0.08, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.18);
      osc.start(now);
      osc.stop(now + 0.19);
    } else if (kind === 'match') {
      osc.type = 'triangle';
      osc.frequency.setValueAtTime(440, now);
      osc.frequency.setValueAtTime(554.37, now + 0.12);
      osc.frequency.setValueAtTime(659.25, now + 0.24);
      gain.gain.setValueAtTime(0.09, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.52);
      osc.start(now);
      osc.stop(now + 0.53);
    } else {
      osc.type = 'sine';
      osc.frequency.setValueAtTime(260, now);
      osc.frequency.linearRampToValueAtTime(195, now + 0.26);
      gain.gain.setValueAtTime(0.08, now);
      gain.gain.exponentialRampToValueAtTime(0.001, now + 0.28);
      osc.start(now);
      osc.stop(now + 0.29);
    }
  } catch {
    // Kein WebAudio verfügbar
  }
}

function pickVoiceForGroup(group: GroupEntry): VoiceEntry {
  const idx = Math.floor(Math.random() * group.voices.length);
  return group.voices[idx] ?? group.voices[0];
}

const AUDIO_CACHE_VERSION = '2';
function withAudioVersion(url: string): string {
  return `${url}${url.includes('?') ? '&' : '?'}v=${AUDIO_CACHE_VERSION}`;
}

function playVoice(voice: VoiceEntry): void {
  activeVoice = voice;
  autoplayBlocked = false;
  audioPlayer.pause();
  audioPlayer.src = withAudioVersion(voice.audioUrl);
  audioPlayer.currentTime = 0;
  const p = audioPlayer.play();
  if (p !== undefined) {
    p.then(() => {
      audioUnlocked = true;
    }).catch(() => {
      autoplayBlocked = true;
      refreshScannerDomOrFullRender();
    });
  }
}

/**
 * Wertet die aufgedeckten/gescannten Karten exakt gegen die Set-Größe der aktiven Spielvariante aus.
 */
function evaluateCardSet(selected: ResolvedCard[]): SetEvaluation {
  const countsByGroup = new Map<string, { group: GroupEntry; count: number }>();
  for (const c of selected) {
    const prev = countsByGroup.get(c.group.groupId);
    if (prev) prev.count += 1;
    else countsByGroup.set(c.group.groupId, { group: c.group, count: 1 });
  }

  if (countsByGroup.size === 1) {
    const only = selected[0].group;
    if (selected.length === only.cards.length) {
      return { matched: true, group: only, feedbackHint: '' };
    }
  }

  let bestSameGroupCount = 0;
  for (const { count } of countsByGroup.values()) {
    if (count > bestSameGroupCount) bestSameGroupCount = count;
  }

  if (bestSameGroupCount >= 2) {
    const wrongCount = selected.length - bestSameGroupCount;
    return {
      matched: false,
      group: null,
      feedbackHint: `Gutes Gespür: ${bestSameGroupCount} dieser ${selected.length} Karten gehören bereits zum selben Set – ${wrongCount === 1 ? 'nur eine Karte stammt' : `${wrongCount} Karten stammen`} aus einer anderen Übung. Dreht die Karten wieder um und merkt euch ihre Plätze!`,
    };
  }

  return {
    matched: false,
    group: null,
    feedbackHint: `Diese ${selected.length} Karten gehören zu verschiedenen Übungen. Dreht sie wieder um, merkt euch ihre Plätze und versucht es im nächsten Zug erneut!`,
  };
}

function parseQrPayload(raw: string): ParsedQrPayload | null {
  const trimmed = raw.trim();
  if (!trimmed) return null;

  try {
    if (trimmed.includes('://') || trimmed.startsWith('?')) {
      const u = new URL(trimmed, window.location.origin);
      const v = u.searchParams.get('v') ?? u.searchParams.get('edition');
      if (v) {
        return { kind: 'variant_edition', editionId: v.trim().toLowerCase() };
      }
      const nParam = u.searchParams.get('n') ?? u.searchParams.get('set');
      if (nParam) {
        const num = Number(nParam);
        if (Number.isInteger(num) && num >= 2 && num <= 6) {
          return { kind: 'variant_size', setSize: num };
        }
      }
      const c = u.searchParams.get('c');
      if (c) {
        return { kind: 'card', code: c.trim().toLowerCase() };
      }
      if (u.hostname.includes('alegro.ag')) {
        return { kind: 'reset' };
      }
    }
  } catch {
    // Kein URL-Format
  }

  const mv = trimmed.match(/[?&](?:v|edition)=([a-z0-9_-]+)/i);
  if (mv) return { kind: 'variant_edition', editionId: mv[1].toLowerCase() };

  const mn = trimmed.match(/[?&](?:n|set)=([2-6])\b/i);
  if (mn) return { kind: 'variant_size', setSize: Number(mn[1]) };

  const mc = trimmed.match(/[?&]c=([a-z0-9]{3,8})/i);
  if (mc) return { kind: 'card', code: mc[1].toLowerCase() };

  if (/^[a-z0-9]{4}$/i.test(trimmed)) {
    return { kind: 'card', code: trimmed.toLowerCase() };
  }

  return null;
}

function activateEditionVariant(editionId: string, fromUrlBoot = false): void {
  const found = catalog.editions.find((e) => e.id === editionId.toLowerCase());
  if (!found) {
    scanOutcome = 'unknown_code';
    refreshScannerDomOrFullRender();
    return;
  }

  selectedEditionId = found.id;
  customSetSizeOverride = null;
  saveStoredVariant();

  stopFocusTimer(true);
  checkedVariations.clear();
  scannedCards = [];
  activeVoice = null;
  autoplayBlocked = false;
  duplicateCardWord = '';
  mismatchHintText = '';
  scanOutcome = 'idle';
  saveStoredScans([]);
  audioPlayer.pause();

  variantActivatedNotice = `✓ Spielvariante eingestellt: „${found.title}“ – Es gehören immer ${found.cardsPerSet} Karten zusammen.`;

  if (!fromUrlBoot) {
    flashReticleHit();
    playSoftTone('match');
  }
  refreshScannerDomOrFullRender();
}

function activateCustomSetSizeVariant(setSize: number, fromUrlBoot = false): void {
  customSetSizeOverride = setSize;
  saveStoredVariant();

  stopFocusTimer(true);
  checkedVariations.clear();
  scannedCards = [];
  activeVoice = null;
  autoplayBlocked = false;
  duplicateCardWord = '';
  mismatchHintText = '';
  scanOutcome = 'idle';
  saveStoredScans([]);
  audioPlayer.pause();

  variantActivatedNotice = `✓ Scanner eingestellt auf ${setSize}er-Variante: Nach der ${setSize}. Karte wird euer Set sofort ausgewertet.`;

  if (!fromUrlBoot) {
    flashReticleHit();
    playSoftTone('match');
  }
  refreshScannerDomOrFullRender();
}

function handleScannedPayload(payload: ParsedQrPayload, fromUrlBoot = false): void {
  if (payload.kind === 'reset') {
    resetScanState();
    return;
  }

  if (payload.kind === 'variant_edition') {
    activateEditionVariant(payload.editionId, fromUrlBoot);
    return;
  }

  if (payload.kind === 'variant_size') {
    activateCustomSetSizeVariant(payload.setSize, fromUrlBoot);
    return;
  }

  const code = payload.code.trim().toLowerCase();
  const card = cardByCode.get(code);
  if (!card) {
    scanOutcome = 'unknown_code';
    refreshScannerDomOrFullRender();
    return;
  }

  variantActivatedNotice = '';

  // Falls der vorherige Zug bereits ausgewertet wurde, beginnt mit diesem Scan direkt der nächste Zug
  if (scanOutcome === 'matched' || scanOutcome === 'mismatched') {
    stopFocusTimer(true);
    checkedVariations.clear();
    scannedCards = [];
    activeVoice = null;
    autoplayBlocked = false;
    duplicateCardWord = '';
    mismatchHintText = '';
    audioPlayer.pause();
  }

  // Automatische Varianten-Anpassung anhand der 1. Karte, falls keine Sondergröße erzwungen wurde
  if (scannedCards.length === 0 && customSetSizeOverride === null && card.edition.id !== selectedEditionId) {
    selectedEditionId = card.edition.id;
    saveStoredVariant();
  }

  const targetCount = getTargetSetSize();

  if (scannedCards.some((c) => c.code === card.code)) {
    duplicateCardWord = card.word;
    scanOutcome = 'same_card';
    refreshScannerDomOrFullRender();
    return;
  }

  scannedCards.push(card);
  duplicateCardWord = '';

  // Noch nicht alle Karten des Sets gescannt -> auf nächste Karte warten
  if (scannedCards.length < targetCount) {
    scanOutcome = 'collecting';
    saveStoredScans(scannedCards);
    if (!fromUrlBoot) {
      flashReticleHit();
      playSoftTone('card');
    }
    refreshScannerDomOrFullRender();
    return;
  }

  // Letzte Karte des Sets gescannt (z. B. 3. Karte bei 3er-Sets) -> Schluss & sofortige Auswertung!
  saveStoredScans([]);
  if (!fromUrlBoot) {
    flashReticleHit();
  }

  const result = evaluateCardSet(scannedCards);
  if (result.matched && result.group) {
    scanOutcome = 'matched';
    mismatchHintText = '';
    playSoftTone('match');
    const chosenVoice = pickVoiceForGroup(result.group);
    playVoice(chosenVoice);
  } else {
    scanOutcome = 'mismatched';
    activeVoice = null;
    mismatchHintText = result.feedbackHint;
    playSoftTone('mismatch');
  }

  refreshScannerDomOrFullRender();
}

function resetScanState(): void {
  stopFocusTimer(true);
  checkedVariations.clear();
  scannedCards = [];
  activeVoice = null;
  autoplayBlocked = false;
  duplicateCardWord = '';
  mismatchHintText = '';
  variantActivatedNotice = '';
  scanOutcome = 'idle';
  lastAcceptedToken = '';
  cardRemovedSinceLastAccept = true;
  saveStoredScans([]);
  audioPlayer.pause();
  refreshScannerDomOrFullRender();
}

function stopCameraScanner(): void {
  if (scanTimerId !== null) {
    window.clearInterval(scanTimerId);
    scanTimerId = null;
  }
  scanInFlight = false;
  if (cameraStream) {
    for (const track of cameraStream.getTracks()) {
      track.stop();
    }
    cameraStream = null;
  }
}

function payloadToken(p: ParsedQrPayload): string {
  if (p.kind === 'card') return `c:${p.code}`;
  if (p.kind === 'variant_edition') return `v:${p.editionId}`;
  if (p.kind === 'variant_size') return `n:${p.setSize}`;
  return 'reset';
}

function evaluateCameraDetection(payload: ParsedQrPayload): void {
  const now = Date.now();
  const token = payloadToken(payload);

  if (payload.kind !== 'card') {
    if (token !== lastAcceptedToken || (cardRemovedSinceLastAccept && now - lastAcceptedTs > 1500)) {
      lastAcceptedToken = token;
      lastAcceptedTs = now;
      cardRemovedSinceLastAccept = false;
      emptyFramesCount = 0;
      handleScannedPayload(payload, false);
    }
    return;
  }

  if (scanOutcome === 'matched' || scanOutcome === 'mismatched') {
    if (token === lastAcceptedToken) {
      if (cardRemovedSinceLastAccept && now - lastAcceptedTs > 1800) {
        lastAcceptedToken = token;
        lastAcceptedTs = now;
        cardRemovedSinceLastAccept = false;
        emptyFramesCount = 0;
        handleScannedPayload(payload, false);
      }
      return;
    }
    if (now - lastAcceptedTs > 950) {
      lastAcceptedToken = token;
      lastAcceptedTs = now;
      cardRemovedSinceLastAccept = false;
      emptyFramesCount = 0;
      handleScannedPayload(payload, false);
    }
    return;
  }

  const alreadyInSlots = scannedCards.some((c) => c.code === payload.code);
  if (!alreadyInSlots) {
    lastAcceptedToken = token;
    lastAcceptedTs = now;
    cardRemovedSinceLastAccept = false;
    emptyFramesCount = 0;
    handleScannedPayload(payload, false);
  } else if (cardRemovedSinceLastAccept && now - lastAcceptedTs > 1500) {
    lastAcceptedTs = now;
    cardRemovedSinceLastAccept = false;
    handleScannedPayload(payload, false);
  }
}

async function startCameraScanner(): Promise<void> {
  stopCameraScanner();
  unlockAudioFromGesture();

  try {
    cameraStream = await navigator.mediaDevices.getUserMedia({
      video: {
        facingMode: { ideal: 'environment' },
        width: { ideal: 1080 },
        height: { ideal: 1080 },
      },
      audio: false,
    });

    lastAcceptedToken = '';
    lastAcceptedTs = 0;
    cardRemovedSinceLastAccept = true;
    emptyFramesCount = 0;

    mountCameraViewportDom();

    const videoEl = document.getElementById('qr-video') as HTMLVideoElement | null;
    if (!videoEl) return;
    videoEl.srcObject = cameraStream;
    await videoEl.play();

    const canvas = document.createElement('canvas');
    canvas.width = SCAN_CANVAS_SIZE;
    canvas.height = SCAN_CANVAS_SIZE;
    const ctx = canvas.getContext('2d', { willReadFrequently: true });

    let nativeDetector: BarcodeDetectorLike | null = null;
    if (typeof BarcodeDetector !== 'undefined') {
      try {
        nativeDetector = new BarcodeDetector({ formats: ['qr_code'] });
      } catch {
        nativeDetector = null;
      }
    }

    scanTimerId = window.setInterval(async () => {
      if (!cameraStream || !ctx || scanInFlight) return;
      const liveVideo = document.getElementById('qr-video') as HTMLVideoElement | null;
      if (!liveVideo || liveVideo.readyState < HTMLMediaElement.HAVE_CURRENT_DATA) return;

      const vw = liveVideo.videoWidth;
      const vh = liveVideo.videoHeight;
      if (vw <= 0 || vh <= 0) return;

      scanInFlight = true;
      try {
        const visibleSide = Math.min(vw, vh);
        const visX = (vw - visibleSide) / 2;
        const visY = (vh - visibleSide) / 2;
        const cropX = Math.round(visX + visibleSide * RETICLE_INSET);
        const cropY = Math.round(visY + visibleSide * RETICLE_INSET);
        const cropSide = Math.round(visibleSide * (1 - 2 * RETICLE_INSET));

        ctx.fillStyle = '#FAF7F0';
        ctx.fillRect(0, 0, SCAN_CANVAS_SIZE, SCAN_CANVAS_SIZE);
        const innerDraw = SCAN_CANVAS_SIZE - 2 * QUIET_ZONE_PAD;
        ctx.drawImage(liveVideo, cropX, cropY, cropSide, cropSide, QUIET_ZONE_PAD, QUIET_ZONE_PAD, innerDraw, innerDraw);

        let rawQrText: string | null = null;

        if (nativeDetector) {
          try {
            const hits = await nativeDetector.detect(canvas);
            if (hits.length > 0 && hits[0].rawValue) {
              rawQrText = hits[0].rawValue;
            }
          } catch {
            // Fallback auf jsQR
          }
        }

        if (!rawQrText) {
          const imgData = ctx.getImageData(0, 0, SCAN_CANVAS_SIZE, SCAN_CANVAS_SIZE);
          const qr = jsQR(imgData.data, SCAN_CANVAS_SIZE, SCAN_CANVAS_SIZE, {
            inversionAttempts: 'attemptBoth',
          });
          if (qr && qr.data) {
            rawQrText = qr.data;
          }
        }

        const parsed = rawQrText ? parseQrPayload(rawQrText) : null;
        if (parsed) {
          emptyFramesCount = 0;
          evaluateCameraDetection(parsed);
        } else {
          emptyFramesCount += 1;
          if (emptyFramesCount >= 7) {
            cardRemovedSinceLastAccept = true;
          }
        }
      } finally {
        scanInFlight = false;
      }
    }, 65);
  } catch (err) {
    alert(
      'Kamerazugriff nicht möglich. Du kannst die QR-Codes jederzeit auch direkt mit deiner normalen Smartphone-Kamera scannen oder unten die Karten antippen.'
    );
    console.error(err);
    stopCameraScanner();
    mountCameraViewportDom();
  }
}

// Digitales Psychery Initialisierung
function initDigitalGame(): void {
  stopFocusTimer(true);
  checkedVariations.clear();
  const ed = getActiveEdition();
  const effectiveCount = Math.min(ed.groups.length, playGroupLimit);
  const chosenGroups = [...ed.groups].sort(() => Math.random() - 0.5).slice(0, effectiveCount);

  activeRoundGroupCount = chosenGroups.length;
  activeRoundSetSize = ed.cardsPerSet;

  const tiles: MemoryTile[] = [];
  const angles = [0, 90, 180, 270];

  for (const grp of chosenGroups) {
    for (const c of grp.cards) {
      const resolved = cardByCode.get(c.code.toLowerCase())!;
      tiles.push({
        uid: `${grp.groupId}-${c.stepIndex}`,
        card: resolved,
        rotDeg: angles[Math.floor(Math.random() * 4)],
        flipped: false,
        matched: false,
      });
    }
  }

  memoryTiles = tiles.sort(() => Math.random() - 0.5);
  flippedIndices = [];
  digitalMismatchHint = null;
  movesCount = 0;
  matchedGroupsCount = 0;
  latestGameMatch = null;
}

function closeMismatchedDigitalTiles(): void {
  for (const idx of flippedIndices) {
    if (memoryTiles[idx] && !memoryTiles[idx].matched) {
      memoryTiles[idx].flipped = false;
    }
  }
  flippedIndices = [];
  digitalMismatchHint = null;
}

function onTileClick(idx: number): void {
  const tile = memoryTiles[idx];
  if (!tile || tile.matched) return;

  // Falls noch ein vorheriger Fehlversuch offen liegt, deckt der Klick auf die nächste verdeckte Karte
  // die bisherigen Nicht-Treffer bequem von selbst zu und startet direkt den neuen Zug!
  if (digitalMismatchHint !== null) {
    if (tile.flipped) return;
    closeMismatchedDigitalTiles();
  }

  if (tile.flipped || flippedIndices.length >= activeRoundSetSize) return;

  unlockAudioFromGesture();
  tile.flipped = true;
  flippedIndices.push(idx);

  if (flippedIndices.length < activeRoundSetSize) {
    playSoftTone('card');
    render();
    return;
  }

  // Alle Karten für diesen Zug sind aufgedeckt -> sofort auswerten!
  stopFocusTimer(true);
  checkedVariations.clear();
  movesCount += 1;

  const selectedCards = flippedIndices.map((i) => memoryTiles[i].card);
  const res = evaluateCardSet(selectedCards);

  if (res.matched && res.group) {
    for (const i of flippedIndices) {
      memoryTiles[i].matched = true;
    }
    flippedIndices = [];
    digitalMismatchHint = null;
    matchedGroupsCount += 1;
    latestGameMatch = res.group;
    playSoftTone('match');
    const v = pickVoiceForGroup(res.group);
    playVoice(v);
  } else {
    digitalMismatchHint = res.feedbackHint;
    playSoftTone('mismatch');
  }
  render();
}

function renderPhysicalCardHtml(card: ResolvedCard): string {
  return `
    <div class="physical-card-preview" style="--card-accent:${card.edition.accentColor}; --card-gold:${card.edition.accentGold}; --card-ink:${card.edition.cardInk};">
      <div class="card-tri-gems"><span class="line"></span><span class="gem"></span><span class="line"></span></div>
      <div class="card-word">${escapeHtml(card.word)}</div>
      <div class="card-divider"></div>
      <div class="card-expl">${escapeHtml(card.explanation)}</div>
      <div class="edition-badge">${escapeHtml(card.edition.title)}</div>
    </div>
  `;
}

function renderGroupChainPillsHtml(group: GroupEntry): string {
  const parts: string[] = [];
  group.cards.forEach((c, idx) => {
    if (idx > 0) parts.push('<span>✦</span>');
    parts.push(`<span class="step-pill">${idx + 1} · ${escapeHtml(c.word)}</span>`);
  });
  return `<div class="trio-chain-pills">${parts.join('')}</div>`;
}

function renderPracticeWidgetHtml(group: GroupEntry): string {
  const examplesHtml = group.practiceExamples.length
    ? `<ul class="practice-examples">${group.practiceExamples.map((ex) => `<li>${escapeHtml(ex)}</li>`).join('')}</ul>`
    : '';

  if (group.practiceType === 'timer60') {
    const pct = Math.round(((60 - focusSecondsLeft) / 60) * 100);
    const btnLabel = focusTimerRunning
      ? '⏸ Kurz pausieren'
      : focusSecondsLeft === 0
        ? '↻ Noch eine Minute starten'
        : focusSecondsLeft < 60
          ? '▶ Weiterlaufen lassen'
          : '⏱️ 60-Sekunden-Fokus starten';
    return `
      <div class="practice-widget">
        <div class="practice-widget-head">🎯 Direkt einstudieren · 60-Sekunden-Fokus</div>
        <p style="font-size:0.92rem; color:var(--text-muted);">${escapeHtml(group.practicePrompt)}</p>
        <div class="timer-row">
          <button class="btn btn-primary" id="btn-focus-toggle">${btnLabel}</button>
          <div class="timer-readout" id="focus-timer-readout">${focusSecondsLeft === 0 ? '✓ 60s geschafft!' : `${focusSecondsLeft} Sek.`}</div>
          <div class="timer-bar-track"><div class="timer-bar-fill" id="focus-timer-fill" style="width:${pct}%;"></div></div>
        </div>
        ${examplesHtml}
      </div>
    `;
  }

  if (group.practiceType === 'variations3') {
    return `
      <div class="practice-widget">
        <div class="practice-widget-head">🎯 Direkt einstudieren · 3 Varianten laut aussprechen</div>
        <p style="font-size:0.92rem; color:var(--text-muted);">${escapeHtml(group.practicePrompt)}</p>
        <div style="display:flex; flex-wrap:wrap; gap:0.5rem; margin-top:0.65rem;">
          ${[1, 2, 3]
            .map(
              (n) =>
                `<button class="btn ${checkedVariations.has(n) ? 'btn-primary' : ''}" data-var-check="${n}">
                  ${checkedVariations.has(n) ? '✓' : '○'} ${n}. Variante gesprochen
                </button>`
            )
            .join('')}
        </div>
        ${examplesHtml}
      </div>
    `;
  }

  if (group.practiceType === 'write_note') {
    return `
      <div class="practice-widget">
        <div class="practice-widget-head">✍️ Direkt sichtbar machen · Dein Satz für heute</div>
        <p style="font-size:0.92rem; color:var(--text-muted);">${escapeHtml(group.practicePrompt)}</p>
        <div class="note-input-row">
          <input type="text" class="note-input" id="anchor-note-input" maxlength="140" placeholder="z. B. Ich habe heute ruhig und klar gehandelt." />
          <button class="btn btn-primary" id="btn-save-note">Sichtbar festhalten</button>
        </div>
        <div id="anchor-save-feedback" style="font-size:0.84rem; color:var(--emerald); margin-top:0.35rem;"></div>
        ${examplesHtml}
      </div>
    `;
  }

  if (group.practiceType === 'music_anchor') {
    return `
      <div class="practice-widget">
        <div class="practice-widget-head">🎵 Direkt verknüpfen · Dein persönlicher Klanganker</div>
        <p style="font-size:0.92rem; color:var(--text-muted);">${escapeHtml(group.practicePrompt)}</p>
        <div class="note-input-row">
          <input type="text" class="note-input" id="anchor-song-input" maxlength="140" placeholder="Songtitel + positiver Gedanke notieren …" />
          <button class="btn btn-primary" id="btn-save-song">Klanganker merken</button>
        </div>
        <div id="anchor-save-feedback" style="font-size:0.84rem; color:var(--emerald); margin-top:0.35rem;"></div>
        ${examplesHtml}
      </div>
    `;
  }

  return `
    <div class="practice-widget">
      <div class="practice-widget-head">💡 Sofort-Impuls für euren Alltag</div>
      <p style="font-size:0.92rem; color:var(--text-muted);">${escapeHtml(group.practicePrompt)}</p>
      ${examplesHtml}
    </div>
  `;
}

function buildScannerLeftHtml(): string {
  const numerals = ['I', 'II', 'III', 'IV', 'V', 'VI'];
  const activeEd = getActiveEdition();
  const targetCount = getTargetSetSize();
  const slotElements: string[] = [];

  for (let i = 0; i < scannedCards.length; i++) {
    slotElements.push(renderPhysicalCardHtml(scannedCards[i]));
  }

  // Exakt so viele Karten-Plätze wie die aktive Variante vorsieht – nach der letzten Karte ist sofort Schluss!
  for (let i = scannedCards.length; i < targetCount; i++) {
    const isNext = i === scannedCards.length;
    const label =
      i === 0
        ? '1. aufgedeckte Karte scannen'
        : isNext
          ? `Jetzt ${i + 1}. Karte scannen …`
          : `${i + 1}. aufgedeckte Karte`;
    slotElements.push(
      `<div class="empty-card-slot"><div class="slot-num">${numerals[i] ?? String(i + 1)}</div><div>${label}</div></div>`
    );
  }

  const variantLabel =
    customSetSizeOverride !== null
      ? `Eigene ${targetCount}er-Variante (${formatSetLabel(targetCount)})`
      : `${activeEd.title} · ${formatSetLabel(targetCount)}`;

  const activatedToastHtml = variantActivatedNotice
    ? `<div class="variant-activated-toast">${escapeHtml(variantActivatedNotice)}</div>`
    : '';

  let statusHtml = '';

  if (scanOutcome === 'matched' && scannedCards.length === targetCount) {
    const group = scannedCards[0].group;
    const voiceButtons = group.voices
      .map((v) => {
        const label = v.gender === 'female' ? '♀ Weibliche Stimme' : '♂ Männliche Stimme';
        const isCurrent = activeVoice?.audioUrl === v.audioUrl;
        return `<button class="btn ${isCurrent ? 'btn-primary' : ''} ${autoplayBlocked && isCurrent ? 'btn-pulse' : ''}" data-play-url="${escapeHtml(v.audioUrl)}">
          🔊 ${label} ${autoplayBlocked && isCurrent ? 'jetzt abspielen' : 'anhören'}
        </button>`;
      })
      .join('');

    statusHtml = `
      <div class="match-box">
        <div class="match-kicker">✨ Psychery-Match! · ${escapeHtml(group.badge)} ✨</div>
        <div class="match-pair-title">${escapeHtml(group.title)}</div>
        ${renderGroupChainPillsHtml(group)}
        <blockquote class="whisper-quote">„${escapeHtml(group.sentence)}“</blockquote>
        ${renderPracticeWidgetHtml(group)}
        <div class="voice-controls">
          ${voiceButtons}
          <button class="btn" id="btn-next-turn">Nächstes Set scannen</button>
        </div>
      </div>
    `;
  } else if (scanOutcome === 'mismatched' && scannedCards.length === targetCount) {
    const titleWords = scannedCards.map((c) => escapeHtml(c.word)).join(' · ');
    statusHtml = `
      <div class="match-box mismatch">
        <div class="match-kicker">Kein passendes Set</div>
        <div class="match-pair-title">${titleWords}</div>
        <p style="color:var(--text-main); margin:0.45rem auto 1rem; max-width:580px;">
          ${escapeHtml(mismatchHintText)}
        </p>
        <button class="btn btn-primary" id="btn-next-turn">Karten wieder umdrehen &amp; nächster Zug</button>
      </div>
    `;
  } else if (scanOutcome === 'same_card') {
    statusHtml += `
      <div class="spec-note" style="margin-top:0.85rem;">
        <strong>Hinweis:</strong> „${escapeHtml(duplicateCardWord)}“ ist bereits gescannt. Halte jetzt die <strong>nächste aufgedeckte Karte</strong> ins Quadrat!
      </div>
    `;
  } else if (scanOutcome === 'unknown_code') {
    statusHtml += `
      <div class="spec-note" style="margin-top:0.85rem;">
        Dieser QR-Code gehört zu keiner bekannten Psychery-Karte.
      </div>
    `;
  }

  const resetRowHtml =
    scannedCards.length > 0 && scanOutcome !== 'matched' && scanOutcome !== 'mismatched'
      ? `<div style="text-align:center; margin-bottom:0.6rem;">
           <button class="btn" id="btn-reset-scan">↻ Aktuellen Zug neu starten</button>
         </div>`
      : '';

  return `
    <h2 class="section-heading">QR-Spielbegleiter zum Kartenspiel</h2>
    <p class="section-lead">
      Decke beim Spielen ${targetCount} Karten auf und scanne sie nacheinander ein. Nach der <strong>${targetCount}. Karte</strong> ist direkt Schluss: Psychery prüft euer Set sofort und liest euch bei einem Treffer den vollständigen Impuls vor!
    </p>

    <div class="variant-status-bar">
      <div>
        <span style="color:var(--text-muted);">Aktive Spielvariante:</span>
        <span class="variant-badge-pill">${escapeHtml(variantLabel)}</span>
      </div>
      <div style="font-size:0.8rem; color:var(--text-muted);">
        Stellt sich per <strong>Startkarten-QR-Code</strong> automatisch ein
      </div>
    </div>

    ${activatedToastHtml}

    <div class="scan-slots">
      ${slotElements.join('')}
    </div>

    ${resetRowHtml}
    ${statusHtml}
  `;
}

function buildCameraLiveStatusHtml(): string {
  const targetCount = getTargetSetSize();
  const pills =
    scannedCards.length > 0
      ? scannedCards
          .map((c, idx) => `<span class="cam-pill filled">${idx + 1}/${targetCount}: ${escapeHtml(c.word)}</span>`)
          .join('')
      : `<span class="cam-pill">Bereit für ${targetCount} Karten (oder Startkarte)</span>`;

  let hint = 'Halte die 1. aufgedeckte Karte mittig in das helle Quadrat.';

  if (scanOutcome === 'matched' && scannedCards.length === targetCount) {
    hint = `✨ Treffer: ${escapeHtml(scannedCards[0].group.title)}! Für den nächsten Zug einfach neue 1. Karte zeigen.`;
  } else if (scanOutcome === 'mismatched' && scannedCards.length === targetCount) {
    hint = 'Kein passendes Set – für den nächsten Zug einfach neue 1. Karte zeigen.';
  } else if (scannedCards.length > 0 && scannedCards.length < targetCount) {
    const lastWord = scannedCards[scannedCards.length - 1].word;
    hint = `✓ „${escapeHtml(lastWord)}“ erfasst – jetzt ${scannedCards.length + 1}. von ${targetCount} Karten scannen!`;
  }

  return `
    <div class="cam-live-pills">${pills}</div>
    <div class="cam-hint-line">${hint}</div>
  `;
}

function buildDemoPickerInnerHtml(): string {
  const currentEdition = getActiveEdition();
  const targetCount = getTargetSetSize();
  const selectedCodes = new Set(scannedCards.map((c) => c.code));
  const sortedCards = currentEdition.groups
    .flatMap((g) => g.cards)
    .slice()
    .sort((a, b) => a.word.localeCompare(b.word, 'de'));

  return `
    <div class="edition-bar" style="margin-top:0.85rem;">
      ${catalog.editions
        .map((ed) => {
          const cardTotal = ed.groups.reduce((acc, g) => acc + g.cards.length, 0);
          return `<button class="edition-pill ${ed.id === selectedEditionId && customSetSizeOverride === null ? 'active' : ''}" data-select-edition="${ed.id}">
              ${escapeHtml(ed.title)} (${ed.cardsPerSet}er-Sets · ${cardTotal} Karten)
            </button>`;
        })
        .join('')}
    </div>
    <p style="font-size:0.86rem; color:var(--text-muted);">
      Tippe nacheinander <strong>${targetCount} Begriffe</strong> an (alphabetisch gemischt) – nach der ${targetCount}. Karte wertet Psychery euer Set sofort aus:
    </p>
    <div class="chip-grid">
      ${sortedCards
        .map(
          (c) =>
            `<button class="word-chip ${selectedCodes.has(c.code) ? 'selected' : ''}" data-sim-code="${c.code}">${escapeHtml(c.word)}</button>`
        )
        .join('')}
    </div>
  `;
}

function mountCameraViewportDom(): void {
  const slot = document.getElementById('camera-viewport-slot');
  if (!slot) return;

  if (cameraStream) {
    slot.innerHTML = `
      <div class="video-wrap">
        <video id="qr-video" playsinline muted autoplay></video>
        <div class="scan-reticle" id="scan-reticle"></div>
      </div>
      <div id="scanner-cam-status">${buildCameraLiveStatusHtml()}</div>
      <button class="btn" id="btn-stop-cam">Kamera beenden</button>
    `;
    document.getElementById('btn-stop-cam')?.addEventListener('click', () => {
      stopCameraScanner();
      mountCameraViewportDom();
    });
  } else {
    slot.innerHTML = `
      <div id="scanner-cam-status">${buildCameraLiveStatusHtml()}</div>
      <button class="btn btn-primary" id="btn-start-cam">📷 Live-Scanner starten</button>
    `;
    document.getElementById('btn-start-cam')?.addEventListener('click', () => {
      startCameraScanner();
    });
  }
}

function refreshScannerDomOrFullRender(): void {
  if (activeTab === 'scanner') {
    const leftPane = document.getElementById('scanner-left-pane');
    const camStatus = document.getElementById('scanner-cam-status');
    const demoContent = document.getElementById('scanner-demo-content');
    if (leftPane && camStatus && demoContent) {
      leftPane.innerHTML = buildScannerLeftHtml();
      camStatus.innerHTML = buildCameraLiveStatusHtml();
      demoContent.innerHTML = buildDemoPickerInnerHtml();
      bindScannerDynamicEvents();
      return;
    }
  }
  render();
}

function renderScannerView(): string {
  const targetCount = getTargetSetSize();
  return `
    <section class="panel">
      <div class="scanner-stage">
        <div id="scanner-left-pane">
          ${buildScannerLeftHtml()}
        </div>

        <div class="camera-card">
          <h3 style="font-family:'Fraunces',serif; font-size:1.18rem; margin-bottom:0.35rem;">Live-Kamera-Scanner</h3>
          <p style="font-size:0.86rem; color:var(--text-muted); margin-bottom:0.5rem;">
            Erfasst gezielt nur das innere Quadrat – danebenliegende Karten auf dem Tisch stören nicht. Erkennt Spielkarten sowie die Startkarte eurer Spielvariante!
          </p>
          <div id="camera-viewport-slot"></div>
        </div>
      </div>

      <details class="demo-details">
        <summary>Spielvariante wechseln oder ohne Kamera ausprobieren (${targetCount} Karten antippen)</summary>
        <div id="scanner-demo-content">
          ${buildDemoPickerInnerHtml()}
        </div>
      </details>
    </section>
  `;
}

function getGridSizeClass(tileCount: number): string {
  if (tileCount <= 12) return 'size-12';
  if (tileCount === 15) return 'size-15';
  if (tileCount === 16) return 'size-16';
  if (tileCount === 18) return 'size-18';
  if (tileCount === 20) return 'size-20';
  if (tileCount === 21) return 'size-21';
  return 'size-24';
}

function renderDigitalPlayView(): string {
  if (memoryTiles.length === 0) {
    initDigitalGame();
  }

  const ed = getActiveEdition();
  const gridSizeClass = getGridSizeClass(memoryTiles.length);

  let mismatchBanner = '';
  if (digitalMismatchHint !== null && flippedIndices.length === activeRoundSetSize) {
    const words = flippedIndices.map((i) => escapeHtml(memoryTiles[i].card.word)).join(' · ');
    mismatchBanner = `
      <div class="match-box mismatch" style="margin-bottom:1.15rem;">
        <div class="match-kicker">Kein passendes Set</div>
        <div class="match-pair-title">${words}</div>
        <p style="margin:0.45rem auto 0.95rem; max-width:580px;">${escapeHtml(digitalMismatchHint)}</p>
        <button class="btn btn-primary" id="btn-digital-close-mismatch">↻ Karten wieder zudecken (oder direkt nächste Karte antippen)</button>
      </div>
    `;
  }

  const matchBanner =
    latestGameMatch && flippedIndices.length === 0 && digitalMismatchHint === null
      ? `
      <div class="match-box" style="margin-bottom:1.2rem;">
        <div class="match-kicker">✨ Gefundenes Set · ${escapeHtml(latestGameMatch.badge)}</div>
        <div class="match-pair-title">${escapeHtml(latestGameMatch.title)}</div>
        ${renderGroupChainPillsHtml(latestGameMatch)}
        <blockquote class="whisper-quote" style="margin:0.35rem auto 0.85rem;">„${escapeHtml(latestGameMatch.sentence)}“</blockquote>
        ${renderPracticeWidgetHtml(latestGameMatch)}
        <div class="voice-controls">
          ${latestGameMatch.voices
            .map(
              (v) =>
                `<button class="btn" data-play-url="${escapeHtml(v.audioUrl)}">🔊 ${v.gender === 'female' ? '♀ Weibliche Stimme' : '♂ Männliche Stimme'} anhören</button>`
            )
            .join('')}
        </div>
      </div>
    `
      : '';

  const victoryBanner =
    matchedGroupsCount === activeRoundGroupCount && activeRoundGroupCount > 0
      ? `
      <div class="match-box" style="margin-bottom:1.2rem; border-color:var(--gold-bright);">
        <div class="match-kicker">🎉 Alle ${activeRoundGroupCount} Sets gefunden!</div>
        <div class="match-pair-title">Dein Gehirn hat heute frische Spuren gelegt</div>
        <p style="color:var(--text-muted); max-width:600px; margin:0.4rem auto 0.95rem;">
          Du hast alle ${activeRoundGroupCount} Sets in ${movesCount} Zügen gelöst. Such dir ein einziges Werkzeug aus, das du heute noch im echten Alltag anwendest!
        </p>
        <button class="btn btn-primary" id="btn-victory-restart">↻ Neue Runde mischen</button>
      </div>
    `
      : '';

  return `
    <section class="panel">
      <h2 class="section-heading">Digitales Psychery – Finden, anhören &amp; einstudieren</h2>
      <p class="section-lead">
        Decke jeweils <strong>${activeRoundSetSize} zusammengehörige Karten</strong> in deinem eigenen Tempo auf. Bei einem Treffer liest dir die Studio-Stimme den Impuls direkt vor; passen die Karten noch nicht zusammen, bleiben sie ohne Hektik lesbar, bis du weiterspielst.
      </p>

      <div class="edition-bar">
        ${catalog.editions
          .map((e) => {
            const cCount = e.groups.reduce((acc, g) => acc + g.cards.length, 0);
            return `<button class="edition-pill ${e.id === selectedEditionId ? 'active' : ''}" data-game-edition="${e.id}">
                ${escapeHtml(e.title)} (${e.groups.length} Sets · ${cCount} Karten)
              </button>`;
          })
          .join('')}
      </div>

      <div class="game-toolbar">
        <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
          ${
            ed.groups.length > 5
              ? `
                <button class="btn ${playGroupLimit === 5 ? 'btn-primary' : ''}" data-group-limit="5">Schnellrunde (5 Sets)</button>
                <button class="btn ${playGroupLimit === 8 ? 'btn-primary' : ''}" data-group-limit="8">Vollrunde (alle ${ed.groups.length} Sets)</button>
              `
              : `<span class="btn btn-primary" style="cursor:default;">Original-Set (5 Sets · 15 Karten)</span>`
          }
          <button class="btn ${backStyle === 'symmetric' ? 'btn-primary' : ''}" data-back-style="symmetric">Cover: Symmetrisch</button>
          <button class="btn ${backStyle === 'free' ? 'btn-primary' : ''}" data-back-style="free">Cover: Gemälde</button>
          <button class="btn" id="btn-restart-game">↻ Neu mischen</button>
        </div>
        <div class="game-stats">
          <span>Gefundene Sets: <strong>${matchedGroupsCount} / ${activeRoundGroupCount}</strong></span>
          <span>Züge: <strong>${movesCount}</strong></span>
        </div>
      </div>

      ${victoryBanner}
      ${mismatchBanner}
      ${matchBanner}

      <div class="memory-grid ${gridSizeClass}">
        ${memoryTiles
          .map(
            (t, idx) => `
          <button class="mem-tile ${t.flipped ? 'flipped' : ''} ${t.matched ? 'matched' : ''}" data-tile-idx="${idx}" ${t.matched || (t.flipped && digitalMismatchHint === null) ? 'disabled' : ''} aria-label="Psychery-Karte">
            <div class="mem-inner">
              <div class="mem-face mem-back">
                <img src="${escapeHtml(backStyle === 'free' ? ed.backImageFreeUrl : ed.backImageUrl)}" alt="" style="transform:rotate(${backStyle === 'free' ? 0 : t.rotDeg}deg);" />
              </div>
              <div class="mem-face mem-front">
                <div class="mem-word">${escapeHtml(t.card.word)}</div>
                <div class="mem-expl">${escapeHtml(t.card.explanation)}</div>
              </div>
            </div>
          </button>
        `
          )
          .join('')}
      </div>
    </section>
  `;
}

function renderScienceView(): string {
  const coreToolsEdition = catalog.editions[0];
  const anchors = loadSavedAnchors();

  const savedAnchorsHtml =
    anchors.length > 0
      ? `
        <div class="panel">
          <h2 class="section-heading">Deine lokal gespeicherten Lichtblicke &amp; Klanganker</h2>
          <p class="section-lead">100 % privat nur in deinem Browser gespeichert – als sichtbare Beweiskraft für dein Gehirn.</p>
          <div class="pairs-list">
            ${anchors
              .map(
                (a) => `
                <div class="pair-row">
                  <div>
                    <span style="color:var(--gold-bright); font-size:0.82rem; text-transform:uppercase; letter-spacing:0.1em;">
                      ${a.kind === 'song' ? '🎵 Klanganker' : '✍️ Sichtbarer Gedanke'} · ${escapeHtml(a.dateLabel)}
                    </span>
                    <div style="font-size:1.04rem; color:var(--ivory); margin-top:0.2rem;">${escapeHtml(a.text)}</div>
                  </div>
                  <button class="btn" style="padding:0.35rem 0.85rem; font-size:0.82rem;" data-del-anchor="${escapeHtml(a.id)}">✕ Entfernen</button>
                </div>
              `
              )
              .join('')}
          </div>
        </div>
      `
      : '';

  return `
    <section class="panel">
      <div class="brand-kicker" style="text-align:left;">Kein Schönreden · Keine toxische Positivität</div>
      <h2 class="section-heading" style="font-size:1.75rem;">Psychologie &amp; Neuroplastizität spielend verankern</h2>
      <p class="section-lead" style="max-width:780px;">
        Wenn du dich auf das Gute konzentrierst, verdrahtet sich dein Gehirn neu, um mehr Gutes wahrzunehmen – nicht, weil das Leben plötzlich problemlos wird, sondern weil dein Gehirn zuverlässig verstärkt, was du wiederholst.
      </p>

      <div class="science-hero-grid">
        <div class="stat-card">
          <div class="stat-big">60.000–80.000</div>
          <div style="font-weight:600; color:var(--ivory); margin-bottom:0.25rem;">Gedanken pro Tag</div>
          <p style="font-size:0.88rem; color:var(--text-muted);">
            Zwei Menschen erleben exakt dieselbe Situation und berichten sie zu 100 % unterschiedlich („War eine Katastrophe“ vs. „War super“) – weil ihre Gehirne unterschiedlich trainiert sind.
          </p>
        </div>
        <div class="stat-card">
          <div class="stat-big">~ 70 % negativ</div>
          <div style="font-weight:600; color:var(--ivory); margin-bottom:0.25rem;">Evolutionärer Negativity Bias</div>
          <p style="font-size:0.88rem; color:var(--text-muted);">
            Früher überlebenswichtig auf der Suche nach Gefahren, heute im Alltag oft sabotierend. Positive Gedanken entstehen deshalb nicht durch bloße Hoffnung, sondern durch bewusstes Training.
          </p>
        </div>
        <div class="stat-card">
          <div class="stat-big">Warum Psychery?</div>
          <div style="font-weight:600; color:var(--ivory); margin-bottom:0.25rem;">Vom Lesen ins Einstudieren</div>
          <p style="font-size:0.88rem; color:var(--text-muted);">
            Kluge Psychologie-Impulse einmal zu lesen klingt gut – doch im Alltag setzt es kaum jemand um. Indem du zusammengehörige Karten aufdeckst, hörst und direkt mitmachst, verankerst du sie dauerhaft.
          </p>
        </div>
      </div>

      <h3 class="section-heading" style="font-size:1.32rem;">Die 5 psychologisch fundierten Alltags-Werkzeuge zum Vorhören</h3>
      <div class="tools-grid">
        ${coreToolsEdition.groups
          .map(
            (g) => `
            <div class="tool-explain-card">
              <span class="tool-num-tag">${escapeHtml(g.badge)}</span>
              <h4 style="font-family:'Fraunces',serif; font-size:1.2rem; color:var(--ivory); margin-bottom:0.4rem;">${escapeHtml(g.title)}</h4>
              <div style="font-size:0.86rem; color:var(--gold-bright); margin-bottom:0.5rem;">
                ${g.cards.map((c) => `<strong>${escapeHtml(c.word)}</strong>`).join(' · ')}
              </div>
              <p style="font-size:0.9rem; color:var(--text-muted); margin-bottom:0.8rem;">${escapeHtml(g.sentence)}</p>
              <div style="display:flex; gap:0.45rem; flex-wrap:wrap;">
                ${g.voices
                  .map(
                    (v) =>
                      `<button class="btn" style="padding:0.42rem 0.9rem; font-size:0.84rem;" data-play-url="${escapeHtml(v.audioUrl)}">
                        🔊 ${v.gender === 'female' ? '♀' : '♂'} ${escapeHtml(v.voiceName)} anhören
                      </button>`
                  )
                  .join('')}
              </div>
            </div>
          `
          )
          .join('')}
      </div>
    </section>
    ${savedAnchorsHtml}
  `;
}

function renderPrintStudioView(): string {
  const activeEd = getActiveEdition();
  const isFree = backStyle === 'free';
  const suffix = isFree ? '-unsymmetrisch' : '';

  return `
    <section class="panel">
      <h2 class="section-heading">Druckfertige Psychery-Karten &amp; Varianten-Startkarten</h2>
      <p class="section-lead">
        Alle Editionen liegen ohne Schnittmarken im Format <strong>60 × 60 mm</strong> bereit – inklusive eigener <strong>Varianten-Startkarte mit QR-Code</strong>, über die sich der Scanner automatisch auf die jeweilige Spielvariante (hier je 3 Karten; bei künftigen Editionen auch 2er- oder 4er-Sets) einstellt.
      </p>

      <div class="edition-bar" style="margin-bottom:1rem;">
        <button class="edition-pill ${!isFree ? 'active' : ''}" data-back-style="symmetric">❖ Drehsymmetrisches Cover (0°/90°/180°/270° identisch)</button>
        <button class="edition-pill ${isFree ? 'active' : ''}" data-back-style="free">🎨 Freies Gemälde-Cover (Unsymmetrisch)</button>
      </div>

      <div class="spec-note">
        <strong>Aktuell gewählte Cover-Variante: ${isFree ? 'Freies Atelier-Gemälde' : 'Exakt drehsymmetrisches Cover (C4-Symmetrie)'}</strong><br/>
        • <strong>Die 5 Werkzeuge:</strong> 15 Spielkarten (5 × 3er-Sets) + 1 Varianten-Startkarte = 16 Druckkarten (2 volle DIN-A4-Bögen).<br/>
        • <strong>Neuro &amp; Fokus:</strong> 24 Spielkarten (8 × 3er-Sets = 3 volle DIN-A4-Bögen) + eigene Varianten-Startkarte.<br/>
        • <strong>Alltags-Praxis:</strong> 24 Spielkarten (8 × 3er-Sets = 3 volle DIN-A4-Bögen) + eigene Varianten-Startkarte.
      </div>

      <div class="editions-showcase">
        ${catalog.editions
          .map((ed) => {
            const rot = backRotationByEdition[ed.id] ?? 0;
            const sample = ed.groups[0].cards[0];
            const imgUrl = isFree ? ed.backImageFreeUrl : ed.backImageUrl;
            const gameCardCount = ed.groups.reduce((acc, g) => acc + g.cards.length, 0);
            const sheetCardCount = gameCardCount + (ed.includeVariantCardInSheets && ed.variantCard ? 1 : 0);
            return `
              <div class="edition-card">
                <div>
                  <div style="font-size:0.74rem; letter-spacing:0.15em; text-transform:uppercase; color:var(--gold-bright);">${escapeHtml(ed.subtitle)}</div>
                  <h3 style="font-family:'Fraunces',serif; font-size:1.35rem; color:var(--ivory); margin-top:0.15rem;">${escapeHtml(ed.title)}</h3>
                  <p style="font-size:0.87rem; color:var(--text-muted); margin-top:0.25rem;">${escapeHtml(ed.description)}</p>
                </div>

                <div class="edition-visual-row">
                  <div>
                    <div class="back-art-frame">
                      <img src="${escapeHtml(imgUrl)}" alt="${escapeHtml(ed.title)} Cover" style="transform:rotate(${rot}deg);" />
                    </div>
                    <div style="text-align:center; margin-top:0.45rem;">
                      <button class="btn" style="padding:0.32rem 0.75rem; font-size:0.78rem; min-height:36px;" data-rotate-ed="${ed.id}">
                        ↻ 90° drehen (${rot}°)
                      </button>
                    </div>
                  </div>

                  <div>
                    <div class="mini-front-sample" style="--card-accent:${ed.accentColor};">
                      <div class="mw">${escapeHtml(sample.word)}</div>
                      <div style="width:32px; height:1px; background:${ed.accentGold}; margin-bottom:0.32rem;"></div>
                      <div class="me">${escapeHtml(sample.explanation)}</div>
                      <div style="margin-top:0.5rem; font-size:0.64rem; color:#555;">+ QR-Code</div>
                    </div>
                    <div style="text-align:center; margin-top:0.45rem; font-size:0.78rem; color:var(--text-muted);">
                      ${ed.cardsPerSet}er-Variante · ${sheetCardCount} Bogen-Karten
                    </div>
                  </div>
                </div>

                <div class="download-stack">
                  <a class="btn btn-primary" href="/druckdaten/${ed.id}/${ed.id}-einzelkarten-duplex${suffix}-60x60mm.pdf" download>
                    <span>⬇ Einzelkarten-Duplex (${isFree ? 'Gemälde' : 'Symmetrisch'})</span>
                    <span>PDF</span>
                  </a>
                  <a class="btn" href="/druckdaten/${ed.id}/${ed.id}-sammelbogen-a4-duplex${suffix}.pdf" download>
                    <span>⬇ DIN-A4-Duplex-Bogen (${isFree ? 'Gemälde' : 'Symmetrisch'})</span>
                    <span>A4 PDF</span>
                  </a>
                  <a class="btn" href="/druckdaten/${ed.id}/${ed.id}-startkarte-variante${suffix}-60x60mm.pdf" download>
                    <span>⬇ Varianten-Startkarte (?v=${escapeHtml(ed.id)})</span>
                    <span>Start PDF</span>
                  </a>
                  <a class="btn" href="/druckdaten/${ed.id}/${ed.id}-einzelbilder-1200px.zip" download>
                    <span>⬇ Alle Einzelbilder + Startkarte (1200px)</span>
                    <span>ZIP</span>
                  </a>
                </div>
              </div>
            `;
          })
          .join('')}
      </div>
    </section>

    <section class="panel">
      <h2 class="section-heading">Alle Karten-Sets &amp; Studio-Stimmen im Überblick</h2>
      <p class="section-lead">Wähle eine Edition, um sämtliche Karten-Sets, Kurzimpulse und eingesprochenen Texte vorzuhören.</p>

      <div class="edition-bar">
        ${catalog.editions
          .map(
            (ed) =>
              `<button class="edition-pill ${ed.id === selectedEditionId ? 'active' : ''}" data-select-edition="${ed.id}">
                ${escapeHtml(ed.title)} (${ed.groups.length} × ${ed.cardsPerSet}er-Set)
              </button>`
          )
          .join('')}
      </div>

      <div class="pairs-list">
        ${activeEd.groups
          .map(
            (g) => `
          <div class="pair-row">
            <div style="flex:1; min-width:250px;">
              <div style="font-size:0.76rem; letter-spacing:0.14em; text-transform:uppercase; color:var(--gold-bright); margin-bottom:0.15rem;">
                ${escapeHtml(g.badge)} · ${escapeHtml(g.title)}
              </div>
              <div class="pair-words">
                ${g.cards.map((c) => escapeHtml(c.word)).join(' <span>✦</span> ')}
              </div>
              <div class="pair-hints">
                ${g.cards.map((c, idx) => `${idx + 1}) ${escapeHtml(c.explanation)}`).join(' · ')}
              </div>
              <div class="pair-sentence">„${escapeHtml(g.sentence)}“</div>
            </div>
            <div style="display:flex; gap:0.45rem; flex-wrap:wrap;">
              ${g.voices
                .map(
                  (v) =>
                    `<button class="btn" style="padding:0.42rem 0.85rem; font-size:0.82rem;" data-play-url="${escapeHtml(v.audioUrl)}">
                      ▶ ${v.gender === 'female' ? '♀' : '♂'} ${escapeHtml(v.voiceName)}
                    </button>`
                )
                .join('')}
            </div>
          </div>
        `
          )
          .join('')}
      </div>
    </section>
  `;
}

function bindPracticeWidgetEvents(): void {
  document.getElementById('btn-focus-toggle')?.addEventListener('click', () => {
    toggleFocusTimer();
  });

  document.querySelectorAll<HTMLButtonElement>('[data-var-check]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const num = Number(btn.dataset.varCheck);
      if (checkedVariations.has(num)) checkedVariations.delete(num);
      else checkedVariations.add(num);
      refreshScannerDomOrFullRender();
    });
  });

  document.getElementById('btn-save-note')?.addEventListener('click', () => {
    const inp = document.getElementById('anchor-note-input') as HTMLInputElement | null;
    const fb = document.getElementById('anchor-save-feedback');
    if (inp && inp.value.trim()) {
      addSavedAnchor('note', inp.value);
      inp.value = '';
      if (fb) fb.textContent = '✓ Gespeichert! Du findest deinen Satz jederzeit auch unter „Warum es wirkt“.';
    }
  });

  document.getElementById('btn-save-song')?.addEventListener('click', () => {
    const inp = document.getElementById('anchor-song-input') as HTMLInputElement | null;
    const fb = document.getElementById('anchor-save-feedback');
    if (inp && inp.value.trim()) {
      addSavedAnchor('song', inp.value);
      inp.value = '';
      if (fb) fb.textContent = '✓ Klanganker gemerkt! Du findest ihn jederzeit auch unter „Warum es wirkt“.';
    }
  });
}

function bindScannerDynamicEvents(): void {
  document.getElementById('btn-reset-scan')?.addEventListener('click', () => {
    resetScanState();
  });

  document.getElementById('btn-next-turn')?.addEventListener('click', () => {
    resetScanState();
  });

  document.querySelectorAll<HTMLButtonElement>('#scanner-left-pane [data-play-url]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const url = btn.dataset.playUrl;
      if (!url) return;
      autoplayBlocked = false;
      audioUnlocked = true;
      audioPlayer.pause();
      audioPlayer.src = withAudioVersion(url);
      audioPlayer.currentTime = 0;
      audioPlayer.play().catch(() => {});
      refreshScannerDomOrFullRender();
    });
  });

  document.querySelectorAll<HTMLButtonElement>('#scanner-demo-content [data-select-edition]').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (btn.dataset.selectEdition) {
        unlockAudioFromGesture();
        activateEditionVariant(btn.dataset.selectEdition, false);
      }
    });
  });

  document.querySelectorAll<HTMLButtonElement>('#scanner-demo-content [data-sim-code]').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (btn.dataset.simCode) {
        unlockAudioFromGesture();
        handleScannedPayload({ kind: 'card', code: btn.dataset.simCode }, false);
      }
    });
  });

  bindPracticeWidgetEvents();
}

function render(): void {
  const app = document.getElementById('app');
  if (!app) return;

  let mainContent = '';
  if (activeTab === 'scanner') mainContent = renderScannerView();
  else if (activeTab === 'play') mainContent = renderDigitalPlayView();
  else if (activeTab === 'science') mainContent = renderScienceView();
  else mainContent = renderPrintStudioView();

  app.innerHTML = `
    <div class="app-shell">
      <header class="top-header">
        <div class="brand-kicker">Alltags-Psychologie &amp; Neuroplastizität · Für Jung &amp; Junggeblieben</div>
        <h1 class="brand-title">Psychery</h1>
        <p class="brand-subtitle">
          Das Psychologie-Memory zum Einstudieren: Zusammengehörige Gedanken- und Übungskarten finden, per Studio-Stimme erleben und direkt im Alltag verankern.
        </p>
        <nav class="nav-tabs" aria-label="Hauptnavigation">
          <button class="nav-tab ${activeTab === 'scanner' ? 'active' : ''}" data-tab="scanner">QR-Begleiter</button>
          <button class="nav-tab ${activeTab === 'play' ? 'active' : ''}" data-tab="play">Digital spielen</button>
          <button class="nav-tab ${activeTab === 'science' ? 'active' : ''}" data-tab="science">Warum es wirkt</button>
          <button class="nav-tab ${activeTab === 'print' ? 'active' : ''}" data-tab="print">Druckdaten &amp; Cover</button>
        </nav>
      </header>

      <main>${mainContent}</main>
    </div>
  `;

  if (activeTab === 'scanner') {
    mountCameraViewportDom();
    if (cameraStream) {
      const videoEl = document.getElementById('qr-video') as HTMLVideoElement | null;
      if (videoEl && videoEl.srcObject !== cameraStream) {
        videoEl.srcObject = cameraStream;
        videoEl.play().catch(() => {});
      }
    }
    bindScannerDynamicEvents();
  } else {
    bindPracticeWidgetEvents();
  }

  bindGlobalEvents();
}

function bindGlobalEvents(): void {
  document.querySelectorAll<HTMLButtonElement>('[data-tab]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const next = btn.dataset.tab as AppTab;
      if (next === activeTab) return;
      if (next !== 'scanner') stopCameraScanner();
      stopFocusTimer(true);
      activeTab = next;
      render();
    });
  });

  if (activeTab !== 'scanner') {
    document.querySelectorAll<HTMLButtonElement>('[data-play-url]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const url = btn.dataset.playUrl;
        if (!url) return;
        autoplayBlocked = false;
        audioUnlocked = true;
        audioPlayer.pause();
        audioPlayer.src = withAudioVersion(url);
        audioPlayer.currentTime = 0;
        audioPlayer.play().catch(() => {});
      });
    });

    document.querySelectorAll<HTMLButtonElement>('[data-select-edition]').forEach((btn) => {
      btn.addEventListener('click', () => {
        if (btn.dataset.selectEdition) {
          selectedEditionId = btn.dataset.selectEdition;
          customSetSizeOverride = null;
          saveStoredVariant();
          render();
        }
      });
    });
  }

  document.querySelectorAll<HTMLButtonElement>('[data-game-edition]').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (btn.dataset.gameEdition) {
        selectedEditionId = btn.dataset.gameEdition;
        customSetSizeOverride = null;
        saveStoredVariant();
        const chosenEd = getActiveEdition();
        playGroupLimit = chosenEd.groups.length > 5 ? 8 : 5;
        initDigitalGame();
        render();
      }
    });
  });

  document.querySelectorAll<HTMLButtonElement>('[data-group-limit]').forEach((btn) => {
    btn.addEventListener('click', () => {
      playGroupLimit = Number(btn.dataset.groupLimit) === 8 ? 8 : 5;
      initDigitalGame();
      render();
    });
  });

  document.getElementById('btn-restart-game')?.addEventListener('click', () => {
    initDigitalGame();
    render();
  });

  document.getElementById('btn-victory-restart')?.addEventListener('click', () => {
    initDigitalGame();
    render();
  });

  document.getElementById('btn-digital-close-mismatch')?.addEventListener('click', () => {
    closeMismatchedDigitalTiles();
    render();
  });

  document.querySelectorAll<HTMLButtonElement>('[data-tile-idx]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const idx = Number(btn.dataset.tileIdx);
      if (!Number.isNaN(idx)) onTileClick(idx);
    });
  });

  document.querySelectorAll<HTMLButtonElement>('[data-rotate-ed]').forEach((btn) => {
    btn.addEventListener('click', () => {
      const edId = btn.dataset.rotateEd;
      if (edId) {
        backRotationByEdition[edId] = ((backRotationByEdition[edId] ?? 0) + 90) % 360;
        render();
      }
    });
  });

  document.querySelectorAll<HTMLButtonElement>('[data-back-style]').forEach((btn) => {
    btn.addEventListener('click', () => {
      backStyle = btn.dataset.backStyle === 'free' ? 'free' : 'symmetric';
      render();
    });
  });

  document.querySelectorAll<HTMLButtonElement>('[data-del-anchor]').forEach((btn) => {
    btn.addEventListener('click', () => {
      if (btn.dataset.delAnchor) {
        deleteSavedAnchor(btn.dataset.delAnchor);
        render();
      }
    });
  });
}

// Initialer Start: gespeicherte Variante & offene Karten laden und URL-QR-Parameter (?v=..., ?n=..., ?c=...) verarbeiten
loadStoredVariant();
scannedCards = loadStoredScans();
if (scannedCards.length > 0) {
  scanOutcome = 'collecting';
}

const initialParsed = parseQrPayload(window.location.search);
if (initialParsed && initialParsed.kind !== 'reset') {
  activeTab = 'scanner';
  window.history.replaceState({}, '', window.location.pathname);
  handleScannedPayload(initialParsed, true);
} else {
  render();
}

// Tab-übergreifende Synchronisation (z. B. wenn mehrere Scans per Handy-Kamera nacheinander geöffnet werden)
window.addEventListener('storage', (ev) => {
  if (ev.key === STORAGE_VARIANT_KEY) {
    loadStoredVariant();
    refreshScannerDomOrFullRender();
  } else if (ev.key === STORAGE_SCANS_KEY) {
    scannedCards = loadStoredScans();
    scanOutcome = scannedCards.length > 0 ? 'collecting' : 'idle';
    refreshScannerDomOrFullRender();
  }
});
