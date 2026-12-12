import js from '@eslint/js';
import globals from 'globals';

export default [
  { ignores: ['dist/**', 'node_modules/**', 'test-results/**', 'playwright-report/**'] },
  js.configs.recommended,
  { files: ['src/**/*.{js,jsx}'], languageOptions: { globals: globals.browser,
    parserOptions: { ecmaFeatures: { jsx: true } } } },
  { files: ['src/voice-capture.js'], languageOptions: { globals: {
    AudioWorkletProcessor: 'readonly', registerProcessor: 'readonly',
  } } },
  { files: ['*.js', 'tests/**/*.js'], languageOptions: { globals: { ...globals.node, ...globals.browser } } },
];
