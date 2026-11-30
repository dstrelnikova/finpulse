import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import ProductAnalytics from "../../pages/ProductAnalytics";

const mocks = vi.hoisted(() => ({ overview: vi.fn() }));
vi.mock("../../api/analytics", () => ({ getAnalyticsOverview: mocks.overview, calculateSampleSize: vi.fn() }));
const empty = { active_users: 0, sessions: 0, new_registrations: 0, activated_users: 0,
  activation_rate: null, ai_analysis_views: 0, ai_success_rate: null, funnel: [], note: "Нет событий",
  feedback_responses: 0, factual_error_reports: 0, research_started: 0, research_completed: 0,
  experiment_variants: [] };
beforeEach(() => { vi.clearAllMocks(); mocks.overview.mockResolvedValue(empty); });

it("renders empty metrics and requests the selected period", async () => {
  render(<ProductAnalytics />);
  expect(await screen.findByText("Нет событий")).toBeInTheDocument();
  expect(screen.getAllByText("Недостаточно данных")).toHaveLength(2);
  fireEvent.change(screen.getByLabelText("Период аналитики"), { target: { value: "28" } });
  expect(mocks.overview).toHaveBeenLastCalledWith(28);
  expect(await screen.findByText("Нет событий")).toBeInTheDocument();
});

it("hides old results when a newly selected period fails", async () => {
  mocks.overview.mockResolvedValueOnce(empty).mockRejectedValueOnce(new Error("offline"));
  render(<ProductAnalytics />);
  await screen.findByText("Нет событий");
  fireEvent.change(screen.getByLabelText("Период аналитики"), { target: { value: "90" } });
  expect(await screen.findByText(/Не удалось загрузить аналитику/)).toBeInTheDocument();
  expect(screen.queryByText("Нет событий")).not.toBeInTheDocument();
});
