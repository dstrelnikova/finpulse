import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import Research from "../../pages/ResearchAiSummary";

const mocks = vi.hoisted(() => ({
  consent: vi.fn(), start: vi.fn(), complete: vi.fn(), withdraw: vi.fn(), token: null as string | null,
}));
vi.mock("../../api/analytics", () => ({
  grantAiSummaryResearchConsent: mocks.consent, startAiSummaryResearch: mocks.start,
  completeAiSummaryResearch: mocks.complete, withdrawAiSummaryResearch: mocks.withdraw,
}));
vi.mock("../../utils/analytics", () => ({
  researchParticipantId: () => "participant-123", researchParticipantIdIsPersisted: () => true,
  trackEvent: vi.fn(), trackOnce: vi.fn(),
  storeResearchDeletionToken: vi.fn((token: string) => { mocks.token = token; return true; }),
  researchDeletionToken: () => mocks.token,
  clearResearchDeletionToken: vi.fn(() => { mocks.token = null; }),
}));

beforeEach(() => {
  vi.clearAllMocks();
  mocks.token = null;
  mocks.consent.mockResolvedValue({ deletion_token: "deletion-token-12345678901234567890", expires_at: "2027-01-01T00:00:00Z", granted_at: "2026-11-30T12:00:00Z" });
  mocks.start.mockResolvedValue({ session_id: "session-123", experiment_id: "FINPULSE-EXP-002",
    variant: "control", task_id: "research-bond-v1", material: "Материал задания", question: "Размер платежа?",
    options: [{ id: "opaque-123", label: "60 рублей" }], analysis: null });
  mocks.complete.mockResolvedValue({ data: { saved: true } });
  mocks.withdraw.mockResolvedValue({ deleted: true });
});

it("completes a task using the server option ID and requires rating", async () => {
  render(<Research />);
  fireEvent.click(screen.getByRole("button", { name: "Соглашаюсь и начинаю задание" }));
  expect(await screen.findByText("Материал задания")).toBeInTheDocument();
  expect(screen.queryByText("Дополнительный разбор")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Перейти к вопросу" }));
  expect(screen.getByRole("button", { name: "Завершить" })).toBeDisabled();
  fireEvent.click(screen.getByLabelText("60 рублей"));
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "4" } });
  fireEvent.click(screen.getByRole("button", { name: "Завершить" }));
  expect(await screen.findByText(/Спасибо! Результат сохранён/)).toBeInTheDocument();
  expect(mocks.complete).toHaveBeenCalledWith("session-123", {
    answer_option: "opaque-123", usefulness_rating: 4, anonymous_id: "participant-123",
  });
});

it("disables repeated starts while the request is pending and shows failure", async () => {
  let reject!: (error: Error) => void;
  mocks.start.mockReturnValue(new Promise((_, fail) => { reject = fail; }));
  render(<Research />);
  const button = screen.getByRole("button", { name: "Соглашаюсь и начинаю задание" });
  fireEvent.click(button); fireEvent.click(button);
  expect(button).toBeDisabled();
  await waitFor(() => expect(mocks.start).toHaveBeenCalledTimes(1));
  reject(new Error("conflict"));
  expect(await screen.findByRole("alert")).toHaveTextContent("Не удалось начать");
  await waitFor(() => expect(button).toBeEnabled());
  expect(screen.getByRole("button", { name: "Отозвать согласие и удалить research-данные" })).toBeVisible();
});

it("withdraws a grant immediately when browser storage cannot retain the deletion token", async () => {
  const { storeResearchDeletionToken } = await import("../../utils/analytics");
  vi.mocked(storeResearchDeletionToken).mockReturnValue(false);
  render(<Research />);
  fireEvent.click(screen.getByRole("button", { name: "Соглашаюсь и начинаю задание" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Согласие отозвано");
  expect(mocks.withdraw).toHaveBeenCalledWith("participant-123", "deletion-token-12345678901234567890");
  expect(mocks.start).not.toHaveBeenCalled();
});
