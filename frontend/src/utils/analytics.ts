import { EventName, sendAnalyticsEvent } from "../api/analytics";

const ANONYMOUS_ID_KEY = "finpulse_anonymous_id";
const SESSION_ID_KEY = "finpulse_session_id";

function id() {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

function getOrCreate(key: string) {
  const current = sessionStorage.getItem(key) ?? (key === ANONYMOUS_ID_KEY ? localStorage.getItem(key) : null);
  if (current) return current;
  const value = id();
  sessionStorage.setItem(key, value);
  if (key === ANONYMOUS_ID_KEY) localStorage.setItem(key, value);
  return value;
}

export function anonymousId() {
  return getOrCreate(ANONYMOUS_ID_KEY);
}

export function trackEvent(name: EventName, properties: Record<string, string | number | boolean> = {}) {
  // Product interactions must not wait for telemetry; failures intentionally stay invisible to the user.
  void sendAnalyticsEvent({
    event_id: id(), name, occurred_at: new Date().toISOString(), anonymous_id: anonymousId(),
    session_id: getOrCreate(SESSION_ID_KEY), properties, schema_version: 1, source: "web",
  }).catch(() => undefined);
}

export function trackOnce(key: string, name: EventName, properties: Record<string, string | number | boolean> = {}) {
  const storageKey = `finpulse_event_once:${key}`;
  if (sessionStorage.getItem(storageKey)) return;
  sessionStorage.setItem(storageKey, "1");
  trackEvent(name, properties);
}
