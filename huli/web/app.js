import {Continuous} from "./continuous.js";
import {central} from "./central.js";
import {Voice} from "./voice.js";

const $ = id => document.getElementById(id);
let sessionNotice = "";
const status = text => $("status").textContent = [text, sessionNotice].filter(Boolean).join(" ");
let token = "", info, voice, busy = false, listening = false, before = null;
let knownAlerts = new Set();
let handOpen = false, continuous, loadCentral;
let topic = "", memoryRequest = 0;
let proof = "", activeReply = null;
const sessionKey = "huli.session";

function keepProof(value) {
  proof = value;
  try {
    if (proof) sessionStorage.setItem(sessionKey, proof);
    else sessionStorage.removeItem(sessionKey);
    return true;
  } catch {
    return false;
  }
}

for (const wave of document.querySelectorAll(".wave")) {
  for (let i = 0; i < 9; i++) wave.append(document.createElement("i"));
}

function element(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}

async function api(path, body = null, method = body ? "POST" : "GET", binary = false, onDelta = null, signal = undefined) {
  const headers = token ? {Authorization: "Bearer " + token} : {"X-Huli-Session": proof};
  if (body && !(body instanceof Blob)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(body);
  }
  let response;
  try {
    response = await fetch("/api/" + path, {method, headers, body, redirect: "error", signal});
  } catch (error) {
    if (signal?.aborted) throw error;
    throw Error("Sem conexão com a HULI. Confira o servidor ou a VPN.");
  }
  if (!response.ok) {
    if (response.status === 401 && proof) {
      keepProof("");
      if (info) location.reload();
      throw Error("Sessão encerrada. Entre novamente.");
    }
    const reason = await response.json().catch(() => ({}));
    throw Error(reason.detail || "Falha no servidor. Confira a operação antes de repetir.");
  }
  if (onDelta && response.headers.get("content-type")?.includes("application/x-ndjson")) {
    return streamResult(response, onDelta);
  }
  if (binary) return response.blob();
  const result = await response.json();
  if (path === "chat" && result.hand_proposal) return handReview(result.hand_proposal);
  return result;
}

async function streamResult(response, onDelta) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const {done, value} = await reader.read();
      buffer += decoder.decode(value, {stream: !done});
      const lines = buffer.split("\n");
      buffer = lines.pop();
      for (const line of lines) {
        if (!line.trim()) continue;
        const event = JSON.parse(line);
        if (event.error) throw Error(event.error);
        if (event.waiting && activeReply) $("cancelReply").hidden = false;
        if (event.delta) onDelta(event.delta);
        if (event.result) return event.result;
      }
      if (done) throw Error("Resposta interrompida. Confira o histórico antes de repetir.");
    }
  } catch (error) {
    if (error instanceof TypeError || error instanceof SyntaxError) {
      throw Error("A conexão foi interrompida. Confira o histórico antes de repetir.");
    }
    throw error;
  } finally {
    reader.releaseLock();
  }
}

async function liveChat(body) {
  const output = $("stream");
  const draft = element("div", "");
  draft.className = "draft";
  const id = Array.from(crypto.getRandomValues(new Uint8Array(16)), n => n.toString(16).padStart(2,"0")).join("");
  const controller = new AbortController();
  activeReply = {id, controller};
  $("cancelReply").disabled = false;
  const start = performance.now();
  status("HULI está pensando…");
  const timer = setInterval(() => {
    const seconds = Math.floor((performance.now() - start) / 1000);
    if (!draft.isConnected && !$("cancelReply").disabled) status("HULI está pensando… " + seconds + " s");
  }, 1000);
  try {
    return await api("chat?stream=true", {...body, request_id:id}, "POST", false, part => {
      const atBottom = output.scrollHeight - output.scrollTop - output.clientHeight < 60;
      if (!draft.isConnected) {
        status("HULI está respondendo…");
        output.append(draft);
      }
      draft.append(document.createTextNode(part));
      if (atBottom) output.scrollTop = output.scrollHeight;
    }, controller.signal);
  } catch (error) {
    if (controller.signal.aborted) throw Error("Resposta cancelada.");
    throw error;
  } finally {
    activeReply = null;
    $("cancelReply").hidden = true;
    clearInterval(timer);
    draft.remove();
  }
}

$("cancelReply").onclick = async () => {
  const reply = activeReply;
  if (!reply) return;
  $("cancelReply").disabled = true;
  status("Cancelando…");
  try {
    const result = await api("chat/cancel", {request_id:reply.id});
    if (result.cancelled) reply.controller.abort();
  } catch {
    // Desconectar a leitura também fecha a conexão do servidor com o Ollama.
    reply.controller.abort();
  }
};

$("access").onsubmit = async event => {
  event.preventDefault();
  token = $("token").value.trim();
  $("token").value = "";
  await enter();
};

async function enter() {
  $("access").querySelector("button").disabled = true;
  try {
    let renewable = true;
    if (token && window.isSecureContext) {
      const session = await api("session", {});
      token = "";
      renewable = keepProof(session.proof);
    }
    info = await api("health");
    $("login").hidden = true;
    $("workspace").hidden = false;
    $("brand").textContent = info.name + " " + info.version;
    $("greeting").textContent = "Olá, " + info.user + "!";
    $("topicName").textContent = "Geral";
    document.title = info.name;
    $("scope").querySelector('[value="work"]').disabled = !info.cloud;
    voice = new Voice(info, api, status, active => {
      listening = active;
      $("mic").setAttribute("aria-pressed", String(active));
      $("mic").setAttribute("aria-label", active ? "Parar gravação" : "Falar");
      $("scope").disabled = active;
      $("send").disabled = active || busy;
    }, playing => {
      $("stopVoice").hidden = !playing;
      continuous?.watchPlayback(playing ? () => voice.stop() : null);
    });
    for (const profile of info.profiles) $("profile").add(new Option(profile, profile));
    $("profile").hidden = !info.profiles.length;
    $("profile").onchange = () => {
      voice.stop();
      voice.profile = $("profile").value;
    };
    continuous = new Continuous(info, api, status, text => send(text, false, true), (on, once) => {
      $("continuous").setAttribute("aria-pressed", String(on));
      $("continuous").textContent = on ? "Desligar microfone" : "Ativar escuta contínua";
      $("mic").disabled = busy || (on && !once);
      $("mic").setAttribute("aria-pressed", String(on && once));
      $("scope").disabled = on;
    });
    loadCentral = central(info, api, status, send);
    if (token || !renewable) {
      sessionNotice = "Neste navegador, recarregar a página pede o token novamente.";
      status("");
    }
    poll();
    setInterval(poll, 15000);
  } catch (error) {
    token = "";
    keepProof("");
    $("loginError").textContent = error.message;
  } finally {
    $("access").querySelector("button").disabled = false;
  }
}
try { proof = sessionStorage.getItem(sessionKey) || ""; } catch {}
if (proof) enter();
$("logout").onclick = async () => {
  continuous?.stop();
  voice.stop();
  activeReply?.controller.abort();
  try {
    if (proof) await api("session", null, "DELETE");
  } finally {
    token = "";
    keepProof("");
    location.reload();
  }
};
$("read").onchange = () => voice.stop();
$("stopVoice").onclick = () => voice.stop();
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && !$("stopVoice").hidden) voice.stop();
});

function message(text, source) {
  $("welcome").hidden = true;
  const item = document.createElement("article");
  if (source) {
    item.append(element("small", info.name + " · " + source));
    const content = element("div", "");
    for (const [i, line] of text.split("\n").entries()) {
      if (i) content.append("\n");
      if (source === "assistente" && /^https:\/\/[^\s]+$/i.test(line)) {
        const link = element("a", line);
        link.href = line;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        content.append(link);
      } else {
        content.append(line);
      }
    }
    item.append(content);
    const play = element("button", "Ouvir");
    play.onclick = () => {
      if (continuous.active) continuous.stop();
      voice.speak(text);
    };
    item.append(play);
  } else {
    item.className = "mine";
    item.textContent = text;
  }
  $("stream").append(item);
  $("stream").scrollTop = $("stream").scrollHeight;
}

function openDialog(id) {
  const dialog = $(id);
  dialog.returnValue = "cancel";
  return new Promise(resolve => {
    dialog.onclose = () => resolve(dialog.returnValue);
    dialog.showModal();
  });
}

async function review(proposal) {
  $("preview").textContent = proposal.preview;
  $("estimate").textContent = proposal.model + " · Reserva estimada de US$ " +
    proposal.reserve_usd.toFixed(6) + ". Válida por 2 minutos.";
  const action = await openDialog("review");
  status("Processando a escolha…");
  return api("decision", {action, ticket: proposal.ticket});
}

async function handReview(proposal) {
  handOpen = true;
  try {
    $("handPreview").textContent = proposal.preview;
    const choice = await openDialog("hand");
    const action = choice === "approve" ? "approve" : "refuse";
    status("Processando a escolha…");
    return await api("hands/decision", {action, ticket: proposal.ticket});
  } finally {
    handOpen = false;
  }
}

async function send(payload, audio = false, dictated = false) {
  if (busy || handOpen || !payload) return;
  if (!dictated && continuous.active) continuous.stop();
  busy = true;
  $("topics").disabled = $("actions").disabled = $("scope").disabled = true;
  voice.stop();
  $("mic").disabled = $("send").disabled = true;
  status(audio ? "Transcrevendo no servidor…" : "Processando…");
  try {
    let result;
    const voiceScope = $("scope").value === "local" ? "local" : "private";
    if (audio) {
      result = await api("audio?reply_audio=false&scope=" + voiceScope +
        (voiceScope === "local" ? "&topic=" + encodeURIComponent(topic) : ""), payload);
      message(result.transcript);
    } else {
      message(payload);
      const scope = dictated ? voiceScope : $("scope").value;
      result = await liveChat({text: payload, scope, topic: scope === "local" ? topic : ""});
    }
    if (result.proposal) result = await review(result.proposal);
    while (result.hand_proposal) result = await handReview(result.hand_proposal);
    message(result.text, result.source);
    status("");
    if ($("read").checked) {
      const playback = voice.speak(result.text);
      if (continuous.active) await playback;
    }
    poll();
  } catch (error) {
    status(error.message);
  } finally {
    busy = false;
    $("scope").disabled = continuous.active || listening;
    $("topics").disabled = $("scope").value !== "local";
    $("actions").disabled = false;
    $("mic").disabled = continuous.active;
    $("send").disabled = listening;
  }
}

$("composer").onsubmit = event => {
  event.preventDefault();
  if (busy || listening || handOpen) return;
  const text = $("input").value.trim();
  if (!text) return;
  $("input").value = "";
  $("input").style.height = "";
  send(text);
};
$("input").oninput = event => {
  event.target.style.height = "auto";
  event.target.style.height = event.target.scrollHeight + "px";
};
$("input").onkeydown = event => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    $("composer").requestSubmit();
  }
};
$("mic").onclick = () => {
  if (continuous.active) return continuous.stop();
  if (info.continuous && !info.listen) {
    voice.stop();
    return continuous.start(true);
  }
  voice.listen(text => send(text, false, true), blob => send(blob, true));
};
$("continuous").onclick = () => {
  if (continuous.active) {
    continuous.stop();
    voice.stop();
    return;
  }
  if (busy || listening || handOpen) return;
  if (!info.continuous) {
    status("Instale a escuta no servidor conforme o README e reinicie a HULI.");
    return;
  }
  if (!confirm("Enquanto a escuta estiver ativa, trechos de fala irão ao seu servidor privado para reconhecer o nome. Após o chamado, a conversa fica aberta por 60 segundos. Ativar?")) return;
  voice.stop();
  continuous.start();
};
document.addEventListener("visibilitychange", () => {
  if (document.hidden && continuous?.active) continuous.stop();
});
window.addEventListener("pagehide", () => continuous?.stop());
for (const button of document.querySelectorAll(".suggestions button")) {
  button.onclick = () => send(button.textContent);
}

async function poll() {
  try {
    if (!busy && !handOpen && !continuous.active && !document.querySelector("dialog[open]")) {
      const pending = await api("hands/pending");
      if (pending.length && !busy && !handOpen && !continuous.active && !document.querySelector("dialog[open]")) {
        let result = await handReview(pending[0]);
        while (result.hand_proposal) result = await handReview(result.hand_proposal);
        message(result.text, result.source);
        if ($("read").checked) voice.speak(result.text);
      }
    }
    const rows = await api("reminders/due");
    const current = new Set(rows.map(row => row.id));
    if (current.size === knownAlerts.size && rows.every(row => knownAlerts.has(row.id))) return;
    $("alerts").replaceChildren();
    for (const row of rows) {
      const label = row.kind === "aviso" ? "Aviso" : "Lembrete";
      const bar = element("div", label + " " + row.id + " · " + row.text);
      bar.className = "alert";
      const button = element("button", "Dispensar");
      button.onclick = async () => {
        try {
          const result = await api("chat", {text: "dispensar " + label.toLowerCase() + " " + row.id});
          status(result.text);
          poll();
        } catch (error) { status(error.message); }
      };
      bar.append(button);
      $("alerts").append(bar);
    }
    const fresh = rows.filter(row => !knownAlerts.has(row.id));
    if (fresh.length && $("read").checked && !listening && !busy && !continuous.active) {
      voice.speak("Aviso. " + fresh.map(row => row.text).join(". "));
    }
    knownAlerts = current;
  } catch (error) { status(error.message); }
}

async function memories(append = false) {
  const request = ++memoryRequest;
  const rows = await api("memories/search", {
    query: $("search").value, kind: $("kind").value || null,
    pinned: $("onlyPins").checked, before: append ? before : null
  });
  if (request !== memoryRequest) return;
  if (!append) $("entries").replaceChildren();
  if (!rows.length && !append) $("entries").append(element("p", "Nenhuma memória encontrada."));
  for (const row of rows) {
    const entry = document.createElement("div");
    entry.className = "entry";
    const group = row.kind === "conversa" || row.topic ? " · " + (row.topic || "Geral") : "";
    entry.append(element("small", "#" + row.id + " · " + row.kind + group + " · " +
      new Date(row.created).toLocaleString("pt-BR")));
    entry.append(element("p", row.text));
    const edit = element("button", "Editar");
    edit.onclick = async () => {
      $("editText").value = row.text;
      if (await openDialog("edit") !== "save") return;
      try {
        await api("memories/" + row.id, {text: $("editText").value}, "PATCH");
        await memories();
      } catch (error) { status(error.message); }
    };
    const del = element("button", "Apagar");
    del.onclick = async () => {
      if (!confirm("Apagar a memória " + row.id + " do servidor?\n" + row.text)) return;
      try {
        await api("memories/" + row.id, null, "DELETE");
        entry.remove();
        status("Memória apagada.");
      } catch (error) { status(error.message); }
    };
    const pin = element("button", row.pinned ? "Desafixar" : "Fixar");
    pin.setAttribute("aria-pressed", String(Boolean(row.pinned)));
    pin.onclick = async () => {
      if (!confirm(pin.textContent + " a memória " + row.id + "?\n" + row.text)) return;
      try {
        await api("memories/" + row.id + "/pin", {enabled: !row.pinned}, "PUT");
        await memories();
      } catch (error) { status(error.message); }
    };
    entry.append(pin, edit, del);
    $("entries").append(entry);
  }
  before = rows.at(-1)?.id;
  $("more").hidden = rows.length < 20;
}
$("more").onclick = () => memories(true).catch(error => status(error.message));
$("filters").onsubmit = event => {
  event.preventDefault();
  memories().catch(error => status(error.message));
};
for (const field of ["kind", "onlyPins", "search"]) {
  $(field).oninput = () => {
    $("more").hidden = true;
    if (field !== "search" || !$("search").value) $("filters").requestSubmit();
  };
}

async function usage() {
  const data = await api("usage");
  $("period").textContent = data.month + (info.cloud ? " · Revisão obrigatória" : " · Nuvem desativada");
  $("figures").replaceChildren();
  const usd = value => "US$ " + value.toFixed(6).replace(".", ",");
  for (const [key, value] of [
    ["Limite mensal", usd(data.limit_usd)], ["Uso medido", usd(data.measured_usd)],
    ["Reservado", usd(data.reserved_usd)], ["Solicitações", data.requests],
    ["Tokens de entrada", data.input_tokens], ["Tokens de saída", data.output_tokens]
  ]) {
    const line = document.createElement("div");
    line.append(element("dt", key), element("dd", value));
    $("figures").append(line);
  }
}

for (const button of document.querySelectorAll("nav button")) {
  button.onclick = async () => {
    document.querySelector("nav [aria-current]").removeAttribute("aria-current");
    button.setAttribute("aria-current", "page");
    const tab = button.dataset.tab;
    if (continuous.active) continuous.stop();
    voice.stop();
    for (const page of document.querySelectorAll(".page")) page.hidden = page.id !== tab;
    status("");
    try {
      if (tab === "central") await loadCentral();
      if (tab === "memories") await memories();
      if (tab === "usage") await usage();
    } catch (error) { status(error.message); }
  };
}

// O assunto viaja com cada mensagem. Trocar de tela em outro aparelho não muda este chat.
function resetChat() {
  voice.stop();
  for (const item of $("stream").querySelectorAll("article")) item.remove();
  $("welcome").hidden = false;
  $("input").value = "";
  $("input").style.height = "";
}

$("scope").onchange = () => {
  const local = $("scope").value === "local";
  $("topics").disabled = !local;
  $("topicName").textContent = local ? topic || "Geral" : "Sem histórico";
  resetChat();
};

for (const button of document.querySelectorAll("[data-close]")) {
  button.onclick = () => button.closest("dialog").close();
}

async function switchTopic(name) {
  if (busy || handOpen || listening || $("scope").value !== "local") return;
  const dialog = $("threads");
  try {
    const history = await api("history", {topic: name});
    if (!dialog.open) return;
    topic = name;
    resetChat();
    $("topicName").textContent = topic || "Geral";
    for (const turn of history) {
      message(turn.content, turn.role === "assistant" ? "histórico" : "");
    }
    dialog.close();
    $("stream").scrollTop = $("stream").scrollHeight;
    $("input").focus();
  } catch (error) {
    dialog.close();
    status(error.message);
  }
}

$("newTopic").onsubmit = event => {
  event.preventDefault();
  const value = $("topicInput").value.trim();
  if (value) switchTopic(value.toLowerCase() === "geral" ? "" : value);
};

$("topics").onclick = async () => {
  if (busy || listening || handOpen) return;
  if (continuous.active) continuous.stop();
  voice.stop();
  $("recent").replaceChildren();
  $("topicInput").value = "";
  $("threads").showModal();
  try {
    const list = await api("topics");
    if (!list.some(row => !row.topic)) list.unshift({topic: "", turns: 0});
    for (const row of list) {
      const item = element("button", row.topic || "Geral");
      item.append(element("small", row.turns + (row.turns === 1 ? " troca" : " trocas")));
      item.onclick = () => switchTopic(row.topic);
      $("recent").append(item);
    }
  } catch (error) {
    $("threads").close();
    status(error.message);
  }
};

$("actions").onclick = async () => {
  if (busy || listening || handOpen) return;
  if (continuous.active) continuous.stop();
  voice.stop();
  $("catalog").showModal();
  $("choices").replaceChildren();
  try {
    let group;
    for (const action of await api("actions")) {
      if (group !== action.group) {
        group = action.group;
        $("choices").append(element("h3", group));
      }
      const item = element("button", action.name);
      item.append(element("small", action.example));
      item.onclick = () => {
        $("catalog").close();
        $("input").value = action.example;
        $("input").dispatchEvent(new Event("input"));
        $("input").focus();
        $("input").select();
      };
      $("choices").append(item);
    }
  } catch (error) {
    $("catalog").close();
    status(error.message);
  }
};
