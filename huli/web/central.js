// Dados do servidor são exibidos como texto, inclusive URLs e mensagens de falha.
export function central(info, api, status, send) {
  const $ = id => document.getElementById(id);
  const node = (tag, text) => {
    const el = document.createElement(tag);
    el.textContent = text;
    return el;
  };
  const time = value => new Date(value).toLocaleString("pt-BR", {dateStyle:"short", timeStyle:"short"});

  function action(text, run) {
    const button = node("button", text);
    button.type = "button";
    button.onclick = async () => {
      button.disabled = true;
      try {
        status("Processando…");
        const result = await run();
        await load();
        status(result || "");
      } catch (error) {
        status(error.message);
      } finally {
        button.disabled = false;
      }
    };
    return button;
  }

  function field(form, title, type, value, placeholder) {
    const label = node("label", title);
    const input = document.createElement("input");
    input.type = type;
    input.value = value;
    input.placeholder = placeholder;
    label.append(input);
    form.append(label);
    return input;
  }

  function system(row) {
    const box = node("section", "");
    box.className = "system";
    const title = node("h2", row.label);
    box.append(title);
    const latest = row.history[0];
    if (row.url) {
      const state = node("strong", row.enabled ? row.last_status || "Aguardando leitura" : "Monitor pausado");
      state.className = !row.enabled || !latest ? "" : latest.passed ? "ok" : "attention";
      box.append(state);
      if (latest) {
        box.append(node("p", time(latest.checked) + " · " + latest.latency + " ms"));
        const failed = row.samples - row.good - row.unknown;
        box.append(node("p", "Em 24 h · " + row.good + " positivas · " + row.unknown +
          " inconclusivas · " + failed + " com falha"));
        if (row.unknown && row.enabled) {
          box.append(node("p", "Uma verificação inconclusiva pode exigir JavaScript ou uma rota de saúde do aplicativo."));
        }
        const history = node("details", "");
        history.append(node("summary", "Últimas verificações"));
        for (const item of row.history) {
          history.append(node("p", time(item.checked) + " · " + item.status + " · " + item.latency + " ms"));
        }
        box.append(history);
      }
      if (row.enabled && info.internet) {
        box.append(action("Verificar agora", async () => {
          const data = await api("chat", {text: "status " + row.label});
          return data.text;
        }));
        box.append(action("Pausar", async () => {
          const data = await api("chat", {text: "parar monitor " + row.id});
          return data.text;
        }));
      }
    }
    const options = node("details", "");
    options.open = !row.enabled;
    options.append(node("summary", row.url ? "Configurar monitor" : "Cadastrar endereço"));
    const form = node("form", "");
    const url = field(form, "Endereço público", "url", row.url, "https://");
    url.required = true;
    const expected = field(form, "Texto esperado (opcional)", "text", row.expected, "Ex. Entrar");
    form.append(node("p", "Para uma rota de saúde que retorne {\"status\":\"ok\"} ou {\"ok\":true}, use json:ok no campo acima."));
    expected.maxLength = 200;
    const minutes = field(form, "Intervalo em minutos", "number", row.minutes, "15");
    minutes.min = 5;
    minutes.max = 1440;
    minutes.required = true;
    const save = node("button", "Salvar e ativar");
    save.className = "primary";
    save.disabled = !info.internet;
    form.append(save);
    form.onsubmit = async event => {
      event.preventDefault();
      save.disabled = true;
      try {
        await api("monitors", {label: row.label, url: url.value.trim(),
          expected: expected.value.trim(), minutes: Number(minutes.value)}, "PUT");
        await load();
        status("Monitor salvo. A primeira consulta ocorrerá no próximo ciclo.");
      } catch (error) {
        status(error.message);
      } finally {
        save.disabled = !info.internet;
      }
    };
    options.append(form);
    box.append(options);
    return box;
  }

  async function load() {
    const data = await api("central");
    $("voiceState").textContent = info.name + " " + info.version + " · " +
      (info.continuous ? "Escuta disponível" : "Escuta pendente") +
      (info.internet ? "" : " · Serviços externos desativados");
    $("systems").replaceChildren(...data.systems.map(system));
    const wa = data.alerts;
    $("waState").textContent = (wa.enabled ? "Alertas automáticos ativos" :
      wa.ready ? "Alertas desativados" : "Configure o número, a conta e o modelo da Meta no servidor.") +
      (wa.last ? " · Última tentativa " + time(wa.last.attempted) + " · " + wa.last.state : "");
    $("waAction").hidden = !wa.ready && !wa.enabled;
    $("waAction").textContent = wa.enabled ? "Desativar alertas" : "Revisar ativação";
    $("waAction").onclick = async () => {
      await send((wa.enabled ? "desativar" : "ativar") + " alertas WhatsApp");
      await load().catch(error => status(error.message));
    };
  }
  $("refresh").onclick = () => load().then(() => status("")).catch(error => status(error.message));
  return load;
}
