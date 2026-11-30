import { beforeEach, expect, it, vi } from "vitest";

vi.mock("../../api/analytics", () => ({ sendAnalyticsEvent: vi.fn() }));
import { sendAnalyticsEvent } from "../../api/analytics";

beforeEach(() => {
  vi.resetModules();
  vi.mocked(sendAnalyticsEvent).mockReset();
  sessionStorage.clear();
  localStorage.clear();
});

it("retains a stable identity and sends events when storage is denied", async () => {
  const spy = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("denied"); });
  try {
    const { anonymousId, trackEvent } = await import("../../utils/analytics");
    expect(anonymousId()).toBe(anonymousId());
    expect(await trackEvent("news_feed_viewed")).toBe(true);
    expect(sendAnalyticsEvent).toHaveBeenCalledOnce();
  } finally { spy.mockRestore(); }
});

it("allows another attempt after failure and suppresses concurrent and successful duplicates", async () => {
  vi.mocked(sendAnalyticsEvent).mockRejectedValueOnce(new Error("offline")).mockResolvedValue(undefined as never);
  const { trackOnce } = await import("../../utils/analytics");
  await Promise.all([trackOnce("feed", "news_feed_viewed"), trackOnce("feed", "news_feed_viewed")]);
  expect(sendAnalyticsEvent).toHaveBeenCalledTimes(1);
  await trackOnce("feed", "news_feed_viewed");
  await trackOnce("feed", "news_feed_viewed");
  expect(sendAnalyticsEvent).toHaveBeenCalledTimes(2);
});

it("keeps research identity separate from product telemetry identity", async () => {
  const { anonymousId, researchParticipantId, trackEvent } = await import("../../utils/analytics");
  const productId = anonymousId();
  const researchId = researchParticipantId();
  expect(researchId).not.toBe(productId);
  expect(researchParticipantId()).toBe(researchId);

  await trackEvent("research_task_started", { task_id: "research-bond-v1", variant: "control" }, {
    anonymousId: researchId,
    sessionId: "research-session-123",
    consentGrantedAt: "2026-11-30T12:00:00Z",
  });

  const event = vi.mocked(sendAnalyticsEvent).mock.calls[0][0];
  expect(event.anonymous_id).toBe(researchId);
  expect(event.session_id).toBe("research-session-123");
  expect(event.research_consent_granted_at).toBe("2026-11-30T12:00:00Z");
});

it("uses persistent research storage when sessionStorage is unavailable", async () => {
  const originalSetItem = Storage.prototype.setItem;
  vi.spyOn(Storage.prototype, "setItem").mockImplementation(function (this: Storage, key, value) {
    if (this === sessionStorage) throw new Error("session storage denied");
    originalSetItem.call(this, key, value);
  });
  try {
    const { researchParticipantId, researchParticipantIdIsPersisted } = await import("../../utils/analytics");
    const participantId = researchParticipantId();
    expect(researchParticipantIdIsPersisted()).toBe(true);
    expect(localStorage.getItem("finpulse_research_participant_id")).toBe(participantId);
  } finally { vi.mocked(Storage.prototype.setItem).mockRestore(); }
});
