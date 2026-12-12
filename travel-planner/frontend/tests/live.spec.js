import { test, expect } from '@playwright/test';
import { fakeLiveConnection, emitLive } from './live-fixture';

test.beforeEach(async ({ page }) => {
  await fakeLiveConnection(page);
  await page.route('**/api/live/session', route => {
    expect(route.request().postDataJSON().sdp).toContain('m=audio');
    return route.fulfill({ status: 201, json: { session: { id: 'test-session' }, transport: { type: 'webrtc', sdp: 'test-answer' } } });
  });
});

async function start(page) {
  await page.goto('/');
  await page.locator('#side-live').click();
  await page.getByRole('button', { name: 'Start OpenAI Live conversation' }).click();
  await expect(page.locator('.live-status')).toHaveText('Live conversation');
}

test('Live is separate, input-free, captioned, and delegates to the existing guarded agent', async ({ page }) => {
  const requests = [];
  await page.route('**/api/chat', route => {
    requests.push(route.request().postDataJSON());
    return route.fulfill({ json: { answer: 'The sample flight leaves at nine.', guardrails: { allowed: true } } });
  });
  await start(page);
  await expect(page.locator('.live-panel input, .live-panel textarea')).toHaveCount(0);
  await emitLive(page, { type: 'session.input_transcript.delta', delta: 'Find flights ', start_ms: 0, end_ms: 300 });
  await emitLive(page, { type: 'session.input_transcript.delta', delta: 'to Singapore.', start_ms: 300, end_ms: 800 });
  await emitLive(page, { type: 'session.output_transcript.delta', delta: 'I will check.', start_ms: 800, end_ms: 1200 });
  await emitLive(page, { type: 'session.delegation.created', offset_ms: 800, delegation: { id: 'task-one', target: 'client' } });
  await expect.poll(() => page.evaluate(() => window.livePeer.channel.sent.length)).toBe(1);
  expect(requests[0]).toEqual({ message: 'Find flights to Singapore.', history: [], voice: true });
  const result = await page.evaluate(() => window.livePeer.channel.sent[0]);
  expect(result).toEqual({ type: 'session.commentary.append', delegation_id: 'task-one', content: 'The sample flight leaves at nine.' });
  await expect(page.locator('.live-transcript')).toContainText('Find flights to Singapore.');
  await emitLive(page, { type: 'session.delegation.created', offset_ms: 800, delegation: { id: 'task-one', target: 'client' } });
  expect(requests).toHaveLength(1);
  expect(await page.evaluate(() => window.livePeer.channel.sent.some(item => item.type === 'session.start'))).toBe(false);
});

test('Stop releases the microphone immediately and waits for graceful close before releasing WebRTC', async ({ page }) => {
  await start(page);
  await page.getByRole('button', { name: 'End OpenAI Live conversation' }).click();
  expect(await page.evaluate(() => window.liveTracksStopped)).toBe(1);
  expect(await page.evaluate(() => window.livePeersClosed)).toBe(0);
  expect(await page.evaluate(() => window.livePeer.channel.sent.at(-1))).toEqual({ type: 'session.close' });
  await emitLive(page, { type: 'session.closed' });
  expect(await page.evaluate(() => window.livePeersClosed)).toBe(1);
  await expect(page.getByRole('button', { name: 'Start OpenAI Live conversation' })).toBeVisible();
});

test('unapproved backend results never reach live speech', async ({ page }) => {
  await page.route('**/api/chat', route => route.fulfill({ json: { answer: 'Unsafe result', guardrails: { allowed: false } } }));
  await start(page);
  await emitLive(page, { type: 'session.input_transcript.delta', delta: 'Find a hotel.', start_ms: 0, end_ms: 500 });
  await emitLive(page, { type: 'session.delegation.created', offset_ms: 500, delegation: { id: 'blocked-task', target: 'client' } });
  await expect.poll(() => page.evaluate(() => window.livePeer.channel.sent.length)).toBe(1);
  expect(await page.evaluate(() => window.livePeer.channel.sent[0].content)).not.toContain('Unsafe result');
});

test('connection errors are actionable and allow retry', async ({ page }) => {
  await page.route('**/api/live/session', route => route.fulfill({ status: 503, json: { detail: 'OpenAI Live access was denied.' } }));
  await page.goto('/');
  await page.locator('#side-live').click();
  await page.getByRole('button', { name: 'Start OpenAI Live conversation' }).click();
  await expect(page.locator('.live-error')).toContainText('access was denied');
  await expect(page.getByRole('button', { name: 'Start OpenAI Live conversation' })).toBeEnabled();
  expect(await page.evaluate(() => window.liveTracksStopped)).toBe(1);
});

test('navigating to text chat stops Live and the mobile page stays within its viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await start(page);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  await page.locator('#side-assistant').click();
  await expect(page.locator('#chat-input')).toBeVisible();
  expect(await page.evaluate(() => window.liveTracksStopped)).toBe(1);
  expect(await page.evaluate(() => window.livePeer.channel.sent.at(-1).type)).toBe('session.close');
});

test('a correction preserves the unanswered question and cancels stale work', async ({ page }) => {
  const requests = [];
  let oldRoute;
  await page.route('**/api/chat', route => {
    requests.push(route.request().postDataJSON());
    if (requests.length === 1) { oldRoute = route; return; }
    return route.fulfill({ json: { answer: 'Checking Mumbai instead.', guardrails: { allowed: true } } });
  });
  await start(page);
  await emitLive(page, { type: 'session.input_transcript.delta', delta: 'Find flights from Delhi to Singapore.', start_ms: 0, end_ms: 800 });
  const first = page.waitForRequest(request => request.url().endsWith('/api/chat'));
  await emitLive(page, { type: 'session.delegation.created', offset_ms: 700, delegation: { id: 'old-task', target: 'client' } });
  await first;
  await emitLive(page, { type: 'session.input_transcript.delta', delta: 'Actually Mumbai, not Delhi.', start_ms: 1000, end_ms: 1600 });
  const aborted = page.waitForEvent('requestfailed', request => request.url().endsWith('/api/chat'));
  await emitLive(page, { type: 'session.delegation.created', offset_ms: 1600, delegation: { id: 'new-task', target: 'client' } });
  await aborted;
  await expect.poll(() => requests.length).toBe(2);
  expect(requests[1].message).toBe('Find flights from Delhi to Singapore.\nActually Mumbai, not Delhi.');
  expect(requests[1].history).toEqual([]);
  await expect.poll(() => page.evaluate(() => window.livePeer.channel.sent.length)).toBe(1);
  await oldRoute.fulfill({ json: { answer: 'Old result', guardrails: { allowed: true } } }).catch(() => {});
  expect(await page.evaluate(() => window.livePeer.channel.sent)).toEqual([
    { type: 'session.commentary.append', delegation_id: 'new-task', content: 'Checking Mumbai instead.' },
  ]);
});

test('Stop during a microphone prompt releases a late permission grant', async ({ page }) => {
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = () => new Promise(resolve => {
      window.grantLiveMicrophone = () => {
        const track = { stop() { window.liveTracksStopped += 1; } };
        resolve({ getTracks: () => [track], getAudioTracks: () => [track] });
      };
    });
  });
  let sessions = 0;
  await page.route('**/api/live/session', () => { sessions += 1; });
  await page.goto('/');
  await page.locator('#side-live').click();
  await page.getByRole('button', { name: 'Start OpenAI Live conversation' }).click();
  await page.getByRole('button', { name: 'End OpenAI Live conversation' }).click();
  await page.evaluate(() => window.grantLiveMicrophone());
  await expect.poll(() => page.evaluate(() => window.liveTracksStopped)).toBe(1);
  expect(sessions).toBe(0);
});
