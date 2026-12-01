/** Gemini Live transport. Every stop path releases the microphone and audio queue. */
export class LiveVoice {
  constructor(onEvent) { this.onEvent = onEvent; this.version = 0; this.nodes = new Set(); }
  async start(runId) {
    this.stop();
    const version = this.version;
    try {
      if (!navigator.mediaDevices?.getUserMedia) throw Error('Microphone access requires localhost or HTTPS.');
      this.context = new AudioContext();
      await this.context.resume();
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true }, video: false });
      if (version !== this.version) { stream.getTracks().forEach(t => t.stop()); return; }
      this.stream = stream;
      await this.context.audioWorklet.addModule('/pcm-worklet.js');
      if (version !== this.version) return;
      this.source = this.context.createMediaStreamSource(stream);
      this.capture = new AudioWorkletNode(this.context, 'pcm-capture');
      this.source.connect(this.capture); this.capture.connect(this.context.destination);
      this.socket = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/ai/audio/${runId}`);
      this.timer = setTimeout(() => this.fail('Voice connection timed out. Try connecting again.'), 30000);
      this.capture.port.onmessage = ({data}) => {
        if (!this.ready || this.socket?.readyState !== WebSocket.OPEN) return;
        if (this.socket.bufferedAmount > 64000) { this.fail('Voice upload fell behind. Reconnect to continue.'); return; }
        let binary = ''; for (const byte of new Uint8Array(data)) binary += String.fromCharCode(byte);
        this.socket.send(JSON.stringify({type: 'audio', data: btoa(binary)}));
      };
      this.socket.onmessage = ({data}) => {
        if (version !== this.version) return;
        try {
          const event = JSON.parse(data);
          if (event.type === 'ready') { this.ready = true; clearTimeout(this.timer); }
          if (event.type === 'audio') this.play(event.data, event.sample_rate);
          if (event.type === 'interrupted') this.clearPlayback();
          if (event.type === 'error') { this.fail(event.message); return; }
          this.onEvent(event);
        } catch { this.fail('Voice returned an unreadable response. Reconnect to continue.'); }
      };
      this.socket.onerror = () => { if (version === this.version) this.fail('Voice connection failed. Check the backend and reconnect.'); };
      this.socket.onclose = () => { if (version === this.version) { this.stop(); this.onEvent({type: 'closed'}); } };
    } catch (error) {
      if (version === this.version) this.fail(error.name === 'NotAllowedError' ? 'Microphone permission was denied. Allow it in your browser and try again.' : error.message || 'Microphone could not start.');
    }
  }
  play(encoded, sampleRate) {
    const binary = atob(encoded);
    if (binary.length % 2) throw Error('Invalid PCM');
    const bytes = Uint8Array.from(binary, c => c.charCodeAt(0));
    const view = new DataView(bytes.buffer);
    const buffer = this.context.createBuffer(1, bytes.length / 2, sampleRate);
    const channel = buffer.getChannelData(0);
    for (let i = 0; i < channel.length; i++) channel[i] = view.getInt16(i * 2, true) / 32768;
    const node = this.context.createBufferSource(); node.buffer = buffer; node.connect(this.context.destination);
    this.nextTime = Math.max(this.nextTime || 0, this.context.currentTime + 0.02);
    if (this.nextTime - this.context.currentTime > 30) throw Error('Voice playback fell behind');
    node.start(this.nextTime); this.nextTime += buffer.duration; this.nodes.add(node);
    node.onended = () => { this.nodes.delete(node); node.disconnect(); };
  }
  clearPlayback() {
    for (const node of this.nodes) { try { node.stop(); node.disconnect(); } catch {} }
    this.nodes.clear(); this.nextTime = 0;
  }
  fail(message) { this.stop(); this.onEvent({type: 'error', message}); }
  stop() {
    this.version++; this.ready = false; clearTimeout(this.timer);
    this.stream?.getTracks().forEach(t => t.stop()); this.stream = null;
    this.capture?.disconnect(); this.source?.disconnect(); this.clearPlayback();
    const socket = this.socket; this.socket = null;
    if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify({type: 'end'}));
    socket?.close(); this.context?.close().catch(() => {}); this.context = null;
  }
}
