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
  await expect(sig.locator('.severity-inline-badge')).toContainText('Critical severity');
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
  const type = await card.locator('h3').textContent();
  await card.locator('button.post-location').click();
  await expect(page.locator('.map-status')).toBeHidden({ timeout: 20_000 });
  const details = page.locator('.hover-card.is-clicked');
  await expect(details).toContainText(type.trim());
  await expect(details).toContainText('Inactive');
  await details.getByRole('button', { name: 'Close incident details' }).click();
  await expect(page.locator('.icon-wrapper.inactive')).toHaveCount(0);
});

const liveIncident = (id, minutes, extra = {}) => ({ incident_no: id, type: 'Traffic Hazard', active: true,
  timestamp: new Date(Date.now() - minutes * 60000).toISOString(), description: id, location: id, source: 'CHP',
  latitude: 32.75, longitude: -117.15, ...extra });

// Headlines ask for incident types; the feed does not.
async function serveIncidents(page, feed, headlines) {
  await page.route('**/api/incidents?*', route => {
    const wantsHeadlines = new URL(route.request().url()).searchParams.has('type');
    return route.fulfill({ json: wantsHeadlines ? headlines() : feed });
  });
}

test('an ongoing SIG Alert older than the first page leads the feed until it ends', async ({ page }) => {
  test.setTimeout(60_000);
  let active = true;
  await serveIncidents(page, [1, 2, 3, 4].map(n => liveIncident(`hazard-${n}`, n)),
    () => [liveIncident('I-15 at Miramar', 200, { type: 'SIG Alert', active })]);
  await page.goto('/');
  const first = page.locator('.post').first();
  await expect(first).toHaveClass(/sig-alert/);
  await expect(first).toContainText('I-15 at Miramar');
  await expect(first).toContainText('Lanes blocked 30+ minutes');
  await expect(page.locator('.post')).toHaveCount(5);
  active = false;
  await expect(first).toContainText('hazard-1', { timeout: 30_000 });
  await expect(page.locator('.post').last()).toContainText('I-15 at Miramar');
});

test('headlines cover every agency, lead with SIG Alerts and open the map', async ({ page }) => {
  await serveIncidents(page, [liveIncident('hazard', 1)], () => [
    liveIncident('Main St', 2, { type: 'Structure Residential', source: 'SDFD', active: false }),
    liveIncident('Broadway', 3, { type: '116 - DISCHARGE OF A FIREARM', source: 'SDSO' }),
    liveIncident('I-15 at Miramar', 90, { type: 'SIG Alert' }),
    liveIncident('Old St', 60 * 13, { type: 'Vegetation Fire', source: 'SDFD', active: false }),
    liveIncident('Elm St', 1, { type: 'SPECIAL DETAIL', source: 'SDPD' }),
  ]);
  await page.goto('/');
  const ticker = page.getByRole('region', { name: 'Important incidents' });
  const items = ticker.locator('.ticker-group').first().locator('li');
  await expect(items).toHaveCount(3);
  await expect(items.nth(0)).toContainText(/SIG Alert\s+I-15 at Miramar.*Active/);
  await expect(items.nth(1)).toContainText(/Discharge of a Firearm\s+Broadway/);
  await expect(items.nth(2)).toContainText(/Structure Residential\s+Main St/);
  await expect(items.nth(2)).not.toContainText('Active');

  const state = () => ticker.locator('.ticker-track').evaluate(el => getComputedStyle(el).animationPlayState);
  expect(await state()).toBe('running');
  await ticker.getByRole('button', { name: 'Pause headlines' }).click();
  expect(await state()).toBe('paused');

  await items.nth(0).getByRole('button').focus();
  await page.keyboard.press('Enter');
  await expect(page.getByRole('button', { name: 'Map', exact: true })).toHaveAttribute('aria-pressed', 'true');
});

test('the headline bar says when nothing major is happening, or when it cannot tell', async ({ page }) => {
  let fail = false;
  await page.route('**/api/incidents?*', route => {
    if (!new URL(route.request().url()).searchParams.has('type')) return route.fulfill({ json: [liveIncident('hazard', 1)] });
    return fail ? route.fulfill({ status: 500, body: 'nope' }) : route.fulfill({ json: [] });
  });
  await page.goto('/');
  const ticker = page.getByRole('region', { name: 'Important incidents' });
  await expect(ticker).toContainText('No major incidents right now');
  fail = true;
  await page.reload();
  await expect(ticker).toContainText('Headlines are unavailable right now');
});

test('reduced motion turns the headlines into a still, scrollable row', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  const ticker = page.getByRole('region', { name: 'Important incidents' });
  await expect(ticker.locator('.ticker-group').first().locator('li').first()).toBeVisible();
  expect(await ticker.locator('.ticker-track').evaluate(el => getComputedStyle(el).animationName)).toBe('none');
  expect(await ticker.locator('.ticker-content').evaluate(el => getComputedStyle(el).overflowX)).toBe('auto');
  await expect(ticker.locator('.ticker-group[aria-hidden="true"]')).toBeHidden();
  await expect(ticker.locator('.ticker-pause')).toBeHidden();
});

test('a card flips over to its comments and back', async ({ page }) => {
  await page.goto('/');
  for (const card of [page.locator('.post.ongoing').first(), page.locator('.post:not(.ongoing)').first()]) {
    const flat = () => card.evaluate(el => el.getAnimations().length === 0);
    const before = await card.boundingBox();
    await card.locator('.comment-button').click();
    const turning = await card.evaluate(el => getComputedStyle(el).transform);
    expect(turning).toMatch(/^matrix3d/);
    const panel = card.locator('.comments-overlay');
    await expect(panel).toBeFocused();
    await expect.poll(flat).toBe(true);
    // The back fills the whole card.
    const [outer, inner] = [await card.boundingBox(), await panel.boundingBox()];
    for (const side of ['x', 'y', 'width', 'height']) expect(Math.abs(outer[side] - inner[side])).toBeLessThan(1);
    expect(outer.width).toBeCloseTo(before.width, 0);
    await card.getByRole('button', { name: 'Close comments' }).click();
    await expect(panel).toHaveCount(0);
    await expect(card.locator('.comment-button')).toBeFocused();
    await expect.poll(flat).toBe(true);
  }
});

test('a like colors only the heart', async ({ page }) => {
  await page.goto('/');
  const like = page.locator('.post .like-button').first();
  const look = () => like.evaluate(el => ({ background: getComputedStyle(el).backgroundColor,
    count: getComputedStyle(el.querySelector('span')).color, heart: getComputedStyle(el.querySelector('svg')).color }));
  await like.click();
  await expect(like).toHaveAttribute('aria-pressed', 'true');
  await page.mouse.move(0, 0);
  await expect.poll(async () => { const now = await look(); return now.heart !== now.count; }).toBe(true);
  expect((await look()).background).toBe('rgba(0, 0, 0, 0)');
  const comment = await page.locator('.post .comment-button span').first().evaluate(el => getComputedStyle(el).color);
  expect((await look()).count).toBe(comment);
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
