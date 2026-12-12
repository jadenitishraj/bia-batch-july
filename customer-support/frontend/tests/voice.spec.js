import { test, expect } from '@playwright/test';
import { fakeMicrophone, speakThenPause } from './voice-fixture';

test('React voice page uses only the Python APIs and resumes after playback', async ({ page }) => {
  await fakeMicrophone(page);
  const questions = [];
  await page.route('**/api/transcribe', route => {
    const body = route.request().postDataBuffer().toString('latin1');
    expect(body).toContain('RIFF');
    expect(body).not.toContain('mlx-community');
    return route.fulfill({ json: { text: 'My package is damaged' } });
  });
  await page.route('**/api/chat', route => {
    questions.push(route.request().postDataJSON());
    return route.fulfill({ json: { answer: 'What damage do you see?' } });
  });
  await page.route('**/api/speech', route => {
    expect(route.request().postDataJSON()).toEqual({ text: 'What damage do you see?' });
    return route.fulfill({ contentType: 'audio/pcm', body: Buffer.alloc(3200) });
  });
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Customer Support' })).toBeVisible();
  await expect(page.locator('input, textarea')).toHaveCount(0);
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.getByRole('status')).toHaveText('Listening…');
  await speakThenPause(page);
  await expect(page.getByRole('status')).toHaveText('Speaking…');
  await expect(page.getByRole('log')).toContainText('You: My package is damaged');
  await expect(page.getByRole('log')).toContainText('Support: What damage do you see?');
  expect(questions[0]).toEqual({ message: 'My package is damaged', history: [] });
  await page.evaluate(() => window.finishVoicePlayback());
  await expect(page.getByRole('status')).toHaveText('Listening…');
  await speakThenPause(page, 2);
  await expect(page.getByRole('status')).toHaveText('Speaking…');
  expect(questions[1].history).toHaveLength(2);
  await page.getByRole('button', { name: 'End voice conversation' }).click();
  await expect(page.getByRole('status')).toHaveText('Tap to start');
  expect(await page.evaluate(() => window.voiceTracksStopped)).toBe(2);
});

test('provider failure stops voice and shows the backend error', async ({ page }) => {
  await fakeMicrophone(page);
  await page.route('**/api/transcribe', route => route.fulfill({ json: { text: 'Hello' } }));
  await page.route('**/api/chat', route => route.fulfill({ status: 503, json: { detail: 'Support agent unavailable.' } }));
  await page.goto('/');
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.getByRole('status')).toHaveText('Listening…');
  await speakThenPause(page);
  await expect(page.getByRole('alert')).toHaveText('Support agent unavailable.');
  await expect(page.getByRole('status')).toHaveText('Tap to start');
});

test('microphone denial leaves a retry button', async ({ page }) => {
  await fakeMicrophone(page);
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () => { throw new Error('Denied'); };
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.getByRole('alert')).toContainText('Allow microphone access');
  await expect(page.getByRole('button', { name: 'Start voice conversation' })).toBeEnabled();
});
