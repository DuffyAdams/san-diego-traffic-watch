import { test, expect } from '@playwright/test';
import { resetMockData } from '../support/test-helpers.js';

test.beforeEach(async ({ request }) => { await resetMockData(request); });

test('recovers from an initial feed failure without creating a fake incident', async ({ page }) => {
  let fail = true;
  await page.route('**/api/incidents?*', async route => {
    if (fail) await route.fulfill({ status: 503, body: 'Unavailable' });
    else await route.continue();
  });
  await page.goto('/');
  await expect(page.getByRole('alert').filter({ hasText: 'Unable to load incidents' })).toBeVisible({ timeout: 15000 });
  await expect(page.locator('.post')).toHaveCount(0);
  fail = false;
  await page.getByRole('button', { name: 'Try again' }).click();
  await expect(page.locator('.post').first()).toBeVisible();
  await expect(page.getByRole('alert').filter({ hasText: 'Unable to load incidents' })).toHaveCount(0);
});

test('empty search can be cleared and incident locations work with a keyboard', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('.post').first()).toBeVisible();
  await page.locator('.search-toggle').click();
  await page.getByRole('searchbox').fill('no-such-incident-xyz');
  await expect(page.getByRole('button', { name: 'Show all incidents' })).toBeVisible();
  await page.getByRole('button', { name: 'Show all incidents' }).click();
  await expect(page.locator('.post').first()).toBeVisible();
  const location = page.getByRole('button', { name: /Show Downtown on map/i }).first();
  await location.focus();
  await location.press('Enter');
  await expect(page.getByRole('button', { name: 'Map', exact: true })).toHaveAttribute('aria-pressed', 'true');
});

test('incident cards stay still and state severity in words', async ({ page }) => {
  await page.goto('/');
  const sig = page.locator('.post.sig-alert').first();
  await expect(sig).toBeVisible();
  await expect(sig.locator('.severity-inline-badge')).toHaveText('Critical severity');
  await expect(sig.locator('.active-status')).toHaveText('Active');
  expect(await sig.evaluate(el => getComputedStyle(el).animationName)).toBe('none');
});

test('filters set in stats stay visible and do not follow you to another source', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Stats', exact: true }).click();
  const filtered = page.waitForRequest(request => request.url().includes('type=Road+Closure'));
  await page.locator('.breakdown-item').filter({ hasText: 'Road Closure' }).click();
  await filtered;
  await page.getByRole('button', { name: 'Stats', exact: true }).click();
  const chip = page.getByRole('button', { name: 'Remove filter: Road Closure' });
  await expect(chip).toBeVisible();

  const next = page.waitForRequest(request => request.url().includes('/api/incidents?') && request.url().includes('source=SDFD'));
  await page.getByRole('button', { name: 'Fire', exact: true }).click();
  expect(new URL((await next).url()).searchParams.has('type')).toBe(false);
  await expect(chip).toHaveCount(0);
  await expect(page.locator('.post').first()).toBeVisible();
});

test('an inactive incident can still be shown on the map', async ({ page }) => {
  await page.goto('/');
  const card = page.locator('.post:not(.active)').first();
  const type = await card.locator('h3').innerText();
  await card.locator('button.post-location').click();
  await expect(page.locator('.map-status')).toBeHidden({ timeout: 20_000 });
  const details = page.locator('.hover-card.is-clicked');
  await expect(details).toContainText(type);
  await expect(details).toContainText('Inactive');
  await details.getByRole('button', { name: 'Close incident details' }).click();
  await expect(page.locator('.icon-wrapper.inactive')).toHaveCount(0);
});

test('an ongoing SIG Alert stays at the top after newer incidents push it down', async ({ page }) => {
  const incident = (id, minutes, extra = {}) => ({ incident_no: id, type: 'Traffic Hazard', active: true,
    timestamp: new Date(Date.now() - minutes * 60000).toISOString(), description: id, location: id,
    latitude: 32.75, longitude: -117.15, ...extra });
  await page.route('**/api/incidents?*', route => route.fulfill({ json: [
    ...[1, 2, 3, 4].map(n => incident(`hazard-${n}`, n)),
    incident('I-15 at Miramar', 40, { type: 'SIG Alert' }),
  ] }));
  await page.goto('/');
  const banner = page.locator('.alert-banner');
  await expect(banner).toHaveText(/SIG Alert\s+I-15 at Miramar/);
  await banner.click();
  await expect(page.getByRole('button', { name: 'Map', exact: true })).toHaveAttribute('aria-pressed', 'true');
});

test.describe('outside Pacific time', () => {
  test.use({ timezoneId: 'America/New_York' });

  test('incident times are San Diego times', async ({ page }) => {
    // The API sends San Diego wall-clock time with no offset.
    const pacific = new Intl.DateTimeFormat('sv-SE', { timeZone: 'America/Los_Angeles',
      dateStyle: 'short', timeStyle: 'medium' }).format(new Date(Date.now() - 10 * 60000));
    await page.route('**/api/incidents?*', route => route.fulfill({ json: [
      { incident_no: 'tz-1', timestamp: pacific, type: 'Traffic Hazard', location: 'I-5', description: 'Debris', active: true },
    ] }));
    await page.goto('/');
    await expect(page.locator('.post time')).toContainText(/1[01] min\. ago/);
  });
});
