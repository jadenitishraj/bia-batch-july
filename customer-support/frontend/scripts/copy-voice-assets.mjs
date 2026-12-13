// npm runs this setup automatically; the browser loads voice-package assets locally.
import { mkdirSync, copyFileSync } from 'node:fs';
mkdirSync('public/vad', { recursive: true });
for (const name of ['silero_vad_v5.onnx', 'vad.worklet.bundle.min.js']) {
  copyFileSync(`node_modules/@ricky0123/vad-web/dist/${name}`, `public/vad/${name}`);
}
for (const name of ['ort-wasm-simd-threaded.mjs', 'ort-wasm-simd-threaded.wasm']) {
  copyFileSync(`node_modules/onnxruntime-web/dist/${name}`, `public/vad/${name}`);
}
