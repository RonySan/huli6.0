// O nome é filtrado antes do chat. Só trechos com fala vão ao transcritor privado.
function wav(frames) {
  const samples = frames.length * 800;
  const data = new DataView(new ArrayBuffer(44 + samples * 2));
  function word(pos, text) {
    for (let i = 0; i < text.length; i++) data.setUint8(pos + i, text.charCodeAt(i));
  }
  word(0, "RIFF");
  data.setUint32(4, 36 + samples * 2, true);
  word(8, "WAVEfmt ");
  data.setUint32(16, 16, true);
  data.setUint16(20, 1, true);
  data.setUint16(22, 1, true);
  data.setUint32(24, 16000, true);
  data.setUint32(28, 32000, true);
  data.setUint16(32, 2, true);
  data.setUint16(34, 16, true);
  word(36, "data");
  data.setUint32(40, samples * 2, true);
  let pos = 44;
  for (const frame of frames) {
    for (const sample of frame) {
      data.setInt16(pos, Math.max(-1, Math.min(1, sample)) * 32767, true);
      pos += 2;
    }
  }
  return new Blob([data.buffer], {type: "audio/wav"});
}

export class Continuous {
  constructor(info, api, status, send, update) {
    this.info = info;
    this.api = api;
    this.status = status;
    this.send = send;
    this.update = update;
    this.session = 0;
    this.active = false;
    this.until = 0;
  }

  async start(once = false) {
    if (this.active) return;
    const session = ++this.session;
    this.active = true;
    this.once = once;
    this.update(true, once);
    this.status("Aguardando permissão do microfone…");
    try {
      if (!window.isSecureContext || !navigator.mediaDevices || !window.AudioWorkletNode) {
        throw Error("Para a escuta, use localhost ou HTTPS em um navegador compatível.");
      }
      const audio = this.audio = new AudioContext({sampleRate: 16000});
      await audio.resume();
      await audio.audioWorklet.addModule("/static/capture.js");
      if (session !== this.session) return;
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true}
      });
      if (session !== this.session) {
        stream.getTracks().forEach(track => track.stop());
        return;
      }
      this.stream = stream;
      stream.getAudioTracks()[0].onended = () => {
        if (session === this.session) this.stop("Microfone desconectado.");
      };
      this.node = new AudioWorkletNode(audio, "huli-capture");
      this.node.port.onmessage = event => {
        if (session === this.session && !this.paused) this.collect(event.data);
      };
      audio.createMediaStreamSource(stream).connect(this.node).connect(audio.destination);
      this.resume();
    } catch (error) {
      if (session === this.session) this.stop("Falha no microfone. " + error.message);
    }
  }

  reset() {
    this.frames = [];
    this.loud = this.silent = 0;
    this.speaking = false;
  }

  pause() {
    if (!this.active) return;
    this.paused = true;
    this.node?.port.postMessage(false);
    if (this.stream) this.stream.getTracks().forEach(track => track.enabled = false);
    this.reset();
  }

  resume() {
    if (!this.active || !this.node) return;
    this.reset();
    this.paused = false;
    this.stream.getTracks().forEach(track => track.enabled = true);
    this.node.port.postMessage(true);
    this.hint();
  }

  hint() {
    clearTimeout(this.timer);
    if (this.once) {
      this.status("Ouvindo uma mensagem. Faça uma pausa para enviar.");
      this.timer = setTimeout(() => this.stop("Tempo de gravação esgotado."), 35000);
    } else if (this.until > Date.now()) {
      this.status("Ouvindo a continuação. Diga “pausar” para voltar à espera.");
      this.timer = setTimeout(() => {
        if (this.active && !this.paused) this.hint();
      }, this.until - Date.now() + 20);
    } else {
      this.status("Microfone ativo. Diga “" + this.info.name + "” e faça seu pedido.");
    }
  }

  stop(reason = "Microfone desligado.") {
    this.session++;
    this.active = false;
    this.until = 0;
    clearTimeout(this.timer);
    this.node?.disconnect();
    this.stream?.getTracks().forEach(track => track.stop());
    this.audio?.close().catch(() => {});
    this.audio = this.stream = this.node = null;
    this.reset();
    this.update(false, false);
    this.status(reason);
  }

  collect(frame) {
    let power = 0;
    for (const value of frame) power += value * value;
    const loud = Math.sqrt(power / frame.length) > 0.012;
    this.frames.push(frame);
    this.loud = loud ? this.loud + 1 : 0;
    this.silent = loud ? 0 : this.silent + 1;
    if (!this.speaking && this.loud >= 2) {
      this.speaking = true;
      this.awake = this.once || Date.now() < this.until;
    }
    if (!this.speaking && this.frames.length > 8) this.frames.shift();
    if (this.speaking && (this.silent >= 15 || this.frames.length >= 580)) {
      this.process(wav(this.frames));
    }
  }

  async process(blob) {
    const session = this.session;
    this.pause();
    this.status("Transcrevendo no servidor privado…");
    try {
      const result = await this.api("transcribe", blob);
      if (session !== this.session) return;
      let text = result.transcript.trim();
      if (this.once) {
        this.stop(text ? "" : "Não entendi. Tente de novo.");
        if (text) await this.send(text);
        return;
      }
      // O transcritor pode colocar um travessão, vírgula ou ponto junto do nome.
      const clean = text.replace(/^[\s,.:;!?…–—-]+/u, "");
      const word = clean.split(/[\s,.:;!?…–—-]+/u)[0];
      const name = this.info.name.toLowerCase();
      const called = word.toLowerCase() === name ||
        (name === "huli" && /^(?:uli|hully|húli)$/iu.test(word));
      if (!called && !this.awake) return;
      if (called) text = clean.slice(word.length).replace(/^[\s,.:;!?…–—-]+/u, "");
      text = text.replace(/\s+([.?!])/g, "$1");
      if (/^(?:(?:desligar|desligue|encerrar|parar)(?: a)? (?:escuta|conversa)|pare|parar|silêncio)[.!?]*$/i.test(text)) {
        this.stop();
        return;
      }
      if (/^(?:pausar|pause|obrigad[oa]|até mais)[.!?]*$/i.test(text)) {
        this.until = 0;
        return;
      }
      if (text) await this.send(text);
      if (session === this.session) this.until = Date.now() + 30000;
    } catch (error) {
      if (session === this.session) this.stop(error.message);
    } finally {
      if (session === this.session) this.resume();
    }
  }
}
