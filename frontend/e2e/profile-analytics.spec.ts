import { expect, test } from "@playwright/test";

test("authenticated user updates profile preferences", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("accessToken", "mock-access");
    localStorage.setItem("refreshToken", "mock-refresh");
  });
  await page.route("**/api/me", (route) => route.fulfill({ status: 200, json: {
    id: 11, email: "profile@example.test", roles: ["user"],
    permissions: ["profile:read_own", "profile:update_own"],
  } }));
  const profile = {
    id: 11, name: "Profile User", email: "profile@example.test", market: "RU",
    investment_horizon: null, experience_level: null, risk_level: null, tickers: [], sectors: [],
  };
  let saved: Record<string, unknown> | null = null;
  await page.route("**/api/profile", (route) => {
    if (route.request().method() === "GET") return route.fulfill({ status: 200, json: profile });
    saved = route.request().postDataJSON();
    return route.fulfill({ status: 200, json: { ...profile, ...saved } });
  });

  await page.goto("/profile");
  await expect(page.getByRole("heading", { name: "Профиль FinPulse" })).toBeVisible();
  await page.getByRole("button", { name: "Изменить" }).click();
  await page.getByRole("button", { name: "Среднесрочный (месяцы)" }).click();
  await page.getByRole("button", { name: "+ SBER" }).click();
  await page.getByRole("button", { name: "Сохранить изменения" }).click();
  await expect(page.getByText("Сохранено")).toBeVisible();
  expect(saved).toMatchObject({ investment_horizon: "mid", tickers: ["SBER"] });
});

test("analytics dashboard allows the dedicated permission", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("accessToken", "mock-admin-access");
    localStorage.setItem("refreshToken", "mock-refresh");
  });
  await page.route("**/api/me", (route) => route.fulfill({ status: 200, json: {
    id: 99, email: "admin@example.test", roles: ["admin"], permissions: ["product_analytics:read"],
  } }));
  await page.route("**/api/admin/product-analytics/overview**", (route) => route.fulfill({ status: 200, json: {
    period_start: "2026-11-23T00:00:00Z", period_end: "2026-11-30T00:00:00Z",
    active_users: 0, sessions: 0, new_registrations: 0, activated_users: 0, activation_rate: null,
    ai_analysis_views: 0, ai_success_rate: null, funnel: [], note: "Недостаточно данных.",
    feedback_responses: 0, feedback_useful_rate: null, factual_error_reports: 0,
    research_started: 0, research_completed: 0, experiment_variants: [],
  } }));

  await page.goto("/admin/product-analytics");
  await expect(page.getByRole("heading", { name: "Продуктовая аналитика" })).toBeVisible();
  await expect(page.getByText("Недостаточно данных").first()).toBeVisible();
});
