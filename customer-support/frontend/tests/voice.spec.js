import { test, expect } from '@playwright/test';
import { fakeMicrophone, speakThenPause } from './voice-fixture';

test('voice packages transcribe locally, send text to Python, and speak the text reply', async ({ page }) => {
  await fakeMicrophone(page);
  const requests = [];
  await page.route('**/speech/v1/audio/transcriptions', route => {
    expect(route.request().postDataBuffer().toString('latin1')).toContain('RIFF');
    expect(route.request().headers().authorization).toBe('Bearer local');
    return route.fulfill({ json: { text: 'My package is damaged' } });
  });
  await page.route('**/api/chat', route => {
    requests.push(route.request().postDataJSON());
    return route.fulfill({ json: { answer: 'What damage do you see?' } });
  });
  await page.route('**/speech/v1/audio/speech', route => {
    expect(route.request().postDataJSON().input).toBe('What damage do you see?');
    return route.fulfill({ contentType: 'audio/wav', body: Buffer.alloc(44) });
  });
  await page.goto('/');
  await expect(page.locator('input, textarea')).toHaveCount(0);
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await speakThenPause(page);
  await expect(page.getByRole('status')).toHaveText('Speaking…');
  await expect(page.getByRole('log')).toContainText('You: My package is damaged');
  expect(requests[0]).toEqual({ message: 'My package is damaged', history: [] });
  await page.evaluate(() => window.finishVoicePlayback());
  await expect(page.getByRole('status')).toHaveText('Listening…');
  await speakThenPause(page);
  await expect(page.getByRole('status')).toHaveText('Speaking…');
  expect(requests[1].history).toHaveLength(2);
  await page.getByRole('button', { name: 'End voice conversation' }).click();
  await expect(page.getByRole('status')).toHaveText('Tap to start');
  expect(await page.evaluate(() => window.voicePauses)).toBeGreaterThan(1);
});

test('backend failure stops the conversation and shows its safe error', async ({ page }) => {
  await fakeMicrophone(page);
  await page.route('**/speech/v1/audio/transcriptions', route => route.fulfill({ json: { text: 'Hello' } }));
  await page.route('**/api/chat', route => route.fulfill({ status: 503, json: { detail: 'Agent unavailable.' } }));
  await page.goto('/');
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await speakThenPause(page);
  await expect(page.getByRole('status')).toHaveText('Agent unavailable.');
  await expect(page.getByRole('button', { name: 'Start voice conversation' })).toBeEnabled();
});

test('microphone denial leaves a clear retry option', async ({ page }) => {
  await fakeMicrophone(page);
  await page.addInitScript(() => { window.denyVoice = true; });
  await page.goto('/');
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.getByRole('status')).toContainText('Allow microphone access');
});
