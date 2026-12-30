// O processador entrega pacotes de 50 ms em mono. Nenhum áudio é reproduzido.
class Capture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.samples = new Float32Array(800);
    this.offset = 0;
    this.enabled = true;
    this.port.onmessage = event => {
      this.enabled = event.data;
      this.offset = 0;
    };
  }

  process(inputs) {
    const input = inputs[0]?.[0];
    if (!input || !this.enabled) return true;
    for (const value of input) {
      this.samples[this.offset++] = value;
      if (this.offset === this.samples.length) {
        this.port.postMessage(this.samples);
        this.offset = 0;
      }
    }
    return true;
  }
}
registerProcessor("huli-capture", Capture);
