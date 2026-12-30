// Um único adaptador para ditado local, gravação no servidor e reprodução.
export class Voice {
  constructor(info, api, status, listening) {
    this.info = info;
    this.api = api;
    this.status = status;
    this.listening = listening;
    this.generation = 0;
    this.profile = "";
    window.speechSynthesis?.getVoices();
  }

  stop() {
    this.generation++;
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
    const synth = window.speechSynthesis;
    const local = synth?.getVoices().find(v => v.localService && /^pt[-_]BR/i.test(v.lang));
    const chunks = text.match(/[\s\S]{1,240}(?:\s|$)|[\s\S]{1,240}/g) || [];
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
        this.finishReading = null;
        if (current !== this.generation) return;
      }
      return;
    }
    if (!this.info.speak && !this.profile) {
      this.status("Ative uma voz local pt-BR no aparelho ou instale eSpeak NG no servidor.");
      return;
    }
    try {
      for (const chunk of chunks) {
        const blob = await this.api("speech", {text: chunk, profile: this.profile}, "POST", true);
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
        }
        if (current !== this.generation) return;
      }
    } catch {
      this.status("O áudio não tocou. Toque em Ouvir para tentar novamente.");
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
