// Read only the assistant's voice. The existing audio player handles the speakers.
export function animateMouth(stream, mouth) {
  const context = new AudioContext();
  const analyser = context.createAnalyser();
  context.createMediaStreamSource(stream).connect(analyser);
  const samples = new Float32Array(512);
  let frame;

  function draw() {
    analyser.getFloatTimeDomainData(samples);
    const volume = samples.reduce((sum, sample) => sum + Math.abs(sample), 0) / samples.length;
    mouth.style.transform = `scaleY(${0.25 + Math.min(1, volume * 9)})`;
    frame = requestAnimationFrame(draw);
  }
  draw();

  return function stop() {
    cancelAnimationFrame(frame);
    mouth.style.transform = '';
    context.close();
  };
}
