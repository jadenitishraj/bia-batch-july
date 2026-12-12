import { test, expect } from '@playwright/test';
import { fakeMicrophone, speakThenPause } from './voice-fixture';

test.beforeEach(async ({ page }) => {
  await page.route('**/api/documents', route => route.fulfill({ json: { sources: [], chunks: 0 } }));
});

test('voice has no input, sends after silence, speaks, resumes, and keeps history', async ({ page }) => {
  await fakeMicrophone(page);
  const requests = [];
  await page.route('**/speech/v1/audio/transcriptions', route => {
    expect(route.request().postDataBuffer().toString('latin1')).toContain('RIFF');
    return route.fulfill({ json: { text: 'How are you?' } });
  });
  await page.route('**/api/chat', route => {
    requests.push(route.request().postDataJSON());
    return route.fulfill({ json: { answer: 'Ready to help. Where would you like to go?', guardrails: { allowed: true } } });
  });
  await page.route('**/speech/v1/audio/speech', route => {
    expect(route.request().postDataJSON().input).toBe('Ready to help. Where would you like to go?');
    expect(route.request().postDataJSON().stream).toBe(true);
    return route.fulfill({ contentType: 'audio/pcm', body: Buffer.alloc(3200) });
  });
  await page.goto('/');
  await page.locator('#side-voice').click();
  await expect(page.locator('.voice-panel input, .voice-panel textarea')).toHaveCount(0);
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.locator('.voice-status')).toHaveText('Listening…');
  await speakThenPause(page);
  await expect(page.locator('.voice-status')).toHaveText('Speaking…');
  await expect(page.locator('.voice-transcript')).toContainText('You: How are you?');
  expect(requests[0]).toEqual({ message: 'How are you?', history: [], voice: true });
  await page.evaluate(() => window.finishVoicePlayback());
  await expect(page.locator('.voice-status')).toHaveText('Listening…');
  await speakThenPause(page);
  await expect(page.locator('.voice-status')).toHaveText('Speaking…');
  expect(requests[1].history).toHaveLength(2);
  await page.getByRole('button', { name: 'End voice conversation' }).click();
  await expect(page.locator('.voice-status')).toHaveText('Tap to start');
  expect(await page.evaluate(() => window.voiceTracksStopped)).toBe(2);
});

test('a blocked answer is never sent to TTS', async ({ page }) => {
  await fakeMicrophone(page);
  await page.route('**/speech/v1/audio/transcriptions', route => route.fulfill({ json: { text: 'Plan a trip' } }));
  await page.route('**/api/chat', route => route.fulfill({ json: { answer: 'Blocked', guardrails: { allowed: false } } }));
  let speechCalls = 0;
  await page.route('**/speech/v1/audio/speech', () => { speechCalls += 1; });
  await page.goto('/');
  await page.locator('#side-voice').click();
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.locator('.voice-status')).toHaveText('Listening…');
  await speakThenPause(page);
  await expect(page.locator('.voice-error')).toContainText('approved answer');
  await expect(page.locator('.voice-transcript')).not.toContainText('Blocked');
  expect(speechCalls).toBe(0);
});

test('leaving voice stops microphone capture and preserves the text assistant', async ({ page }) => {
  await fakeMicrophone(page);
  await page.goto('/');
  await page.locator('#side-voice').click();
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.locator('.voice-status')).toHaveText('Listening…');
  await page.locator('#side-assistant').click();
  await expect(page.locator('#chat-input')).toBeVisible();
  expect(await page.evaluate(() => window.voiceTracksStopped)).toBe(1);
  await page.locator('#side-voice').click();
  await expect(page.getByRole('button', { name: 'Start voice conversation' })).toBeVisible();
});

test('microphone denial gives an actionable error and permits retry', async ({ page }) => {
  await fakeMicrophone(page);
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () => { throw new Error('Denied'); };
  });
  await page.goto('/');
  await page.locator('#side-voice').click();
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.locator('.voice-error')).toContainText('Allow microphone access');
  await expect(page.getByRole('button', { name: 'Start voice conversation' })).toBeEnabled();
});

test('a transcript preview appears while still listening without calling the assistant', async ({ page }) => {
  await fakeMicrophone(page);
  await page.clock.install();
  await page.route('**/speech/v1/audio/transcriptions', route => route.fulfill({ json: { text: 'Find flights to Singapore' } }));
  let questions = 0;
  await page.route('**/api/chat', () => { questions += 1; });
  await page.goto('/');
  await page.locator('#side-voice').click();
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.locator('.voice-status')).toHaveText('Listening…');
  await page.clock.runFor(1600);
  await page.evaluate(() => {
    for (let i = 0; i < 5; i += 1) {
      window.voiceCapture.port.onmessage({ data: new Float32Array(1600).fill(0.1) });
    }
  });
  await expect(page.locator('.voice-transcript')).toContainText('Find flights to Singapore');
  await expect(page.locator('.voice-status')).toHaveText('Listening…');
  expect(questions).toBe(0);
  await page.getByRole('button', { name: 'End voice conversation' }).click();
});

test('a transcription failure ends the session and never calls the assistant', async ({ page }) => {
  await fakeMicrophone(page);
  await page.route('**/speech/v1/audio/transcriptions', route => route.fulfill({ status: 503, json: { detail: 'offline' } }));
  let questions = 0;
  await page.route('**/api/chat', () => { questions += 1; });
  await page.goto('/');
  await page.locator('#side-voice').click();
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.locator('.voice-status')).toHaveText('Listening…');
  await speakThenPause(page);
  await expect(page.locator('.voice-error')).toContainText('Check the local speech server');
  await expect(page.locator('.voice-status')).toHaveText('Tap to start');
  expect(questions).toBe(0);
});

test('ending a turn while thinking aborts the request and prevents late speech', async ({ page }) => {
  await fakeMicrophone(page);
  await page.route('**/speech/v1/audio/transcriptions', route => route.fulfill({ json: { text: 'Hello' } }));
  let pending;
  await page.route('**/api/chat', route => { pending = route; });
  let speechCalls = 0;
  await page.route('**/speech/v1/audio/speech', () => { speechCalls += 1; });
  await page.goto('/');
  await page.locator('#side-voice').click();
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.locator('.voice-status')).toHaveText('Listening…');
  await speakThenPause(page);
  await expect(page.locator('.voice-status')).toHaveText('Thinking…');
  const aborted = page.waitForEvent('requestfailed', request => request.url().endsWith('/api/chat'));
  await page.getByRole('button', { name: 'End voice conversation' }).click();
  await aborted;
  await pending.fulfill({ json: { answer: 'A late reply.', guardrails: { allowed: true } } }).catch(() => {});
  await expect(page.locator('.voice-status')).toHaveText('Tap to start');
  await expect(page.locator('.voice-transcript')).not.toContainText('A late reply.');
  expect(speechCalls).toBe(0);
});
