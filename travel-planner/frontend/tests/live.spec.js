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

test('Live shows captions while Python owns every agent request', async ({ page }) => {
  const requests = [];
  await page.route('**/api/chat', route => {
    requests.push(route.request().postDataJSON());
    return route.fulfill({ status: 500 });
  });
  await start(page);
  await expect(page.locator('.live-panel input, .live-panel textarea')).toHaveCount(0);
  await emitLive(page, { type: 'session.input_transcript.delta', delta: 'Find flights ', start_ms: 0, end_ms: 300 });
  await emitLive(page, { type: 'session.input_transcript.delta', delta: 'to Singapore.', start_ms: 300, end_ms: 800 });
  await emitLive(page, { type: 'session.delegation.created', offset_ms: 800, delegation: { id: 'task-one', target: 'client' } });
  await expect(page.locator('.live-status')).toHaveText('Your travel agent is checking…');
  await emitLive(page, { type: 'session.output_transcript.delta', delta: 'The flight leaves at nine.', start_ms: 800, end_ms: 1200 });
  await expect(page.locator('.live-transcript')).toContainText('Find flights to Singapore.');
  await expect(page.locator('.live-transcript')).toContainText('The flight leaves at nine.');
  expect(requests).toEqual([]);
  expect(await page.evaluate(() => window.livePeer.channel.sent)).toEqual([]);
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

test('the avatar follows the incoming sound and resets on stop', async ({ page }) => {
  await start(page);
  const mouth = page.locator('.live-mouth');
  await expect(mouth).toBeVisible();
  // Feed a tone into the assistant track, without using an API key or a real microphone.
  await page.evaluate(() => {
    const context = new AudioContext();
    const output = context.createMediaStreamDestination();
    const tone = context.createOscillator();
    tone.connect(output);
    tone.start();
    window.testTone = tone;
    const track = output.stream.getAudioTracks()[0];
    window.livePeer.dispatchEvent(Object.assign(new Event('track'), { track }));
  });
  const height = () => mouth.evaluate(el => parseFloat(el.style.transform.slice(7)));
  await expect.poll(height).toBeGreaterThan(0.5);
  await page.evaluate(() => window.testTone.stop());
  await expect.poll(height).toBe(0.25);
  await page.getByRole('button', { name: 'End OpenAI Live conversation' }).click();
  expect(await mouth.evaluate(el => el.style.transform)).toBe('');
  await page.evaluate(() => window.testTone.context.close());
});
