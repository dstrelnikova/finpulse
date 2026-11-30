import { http, HttpResponse } from "msw";

export const handlers = [
  http.post("*/analytics/events", () => HttpResponse.json({ accepted: true, duplicate: false }, { status: 202 })),
  http.get("*/health", () => HttpResponse.json({ ok: true })),
];
