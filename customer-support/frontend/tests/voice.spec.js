import { test, expect } from '@playwright/test';
import { fakeMicrophone, speakThenPause } from './voice-fixture';

test('one voice request contains the recording and history, then playback resumes listening', async ({ page }) => {
  await fakeMicrophone(page);
  const requests = [];
  await page.route('**/api/voice', route => {
    const body = route.request().postDataBuffer().toString('latin1');
    requests.push(body);
    expect(body).toContain('RIFF');
    expect(body).not.toContain('mlx-community');
    return route.fulfill({ json: { question: 'My package is damaged',
      answer: 'What damage do you see?', audio: Buffer.alloc(44).toString('base64') } });
  });
  await page.goto('/');
  await expect(page.locator('input, textarea')).toHaveCount(0);
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.getByRole('status')).toHaveText('Listening…');
  await speakThenPause(page);
  await expect(page.getByRole('status')).toHaveText('Speaking…');
  await expect(page.getByRole('log')).toContainText('You: My package is damaged');
  await expect(page.getByRole('log')).toContainText('Support: What damage do you see?');
  expect(requests[0]).toContain('\r\n\r\n[]\r\n');
  await page.evaluate(() => window.finishVoicePlayback());
  await expect(page.getByRole('status')).toHaveText('Listening…');
  await speakThenPause(page, 2);
  await expect(page.getByRole('status')).toHaveText('Speaking…');
  expect(requests[1]).toContain('What damage do you see?');
  await page.getByRole('button', { name: 'End voice conversation' }).click();
  await expect(page.getByRole('status')).toHaveText('Tap to start');
  expect(await page.evaluate(() => window.voiceTracksStopped)).toBe(2);
});

test('backend failure stops the conversation and shows its safe error', async ({ page }) => {
  await fakeMicrophone(page);
  await page.route('**/api/voice', route => route.fulfill({ status: 503, json: { detail: 'Voice service unavailable.' } }));
  await page.goto('/');
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.getByRole('status')).toHaveText('Listening…');
  await speakThenPause(page);
  await expect(page.getByRole('status')).toHaveText('Voice service unavailable.');
  await expect(page.getByRole('button', { name: 'Start voice conversation' })).toBeEnabled();
});

test('microphone denial leaves a clear retry option', async ({ page }) => {
  await fakeMicrophone(page);
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () => { throw new Error('Denied'); };
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.getByRole('status')).toContainText('Allow microphone access');
  await expect(page.getByRole('button', { name: 'Start voice conversation' })).toBeEnabled();
});
