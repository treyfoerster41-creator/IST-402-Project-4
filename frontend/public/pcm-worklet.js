/* Microphone samples -> signed little-endian PCM16 at 16 kHz, 100 ms chunks. */
class PCMProcessor extends AudioWorkletProcessor {
  constructor() { super(); this.samples = []; this.phase = 0; this.total = 0; this.count = 0; }
  process(inputs) {
    const input = inputs[0]?.[0];
    if (!input) return true;
    for (const sample of input) {
      this.total += sample; this.count++; this.phase += 16000;
      if (this.phase >= sampleRate) {
        this.samples.push(Math.max(-1, Math.min(1, this.total / this.count)));
        this.phase -= sampleRate; this.total = 0; this.count = 0;
      }
      if (this.samples.length === 1600) {
        const bytes = new ArrayBuffer(3200), view = new DataView(bytes);
        this.samples.forEach((s, i) => view.setInt16(i * 2, Math.round(s < 0 ? s * 32768 : s * 32767), true));
        this.port.postMessage(bytes, [bytes]); this.samples = [];
      }
    }
    return true;
  }
}
registerProcessor('pcm-capture', PCMProcessor);
