import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import { gotoApp, resetMockData } from "../support/test-helpers.js";

async function pickPlace(page, field, text, option) {
  await page.getByRole("combobox", { name: field }).fill(text);
  await page.getByRole("option", { name: option }).click();
}

async function addCommute(page) {
  await page.getByRole("button", { name: /Add your commute/ }).click();
  await pickPlace(page, "From", "pacific", /Pacific Beach/);
  await pickPlace(page, "To", "downtown", /Downtown San Diego/);
  await page.getByRole("button", { name: "Show my commute" }).click();
  await expect(page.getByRole("heading", { name: "My commute" })).toBeVisible();
}

test.beforeEach(async ({ page, request }) => {
  await resetMockData(request);
  await gotoApp(page);
});

test("a commute shows only what is on the route, and survives a reload", async ({ page }) => {
  await addCommute(page);
  await expect(page.locator(".commute-bar")).toContainText("Pacific Beach → Downtown San Diego");
  await expect(page.locator(".commute-bar")).toContainText("via I-5 S · 8.5 mi");
  await expect(page.locator(".post")).toHaveCount(1);
  await expect(page.locator(".post")).toContainText("Downtown");

  await page.reload();
  await expect(page.getByRole("heading", { name: "My commute" })).toBeVisible();
  await expect(page.locator(".post")).toHaveCount(1);

  const toggle = page.getByRole("switch", { name: "Show only my commute" });
  await toggle.click();
  await expect(page.getByRole("heading", { name: "Traffic incidents" })).toBeVisible();
  await expect(page.locator(".post").nth(3)).toBeVisible();
  await toggle.click();
  await expect(page.locator(".post")).toHaveCount(1);
});

test("addresses are never part of a URL", async ({ page }) => {
  const urls = [];
  page.on("request", (request) => urls.push(decodeURIComponent(request.url())));
  const feed = page.waitForRequest((request) => Boolean(request.headers()["x-commute"]));
  await addCommute(page);
  expect((await feed).headers()["x-commute"]).toBe("32.79984,-117.23504;32.7157,-117.1611;I-5 S");
  expect(urls.filter((url) => /pacific|downtown|117\.2|32\.7/i.test(url))).toEqual([]);
});

test("the other way to go and the way back keep the chosen freeway", async ({ page }) => {
  await page.getByRole("button", { name: /Add your commute/ }).click();
  await pickPlace(page, "From", "pacific", /Pacific Beach/);
  await pickPlace(page, "To", "petco", /Petco Park/);
  await page.getByRole("radio", { name: /SR-163 S/ }).check({ force: true });
  await page.getByRole("button", { name: "Show my commute" }).click();
  await expect(page.locator(".commute-bar")).toContainText("via SR-163 S");
  await page.getByRole("button", { name: "Swap direction" }).click();
  await expect(page.locator(".commute-bar")).toContainText("Petco Park → Pacific Beach");
  await expect(page.locator(".commute-bar")).toContainText("via SR-163 N");

  // Editing starts from what is saved, including the chosen way.
  await page.getByRole("button", { name: /Edit commute/ }).click();
  await expect(page.getByRole("combobox", { name: "From" })).toHaveValue("Petco Park, San Diego");
  await expect(page.getByRole("radio", { name: /SR-163 N/ })).toBeChecked();
  await page.getByRole("button", { name: "Remove commute" }).click();
  await expect(page.getByRole("button", { name: /Add your commute/ })).toBeVisible();
  await expect(page.locator(".post").nth(3)).toBeVisible();
});

test("a quiet route says so", async ({ page }) => {
  await page.getByRole("button", { name: /Add your commute/ }).click();
  await pickPlace(page, "From", "1200 main", /Ramona/);
  await pickPlace(page, "To", "1200 main", /El Cajon/);
  await page.getByRole("radio", { name: /I-5/ }).check({ force: true });
  await page.route("**/api/incidents?*", (route) =>
    route.request().headers()["x-commute"] ? route.fulfill({ json: [] }) : route.fallback());
  await page.getByRole("button", { name: "Show my commute" }).click();
  await expect(page.getByText("Your route looks clear")).toBeVisible();
  await page.getByRole("button", { name: "Show all traffic" }).click();
  await expect(page.locator(".post").first()).toBeVisible();
});

test("places can be chosen with the keyboard, and an unknown one is explained", async ({ page }) => {
  await page.getByRole("button", { name: /Add your commute/ }).click();
  const from = page.getByRole("combobox", { name: "From" });
  await from.fill("1200 main");
  await expect(page.getByRole("option")).toHaveCount(2);
  await from.press("ArrowDown");
  await from.press("Enter");
  await expect(from).toHaveValue("1200 E Main St, El Cajon 92019");
  await from.fill("los angeles");
  await expect(page.getByText(/No match in San Diego County/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Show my commute" })).toBeDisabled();
  await from.fill("1200 main");
  await expect(page.getByRole("option")).toHaveCount(2);
  await from.press("Escape");
  await expect(page.getByRole("option")).toHaveCount(0);
  await expect(page.getByRole("dialog")).toBeVisible();
});

test("the commute sheet and bar meet accessibility checks in both themes", async ({ page }) => {
  for (const colorScheme of ["light", "dark"]) {
    await page.emulateMedia({ colorScheme });
    await page.evaluate(() => localStorage.clear());
    await page.reload();
    await page.getByRole("button", { name: /Add your commute/ }).click();
    await pickPlace(page, "From", "pacific", /Pacific Beach/);
    await page.getByRole("combobox", { name: "To" }).fill("a");
    await page.getByRole("combobox", { name: "To" }).fill("main");
    await expect(page.getByRole("option").first()).toBeVisible();
    await page.waitForTimeout(350);
    expect((await new AxeBuilder({ page }).include("dialog").analyze()).violations).toEqual([]);
    await pickPlace(page, "To", "downtown", /Downtown/);
    await page.getByRole("button", { name: "Show my commute" }).click();
    await expect(page.getByRole("switch")).toBeVisible();
    await page.waitForTimeout(350);
    expect((await new AxeBuilder({ page }).include(".commute-bar").analyze()).violations).toEqual([]);
  }
});

test("long dispatch details scroll inside the card, front and back", async ({ page }) => {
  const details = Array.from({ length: 60 }, (_, i) => `Unit ${i} update: lane three still blocked by debris`);
  await page.route("**/api/incidents?*", async (route) => {
    const response = await route.fetch();
    const incidents = await response.json();
    await route.fulfill({ response, json: incidents.map((incident) => ({ ...incident, Details: details, type: "Traffic Hazard" })) });
  });
  await page.reload();
  const card = page.locator(".post").first();
  const before = (await card.boundingBox()).height;
  await card.getByRole("button", { name: "Dispatch details" }).click();
  const log = card.getByRole("region", { name: "Dispatch details" });
  await expect(log).toBeVisible();
  await page.waitForTimeout(300);
  expect((await card.boundingBox()).height).toBeLessThanOrEqual(before + 180);
  // The last line is still reachable.
  await log.focus();
  await page.keyboard.press("End");
  await expect(log.getByText("Unit 59 update")).toBeInViewport();

  await card.getByRole("button", { name: /^Comment/ }).click();
  await expect(card.locator(".comments-overlay")).toBeVisible();
  await page.waitForTimeout(600);
  expect((await card.boundingBox()).height).toBeLessThanOrEqual(480);
});
