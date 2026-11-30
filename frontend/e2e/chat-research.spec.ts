import { expect, test } from "@playwright/test";

test("chat shows model-unavailable error and recovers on retry", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("accessToken", "mock-access");
    localStorage.setItem("refreshToken", "mock-refresh");
  });
  await page.route("**/api/me", (route) => route.fulfill({ status: 200, json: {
    id: 10, email: "user@example.test", roles: ["user"], permissions: ["chat:use"],
  } }));
  await page.route("**/api/chat", (route) => route.fulfill({ status: 200, json: [
    { id: 1, title: "Общий чат", is_default: true },
  ] }));
  await page.route("**/api/chat/history**", (route) => route.fulfill({ status: 200, json: [] }));
  let attempts = 0;
  await page.route("**/api/chat/send", (route) => {
    attempts += 1;
    if (attempts === 1) return route.fulfill({ status: 503, json: { detail: "CHAT_MODEL_UNAVAILABLE" } });
    return route.fulfill({ status: 200, json: { answer: "Ответ после восстановления.", chat_id: 1 } });
  });

  await page.goto("/chat");
  const prompt = page.getByPlaceholder("Спросите про рынок, портфель или риск...");
  await expect(page.getByText("История пуста")).toBeVisible();
  await prompt.fill("Объясни риск облигаций");
  await page.getByRole("button", { name: "Отправить" }).click();
  await expect(page.getByText("Модель чата временно недоступна. Попробуйте ещё раз через минуту.")).toBeVisible();
  await expect(page.getByText("Объясни риск облигаций")).toBeVisible();

  await prompt.fill("Повторить после восстановления");
  await page.getByRole("button", { name: "Отправить" }).click();
  await expect(page.getByText("Ответ после восстановления.")).toBeVisible();
  expect(attempts).toBe(2);
});

test("research consent, withdrawal and renewed explicit consent", async ({ page }) => {
  let grants = 0;
  let withdrawals = 0;
  const researchEvents: Record<string, unknown>[] = [];
  const epochs = ["2026-11-30T12:00:00Z", "2026-11-30T13:00:00Z"];
  await page.route("**/api/research/ai-summary/consent", (route) => {
    grants += 1;
    return route.fulfill({ status: 200, json: {
      deletion_token: `mock-delete-token-${grants}-long-enough-123456`,
      expires_at: "2027-02-28T12:00:00Z", granted_at: epochs[grants - 1],
    } });
  });
  await page.route("**/api/research/ai-summary/start", (route) => route.fulfill({ status: 201, json: {
    experiment_id: "FINPULSE-EXP-002", variant: "control", session_id: `research-session-${grants}`,
    task_id: "research-bond-v1", material: "Синтетический учебный материал.", question: "Каков купон?",
    options: [{ id: "option-1", label: "60 рублей" }], analysis: null,
  } }));
  await page.route("**/api/research/ai-summary/withdraw", (route) => {
    withdrawals += 1;
    return route.fulfill({ status: 200, json: { deleted: true } });
  });
  await page.route("**/api/analytics/events", (route) => {
    researchEvents.push(route.request().postDataJSON());
    return route.fulfill({ status: 202, json: { accepted: true } });
  });

  await page.goto("/research/ai-summary");
  await expect(page.getByText(/Вы можете добровольно принять участие/)).toBeVisible();
  expect(researchEvents).toHaveLength(0);
  await page.getByRole("button", { name: "Соглашаюсь и начинаю задание" }).click();
  await expect(page.getByText("Синтетический учебный материал.")).toBeVisible();
  await expect.poll(() => researchEvents.length).toBeGreaterThan(0);
  expect(researchEvents.every((event) => event.research_consent_granted_at === epochs[0])).toBe(true);
  await page.getByRole("button", { name: "Отозвать согласие и удалить research-данные" }).click();
  await expect(page.getByText(/Согласие отозвано, связанные research-данные удалены/)).toBeVisible();
  expect(withdrawals).toBe(1);

  await page.reload();
  await page.getByRole("button", { name: "Соглашаюсь и начинаю задание" }).click();
  await expect(page.getByText("Синтетический учебный материал.")).toBeVisible();
  expect(grants).toBe(2);
  await expect.poll(() => researchEvents.some((event) => event.research_consent_granted_at === epochs[1])).toBe(true);
});

test("research stays fail-closed when browser storage rejects the deletion token", async ({ page }) => {
  await page.addInitScript(() => {
    const original = Storage.prototype.setItem;
    Storage.prototype.setItem = function (key: string, value: string) {
      if (key === "finpulse_research_deletion_token") throw new Error("storage denied");
      return original.call(this, key, value);
    };
  });
  let started = false;
  let withdrawn = false;
  await page.route("**/api/research/ai-summary/consent", (route) => route.fulfill({ status: 200, json: {
    deletion_token: "mock-delete-token-storage-denied-123456", expires_at: "2027-02-28T12:00:00Z",
    granted_at: "2026-11-30T12:00:00Z",
  } }));
  await page.route("**/api/research/ai-summary/start", (route) => {
    started = true;
    return route.fulfill({ status: 201, json: {} });
  });
  await page.route("**/api/research/ai-summary/withdraw", (route) => {
    withdrawn = true;
    return route.fulfill({ status: 200, json: { deleted: true } });
  });

  await page.goto("/research/ai-summary");
  await page.getByRole("button", { name: "Соглашаюсь и начинаю задание" }).click();
  await expect(page.getByRole("alert")).toContainText("Согласие отозвано");
  expect(withdrawn).toBe(true);
  expect(started).toBe(false);
});

test("product analytics route denies a user without its permission", async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem("accessToken", "mock-access");
    localStorage.setItem("refreshToken", "mock-refresh");
  });
  await page.route("**/api/me", (route) => route.fulfill({ status: 200, json: {
    id: 10, email: "user@example.test", roles: ["user"], permissions: ["news:read"],
  } }));
  let overviewRequested = false;
  await page.route("**/api/admin/product-analytics/overview**", (route) => {
    overviewRequested = true;
    return route.fulfill({ status: 403, json: { detail: "Forbidden" } });
  });

  await page.goto("/admin/product-analytics");
  await expect(page.getByRole("heading", { name: "403 Forbidden" })).toBeVisible();
  expect(overviewRequested).toBe(false);
});
