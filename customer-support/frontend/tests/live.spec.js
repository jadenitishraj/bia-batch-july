import { test, expect, chromium } from '@playwright/test';

// Opt in with a synthetic greeting WAV. This calls the real backend and models.
test('real microphone fixture reaches the support agent and speaks its reply', async ({ browserName }) => {
  test.skip(!process.env.VOICE_LIVE_AUDIO || browserName !== 'chromium', 'Set VOICE_LIVE_AUDIO to a synthetic greeting WAV.');
  test.setTimeout(180000);
  const browser = await chromium.launch({ args: [
    '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
    `--use-file-for-fake-audio-capture=${process.env.VOICE_LIVE_AUDIO}`,
    '--autoplay-policy=no-user-gesture-required',
  ] });
  const page = await browser.newPage({ permissions: ['microphone'] });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  try {
    await page.goto('http://127.0.0.1:5177');
    await expect(page.locator('input,textarea')).toHaveCount(0);
    await page.getByRole('button', { name: 'Start voice conversation', exact: true }).click();
    await expect(page.getByRole('status')).toHaveText('Speaking…', { timeout: 120000 });
    await expect(page.getByRole('log')).toContainText('You: Hello');
    await expect(page.getByRole('log')).toContainText('Support:');
    await expect(page.getByRole('alert')).toHaveCount(0);
    await expect(page.getByRole('status')).toHaveText('Listening…', { timeout: 60000 });
    await page.getByRole('button', { name: 'End voice conversation', exact: true }).click();
    await expect(page.getByRole('status')).toHaveText('Tap to start');
    expect(errors).toEqual([]);
  } finally { await browser.close(); }
});
