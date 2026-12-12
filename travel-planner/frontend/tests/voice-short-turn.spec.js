import { test, expect } from '@playwright/test';
import { fakeMicrophone } from './voice-fixture';

test('a brief spoken yes is submitted after silence', async ({ page }) => {
  await fakeMicrophone(page);
  await page.route('**/api/documents', route => route.fulfill({ json: { sources: [], chunks: 0 } }));
  await page.route('**/speech/v1/audio/transcriptions', route => route.fulfill({ json: { text: 'Yes' } }));
  await page.route('**/api/chat', route => route.fulfill({ status: 503, json: { detail: 'Test turn received.' } }));
  await page.goto('/');
  await page.locator('#side-voice').click();
  await page.getByRole('button', { name: 'Start voice conversation' }).click();
  await expect(page.locator('.voice-status')).toHaveText('Listening…');
  await page.evaluate(() => {
    for (let i = 0; i < 2; i += 1) {
      window.voiceCapture.port.onmessage({ data: new Float32Array(1600).fill(0.1) });
    }
    for (let i = 0; i < 6; i += 1) {
      window.voiceCapture.port.onmessage({ data: new Float32Array(1600) });
    }
  });
  await expect(page.locator('.voice-transcript')).toContainText('You: Yes');
  await expect(page.locator('.voice-error')).toContainText('Test turn received.');
});
