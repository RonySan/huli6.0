// Prepara a leitura sem mudar a mensagem que fica na tela ou no histórico.
function spokenText(text) {
  return text.replace(/https?:\/\/\S+/gi, "link na tela")
    .replace(/R\$\s*([\d.]+),(\d{2})\b/g, (_, value, fraction) => {
      const reais = value.replaceAll(".", "");
      const cents = Number(fraction);
      const unit = reais === "1" ? "real" : "reais";
      const change = cents === 1 ? "1 centavo" : cents + " centavos";
      if (!cents) return reais + " " + unit;
      return reais === "0" ? change : reais + " " + unit + " e " + change;
    })
    .replace(/\b([01]?\d|2[0-3]):([0-5]\d)\b/g, (_, hour, minute) => {
      const time = Number(hour) + (Number(hour) === 1 ? " hora" : " horas");
      return Number(minute) ? time + " e " + Number(minute) : time;
    })
    .replace(/\*\*|__|\x60/g, "")
    .replace(/[ \t]*·[ \t]*/g, ", ")
    .replace(/([^.!?\s])\n+/g, "$1. ")
    .trim();
}

// Prefere uma pausa natural ao fim do bloco de áudio.
function phrases(text) {
  const blocks = [];
  let rest = spokenText(text);
  while (rest.length > 280) {
    const part = rest.slice(0, 280);
    const end = Math.max(part.lastIndexOf(". "), part.lastIndexOf("? "), part.lastIndexOf("! "));
    const at = end >= 80 ? end + 1 : part.lastIndexOf(" ");
    const size = at > 0 ? at : 280;
    blocks.push(rest.slice(0, size));
    rest = rest.slice(size).trimStart();
  }
  if (rest) blocks.push(rest);
  return blocks;
}

export class Voice {
  constructor(info, api, status, listening, playing) {
    this.info = info;
    this.api = api;
    this.status = status;
    this.listening = listening;
    this.playing = playing;
    this.generation = 0;
    this.profile = "";
    window.speechSynthesis?.getVoices();
  }

  stop() {
    this.generation++;
    this.playing(false);
    this.cancelPlayback?.();
    this.cancelPlayback = null;
    this.finishReading?.();
    window.speechSynthesis?.cancel();
    if (this.audio) {
      this.audio.pause();
      URL.revokeObjectURL(this.audio.src);
      this.audio = null;
    }
  }

  async speak(text) {
    this.stop();
    const current = this.generation;
    this.playing(true);
    const cancelled = new Promise(resolve => { this.cancelPlayback = resolve; });
    try {
      await Promise.race([this.read(text, current), cancelled]);
    } finally {
      if (current === this.generation) {
        this.cancelPlayback = null;
        this.playing(false);
      }
    }
  }

  async read(text, current) {
    const synth = window.speechSynthesis;
    const local = synth?.getVoices().find(v => v.localService && /^pt[-_]BR/i.test(v.lang));
    const chunks = phrases(text);
    if (!this.profile && ((this.info.voice === "browser" && !this.info.server_tts) || !this.info.speak) && local) {
      for (const chunk of chunks) {
        const line = new SpeechSynthesisUtterance(chunk);
        line.voice = local;
        line.lang = local.lang;
        await new Promise(resolve => {
          this.finishReading = resolve;
          line.onend = resolve;
          line.onerror = () => {
            if (current === this.generation) this.status("Falha na leitura. Toque em Ouvir.");
            resolve();
          };
          synth.speak(line);
        });
        if (current !== this.generation) return;
        this.finishReading = null;
      }
      return;
    }
    if (!this.info.speak && !this.profile) {
      this.status("Ative uma voz local pt-BR no aparelho ou instale eSpeak NG no servidor.");
      return;
    }
    try {
      for (const chunk of chunks) {
        // Parar descarta a reprodução na hora. O Piper ainda pode estar terminando
        // o áudio anterior no servidor, que aceita só uma síntese por vez.
        if (this.rendering) await this.rendering.catch(() => {});
        if (current !== this.generation) return;
        let blob;
        this.rendering = this.api("speech", {text: chunk, profile: this.profile}, "POST", true);
        try {
          blob = await this.rendering;
        } finally {
          this.rendering = null;
        }
        if (current !== this.generation) return;
        const url = URL.createObjectURL(blob);
        const audio = this.audio = new Audio(url);
        try {
          await new Promise((resolve, reject) => {
            audio.onended = audio.onpause = resolve;
            audio.onerror = reject;
            audio.play().catch(reject);
          });
        } finally {
          URL.revokeObjectURL(url);
          if (this.audio === audio) this.audio = null;
        }
        if (current !== this.generation) return;
      }
    } catch {
      if (current === this.generation) this.status("O áudio não tocou. Toque em Ouvir para tentar novamente.");
    }
  }

  async listen(onText, onAudio) {
    if (this.finish) {
      this.finish();
      return;
    }
    this.stop();
    this.listening(true);
    try {
      const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
      // Evita o modo padrão de alguns navegadores, que pode enviar fala à nuvem.
      if (this.info.voice === "browser" && Speech && "processLocally" in Speech.prototype) {
        const options = {langs: ["pt-BR"], processLocally: true};
        let state = Speech.available ? await Speech.available(options).catch(() => "unavailable") : "available";
        if (state === "downloadable" && Speech.install && confirm("Baixar o idioma pt-BR para ditado local?")) {
          state = await Speech.install(options) ? "available" : "unavailable";
        }
        if (state === "available") {
          this.dictate(Speech, onText);
          return;
        }
      }
      if (!this.info.listen) {
        throw Error("Ditado local indisponível. Instale o idioma pt-BR ou configure o Whisper no servidor.");
      }
      await this.record(onAudio);
    } catch (error) {
      this.listening(false);
      this.status(error.message || "Confira a permissão do microfone e o HTTPS.");
    }
  }

  dictate(Speech, onText) {
    const rec = new Speech();
    rec.lang = "pt-BR";
    rec.processLocally = true;
    rec.interimResults = false;
    rec.onresult = event => onText(event.results[0][0].transcript);
    rec.onerror = () => this.status("Falha no ditado local. Confira a permissão e o idioma pt-BR.");
    rec.onend = () => {
      this.finish = null;
      this.listening(false);
    };
    rec.start();
    this.finish = () => rec.stop();
    this.status("Ouvindo no aparelho…");
  }

  async record(onAudio) {
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder) {
      throw Error("O microfone requer HTTPS ou localhost e suporte a gravação.");
    }
    const stream = await navigator.mediaDevices.getUserMedia({audio: true});
    const close = () => stream.getTracks().forEach(track => track.stop());
    try {
      const recorder = new MediaRecorder(stream);
      const chunks = [];
      recorder.ondataavailable = event => chunks.push(event.data);
      this.finish = () => {
        if (recorder.state === "recording") recorder.stop();
        close();
      };
      const timer = setTimeout(this.finish, 40000);
      recorder.onstop = () => {
        clearTimeout(timer);
        close();
        this.finish = null;
        this.listening(false);
        onAudio(new Blob(chunks, {type: recorder.mimeType || chunks[0]?.type || "audio/webm"}));
      };
      recorder.start();
      this.status("Gravando para o servidor privado. Toque de novo para enviar.");
    } catch (error) {
      this.finish = null;
      close();
      throw error;
    }
  }
}
