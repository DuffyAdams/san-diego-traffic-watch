import { test, expect } from "@playwright/test";
import { gotoApp, resetMockData } from "../support/test-helpers.js";

// Regression coverage for states that used to be spread across boolean flags.

test.beforeEach(async ({ request }) => resetMockData(request));

const incidents = (prefix, count) => Array.from({ length: count }, (_, i) => ({
  incident_no: `${prefix}-${i}`, timestamp: new Date(Date.now() - i * 60000).toISOString(),
  description: `${prefix} incident ${i}`, location: prefix, active: true,
}));

test("the offline warning is removed when the connection returns", async ({ page, context }) => {
  await gotoApp(page);
  const offline = page.locator(".toast").filter({ hasText: "You are offline" });
  await context.setOffline(true);
  await expect(offline).toHaveCount(1);
  await context.setOffline(false);
  await expect(page.locator(".toast").filter({ hasText: "Connection restored" })).toBeVisible();
  await expect(offline).toHaveCount(0);
});

test("starting offline shows a retryable error instead of endless skeletons", async ({ page }) => {
  await page.addInitScript(() => {
    window.__online = false;
    Object.defineProperty(navigator, "onLine", { configurable: true, get: () => window.__online });
  });
  await page.goto("/");
  await expect(page.getByRole("alert").filter({ hasText: "Unable to load incidents" })).toBeVisible();
  await expect(page.locator(".loading-container")).toHaveCount(0);
  await page.evaluate(() => {
    window.__online = true;
    window.dispatchEvent(new Event("online"));
  });
  await expect(page.locator(".post").first()).toBeVisible();
  await expect(page.getByRole("alert").filter({ hasText: "Unable to load incidents" })).toHaveCount(0);
});

test("a failed feed recovers on the next background refresh", async ({ page }) => {
  test.setTimeout(60_000);
  let fail = true;
  await page.route("**/api/incidents?*", async (route) => {
    if (fail) await route.fulfill({ status: 503, body: "Unavailable" });
    else await route.continue();
  });
  await page.goto("/");
  const alert = page.getByRole("alert").filter({ hasText: "Unable to load incidents" });
  await expect(alert).toBeVisible({ timeout: 15_000 });
  fail = false;
  // No click: the 20 s refresh must retry the feed rather than reconcile
  // results into a list hidden behind the error panel.
  await expect(page.locator(".post").first()).toBeVisible({ timeout: 30_000 });
  await expect(alert).toHaveCount(0);
});

test("a failed page asks for a tap instead of retrying on every scroll", async ({ page }) => {
  let failPages = true;
  let pageRequests = 0;
  await page.route("**/api/incidents?*", async (route) => {
    const params = new URL(route.request().url()).searchParams;
    if (!params.has("cursor")) return route.fulfill({ json: incidents("first", 15) });
    pageRequests++;
    if (failPages) return route.fulfill({ status: 503, body: "Unavailable" });
    return route.fulfill({ json: incidents("next", 1) });
  });
  await gotoApp(page);
  const indicator = page.locator(".scroll-indicator");
  await indicator.dispatchEvent("click");
  await expect(indicator).toContainText("Couldn't load more incidents", { timeout: 15_000 });
  const attempts = pageRequests;
  for (let i = 0; i < 3; i++) {
    await page.mouse.wheel(0, 4000);
    await page.waitForTimeout(250);
  }
  expect(pageRequests).toBe(attempts);
  failPages = false;
  await indicator.dispatchEvent("click");
  await expect(page.locator(".post")).toHaveCount(16);
});

test("the stats chart keeps its period until the next period's data arrives", async ({ page }) => {
  let releaseWeek;
  const weekGate = new Promise((resolve) => { releaseWeek = resolve; });
  await page.route("**/api/incident_stats?**", async (route) => {
    const params = new URL(route.request().url()).searchParams;
    const response = await route.fetch();
    const data = await response.json();
    if (params.get("date_filter") === "week") {
      await weekGate;
      return route.fulfill({ json: { ...data, hourlyData: Array(7).fill(3) } });
    }
    return route.fulfill({ json: { ...data, hourlyData: Array(24).fill(4) } });
  });
  await gotoApp(page);
  await page.getByRole("button", { name: "Stats", exact: true }).click();
  const bars = page.locator(".bar-wrapper");
  const chart = page.locator(".activity-chart-section");
  await expect(bars).toHaveCount(24);
  await expect(chart).toHaveAttribute("aria-busy", "false");

  await page.getByRole("button", { name: "Week", exact: true }).click();
  await expect(page.getByRole("button", { name: "Week", exact: true })).toHaveClass(/active/);
  await expect(chart).toHaveAttribute("aria-busy", "true");
  // Old behavior: the last 7 hourly buckets were relabeled as weekdays.
  await expect(bars).toHaveCount(24);

  releaseWeek();
  await expect(bars).toHaveCount(7);
  await expect(chart).toHaveAttribute("aria-busy", "false");
});

test("a failed comment keeps the draft and reports the failure", async ({ page }) => {
  await page.route("**/api/incidents/*/comment", (route) => route.fulfill({ status: 500, body: "nope" }));
  await gotoApp(page);
  const card = page.locator(".post").first();
  await card.getByRole("button", { name: /^Comment/i }).click();
  const input = page.getByPlaceholder("Write a comment...");
  await input.fill("Detour confirmed.");
  await page.getByRole("button", { name: /send/i }).click();
  await expect(card.getByRole("alert")).toHaveText("Failed to submit comment.", { timeout: 10_000 });
  await expect(input).toHaveValue("Detour confirmed.");
  await expect(page.getByRole("button", { name: /send/i })).toBeEnabled();
});

test("a background refresh keeps the comment being typed", async ({ page }) => {
  test.setTimeout(60_000);
  let likes = 1;
  await page.route("**/api/incidents?*", (route) =>
    route.fulfill({ json: incidents("live", 3).map((incident) => ({ ...incident, timestamp: "2026-01-05 08:00:00", likes })) }),
  );
  await gotoApp(page);
  const card = page.locator(".post").first();
  await card.getByRole("button", { name: /^Comment/i }).click();
  const input = page.getByPlaceholder("Write a comment...");
  await input.fill("Right lane still blocked");
  // Someone else likes the incident; the 20 s refresh then replaces the post.
  likes = 7;
  await expect(card.locator(".like-button")).toContainText("7", { timeout: 30_000 });
  await expect(input).toHaveValue("Right lane still blocked");
});

test("a failed like restores the count and marks the button", async ({ page }) => {
  await page.route("**/api/incidents/*/like", (route) => route.fulfill({ status: 500, body: "nope" }));
  await gotoApp(page);
  const like = page.locator(".post").first().locator(".like-button");
  const before = await like.innerText();
  await like.click();
  await expect(like).toHaveClass(/like-error/, { timeout: 10_000 });
  await expect(like).toHaveText(before);
});

test.describe("touch", () => {
  test.use({ hasTouch: true });

  test("a cancelled touch clears the swipe indicator", async ({ page }) => {
    await gotoApp(page);
    await page.evaluate(() => {
      const target = document.querySelector(".container");
      const touch = (x) => new Touch({ identifier: 1, target, clientX: x, clientY: 300 });
      target.dispatchEvent(new TouchEvent("touchstart", { touches: [touch(300)], bubbles: true }));
      target.dispatchEvent(new TouchEvent("touchmove", { touches: [touch(250)], bubbles: true }));
    });
    await expect(page.locator(".swipe-indicator")).toBeVisible();
    await page.evaluate(() => {
      const target = document.querySelector(".container");
      target.dispatchEvent(new TouchEvent("touchcancel", { touches: [], bubbles: true }));
    });
    await expect(page.locator(".swipe-indicator")).toHaveCount(0);
  });

  test("dragging sideways inside the comments sheet does not switch views", async ({ page }) => {
    await gotoApp(page);
    await page.locator(".post").first().getByRole("button", { name: /^Comment/ }).click();
    await page.locator("dialog .sheet-content").evaluate((target) => {
      const touch = (x) => new Touch({ identifier: 1, target, clientX: x, clientY: 300 });
      target.dispatchEvent(new TouchEvent("touchstart", { touches: [touch(300)], bubbles: true }));
      target.dispatchEvent(new TouchEvent("touchmove", { touches: [touch(100)], bubbles: true }));
      target.dispatchEvent(new TouchEvent("touchend", { touches: [], bubbles: true }));
    });
    await expect(page.locator(".feed")).toBeVisible();
    await expect(page.locator(".incidents-table")).toHaveCount(0);
  });
});

test("a map whose library fails to download offers a reload that recovers", async ({ page }) => {
  let failLibrary = true;
  await page.route(/maplibre-gl\.js/, (route) =>
    failLibrary ? route.abort("connectionfailed") : route.continue());
  await gotoApp(page);
  await page.getByRole("button", { name: /^map$/i }).click();
  const status = page.locator(".map-status");
  await expect(status).toContainText("reload the page", { timeout: 20_000 });
  // Browsers cache a failed module fetch, so an in-place retry cannot work.
  failLibrary = false;
  await Promise.all([
    page.waitForEvent("load"),
    status.getByRole("button", { name: "Reload page" }).click(),
  ]);
  await page.getByRole("button", { name: /^map$/i }).click();
  await expect(page.locator(".maplibregl-canvas").last()).toBeVisible({ timeout: 20_000 });
  await expect(status).toBeHidden({ timeout: 20_000 });
});
