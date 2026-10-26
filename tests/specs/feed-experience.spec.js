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

test('incident cards use subtle states and respect reduced motion', async ({ page }) => {
  await page.goto('/');
  const sig = page.locator('.post.sig-alert').first();
  await expect(sig).toBeVisible();
  const preview = sig.locator('.post-image-container');
  expect(await preview.evaluate(el => getComputedStyle(el).borderBottomWidth)).toBe('0px');
  const severity = sig.locator('.severity-inline-badge');
  await expect(severity).toBeVisible();
  expect(await severity.evaluate(el => getComputedStyle(el).borderTopWidth)).toBe('0px');
  await expect.poll(() => sig.evaluate(el => getComputedStyle(el).animationName)).toContain('sig-border-breathe');
  await page.emulateMedia({ reducedMotion: 'reduce' });
  expect(await sig.evaluate(el => parseFloat(getComputedStyle(el).animationDuration))).toBeLessThan(0.001);
});
