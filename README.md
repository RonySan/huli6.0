# HULI • assistente pessoal em Python

Projeto educacional v1, para uma pessoa e vários aparelhos. O servidor mantém a conversa, os dados e as ferramentas. O navegador e o terminal chamam a mesma API. Comece pelo modo de regras se quiser estudar sem instalar modelos. O padrão de fábrica tenta o Ollama para conversas e continua aceitando comandos quando o modelo está indisponível.

**Ordem de leitura** — veja a árvore, faça o primeiro teste, abra os arquivos Python e siga [o roteiro de estudo](ROTEIRO.md). A [verificação por requisito](VERIFICACAO.md) registra o que foi testado e os limites desta versão.

## Árvore do projeto

```text
huli-estudo-v1/
├── README.md
├── ROTEIRO.md
├── VERIFICACAO.md
├── .env.example
├── .gitignore
├── personalidade.json
├── requirements.txt
├── requirements-dev.txt
├── preparar.py
├── servidor.py
├── terminal.py
├── backup.py
├── huli/
│   ├── __init__.py
│   ├── config.py
│   ├── api.py
│   ├── assistant.py
│   ├── hands.py
│   ├── memory.py
│   ├── voice.py
│   ├── brain/
│   │   ├── __init__.py
│   │   ├── engines.py
│   │   ├── router.py
│   │   ├── budget.py
│   │   └── transport.py
│   ├── skills/
│   │   ├── __init__.py
│   │   ├── router.py
│   │   ├── clock.py
│   │   ├── reminders.py
│   │   ├── tasks.py
│   │   ├── notes.py
│   │   ├── calculator.py
│   │   └── memories.py
│   └── web/
│       ├── index.html
│       ├── style.css
│       ├── app.js
│       └── voice.js
├── deploy/
│   ├── huli.service
│   ├── huli-backup.service
│   └── huli-backup.timer
└── tests/
    ├── conftest.py
    ├── test_memory.py
    ├── test_skills.py
    ├── test_brain.py
    ├── test_api.py
    ├── test_hands.py
    └── test_voice_backup.py
```

## 1. Primeiro teste no Windows

Extraia o ZIP de modo que exista `C:\huli-estudo-v1\servidor.py`. Este projeto tem pasta, ambiente e banco próprios. Use Python 3.12 de 64 bits com o inicializador `py`. Execute os comandos no **PowerShell**. Os caminhos abaixo usam o Python do ambiente diretamente, inclusive quando a ativação de scripts do PowerShell está restrita.

```powershell
cd C:\huli-estudo-v1
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe preparar.py
.\.venv\Scripts\python.exe servidor.py
```

O preparador cria `.env` na primeira execução e mostra um token aleatório. Copie-o em particular. Se já existir um arquivo, abra-o no Bloco de Notas e consulte `HULI_TOKEN`. Cole só o valor após o sinal de igual no navegador. Ao trocar o token no servidor e reiniciar o processo, os aparelhos precisarão entrar novamente.

1. Deixe a primeira janela aberta. Visite **http://127.0.0.1:8000** e entre com o token.
2. Digite **Que horas são?** e **Calcule (12,50 + 5) * 2**. O segundo resultado deve ser 35, com possíveis casas decimais.
3. Envie **Guarde: estou estudando Python**. Na aba Memória, confira, edite e apague o registro.
4. Para testar o cliente de terminal, abra outra janela do PowerShell e execute o bloco seguinte. Cole o mesmo token quando for solicitado. A digitação fica oculta.

```powershell
cd C:\huli-estudo-v1
.\.venv\Scripts\python.exe terminal.py
```

Digite `ajuda` no terminal. Use `sair` para fechar o cliente e Ctrl+C na janela do servidor para encerrá-lo. Nas próximas vezes, rode apenas `.\.venv\Scripts\python.exe servidor.py` na pasta do projeto. Para usar outra porta, altere `HULI_PORT` e passe a URL correspondente a `terminal.py --url`.

**Teste rápido sem modelo.** Ajuste `HULI_ENGINE=rules` em `.env` e reinicie. Para o modo completo, siga a próxima seção. As quatro dependências de execução são FastAPI (API e validação), Uvicorn (servidor), python-dotenv (configuração) e tzdata (fusos, inclusive no Windows). SQLite, HTTP de saída e o terminal usam a biblioteca padrão. Os testes instalam pytest e HTTPX separadamente.

## 2. Ollama, CPU e memória

Instale o [Ollama para Windows](https://ollama.com/download/windows). Para desativar as funções de nuvem do próprio Ollama, execute no PowerShell e depois encerre o aplicativo da bandeja e abra-o novamente.

```powershell
[Environment]::SetEnvironmentVariable("OLLAMA_NO_CLOUD", "1", "User")
```

Baixe uma vez o modelo escolhido. A instalação de pacotes e os downloads iniciais precisam de conexão. Depois, a conversa local pode rodar offline.

```powershell
ollama pull qwen3:8b
ollama list
ollama run qwen3:8b "Explique em português o que é uma variável, em duas frases."
```

Com `HULI_ENGINE=ollama` e `HULI_OLLAMA_MODEL=qwen3:8b`, inicie a HULI. Se o serviço estiver parado, abra o aplicativo ou use `ollama serve` em outra janela. Se já houver um processo na porta 11434, basta mantê-lo aberto. O servidor consulta o modelo pelo endereço de loopback, verifica a descrição e recusa modelos identificados como remotos. Configure a restrição de nuvem também no daemon.

| Escolha para o Ryzen 5 com 32 GB DDR5 | Uso sugerido | Compromisso |
| --- | --- | --- |
| [Qwen3 8B](https://ollama.com/library/qwen3:8b), padrão, download em torno de 5,2 GB | Conversa, português e explicações breves por voz | Comece aqui. A primeira resposta inclui o carregamento. Meça a demora no seu Ryzen. |
| [Qwen3 14B](https://ollama.com/library/qwen3:14b), em torno de 9,3 GB | Revisões mais complexas e textos técnicos locais | Tende a lidar melhor com instruções longas e nuances de português, com mais RAM e tempo de CPU por resposta. |
| [Qwen3 4B](https://ollama.com/library/qwen3:4b) | Notebook limitado ou voz com muita espera | Menor latência provável, com mais chances de perder detalhes em tarefas complexas. |

Os tamanhos são dos modelos publicados. A memória de execução também inclui o contexto e as estruturas de inferência. Planeje para CPU e RAM, sem contar com aceleração da RX 550 de 4 GB. O desempenho depende da geração exata do Ryzen 5, do contexto e de outros serviços. A HULI limita a uma geração local por vez, pede 8.192 tokens de contexto, até 768 de saída e desliga a etapa extra de reflexão do Qwen3 para favorecer conversa. O tempo limite inicial é 90 segundos. Aumente `HULI_OLLAMA_TIMEOUT` até 300 se necessário. Modelos médios locais geralmente têm menor capacidade que grandes modelos de nuvem, especialmente em raciocínio longo e código amplo.

Para trocar, execute `ollama pull qwen3:14b`, altere apenas `HULI_OLLAMA_MODEL=qwen3:14b` e reinicie a HULI. Observe a alocação com `ollama ps`. Em textos grandes, divida o conteúdo em trechos, pois o servidor aceita 16.000 caracteres, mas a janela do modelo é contada em tokens e inclui memória e instruções.

Referências de instalação e operação — [Windows](https://docs.ollama.com/windows), [Linux](https://docs.ollama.com/linux), [modo exclusivamente local](https://docs.ollama.com/faq), [conversa HTTP](https://docs.ollama.com/api/chat).

## 3. Comandos, personalidade e memória

Edite `personalidade.json` para mudar `nome`, `tom` e `usuario`. O nome aparece no painel e pode iniciar um comando, por exemplo, “HULI, que horas são?”. O tom orienta a geração local. As ferramentas usam respostas previsíveis. Reinicie após mudar configurações.

| Escreva ou diga | Resultado |
| --- | --- |
| `Que dia é hoje?` | Data e hora no fuso de `HULI_TIMEZONE`, inicialmente São Paulo |
| `Me lembre amanhã às 09:30 de ligar` | Cria um aviso com horário |
| `Lembrete 14:20 revisar orçamento` | Próxima ocorrência de 14h20, uma única vez |
| `Lembrete 31/12/2030 18:00 fechar caixa` | Agenda uma data específica |
| `Lembretes` / `dispensar lembrete 1` | Lista ou encerra pelo ID |
| `Tarefa: revisar o filtro` / `tarefas` / `concluir tarefa 2` | Gerencia pendências |
| `Anote: reunião no salão` / `notas` / `apagar nota 3` | Mantém notas |
| `Quanto é (25 + 5) / 2?` | Executa uma conta sem avaliar código arbitrário |
| `Guarde que estudo Python` / `prefiro: exemplos curtos` | Grava um fato ou uma preferência |
| `Memórias` / `corrigir memória 4: estudo Python e SQL` / `apagar memória 4` | Consulta e ajusta o registro exato |
| `Apagar todas as memórias` | Mostra o comando de confirmação necessário para excluir fatos, preferências e histórico |

Use os IDs que a sua HULI devolver. Tarefas, notas e lembretes compartilham uma sequência de IDs. As listas por comando exibem até 30 itens ativos ou 20 memórias. A tela de memória pagina registros anteriores. O servidor guarda os horários de lembretes em UTC e os mostra no fuso configurado.

**Entrega dos avisos.** Crie um lembrete para dois minutos à frente. Deixe o painel em primeiro plano ou o terminal aberto. Ambos consultam o servidor a cada 15 segundos e mostram avisos vencidos até a dispensa. O navegador tenta ler novos avisos quando a voz está ligada. O terminal emite também um sinal. Sem cliente ativo, o lembrete aguarda a próxima consulta. O sistema operacional pode suspender a aba com a tela bloqueada. Notificação push é uma evolução.

**O que fica no banco.** Um arquivo SQLite atende todos os aparelhos autenticados, com um único perfil. Conversas locais são registradas em pares de pergunta e resposta. Antes de uma geração local, a busca compara palavras, desconsidera acentos e combina até cinco coincidências, três conversas recentes e duas preferências. A busca usa trechos de 600 caracteres das últimas 80 preferências, 150 fatos e 60 conversas. Uma correção afeta o registro indicado. Outras conversas que mencionem o mesmo assunto podem ser apagadas separadamente. Comandos atuam nas tabelas próprias, sem cópia automática no histórico. Apagar memórias preserva tarefas, notas, lembretes, contabilidade e cópias de segurança anteriores.

### Mãos fase 1: arquivos e comandos com aprovação

A HULI ganhou as primeiras mãos: ela trabalha numa **área de trabalho isolada**, por padrão `data/area_de_trabalho` dentro do projeto (mude com `HULI_WORKSPACE` no `.env` e reinicie). Tudo o que ela faz com arquivos e comandos fica confinado a essa pasta. Coloque ali os projetos e textos que você quer que ela leia, escreva e teste.

A regra é a mesma dos créditos: **ler é livre; escrever, apagar e rodar comando só acontecem depois da sua aprovação**. Quando ela quer fazer algo assim, a tela mostra exatamente o que será feito — o arquivo, o conteúdo, o comando — com botões **Aprovar e executar** e **Recusar**. O pedido vale por 10 minutos e só pode ser usado uma vez. Recusar não executa nada. No terminal, ela mostra a prévia e pede para digitar `APROVAR`.

| Escreva ou diga | O que acontece |
| --- | --- |
| `Liste os arquivos` | Lista a área de trabalho, sem aprovação |
| `Leia o arquivo notas.txt` | Mostra o conteúdo, sem aprovação |
| `Busque "pilhas" nos arquivos` | Procura o texto, sem aprovação |
| `Crie o arquivo teste.txt com olá` | Pede aprovação mostrando o conteúdo |
| `Crie a pasta projeto` | Pede aprovação |
| `Edite o arquivo teste.txt trocando "olá" por "oi"` | Pede aprovação mostrando a troca |
| `Apague o arquivo velho.txt` | Pede aprovação e move para a lixeira interna `.lixeira`, nunca apaga de vez |
| `Rode os testes` | Pede aprovação e roda `python -m pytest -q` na área de trabalho |
| `Rode o comando git status` | Pede aprovação; do git, só leitura: `status`, `diff`, `log`, `branch` |

Com o Ollama, você também pode pedir em conversa normal — "leia o relatório e grave um resumo" — e o modelo local chama as ferramentas sozinho: a leitura volta para ele continuar, e a escrita vira o mesmo pedido de aprovação na tela.

**Limites de segurança desta fase.** Caminhos fora da área de trabalho são recusados, inclusive atalhos que escapam dela. Arquivos de segredo (`.env`, chaves `.pem`/`.key`, banco de dados) são bloqueados mesmo dentro da área. Não há shell livre: comandos passam por uma lista de permitidos (`python --version`, `pytest`, `py_compile`, git de leitura), sem rede, sem instalar pacotes, sem elevação, com limite de 60 segundos e de tamanho da saída. O processo do comando não enxerga o token nem as chaves do servidor. Conteúdo de arquivo lido não entra no histórico, não vai para a memória e nunca acompanha uma tarefa para a OpenAI. As decisões ficam registradas no log do servidor sem o conteúdo dos arquivos.

Para testar: reinicie a HULI, escreva `liste os arquivos`, depois `crie o arquivo teste.txt com olá, sou a HULI` e aprove na tela. Em seguida peça `leia o arquivo teste.txt`.

## 4. Quando os créditos entram em cena

A configuração inicial tem nuvem desabilitada, orçamento zero e chave vazia. O token da HULI protege a sua instalação. A chave OpenAI pertence à conta da API e fica somente no servidor.

| Modo de mensagem | Tratamento |
| --- | --- |
| Local | Usa ferramentas ou Ollama e salva conversa no SQLite. Nenhuma proposta de nuvem. |
| Privado | Use o seletor, o prefixo `privado:` ou `/privado texto` no terminal. A conversa não entra no histórico automático. Comandos explícitos de gravação, como criar uma tarefa, ainda salvam os itens solicitados. |
| Trabalho | Área para uma tarefa pública isolada. Abra no seletor ou use `/trabalho texto`. Cada envio externo exige revisar e confirmar o texto. Conversas desse modo ficam fora do histórico automático. |

No modo Trabalho, a HULI propõe a OpenAI se o texto começar com `OpenAI:`, tiver ao menos 6.000 caracteres ou for técnico com 1.500 caracteres ou mais. Com `HULI_ENGINE=openai`, dá prioridade à revisão externa em tarefas técnicas a partir de 700 caracteres. São heurísticas ajustáveis em `huli/brain/router.py`. Com `rules`, toda a execução usa regras e ferramentas locais. Ferramentas têm prioridade nos três casos.

O envio externo exige modo Trabalho, configuração habilitada, triagem de sinais pessoais, confirmação de que o texto exibido é público e saldo para a reserva. A revisão expira em dois minutos e só pode ser usada uma vez. É possível cancelar ou resolver localmente. O corpo do pedido inclui somente a tarefa revisada e parâmetros técnicos. Áudio, perfil, histórico, memórias e conversas em modo Local ou Privado ficam fora desse fluxo. **A triagem por palavras é limitada.** Mantenha conversas pessoais no modo Local ou Privado. Só confirme como público algo que você leu e quer compartilhar. A marcação privada prevalece, inclusive no modo Trabalho.

### Habilitação opcional

1. Crie uma chave de projeto no [painel da API](https://platform.openai.com/api-keys). Confira o modelo disponível e os preços por milhão de tokens de entrada e saída na [página do modelo](https://developers.openai.com/api/docs/models/gpt-5.4-mini). A cobrança é da API.
2. No `.env` do servidor, preencha `OPENAI_API_KEY`, `HULI_OPENAI_MODEL`, `HULI_INPUT_USD_PER_MILLION` e `HULI_OUTPUT_USD_PER_MILLION`. Use números com ponto decimal. Exemplo de referência para `gpt-5.4-mini` na tarifa padrão consultada, entrada 0.75 e saída 4.50. Confira novamente ao habilitar e a cada troca de modelo.
3. Defina seu teto, por exemplo `HULI_MONTHLY_USD=3.00`, e só então `HULI_OPENAI_ENABLED=true`. Mantenha `HULI_ENGINE=ollama` para o comportamento padrão. Reinicie e entre novamente.
4. Selecione Trabalho e escreva `OpenAI: explique a complexidade da busca binária em português`. Na primeira vez, escolha **Cancelar** e confira a aba Consumo. Para uma chamada real, envie novamente e confirme a prévia. No terminal, use `/trabalho OpenAI: explique a busca binária` e depois `/uso`.

**Como o teto funciona.** O mês é o do fuso do servidor da HULI. Antes do POST, uma transação SQLite reserva o custo de um token por byte UTF-8 de entrada, mais 512 de margem e até 2.048 de saída. Uma segunda chamada concorrente enxerga essa reserva. Após a resposta, os tokens informados substituem a estimativa. O cálculo usa milionésimos de dólar, arredonda o custo para cima e não desconta cache. Uma falha ou resposta sem uso confirmado conserva a reserva, inclusive se o processo cair. Não há repetição automática. Compare a aba Consumo com o [painel de uso](https://platform.openai.com/usage) antes de repetir. A tabela `usage` guarda mês, modelo, estado, tokens e valor por tentativa. A aba mostra o mês corrente.

O teto cobre os pedidos desta instalação e depende das tarifas configuradas. Mudanças de preço, custos externos, outras aplicações com a mesma chave e restauração de uma cópia antiga podem produzir diferenças na fatura. Após restaurar, mantenha a nuvem desligada até conferir o consumo do mês. A chamada usa `store=false`. Consulte [Responses API](https://developers.openai.com/api/docs/guides/text) e as condições da conta para o tratamento dos dados enviados.

## 5. Fala gratuita e troca de voz

**Caminho leve.** Abra em localhost ou HTTPS, permita o microfone e toque nele. O navegador tenta ditado pt-BR com `processLocally=true` e pode oferecer o download do idioma. Para responder, procura uma voz pt-BR marcada como local. Toque em **Ouvir** se o navegador bloquear a reprodução automática. Em Local, as falas entram no histórico para dar continuidade à conversa. Privado e Trabalho tratam a voz sem histórico automático. A fala nunca aciona o motor pago.

A disponibilidade de ditado local varia por aparelho, navegador e idioma. A aplicação evita o reconhecimento remoto automático do navegador. Se o aparelho não tiver ditado local, o botão pode gravar até 40 segundos e mandar ao seu servidor configurado. Toque de novo para enviar antes do limite. A alternativa mais leve, enquanto prepara o servidor, é digitar e habilitar uma voz local de português no sistema.

**Caminho no servidor.** O servidor aceita áudio binário, usa FFmpeg para converter, whisper.cpp para transcrever em português e eSpeak NG para produzir WAV. São programas externos opcionais. Nenhum peso acompanha o ZIP. O reconhecimento ocupa CPU durante a gravação processada e recarrega o modelo a cada solicitação. O modelo multilíngue `base` é um ponto de partida. `tiny` usa menos recursos com possível perda de precisão. Prefira `base` a `base.en` para português. A voz do eSpeak é simples e sintética.

No Ubuntu, depois de preparar o usuário e a pasta da seção 7, execute com uma conta administrativa, em uma pasta de trabalho fora de /opt/huli.

```bash
sudo apt install -y ffmpeg espeak-ng git build-essential cmake curl
git clone --depth 1 https://github.com/ggml-org/whisper.cpp.git
cd whisper.cpp
cmake -B build -DBUILD_SHARED_LIBS=OFF -DWHISPER_BUILD_TESTS=OFF
cmake --build build --config Release -j 2 --target whisper-cli
bash models/download-ggml-model.sh base
sudo install -m 755 build/bin/whisper-cli /usr/local/bin/whisper-cli
sudo install -d -m 755 /opt/huli/modelos
sudo install -m 644 models/ggml-base.bin /opt/huli/modelos/ggml-base.bin
espeak-ng -v pt-br -w /tmp/huli-voz.wav "Que horas são?"
```

Para um ensaio em português com a voz sintetizada, converta-a e transcreva.

```bash
ffmpeg -y -i /tmp/huli-voz.wav -ar 16000 -ac 1 /tmp/huli-16k.wav
whisper-cli -l pt -m /opt/huli/modelos/ggml-base.bin -f /tmp/huli-16k.wav
```

No arquivo `.env` do servidor, ajuste as linhas abaixo e reinicie. Use `browser` para preferir o aparelho e usar a reserva do servidor, ou `server` para preferir a voz central. No Windows, também é possível apontar as quatro opções para caminhos absolutos com barras normais, como `C:/voz/whisper-cli.exe`, `C:/voz/ggml-base.bin`, `C:/voz/ffmpeg.exe` e `C:/voz/espeak-ng.exe`. Preserve as bibliotecas e os arquivos de dados da instalação dos programas. Use os pacotes indicados pelos respectivos projetos.

```dotenv
HULI_VOICE=server
HULI_WHISPER_BIN=/usr/local/bin/whisper-cli
HULI_WHISPER_MODEL=/opt/huli/modelos/ggml-base.bin
HULI_FFMPEG_BIN=/usr/bin/ffmpeg
HULI_ESPEAK_BIN=/usr/bin/espeak-ng
```

**Troca futura.** O contrato `Voice` em `huli/voice.py` oferece `listen(bytes) -> str`, `speak(str) -> bytes` em WAV e duas propriedades de disponibilidade. Crie outro adaptador no mesmo módulo e selecione-o no lugar de `LocalVoice` na fábrica da API ou injete-o com `create_app(cfg, voice=adaptador)`. Mantenha `HULI_VOICE=server` para os clientes receberem o mesmo WAV. Um adaptador futuro pode delegar a transcrição ao atual e escolher o perfil de síntese por configuração. Para vozes de pessoas, obtenha autorização individual e guarde amostras e modelos fora do repositório.

Referências — [Web Speech API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API/Using_the_Web_Speech_API), [captura de áudio](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia), [whisper.cpp](https://github.com/ggml-org/whisper.cpp), [eSpeak NG](https://github.com/espeak-ng/espeak-ng), [FFmpeg](https://ffmpeg.org/download.html).

## 6. API em uma página

O HTML e seus arquivos estáticos são públicos. Todas as rotas de dados, inclusive saúde, exigem `Authorization: Bearer TOKEN`. JSON usa `Content-Type: application/json`. Os clientes devem enviar o tamanho do corpo. O servidor aceita até 128.000 bytes no JSON e 6.000.000 bytes no áudio, convertido até 45 segundos. Arquivos temporários são removidos ao concluir o processamento.

| Método e rota | Corpo ou parâmetro | Retorno |
| --- | --- | --- |
| GET /api/health | — | Processo, acesso ao banco, perfil e capacidade de voz. A disponibilidade do Ollama é verificada ao conversar. |
| POST /api/chat | `{"text":"oi","scope":"local","audio":false}` | `text`, `source` e, quando solicitado, `audio_wav` em base64 ou `audio_warning`. Pode haver `proposal` (créditos) ou `hand_proposal` (mãos). |
| POST /api/audio | Corpo binário WAV, WebM, MP4, Ogg, FLAC ou MP3 com MIME de áudio. Opções `?scope=private&reply_audio=true` | Transcrição em `transcript`, texto, origem e WAV quando disponível. Aceita só local ou private. |
| POST /api/speech | `{"text":"Olá"}` até 2.000 caracteres | Binário audio/wav do sintetizador instalado |
| POST /api/decision | `ticket` da proposta e `action` igual a `cancel`, `local` ou `public_work_confirmed` | Decisão única, restrita ao texto revisado |
| GET /api/hands/pending | — | Pedidos das mãos aguardando aprovação, com a prévia exata |
| POST /api/hands/decision | `ticket` do pedido e `action` igual a `approve` ou `refuse` | Executa só se aprovado; decisão única |
| GET /api/memories | `?limit=20&before=50` opcional | Registros em ordem decrescente de ID |
| PATCH ou DELETE /api/memories/4 | PATCH recebe `{"text":"novo conteúdo"}` | Corrige ou apaga o ID |
| DELETE /api/memories?confirm=APAGAR | Confirmação obrigatória | Quantidade de registros excluídos |
| GET /api/reminders/due | — | Até 30 avisos vencidos e pendentes |
| GET /api/usage | — | Totais, reservas e limite do mês |

No PowerShell, com o servidor aberto e na pasta do projeto, faça um teste direto. O token fica em uma variável da sessão.

```powershell
$chaveHuli = ((Get-Content .env | Where-Object { $_ -like 'HULI_TOKEN=*' }) -split '=',2)[1]
$cabecalhoHuli = @{ Authorization = "Bearer $chaveHuli" }
Invoke-RestMethod http://127.0.0.1:8000/api/health -Headers $cabecalhoHuli
Invoke-RestMethod http://127.0.0.1:8000/api/chat -Method Post -Headers $cabecalhoHuli -ContentType 'application/json' -Body '{"text":"calcule 6 * 7"}'
```

Para testar áudio, com a voz do servidor instalada e uma gravação chamada `pergunta.wav` na pasta atual, execute o bloco a seguir. O servidor poderá executar o comando falado. Confira a transcrição.

```powershell
$respostaHuli = Invoke-RestMethod http://127.0.0.1:8000/api/audio -Method Post -Headers $cabecalhoHuli -ContentType 'audio/wav' -InFile .\pergunta.wav
$respostaHuli.transcript
$respostaHuli.text
if ($respostaHuli.audio_wav) {
    [IO.File]::WriteAllBytes((Join-Path $PWD 'resposta.wav'), [Convert]::FromBase64String($respostaHuli.audio_wav))
    Start-Process .\resposta.wav
} else {
    $respostaHuli.audio_warning
}
```

Códigos úteis — 401 para token ausente ou inválido, 409 para revisão vencida ou utilizada, 413 para corpo excessivo, 415 para formato incompatível, 422 para parâmetros inválidos e 503 para voz sem configuração ou indisponível. Se o texto já voltou com aviso de áudio, evite reenviar o comando de criação. Use Ouvir ou /api/speech.

## 7. Migrar para Ubuntu Server LTS sem interface gráfica

Use, por exemplo, Ubuntu Server 24.04 LTS com Python 3.12. Faça uma instalação limpa no NVMe. Na instalação do sistema, identifique o disco pelo modelo e capacidade. Preserve os dados existentes nos dois HDs. A HULI pode funcionar só com o NVMe enquanto você prepara os backups.

| Disco | Caminho | Uso |
| --- | --- | --- |
| NVMe 500 GB | `/opt/huli`, `/var/lib/huli`, `/var/lib/ollama-modelos` | Sistema, aplicação, SQLite ativo, modelos e ferramentas de voz |
| HD 1 de 180 GB | `/srv/huli-arquivos` | Documentos e primeira cópia diária do banco |
| HD 2 de 180 GB | `/srv/huli-backup` | Segunda cópia diária do banco, cópia dos documentos e versões substituídas |

### Aplicação e serviço

Copie o ZIP pelo seu meio privado de transferência para a pasta pessoal do usuário administrativo no servidor. Pelo terminal local ou SSH, execute uma vez os passos abaixo. A conta de serviço tem acesso de leitura ao código e grava em `/var/lib/huli`.

```bash
sudo apt update
sudo apt install -y python3 python3-venv unzip curl less rsync ca-certificates zstd
sudo useradd --system --user-group --home-dir /var/lib/huli --shell /usr/sbin/nologin huli
sudo install -d -o huli -g huli -m 700 /var/lib/huli
sudo install -d -m 755 /opt/huli
cd ~
unzip huli-estudo-v1.zip
sudo rsync -a --chown=root:root --exclude=.env --exclude=.venv --exclude=data huli-estudo-v1/ /opt/huli/
cd /opt/huli
sudo python3 -m venv .venv
sudo .venv/bin/python -m pip install -r requirements.txt
sudo .venv/bin/python preparar.py
sudo chown root:huli .env
sudo chmod 640 .env
sudoedit /opt/huli/.env
```

Ajuste `HULI_DB=/var/lib/huli/huli.sqlite3`. Mantenha `HULI_HOST=127.0.0.1` e `HULI_PORT=8000`. O serviço usa esses caminhos. Para mudar a pasta de dados, atualize também `ReadWritePaths` nas unidades. A configuração pode ser diferente da usada no notebook. O código é o mesmo.

**Trazer seus dados do notebook.** Se quiser o banco antigo deste projeto, no Windows rode `.\.venv\Scripts\python.exe backup.py .\exportacao`. Transfira a cópia gerada por meio privado para o servidor. Antes da primeira partida, instale essa cópia com dono `huli:huli`, permissão 600 e nome `/var/lib/huli/huli.sqlite3`. Use o comando abaixo após substituir o caminho de exemplo pelo nome que recebeu. Em um servidor que já tenha dados, siga a restauração da seção 8.

```bash
sudo install -o huli -g huli -m 600 /caminho/da/copia.sqlite3 /var/lib/huli/huli.sqlite3
```

### Ollama no servidor

Baixe o instalador oficial, examine o script e execute-o. Se quiser testar só regras, deixe `HULI_ENGINE=rules` e pule para a ativação do serviço HULI.

```bash
curl -fsSL https://ollama.com/install.sh -o /tmp/instalar-ollama.sh
less /tmp/instalar-ollama.sh
sh /tmp/instalar-ollama.sh
sudo install -d -o ollama -g ollama -m 750 /var/lib/ollama-modelos
sudo systemctl edit ollama.service
```

No editor do systemd, salve estas linhas na área indicada para o complemento. O caminho deve ficar no NVMe.

```ini
[Service]
Environment="OLLAMA_HOST=127.0.0.1:11434"
Environment="OLLAMA_NO_CLOUD=1"
Environment="OLLAMA_MODELS=/var/lib/ollama-modelos"
Environment="OLLAMA_NUM_PARALLEL=1"
Environment="OLLAMA_MAX_LOADED_MODELS=1"
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ollama
sudo systemctl restart ollama
ollama pull qwen3:8b
ollama list
```

### Ativar a HULI no boot

```bash
cd /opt/huli
sudo install -m 644 deploy/huli.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now huli.service
sudo systemctl status huli.service --no-pager
sudo journalctl -u huli.service -n 30 --no-pager
python3 terminal.py
```

Depois de editar o `.env` ou a personalidade, use `sudo systemctl restart huli`. O registro mostra método HTTP, rota sem parâmetros, resultado, ação e origem. A aplicação evita gravar nos logs o token, a chave e o conteúdo da conversa. Os dados do SQLite são legíveis para quem tem acesso ao arquivo. Proteja o sistema, o acesso administrativo e os volumes de backup. Um único token concede acesso integral ao perfil.

## 8. Discos, backup automático e recuperação

**Montagem.** Confira primeiro quais partições já têm sistema de arquivos e seus UUIDs.

```bash
lsblk -o NAME,SIZE,MODEL,FSTYPE,UUID,MOUNTPOINTS
sudo blkid
sudo mkdir -p /srv/huli-arquivos /srv/huli-backup
sudo cp -an /etc/fstab /etc/fstab.antes-huli
sudoedit /etc/fstab
```

Para duas partições ext4 já preparadas, adicione linhas como as abaixo substituindo os dois nomes de exemplo por UUIDs reais e distintos. Se o disco estiver vazio, prepare previamente o volume no instalador ou utilitário de discos, depois de confirmar dispositivo e cópias. Para outro sistema de arquivos, ajuste o tipo, as permissões e as opções de montagem correspondentes.

```fstab
UUID=UUID_DO_HD_1 /srv/huli-arquivos ext4 defaults,nofail,nodev,nosuid 0 2
UUID=UUID_DO_HD_2 /srv/huli-backup ext4 defaults,nofail,nodev,nosuid 0 2
```

```bash
sudo systemctl daemon-reload
sudo findmnt --verify
sudo mount -a
findmnt --mountpoint /srv/huli-arquivos
findmnt --mountpoint /srv/huli-backup
```

Confirme que as duas saídas mostram os HDs distintos. Só então crie as subpastas e ative o temporizador. Os comandos supõem discos dedicados à HULI.

```bash
sudo install -d -o huli -g huli -m 700 /srv/huli-arquivos/banco /srv/huli-arquivos/documentos
sudo install -d -o huli -g huli -m 700 /srv/huli-backup/banco /srv/huli-backup/documentos /srv/huli-backup/anteriores
cd /opt/huli
sudo install -m 644 deploy/huli-backup.service deploy/huli-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl start huli-backup.service
sudo journalctl -u huli-backup.service -n 20 --no-pager
sudo systemctl enable --now huli-backup.timer
systemctl list-timers huli-backup.timer
sudo ls -lt /srv/huli-backup/banco
df -h /srv/huli-arquivos /srv/huli-backup
```

O timer roda às 03h15 no relógio do sistema e recupera uma execução perdida ao voltar. Para usar o horário de São Paulo no sistema inteiro, confira `timedatectl` e, se apropriado, rode `sudo timedatectl set-timezone America/Sao_Paulo`. As unidades exigem os pontos de montagem. O script abre o banco em modo de leitura, usa a API de backup do SQLite, valida a integridade, publica com troca atômica e guarda as 14 cópias mais recentes em cada destino. O rsync copia arquivos de `documentos` do HD 1 ao HD 2, sem propagar exclusões. A pasta `anteriores` conserva a última versão substituída de cada caminho. Verifique espaço e registros regularmente. Dois discos de mesma capacidade exigem reservar folga para cópias e arquivos anteriores.

**Ensaio de restauração.** Escolha uma cópia específica e valide-a em modo de leitura antes de substituir qualquer arquivo. No exemplo abaixo informe o caminho completo quando solicitado.

```bash
read -r -p "Caminho completo da cópia: " copia_huli
sudo -u huli /opt/huli/.venv/bin/python - "$copia_huli" <<'PY'
import sqlite3, sys
from pathlib import Path
db = sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + "?mode=ro", uri=True)
print(db.execute("PRAGMA integrity_check").fetchone())
print("Memórias:", db.execute("SELECT count(*) FROM memory").fetchone()[0])
db.close()
PY
```

Para um exercício isolado, copie o arquivo validado para outra pasta acessível ao proprietário de testes e aponte uma instalação de estudo para ele via `HULI_DB`, com a nuvem desativada. Para recuperação real, depois de confirmar o resultado `ok`, desabilite a nuvem no `.env`, pare o serviço e guarde o banco atual com seus arquivos auxiliares. Execute este bloco na mesma sessão de Bash. A última linha inicia a HULI com a cópia selecionada.

```bash
set -e
sudo systemctl stop huli-backup.timer huli-backup.service huli.service
pasta_resgate=$(sudo mktemp -d /var/lib/huli/resgate.XXXXXXXX)
sudo find /var/lib/huli -maxdepth 1 -type f -name 'huli.sqlite3*' -exec mv -t "$pasta_resgate" -- {} +
sudo install -o huli -g huli -m 600 "$copia_huli" /var/lib/huli/huli.sqlite3
sudo systemctl start huli.service huli-backup.timer
set +e
```

Confira a aba Memória, uma nota e um lembrete. Mantenha o resgate anterior até terminar a conferência. Se o objetivo for recuperar apenas documentos, copie os arquivos escolhidos de `/srv/huli-backup/documentos` ou `anteriores` para uma pasta de conferência, sem trocar o SQLite.

Referências — [SQLite em Python](https://docs.python.org/3/library/sqlite3.html#sqlite3.Connection.backup), [temporizadores systemd](https://www.freedesktop.org/software/systemd/man/latest/systemd.timer.html).

## 9. Celular e notebook em casa e na rua

Recomendação para a v1 — **Tailscale Serve com HTTPS privado**. O servidor escuta em 127.0.0.1. A rede privada termina o HTTPS e encaminha a solicitação para a porta local. Não abra portas 8000 ou 11434 no roteador. Mantenha o Ollama restrito ao computador que roda a HULI.

1. Instale o [Tailscale no Ubuntu](https://tailscale.com/docs/install/linux) e abra a URL de autenticação exibida por `tailscale up`. No celular e no notebook, instale o aplicativo e entre na mesma rede privada.
2. No painel do Tailscale, habilite DNS da rede e certificados HTTPS se solicitado. Restrinja o acesso à máquina e à porta HTTPS aos seus dispositivos ou à sua identidade.
3. No servidor, execute os comandos abaixo. Use **Serve**. O recurso Funnel disponibiliza serviços publicamente e fica fora desta configuração.

```bash
sudo tailscale up
sudo tailscale serve --bg http://127.0.0.1:8000
tailscale serve status
```

4. Copie a URL HTTPS que o comando imprimir. Abra-a no celular, cole o token da HULI e autorize o microfone. Salve um atalho na tela inicial. Desligue o Wi-Fi e teste com dados móveis e a VPN ativa.
5. No notebook remoto, basta ter Python e o arquivo `terminal.py`. Use `py -3.12 terminal.py --url https://nome-do-servidor.nome-da-rede.ts.net`, trocando pelo endereço real. O token é solicitado sem eco. Nunca copie a chave de API para o cliente.

O mesmo procedimento de Serve pode apontar para o notebook durante os testes, com o Tailscale instalado nele. Em WireGuard autogerenciado, configure os pares, restrinja o firewall à interface privada e publique a aplicação por proxy HTTPS com certificado confiável. O microfone em navegadores costuma exigir contexto seguro. Consulte a [referência do Serve](https://tailscale.com/docs/reference/tailscale-cli/serve).

## 10. Criar uma ferramenta nova e rodar os testes

Experimente uma ferramenta de conversão de minutos. Ela funciona offline e tem um comando específico.

1. Crie `huli/skills/duration.py` com o código abaixo.

```python
import re

NAME = "duração"
DESCRIPTION = "Converter minutos em horas"
EXAMPLE = "converter 135 minutos"


def run(text, memory, now):
    match = re.fullmatch(r"converter (\d{1,6}) minutos?", text, re.I)
    if match:
        hours, minutes = divmod(int(match[1]), 60)
        return f"{hours} h e {minutes} min"
```

2. Em `huli/skills/router.py`, adicione `from . import duration` junto aos imports e inclua `duration` na tupla `SKILLS`. A primeira função que devolve texto atende ao pedido. Quando não houver correspondência, o retorno implícito é `None`.
3. Acrescente este teste ao final de `tests/test_skills.py`.

```python
def test_duration(memory):
    assert dispatch("converter 135 minutos", memory, NOW) == ("duração", "2 h e 15 min")
```

4. Na raiz do projeto, execute no Windows:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

No Ubuntu, em uma cópia de desenvolvimento, use `.venv/bin/python -m pip install -r requirements-dev.txt` e `.venv/bin/python -m pytest -q`. Reinicie o servidor e digite **converter 135 minutos**. O comando deve aparecer em **ajuda**. O teste de FFmpeg é pulado se o executável estiver ausente. Os testes usam bancos temporários e substitutos dos serviços pagos.

## 11. Mapa de evolução

| Fase | O que estudar e construir | Evidência de conclusão |
| --- | --- | --- |
| 1. Conversa local | Meça tempo até a primeira resposta, RAM, qualidade em português e erro de transcrição. Compare 4B, 8B e 14B com as mesmas perguntas. | Escolha documentada com tempos do seu hardware e revisão de dez respostas. |
| 2. Voz personalizada | Estude áudio PCM, síntese local, licenças e autorização de cada participante. Implemente perfis separados com escolha explícita e exclusão das amostras. | Trocar o adaptador altera o WAV e mantém o contrato dos clientes. |
| 3. Visão | Estude captura pontual, resolução, descarte de imagens e modelos multimodais locais. Comece por objetos sobre uma mesa. | Uma foto autorizada é descrita e descartada após o pedido. |
| 4. Casa conectada | Estude MQTT ou Home Assistant, lista de dispositivos, autorização por ação, confirmação e repetição segura. Comece por um sensor e uma lâmpada. | A ação muda um único dispositivo autorizado e deixa registro sem segredos. |
| 5. Modelo e memória | Estude busca textual FTS5, avaliação de relevância, resumo local e quantização. Compare precisão e memória antes de adicionar vetores. | Perguntas antigas encontram os fatos corretos em um conjunto de testes conhecido. |
| 6. Aplicativo próprio | Estude PWA, armazenamento seguro do token, notificações, gravação e acessibilidade em Android e iOS. Acrescente perfis e isolamento antes de compartilhar o servidor. | O celular recebe um aviso com tela bloqueada e o usuário pode revogar o aparelho. |
