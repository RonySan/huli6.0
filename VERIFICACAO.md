# Autoverificação da HULI 6.4.1

02/01/2027 · Base [6.4.0 no GitHub](https://github.com/RonySan/huli6.0/commit/3faa8ac34908f7cd583dc66c783f17b35abedc3d). O [README](README.md) contém a árvore completa, os comandos de teste e a instalação. O [roteiro](ROTEIRO.md) mostra onde acompanhar cada etapa do atendimento.

## 1. Implementado e testado neste ambiente

Linux, Python 3.12.16, bancos isolados com dados fictícios. A suíte passou de **216 para 289 testes**. Todos passaram com `python -m pytest -q -W error`. Os 73 casos adicionais estão em `tests/test_641.py` e `tests/test_641_http.py`. Os testes anteriores de escrita por HTTP passaram a verificar também a prévia e a decisão. A análise com Ruff (E4, E7, E9 e F) e a verificação de sintaxe do JavaScript passaram.

| Correção | Evidência |
| --- | --- |
| 1. Confirmar só o estado conferido | No Chrome de teste, criei a tarefa, alterei o prazo, cancelei o lembrete, marquei a compra e reli as listas. Recusei uma inclusão e conferi a ausência. Na suíte, 11 falhas induzidas por gatilhos SQLite ignoraram ou modificaram gravações em tarefas, lembretes, compras, notas, agenda, caixa e memória. A HULI devolveu erro de verificação e a tabela voltou ao estado original. Também testei prévia vencida por mudança do alvo, decisão repetida, substituição de arquivo sem efeito, processo do Windows simulado e recibos inventados pelo modelo em vários blocos. |
| 2. Português local | O lembrete 24 e a compra 26 foram criados em banco temporário. A suíte conferiu o tipo, a recusa, os pendentes e a repetição. Testei foco por assunto, sexta, sábado no próprio sábado, amanhã, DD/MM, virada de ano, 29/02, data inválida e ID ausente. As combinações de hora e data e as pesquisas de notas passaram com falha imediata do teste se houvesse acesso ao modelo ou à rede. |
| 3. Conversa | No Chrome com o Ollama local, vi blocos de texto e interrompi duas gerações. Na rodada final a tela liberou o envio em 0,31 s durante a espera e em 0,17 s durante a escrita. Uma pergunta de relógio funcionou logo depois e o histórico ficou sem as respostas interrompidas. Servidores HTTP de teste comprovaram o fechamento da conexão antes do primeiro bloco e no meio da geração. A suíte simulou indisponibilidade e verificou a orientação em português. |
| 4. Internet | O teste de leitura de respostas públicas capturadas para “Ollama” encontrou na lista da Wikipédia “Ollama”, “Open WebUI”, “Ollans”, “Inteligência artificial” e “Llama.cpp”. O filtro apresentou somente [Ollama](https://pt.wikipedia.org/wiki/Ollama). A suíte cobriu também Java/JavaScript, Lua/Luar, múltiplos títulos, fonte com endereço, ausência de resultado, instrução em trecho externo e bloqueio em Privado. A consulta direta da aplicação caiu na resposta sem resultado confiável porque a resolução de nomes externos falhou neste ambiente. |
| 5. Fatos | Conferi “Guarde que”, “Lembre que” e “Me lembre que”, o campo de tipo e o assunto. A busca funcionou por palavra da frase e pelo nome do assunto. Após fixar e apagar, conferi a ausência nas duas consultas, no histórico e na tabela. |
| 6. Sessão | Fiz login, recarreguei a aba e continuei a usar os comandos. Verifiquei a ausência do token permanente na URL, conteúdo da página, armazenamento do navegador, histórico de navegação e logs. Vi o cabeçalho Bearer apenas no login. Depois de sair, o F5 manteve a tela de entrada. A suíte recusou cookie isolado, acesso de outra origem, sessão revogada e sessão expirada. Testei o atributo Secure em HTTPS e no cenário com término TLS em proxy local. |

### Medição de conversa com contexto

Chrome sem interface gráfica e Ollama local com `qwen3:8b` em CPU. Em cada versão, iniciei uma instância nova e preparei o mesmo assunto “Passeio” com 12 trocas fictícias repetidas. O cronômetro começou no envio e marcou a primeira parte de texto visível e o fim do turno. Cada par de tempos é uma observação, sem média estatística.

| Pedido | 6.4.0 até texto / total | 6.4.1 até texto / total |
| --- | --- | --- |
| Que lanche simples vale levar nesse passeio? Responda em uma frase. | 41,43 s / 47,10 s | 32,26 s / 38,40 s |
| E se chover? Me dê um plano alternativo em duas frases. | 17,16 s / 25,71 s | 7,69 s / 17,59 s |

O processamento da primeira entrada consumiu 22,58 s para 394 tokens na base e 13,52 s para 278 tokens na nova versão. Esse trabalho ocorre antes da chegada do primeiro bloco. A carga inicial do modelo também influencia a espera. A janela curta limita a 1.500 caracteres o histórico mais as referências, priorizando o assunto selecionado. As conversas completas continuam no banco. Os limites de inatividade e duração estão na seção 2 do README.

### Instalação e compatibilidade

Executei o atualizador Python dos arquivos extraídos sobre uma cópia descartável da 6.4.0 com banco preenchido, perfil e token fictícios. O ensaio em Linux simulou o caminho do executável do Windows. A suíte passou na cópia nova, e a configuração e a personalidade foram preservadas byte a byte. Conferi o backup anterior, a restauração de uma cópia SQLite e a consulta de dados antigos, inclusive o valor correto de uma despesa cujo histórico continha uma resposta incorreta.

A página foi exercitada nas larguras de 1.280, 390 e 360 pixels. O botão temporário de cancelamento usa a área de voz existente. Os testes de monitoramento continuam cobrindo o caso de conteúdo inconclusivo. O resumo inicial das 07:00, a internet e o monitor padrão permanecem ativos em configuração nova.

## 2. Validação no PC de destino

| Correção | Conferência do Muse |
| --- | --- |
| 1 | Use IDs de ensaio na instalação real. Releia a lista depois da decisão, teste um ID inexistente e confira a janela do programa no Windows. |
| 2 | Dite e digite os exemplos do README com o fuso do computador. Confira o vencimento no calendário e o isolamento da busca nas notas. |
| 3 | Cronometre a conversa com o histórico e o modelo do notebook. Cancele antes e depois do primeiro texto. Teste o Ollama fechado, a voz e a retomada. |
| 4 | Repita a consulta pela rede doméstica e confira os títulos e endereços que os provedores oferecerem nesse momento. Repita em Privado. |
| 5 | Selecione um assunto com o seu histórico, guarde um fato fictício, consulte, fixe, apague e consulte outra vez. |
| 6 | No seu perfil do Chrome, use F5 após o login e depois de sair. Teste também o HTTPS da rede privada se estiver configurado. |

## 3. Limites desta entrega

- As seis correções têm implementação e testes. A instalação física via BAT, o desempenho no notebook e a resposta ao vivo dos buscadores pela conexão doméstica dependem da etapa 2.
- As frases operacionais reconhecidas passam pelas ferramentas. Para linguagem livre há detecção de ordens e de confirmações indevidas em português. Expressões inéditas podem escapar desses padrões. A confirmação de uma operação deve vir da ferramenta.
- As rotas de conversa e áudio usam `Assistant.request`. O método Python interno `ask` e as operações de banco são executores de confiança para a aplicação e testes. Clientes externos devem usar a API. O painel envia decisões explícitas de edição, remoção e fixação para as rotas autenticadas de memória. O histórico automático do modo Local e as rotinas já autorizadas continuam funcionando.
- A atualização não limpa os três itens de teste do banco pessoal. Confira os IDs e os conteúdos na prévia antes de decidir. A rota de saúde do MEDYNX ficou fora do escopo. O monitor mantém o estado inconclusivo quando faltam evidências.

## Resumo por arquivo

| Arquivo | Mudança |
| --- | --- |
| [`README.md`](README.md) | Árvore dos 100 arquivos, instalação, seis roteiros manuais, API e limites. |
| [`ROTEIRO.md`](ROTEIRO.md) | Caminho da prévia à transação e exercícios de falha e cancelamento. |
| [`VERIFICACAO.md`](VERIFICACAO.md) | Resultados desta versão, medições, dependências do PC e este mapa. |
| [`.env.example`](.env.example) | Identificação da versão no exemplo de configuração. |
| [`ATUALIZAR_HULI.bat`](ATUALIZAR_HULI.bat) | Versão exibida pelo atualizador. |
| [`INICIAR_HULI.bat`](INICIAR_HULI.bat) | Versão exibida ao iniciar no Windows. |
| [`atualizar_windows.py`](atualizar_windows.py) | Identificação da cópia instalada na conclusão. |
| [`iniciar_huli.py`](iniciar_huli.py) | Versão informada na inicialização. |
| [`personalidade.json`](personalidade.json) | Tratamento genérico para a primeira instalação. |
| [`huli/__init__.py`](huli/__init__.py) | Identificação do pacote. |
| [`huli/config.py`](huli/config.py) | Nome de usuário padrão genérico quando faltar configuração. |
| [`huli/api.py`](huli/api.py) | Versão, sessão, entrada revisada de texto e áudio, avisos de espera e cancelamento por ID. |
| [`huli/sessions.py`](huli/sessions.py) | Sessão temporária em duas partes, expiração, limite de sessões e revogação. |
| [`huli/assistant.py`](huli/assistant.py) | Revisão e revalidação dos pedidos, prioridades locais, recibos das ferramentas e histórico após geração completa. |
| [`huli/changes.py`](huli/changes.py) | Controle de prévia por requisição, comparação de registros e verificação de remoção. |
| [`huli/intent.py`](huli/intent.py) | Identificação de ordens incertas, exemplos de comandos e filtro de recibos gerados. |
| [`huli/memory.py`](huli/memory.py) | Transações verificadas em itens, fatos, perfil, edição, fixação e exclusão. |
| [`huli/dialogue.py`](huli/dialogue.py) | Consulta de fatos por texto e assunto, fixação por ID e prazo com tarefa em foco. |
| [`huli/continuity.py`](huli/continuity.py) | Preservação do assunto e conferência de preferências, inclusive após responder “sim”. |
| [`huli/relationships.py`](huli/relationships.py) | Assunto ativo nos fatos relativos ao perfil. |
| [`huli/hands.py`](huli/hands.py) | Gravação por substituição, releitura, verificação de pasta e lixeira e proteção contra prévias desatualizadas. |
| [`huli/desktop.py`](huli/desktop.py) | Conferência do processo iniciado e do destino das movimentações. |
| [`huli/alerts.py`](huli/alerts.py) | Conferência da autorização de alertas e prévia para desligamento. |
| [`huli/routines.py`](huli/routines.py) | Releitura de compromisso, avisos, horário do resumo e mudanças manuais de monitor. |
| [`huli/connections.py`](huli/connections.py) | Definição curta, filtros de privacidade, falha da pesquisa e revisão da limpeza da caixa local. |
| [`huli/internet.py`](huli/internet.py) | Termos inteiros no título, validação dos links, opções e retorno sem correspondência. |
| [`huli/brain/context.py`](huli/brain/context.py) | Janela curta para histórico e referências do assunto. |
| [`huli/brain/engines.py`](huli/brain/engines.py) | Tamanho de contexto variável, seleção de ferramentas e encerramento na proposta de escrita. |
| [`huli/brain/router.py`](huli/brain/router.py) | Indicação dos recursos que continuam disponíveis e remoção da etapa que devolvia o recibo ao modelo. |
| [`huli/brain/transport.py`](huli/brain/transport.py) | Interrupção da conexão local por geração, inclusive durante a espera dos cabeçalhos. |
| [`huli/skills/clock.py`](huli/skills/clock.py) | Perguntas de hora e data juntas, nas duas ordens. |
| [`huli/skills/finances.py`](huli/skills/finances.py) | Prévia e releitura de lançamento, orçamento e estorno. |
| [`huli/skills/memories.py`](huli/skills/memories.py) | Comandos de fato, assunto e mensagem com o conteúdo registrado. |
| [`huli/skills/notes.py`](huli/skills/notes.py) | Resultado de criação e exclusão com identificação da nota. |
| [`huli/skills/organization.py`](huli/skills/organization.py) | Datas relativas, busca restrita a notas e conferência de lote, prazo, prioridade, edição e conversão. |
| [`huli/skills/reminders.py`](huli/skills/reminders.py) | Cancelamento por número e confirmação da saída dos pendentes. |
| [`huli/skills/router.py`](huli/skills/router.py) | Envio do assunto ativo à ferramenta de memória. |
| [`huli/skills/schedule.py`](huli/skills/schedule.py) | Prévia do horário e conferência de adiamento e recorrência. |
| [`huli/skills/shopping.py`](huli/skills/shopping.py) | Inclusão verificada e baixa por ID ou nome. |
| [`huli/skills/tasks.py`](huli/skills/tasks.py) | Conteúdo na criação e identificação da tarefa concluída. |
| [`huli/web/app.js`](huli/web/app.js) | Login temporário, retomada, saída, progresso, interrupção e decisões do painel. |
| [`huli/web/index.html`](huli/web/index.html) | Botão temporário Cancelar resposta e campo de acesso sem preenchimento automático solicitado. |
| [`huli/web/style.css`](huli/web/style.css) | Ajuste do botão de cancelamento na área de voz. |
| [`tests/test_641.py`](tests/test_641.py) | Novos cenários de comandos, falha induzida, recibo, arquivo, programa, memória e busca. |
| [`tests/test_641_http.py`](tests/test_641_http.py) | Novos cenários de sessão, áudio, contexto, indisponibilidade e interrupção HTTP. |
| [`tests/test_633.py`](tests/test_633.py) | Amostra positiva da Wikipédia com o termo consultado no título. |
| [`tests/test_64.py`](tests/test_64.py) | Aprovação do dado de perfil no fluxo progressivo. |
| [`tests/test_api.py`](tests/test_api.py) | Decisão explícita e ausência de escrita antes da aprovação, inclusive com falha da síntese. |
| [`tests/test_brain.py`](tests/test_brain.py) | Teste de privacidade usando o nome da configuração. |
| [`tests/test_hands.py`](tests/test_hands.py) | O teste falha se o recibo de escrita voltar ao modelo para ser reescrito. |
| [`tests/test_local_records.py`](tests/test_local_records.py) | Conferência da prévia de despesa e estorno pela API. |
| [`tests/test_mixed_chat.py`](tests/test_mixed_chat.py) | Aprovação antes da atualização de perfil em conversa por HTTP. |

## Histórico de verificações

Os relatórios abaixo registram os ensaios das versões anteriores. Para o fluxo vigente, siga as seções da 6.4.1 acima.

## Testes da HULI 6.4.0

Os 216 testes passaram com avisos tratados como erros. A suíte inclui 19 casos em `tests/test_64.py`. Todos os dados usados nos ensaios são fictícios.

| Recurso e arquivos | Resultado observado |
| --- | --- |
| Memória por data e preferências em `huli/continuity.py` e `huli/memory.py` | A consulta respeitou o assunto e a meia-noite local. Testamos recusa, confirmação, expiração e repetição de uma preferência. |
| Família em `huli/relationships.py`, `huli/dialogue.py` e `huli/assistant.py` | A pergunta de continuação recuperou o compromisso da pessoa em foco. Com dois nomes possíveis, a HULI pediu esclarecimento antes de guardar o gosto de alguém. |
| Projetos e conversa em `huli/skills/projects.py` e `huli/brain/context.py` | O acompanhamento recuperou atualizações e tarefas em aberto. As repetições consecutivas foram compactadas na entrada do modelo e preservadas na interface. |
| Agenda e autonomia em `huli/planning.py`, `huli/routines.py` e `huli/connections.py` | A suíte cobriu duração, conflitos locais, compromissos consecutivos, virada da meia-noite, prioridades e deduplicação de avisos de atraso. |
| Navegador e terminal | O terminal acessou a API. No Chrome Headless testamos a conversa e o planejamento em larguras de 1280, 390 e 360 px. |
| Ollama em CPU | Com o modelo Qwen3 4B Instruct e 12 trocas anteriores repetidas, a sugestão de lanche começou em 19,84 s e terminou em 24,30 s. A pergunta seguinte sobre chuva manteve o contexto do lanche, começou em 1,47 s e terminou em 10,56 s. São duas medições nesta máquina. |
| Voz em `huli/web/voice.js`, `huli/web/continuous.js`, `huli/api.py` e `huli/speech.py` | Um microfone virtual no Chrome recebeu áudio sintético em português. A voz Helena parou com “Huli, silêncio” e a pergunta seguinte funcionou sem repetir o nome. Também testamos o botão, Esc e um trecho captado durante a leitura, que foi descartado. Em um ensaio sob carga a escuta perdeu uma chamada antecipada. Espere o aviso na tela. O teste físico depende do aparelho. |
| Atualização em `atualizar_windows.py` | Simulação Linux com estrutura de pastas Windows e instalações 6.3.1 e 6.3.3. Conferimos token, perfil, banco, backup, restauração e o valor real de uma despesa diante de uma resposta antiga incorreta. A execução dos arquivos BAT ainda precisa de validação em Windows. |

## Testes da HULI 6.3.3

A suíte passou com 197 testes e avisos tratados como erros. Os 17 casos de `tests/test_633.py` cobrem os novos comportamentos. Os testes usaram dados descartáveis.

| Cenário | Resultado observado |
| --- | --- |
| Navegador e terminal | Chrome Headless em 1280, 390 e 360 px e cliente de terminal acessaram o servidor de testes. A consulta pelo valor de uma despesa de R$ 1,00 leu o lançamento real. |
| Conversa com Ollama em CPU | Com 12 trocas anteriores no mesmo assunto, a primeira pergunta começou a aparecer em 50,83 s com Qwen3 8B e em 20,41 s com Qwen3 4B Instruct no modo leve. As duas respostas terminaram em 54,70 s e 22,26 s, respectivamente. São amostras isoladas no ambiente de teste. O tempo varia com o hardware, o contexto e o reaproveitamento do modelo. |
| Texto progressivo | No navegador, as duas perguntas consecutivas em cada modelo mostraram texto antes da mensagem final. A suíte simulou perda de conexão e conferiu que o histórico só recebe trocas completas. |
| Voz | O microfone virtual do Chrome recebeu áudio sintético em português. A escuta ignorou um pedido sem chamada, reconheceu “Huli, que horas são?” e “Huli, minhas tarefas”, reproduziu as duas respostas com a voz Helena e voltou a ouvir. Também reconheceu “Huli, calcule quinze por cento de duzentos” com resultado 30. Teste físico pendente no notebook. |
| Prazos e arquivos | Cobertura de virada do ano, 23:59 como horário padrão, hora inválida, busca restrita à pasta e prévia completa antes de gravar. |
| Internet e preço | O processamento de respostas reais salvas do DuckDuckGo e da Wikipédia foi conferido separadamente da rede. A suíte simulou indisponibilidade, páginas com parcelas e preços conflitantes. O acesso direto a esses sites depende da rede e da resposta de cada serviço. |
| MEDYNX | Foram simulados desafios do navegador, interrupções e respostas de saúde em JSON. O endereço inicial ainda requer validação externa. A HULI precisa de uma rota fornecida pelo próprio sistema para confirmar a saúde da aplicação. |
| Atualização | O script Python foi executado em diretórios temporários em Linux com a estrutura de pastas do Windows. Sobre cópias de 6.3.1 e 6.3.2, verificamos token, perfil, backup do banco, restauração, histórico e consulta de uma despesa mesmo com uma resposta antiga incorreta no histórico. A execução dos arquivos BAT no Windows depende do computador de destino. |

## Testes da HULI 6.3.2

A suíte passou em Linux com Python 3.12 e avisos tratados como erros. Foram 180 testes, incluindo 19 casos de regressão em `tests/test_local_records.py`.

| Cenário | Resultado |
| --- | --- |
| Valor sugerido incorretamente no histórico | A pergunta sobre a despesa recuperou R$ 1,00 do caixa mesmo com R$ 150,00 no histórico e outros lançamentos ativos. O teste falha se a consulta for enviada ao modelo. |
| Caixa e estorno | Consultas por ID, descrição, dia e mês, repetição de descrição, mudança de ano, pergunta sem gravação e dois estornos simultâneos do mesmo lançamento. |
| Lembrança do teste | A busca local voltou ao fato mesmo com dez respostas posteriores que citavam a mesma palavra. A busca de conversa respeitou o assunto ativo. |
| Ollama ocupado e indisponível | Ensaio em CPU com Qwen3 8B em paralelo com consultas locais e repetição das consultas em uma porta sem serviço. O tempo de geração de uma resposta aberta varia conforme a carga e o equipamento. |
| Escuta contínua | No Chrome Headless em Linux, o microfone virtual reproduziu fala sintética em português. A HULI ignorou “minhas tarefas” em espera, respondeu a “Huli, que horas são?” e “Huli, minhas tarefas”, reproduziu os dois áudios com Helena e voltou a ouvir. Usamos o modelo base local do faster-whisper. A captação física e a voz do usuário precisam ser verificadas no aparelho. |

## Testes da HULI 6.3.1

Os 161 testes passaram em Linux com Python 3.12 e avisos tratados como erros. Os 20 casos de `tests/test_mixed_chat.py` verificam o registro de nomes durante uma conversa, gravação antes de uma falha, repetição, correção, leitura em outra instância, isolamento dos modos e respostas em blocos. Também cobrem falhas de conexão, tempo excedido, resposta interrompida, modelo ausente e erro HTTP.

Durante o desenvolvimento, usamos o Qwen3 8B na CPU para planejar uma festa, guardar dois nomes e pedir uma sugestão de prato. Após reiniciar a assistente, consultamos os nomes e pedimos a receita do prato sugerido. A geração da receita levou cerca de 121 segundos com o tempo de espera por dados configurado em 90 segundos. A duração depende do equipamento. A verificação avalia a continuidade da conversa e o transporte da resposta.

## Testes da HULI 6.3

A suíte passou em Linux com Python 3.12 e avisos tratados como erros. Foram 139 testes, incluindo 47 casos adicionais sobre a 6.2. A suíte pode pular casos dependentes de FFmpeg ou da criação de links simbólicos no Windows.

| Recurso | Como foi verificado |
| --- | --- |
| 20 ações novas | Os exemplos da API foram exercitados por `tests/test_actions.py`. A suíte verifica efeitos no banco, transição de mês, duplicatas, adiamento e recorrência após reinício. |
| Memória e contexto | `tests/test_dialogue.py` cobre um fato antigo seguido por três mil registros, edição, exclusão, fixação, busca alternativa, recuperação por assunto, perfil compartilhado e privacidade. |
| Conversa livre | Ensaio com Qwen3 8B local em CPU. O modelo retomou o local onde um cachorro dormia depois de 16 trocas intermediárias, reconheceu a mudança de cidade e tratou a pergunta em outro assunto sem recuperar o nome do cachorro. Em um rascunho sobre embalagem danificada o modelo presumiu que o conteúdo estava intacto. Adicionamos uma verificação de algumas afirmações e um teste de regressão para pedir confirmação. A qualidade de cada resposta varia. |
| Painel e terminal | Chrome Headless em 360, 390 e 1.280 pixels. Abertura de conversa iniciada pelo terminal, catálogo com 20 exemplos, conversão de nota em tarefa, prioridade, pesquisa, fixação e troca de modo. |
| Atualização | Simulação do caminho Windows em Linux, com dados gerados pela 6.2 e pacote 6.3 extraído. O ensaio verifica configuração, perfil, token, arquivo de backup, dados antigos e integridade da cópia. |

### Recursos trazidos da 6.2

Os ensaios físicos ou simulados de voz e serviços da versão anterior estão descritos abaixo. A suíte automatizada foi executada novamente na 6.3.

| Recurso | Como foi verificado |
| --- | --- |
| Escuta e continuidade | Chromium recebeu áudio sintético como microfone. O painel ignorou a frase anterior ao chamado, respondeu “Huli, que horas são?”, aceitou a continuação e desligou. Transcrição real com CPU e modelo multilíngue local. A qualidade com o microfone físico depende do ruído e da pronúncia. |
| Memória | Seleção por projeto, tarefa e compromisso, correção, exclusão e reabertura da base. |
| Alertas | API da Meta simulada, sem envio real. Recusa, revogação, mudança de destinatário, agrupamento e ausência de repetição após falha. |
| Monitoramento | Cenários simulados de sucesso, falha e texto ausente. Formulário, pausa e recusa de ação no navegador. O OSSisten depende do endereço de destino. |
| Windows | Catálogo e abertura de programas simulados. Movimentação, colisão e reversão de arquivos executadas em pastas temporárias. Dependências resolvidas em simulação de instalação para Windows x64 e Python 3.12. |
| Ubuntu | Verificação sintática dos scripts de instalação. Servidor físico, montagem dos discos, autenticação da VPN e acesso pelo celular dependem do equipamento. |
| Voz personalizada | Cadastro condicionado a consentimento. Testes com perfil simulado, recusa de amostra alterada e perfil desconhecido. As vozes reais exigem gravações e o modelo autorizado. |

## Arquitetura e entrega

| Requisito | Onde conferir | Resultado e alcance |
| --- | --- | --- |
| Projeto novo, em Python e com finalidade educacional | `README.md`, `ROTEIRO.md`, `huli/` | Implementação independente. O pacote contém código e documentação, sem modelos, dados de treino, credenciais reais ou histórico anterior. |
| Servidor único e mudança por configuração | `servidor.py`, `huli/config.py`, `.env.example`, `deploy/huli.service` | O mesmo programa atende o notebook e o servidor. Endereço, banco, motores e voz são configuráveis. |
| 1. Endpoints de texto, áudio, resposta falada, saúde e memória | `huli/api.py`, `huli/voice.py`, `tests/test_api.py` | Contratos HTTP, validação e falha de áudio testados. Áudio binário no servidor exige instalar os componentes da seção 5 do README. |
| 2. Web responsiva no próprio servidor | `huli/web/index.html`, `style.css`, `app.js`, `voice.js` e montagem em `huli/api.py` | Login, conversa, tela de memória e consumo exercitados no Chromium em larguras de 390 e 1.280 px. Teste de edição e exclusão também em 375 px. |
| 3. Terminal | `terminal.py` | Conexão a um processo real do servidor pela interface de loopback. Uma memória criada pelo terminal ficou disponível no navegador. |
| 4. Interface única | `huli/brain/engines.py`, `huli/brain/router.py` | Contrato `Engine.answer` aplicado aos três motores. |
| 4a. Ollama | `Ollama` em `engines.py`, `transport.py` e `config.py` | Modelo configurável, conexão local, verificação de modelo remoto, limites e mensagens em português. HTTP testado com servidor substituto. A qualidade e a velocidade do modelo real dependem da instalação. |
| 4b. Regras offline | `Rules` em `engines.py`, `huli/skills/router.py` | Comandos, saudação e ajuda exercitados sem modelo. Desligamento e modelo ausente simulados. |
| 4c. OpenAI opcional | `OpenAI` em `engines.py`, `.env.example`, `README.md` §4 | Integração via Responses API com credencial de ambiente. A configuração inicial bloqueia gastos. O teste substitui a resposta do provedor. |
| 4d. Roteamento privado e aviso de créditos | `huli/assistant.py`, `huli/brain/router.py`, `huli/web/app.js`, `terminal.py` | Conversas comuns usam o motor local. Modo Privado bloqueia os conectores externos do pedido. Consultas explícitas e rotinas têm acesso aos provedores configurados. Só Trabalho pode propor uma tarefa de texto revisada e confirmada como pública. A heurística de dados pessoais não é um classificador infalível. |
| 4d. Limite e registro mensais | `huli/brain/budget.py`, tabela `usage` em `memory.py`, `/api/usage` | Testados reserva concorrente, confirmação única, saldo insuficiente, mês seguinte, uso medido e falha após tentativa. O valor em dólares é uma estimativa local dependente das tarifas. |
| Recomendação para Ryzen 5, 32 GB e RX 550 | `README.md` §2 e §7 | Qwen3 8B para iniciar, 14B para trabalho local mais exigente e 4B para menor espera. Orientação de CPU, RAM, português, armazenamento e comparação de capacidade com a nuvem. |
| 5 e 5a. Voz gratuita e modular | `huli/voice.py`, `huli/web/voice.js`, `huli/api.py` | Reconhecimento e síntese locais do navegador quando disponíveis. Alternativa central com FFmpeg, whisper.cpp e eSpeak NG. Reconhecimento, síntese e eventos do navegador exercitados com substitutos. A conversão do FFmpeg foi executada de fato. |
| 5b. Substituição futura de voz | Contrato `Voice`, fábrica `create_app`, `README.md` §5 | O ponto de injeção aceita outro adaptador com o mesmo contrato. Piper e o processo opcional XTTS seguem o mesmo contrato. A personalização com amostra real exige autorização do locutor. |
| 6. Memória compartilhada | `huli/memory.py`, `huli/skills/memories.py`, `tests/test_memory.py` | Fatos, preferências, histórico, busca de contexto, paginação, edição, exclusão e reabertura do banco testados. Um proprietário por instalação. |
| 7. Ferramentas independentes | `huli/skills/clock.py`, `reminders.py`, `tasks.py`, `notes.py`, `calculator.py` e `router.py` | Nome, descrição, exemplo e função em cada ferramenta. Lembretes são persistentes, com alerta por consulta dos clientes. Avisos com o aparelho suspenso exigirão push. |
| 8. Token, logs e acesso remoto | `preparar.py`, `huli/api.py`, `servidor.py`, `README.md` §7–9 | Token aleatório, rotas privadas autenticadas, registro da ação e acesso indicado por VPN e HTTPS. Teste de recusa sem token e inspeção do log de um comando. |
| 9. Personalidade | `personalidade.json`, `huli/config.py`, `huli/brain/engines.py` | Nome, tom e vocativo editáveis. O perfil orienta a conversa local. |
| 10. Testes automatizados | `tests/` e `requirements-dev.txt` | Suíte pytest na máquina de validação, incluindo integração HTTP, ferramentas, memória, voz e backup. |
| 11. Manual e evolução | `README.md` §1–11, `backup.py`, `deploy/` | Instruções para PowerShell, Ubuntu Server, Ollama, dois HDs, restauração, systemd, celular, acesso remoto, chave opcional, ferramenta de exemplo e seis fases de evolução. |
| Árvore, estudo e autoverificação | Início de `README.md`, `ROTEIRO.md` e este arquivo | Árvore antes dos exemplos, leitura módulo por módulo e exercícios de evolução. |
| Dependências e organização | `requirements.txt`, `requirements-dev.txt`, módulos em `huli/` | Versões das dependências Python fixadas. Programas opcionais de voz e modelos são instalados separadamente. |

## Validação da versão 6.1

Foram aprovados **77 testes** com Python 3.12 em Linux, com avisos tratados como erros. A contagem pode variar em sistemas sem FFmpeg ou suporte a links simbólicos.

| Área | Implementação e evidência |
| --- | --- |
| Histórico | `huli/memory.py` e `tests/test_upgrade.py`. Migração de uma base antiga, limites dos turnos, alteração e exclusão de conversas multilinha. |
| Instalação | `atualizar_windows.py` testado em pastas temporárias no Linux com a estrutura do ambiente virtual simulada. Cópia de segurança, token, SQLite, arquivo JS e ativação do Piper conferidos. O arquivo BAT requer Windows. |
| Mãos | `huli/hands.py`. Criação real mediante aprovação, leitura e pytest em projeto temporário. Recusa pelo painel e uso único do pedido. |
| Internet | `huli/internet.py`. Busca, clima e MEDYNX também exercitados com respostas reais pelo transporte HTTPS do ambiente de teste, pois a resolução DNS direta estava indisponível. A página pública do MEDYNX respondeu HTTP 200 com verificação JavaScript. Estado interno do aplicativo inconclusivo. |
| Rotinas | `huli/routines.py` e `tests/test_connections.py`. Simulação de relógio, reinício, véspera, recuperação do monitor e dispensa dos avisos. |
| Modelo e voz | Ollama com `qwen3:8b` em CPU respondeu a uma pergunta e resumiu um texto de teste. O Piper gerou WAV real a 22.050 Hz. Contrato de consentimento do XTTS testado com simulador. |
| Contas | `conectar_google.py`, `huli/accounts.py` e `huli/whatsapp.py`. Provedores simulados para autorização, resumo, rascunho, envio, evento e webhook. Conexões reais dependem das credenciais do proprietário. |
| Ubuntu | `deploy/instalar-ubuntu.sh` passou em `bash -n`. O systemd validou uma cópia da unidade com os caminhos do ambiente de teste. O hardware, os discos e a VPN de destino ainda exigem implantação. |

## Cenários da suíte e das verificações anteriores

- Instalação em ambiente virtual limpo, preparação repetida sem trocar o token, início do servidor Uvicorn, CLI e navegador usando o mesmo banco.
- Execução de `python -m pytest -q` e verificação estática com Ruff. O caso de concorrência dispara cinco tentativas quando cabe apenas uma reserva.
- Simulação dos eventos locais de ditado e leitura do navegador com um servidor HTTP de teste em vez do Ollama. A frase chegou ao motor e a resposta retornou ao mecanismo de leitura simulado.
- Conversão real de amostras sintéticas WAV, WebM, Ogg e MP4 pelo FFmpeg. Recuperação de uma nota a partir de uma cópia criada com o banco original aberto.
- Fluxo da OpenAI com respostas simuladas, sem envio a uma conta e sem consumo de créditos reais.

## Validação que depende do ambiente final

| No seu equipamento | Como conferir |
| --- | --- |
| Windows, entrada e saída de voz reais | Abra o painel, diga “Que horas são?” e ouça a resposta. Se faltar suporte local, siga o procedimento de instalação do servidor de voz. |
| Modelo local no Ryzen e na RAM disponível | Execute a mesma pergunta com cada tamanho e anote o tempo de resposta e o uso mostrado por `ollama ps`. |
| Gastos reais, se optar pela integração | Confira preços e modelo, use uma tarefa pública curta, compare a aba Consumo ao painel da API e desabilite o recurso se desejar. |
| Ubuntu, discos e acesso remoto | Confira caminhos e usuários, rode `systemd-analyze verify` com os executáveis instalados, teste o timer manualmente, reinicie o computador e abra o painel pelos dados móveis com a VPN ativa. |

O serviço de produção, a montagem dos HDs, a execução do rsync nos discos e a rede privada dependem da máquina de destino. No ambiente de validação, a verificação das unidades informou ausência dos executáveis nos caminhos de implantação `/opt/huli/.venv/bin/python` e `/usr/bin/rsync`. O README instala esses componentes antes da ativação. A entrega inclui os arquivos para instalação e teste.
