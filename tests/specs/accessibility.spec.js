import AxeBuilder from "@axe-core/playwright";
import { test, expect } from "@playwright/test";
import { gotoApp, resetMockData } from "../support/test-helpers.js";

test.beforeEach(async ({ request }) => {
  await resetMockData(request);
});

test("keeps critical accessibility violations at zero on the main feed", async ({ page }, testInfo) => {
  await gotoApp(page);

  const results = await new AxeBuilder({ page }).analyze();
  const criticalViolations = results.violations.filter(
    (violation) => violation.impact === "critical",
  );

  await testInfo.attach("axe-results.json", {
    body: JSON.stringify(results, null, 2),
    contentType: "application/json",
  });

  expect(criticalViolations).toEqual([]);
});

test("supports keyboard access to search, diagnostics, and comments", async ({ page }) => {
  await gotoApp(page);

  for (const name of ["Traffic", "SDPD", "Sheriff", "Fire", "Map", "Search incidents"]) {
    await page.keyboard.press("Tab");
    await expect(page.getByRole("button", { name, exact: true })).toBeFocused();
  }

  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: /accessibility mode/i })).toBeFocused();

  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: /switch to/i })).toBeFocused();

  await page.keyboard.press("Tab");
  await expect(page.getByRole("button", { name: /^stats$/i })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByText("24-Hour Activity")).toBeVisible();

  await page.keyboard.press("Enter");
  await expect(page.getByText("24-Hour Activity")).toBeHidden();

  const searchToggle = page.getByRole("button", { name: "Search incidents", exact: true });
  await searchToggle.focus();
  await searchToggle.press("Enter");
  await expect(page.getByRole("searchbox")).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(searchToggle).toBeFocused();

  const comment = page.locator(".post").first().getByRole("button", { name: /^Comment/ });
  await comment.focus();
  await comment.press("Enter");
  await expect(page.getByRole("region", { name: /^Comments/ })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("region", { name: /^Comments/ })).toHaveCount(0);
  await expect(comment).toBeFocused();
});

for (const theme of ["light", "dark"]) {
  test(`text meets contrast guidelines in the ${theme} theme`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: theme, reducedMotion: "reduce" });
    await gotoApp(page);
    await page.getByRole("button", { name: "Stats", exact: true }).click();
    await expect(page.locator(".breakdown-item").first()).toBeVisible();
    await expect(page.locator(".activity-chart-section")).toHaveAttribute("aria-busy", "false");
    const { violations } = await new AxeBuilder({ page }).withRules(["color-contrast", "nested-interactive"]).analyze();
    expect(violations.flatMap(({ nodes }) => nodes.map((node) => node.failureSummary))).toEqual([]);
  });
}
