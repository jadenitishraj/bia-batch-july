import { test, expect } from '@playwright/test';

// Fake API responses keep browser checks fast and independent of paid models.
test.beforeEach(async ({ page }) => {
  await page.route('**/api/**', route => route.fulfill({ json: { sources: [], chunks: 0 } }));
});

test('a trip request displays only its approved answer', async ({ page }) => {
  let request;
  await page.route('**/api/plan/guarded', route => {
    request = route.request().postDataJSON();
    return route.fulfill({ json: { answer: '**Singapore flight**', guardrails: { allowed: true } } });
  });
  await page.goto('/');
  await page.locator('#request').fill('Find Singapore flights');
  await page.locator('#send').click();
  await expect(page.locator('#answer strong')).toHaveText('Singapore flight');
  expect(request).toEqual({ request: 'Find Singapore flights' });
});

test('a policy rejection displays the error without an answer', async ({ page }) => {
  await page.route('**/api/plan/guarded', route => route.fulfill({
    status: 400, json: { detail: 'Content blocked due to policy.' },
  }));
  await page.goto('/');
  await page.locator('#request').fill('A blocked request');
  await page.locator('#send').click();
  await expect(page.locator('#error')).toHaveText('Content blocked due to policy.');
  await expect(page.locator('#answer')).toBeEmpty();
});

test('an unapproved response never appears in the page', async ({ page }) => {
  await page.route('**/api/plan/guarded', route => route.fulfill({
    json: { answer: 'Unapproved answer', guardrails: { allowed: false } },
  }));
  await page.goto('/');
  await page.locator('#request').fill('Plan a trip');
  await page.locator('#send').click();
  await expect(page.locator('#error')).toHaveText('Content blocked due to policy.');
  await expect(page.locator('#answer')).toBeEmpty();
});

test('chat sends earlier turns and New chat clears them', async ({ page }) => {
  const requests = [];
  await page.route('**/api/chat', route => {
    requests.push(route.request().postDataJSON());
    return route.fulfill({ json: { answer: 'Singapore for four days.', guardrails: { allowed: true } } });
  });
  await page.goto('/');
  await page.locator('#side-assistant').click();
  await page.locator('#chat-input').fill('Singapore for four days');
  await page.locator('#chat-send').click();
  await expect(page.locator('.chat-assistant')).toHaveCount(1);
  await page.locator('#chat-input').fill('How many days?');
  await page.locator('#chat-send').click();
  await expect(page.locator('.chat-assistant')).toHaveCount(2);
  expect(requests[1].history).toEqual([
    { role: 'user', content: 'Singapore for four days' },
    { role: 'assistant', content: 'Singapore for four days.' },
  ]);
  await page.locator('#new-chat').click();
  await page.locator('#chat-input').fill('A new trip');
  await page.locator('#chat-send').click();
  await expect(page.locator('.chat-assistant')).toHaveCount(1);
  expect(requests[2].history).toEqual([]);
});
