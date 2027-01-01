# Autoverificação da HULI 6.4.0

Esta matriz liga os requisitos ao código entregue. Os testes foram executados em Linux com Python 3.12. O objetivo é distinguir o comportamento observado das partes que ainda dependem dos seus aparelhos e das suas contas.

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
