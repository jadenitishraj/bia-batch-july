import { test, expect, chromium } from '@playwright/test';

// Opt in with a synthetic spoken WAV. No physical microphone or fake API replies.
test('local voice uses real models and resumes after real audio playback', async ({ browserName }, testInfo) => {
  test.skip(browserName !== 'chromium', 'Synthetic microphone capture uses Chromium flags.');
  test.skip(!process.env.VOICE_LIVE_AUDIO, 'Set VOICE_LIVE_AUDIO to a synthetic spoken WAV file.');
  test.setTimeout(180000);
  const browser = await chromium.launch({ args: [
    '--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream',
    `--use-file-for-fake-audio-capture=${process.env.VOICE_LIVE_AUDIO}`,
    '--autoplay-policy=no-user-gesture-required',
  ] });
  const context = await browser.newContext({ permissions: ['microphone'], viewport: { width: 1440, height: 1000 } });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  try {
    await page.goto(process.env.VOICE_LIVE_URL || 'http://127.0.0.1:5174');
    await page.locator('#side-voice').click();
    await expect(page.locator('.voice-panel input, .voice-panel textarea')).toHaveCount(0);
    await page.evaluate(() => {
      window.voiceTimings = [];
      new MutationObserver(() => window.voiceTimings.push({
        state: document.querySelector('.voice-status').textContent, seconds: performance.now() / 1000,
      })).observe(document.querySelector('.voice-status'), { childList: true });
    });
    await page.getByRole('button', { name: 'Start voice conversation', exact: true }).click();
    await expect(page.locator('.voice-status')).toHaveText('Speaking…', { timeout: 120000 });
    await expect(page.locator('.voice-error')).toBeHidden();
    await expect(page.locator('.voice-transcript')).toContainText('You: Hello');
    await expect(page.locator('.voice-transcript')).toContainText('Travel Assistant:');
    await page.screenshot({ path: testInfo.outputPath('local-voice-speaking.png'), fullPage: true });
    await expect(page.locator('.voice-status')).toHaveText('Listening…', { timeout: 60000 });
    await page.getByRole('button', { name: 'End voice conversation', exact: true }).click();
    await expect(page.locator('.voice-status')).toHaveText('Tap to start');
    const timings = await page.evaluate(() => window.voiceTimings);
    await testInfo.attach('voice-timings', { body: JSON.stringify(timings, null, 2), contentType: 'application/json' });
    expect(errors).toEqual([]);
  } finally { await browser.close(); }
});
