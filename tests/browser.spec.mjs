import { test, expect } from '@playwright/test';

async function mockCloud(page, { lostResponse = false } = {}) {
  const submitted = [];
  const queued = new Set();
  const headers = [];
  await page.route('https://fonts.googleapis.com/**', route => route.abort());
  await page.route('https://printie-test.supabase.co/**', async route => {
    const request = route.request();
    const path = new URL(request.url()).pathname;
    if (path !== '/rest/v1/rpc/submit_job') return route.fulfill({ status: 404, body: 'Unexpected mock endpoint' });
    const body = request.postDataJSON(); submitted.push(body); headers.push(request.headers());
    const reply = data => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(data) });
    if (body.p_passcode !== 'paper-plane') return reply(null);
    queued.add(body.p_id);
    if (lostResponse && submitted.length === 1) return route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ message: 'Response interrupted' }) });
    return reply(body.p_id);
  });
  return { submitted, queued, headers };
}

test('no login: wrong passcode, then send and remember passcode', async ({ page }) => {
  const errors = []; page.on('pageerror', error => errors.push(error.message));
  const cloud = await mockCloud(page);
  await page.goto('/');
  await page.getByLabel('What’s on your mind?').fill('hi Taylor\na note from far away');
  // The block cursor sits after the last character, on the second line.
  const cursor = page.locator('.cursor-wrap:has(#message) .block-cursor');
  await expect(cursor).toBeVisible();
  const [box, area] = [await cursor.boundingBox(), await page.locator('#message').boundingBox()];
  expect(box.y).toBeGreaterThan(area.y + 20);
  expect(box.x).toBeGreaterThan(area.x + 100);
  await expect(page.locator('#preview')).toHaveText('hi Taylor\na note from far away');
  await page.getByLabel('Passcode').fill('nope-nope');
  await page.getByRole('button', { name: 'Send to printer' }).click();
  await expect(page.locator('#notice')).toContainText('passcode didn’t work');
  await page.getByLabel('Passcode').fill('paper-plane');
  await page.screenshot({ path: '.build/printie-desktop.png', fullPage: true });
  await page.getByLabel('What’s on your mind?').press('ControlOrMeta+Enter');
  await expect(page.locator('#notice')).toContainText('Sent!');
  await expect(page.locator('#message')).toHaveValue('');
  expect(cloud.queued.size).toBe(1);
  expect(cloud.headers[0].apikey).toBe('sb_publishable_TEST_ONLY');
  await page.reload();
  await expect(page.getByLabel('Passcode')).toHaveValue('paper-plane');
  expect(errors).toEqual([]);
});

test('lost submission response reuses the request ID', async ({ page }) => {
  const cloud = await mockCloud(page, { lostResponse: true });
  await page.goto('/');
  await page.locator('#passcode').fill('paper-plane');
  await page.locator('#message').fill('only one receipt');
  await page.locator('#send').click();
  await expect(page.locator('#notice')).toContainText('won’t print it twice');
  await page.reload();
  await page.locator('#passcode').fill('paper-plane');
  await page.locator('#message').fill('only one receipt');
  await page.locator('#send').click();
  await expect(page.locator('#notice')).toContainText('Sent!');
  expect(cloud.submitted).toHaveLength(2);
  expect(cloud.submitted[0].p_id).toBe(cloud.submitted[1].p_id);
  expect(cloud.queued.size).toBe(1);
});

test('mobile layout, unsupported characters, and safe text rendering', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  const cloud = await mockCloud(page);
  await page.goto('/');
  await page.locator('#passcode').fill('paper-plane');
  await page.locator('#message').fill('hello 👋');
  await page.locator('#send').click();
  await expect(page.locator('#notice')).toContainText('can’t print 👋');
  expect(cloud.submitted).toHaveLength(0);
  await page.locator('#message').fill('it’s “fine” — really…');
  await expect(page.locator('#preview')).toHaveText('it\'s "fine" - really...');
  await page.locator('#send').click();
  await expect(page.locator('#notice')).toContainText('Sent!');
  expect(cloud.submitted.at(-1).p_message).toBe('it\'s "fine" - really...');
  await expect(page.locator('#message')).toHaveValue('');
  await page.locator('#message').fill('<img src=x onerror=alert(1)>');
  await expect(page.locator('#preview img')).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await page.screenshot({ path: '.build/printie-mobile.png', fullPage: true });
});
