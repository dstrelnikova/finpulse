import { EventName, sendAnalyticsEvent } from "../api/analytics";

const ANONYMOUS_ID_KEY = "finpulse_anonymous_id";
const SESSION_ID_KEY = "finpulse_session_id";
const RESEARCH_ID_KEY = "finpulse_research_participant_id";
const RESEARCH_DELETION_TOKEN_KEY = "finpulse_research_deletion_token";
const fallback = new Map<string, string>();
const pending = new Set<string>();

function read(key: string) {
  let current: string | null = null;
  try { current = sessionStorage.getItem(key); } catch { /* Continue to persistent storage or memory. */ }
  if (current) return current;
  if (key === ANONYMOUS_ID_KEY || key === RESEARCH_ID_KEY) {
    try { current = localStorage.getItem(key); } catch { /* Continue with the in-memory copy. */ }
  }
  return current ?? fallback.get(key);
}

function write(key: string, value: string) {
  fallback.set(key, value);
  try { sessionStorage.setItem(key, value); } catch { /* Persistent storage may still be available. */ }
  if (key === ANONYMOUS_ID_KEY || key === RESEARCH_ID_KEY) {
    try { localStorage.setItem(key, value); } catch { /* Research consent checks persistence before start. */ }
  }
}

function id() {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function getOrCreate(key: string) {
  const current = read(key);
  if (current) return current;
  const value = id();
  write(key, value);
  return value;
}

export function anonymousId() {
  return getOrCreate(ANONYMOUS_ID_KEY);
}

export function researchParticipantId() {
  return getOrCreate(RESEARCH_ID_KEY);
}

export function researchParticipantIdIsPersisted() {
  try { return localStorage.getItem(RESEARCH_ID_KEY) === researchParticipantId(); }
  catch { return false; }
}

export function researchDeletionToken() {
  try {
    return localStorage.getItem(RESEARCH_DELETION_TOKEN_KEY) ?? fallback.get(RESEARCH_DELETION_TOKEN_KEY) ?? null;
  } catch {
    return fallback.get(RESEARCH_DELETION_TOKEN_KEY) ?? null;
  }
}

export function storeResearchDeletionToken(token: string) {
  fallback.set(RESEARCH_DELETION_TOKEN_KEY, token);
  try {
    localStorage.setItem(RESEARCH_DELETION_TOKEN_KEY, token);
    return localStorage.getItem(RESEARCH_DELETION_TOKEN_KEY) === token;
  } catch { return false; }
}

export function clearResearchDeletionToken() {
  fallback.delete(RESEARCH_DELETION_TOKEN_KEY);
  try { localStorage.removeItem(RESEARCH_DELETION_TOKEN_KEY); } catch { /* Browser storage is optional. */ }
}

type EventIdentity = { anonymousId: string; sessionId: string; consentGrantedAt?: string };

export async function trackEvent(
  name: EventName,
  properties: Record<string, string | number | boolean> = {},
  identity?: EventIdentity,
) {
  // Product interactions must not wait for telemetry; failures intentionally stay invisible to the user.
  try {
    await sendAnalyticsEvent({
    event_id: id(), name, occurred_at: new Date().toISOString(),
    anonymous_id: identity?.anonymousId ?? anonymousId(),
    session_id: identity?.sessionId ?? getOrCreate(SESSION_ID_KEY), properties, schema_version: 1, source: "web",
    ...(identity?.consentGrantedAt ? { research_consent_granted_at: identity.consentGrantedAt } : {}),
    });
    return true;
  } catch { return false; }
}

export async function trackOnce(
  key: string,
  name: EventName,
  properties: Record<string, string | number | boolean> = {},
  identity?: EventIdentity,
) {
  const storageKey = `finpulse_event_once:${key}`;
  if (read(storageKey) || pending.has(storageKey)) return;
  pending.add(storageKey);
  try {
    if (await trackEvent(name, properties, identity)) write(storageKey, "1");
  } finally { pending.delete(storageKey); }
}
