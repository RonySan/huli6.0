# Como estudar a HULI 6.4.1

Comece com uma cópia do projeto, um banco de treino e `HULI_ENGINE=rules`. Para criar o banco de treino, defina `HULI_DB=data/estudo.sqlite3` e reinicie. Abra o servidor em uma janela e o terminal em outra. A cada etapa, faça uma mudança pequena, execute os testes e observe o que realmente mudou.

## Experimento inicial • siga dois pedidos

**“HULI, tarefa: revisar a bomba”**

1. O formulário em `huli/web/index.html` dispara o evento tratado em `app.js`. O terminal envia o mesmo formato de JSON.
2. A função `protect` em `huli/api.py` verifica o token ou as duas partes da sessão temporária de `huli/sessions.py`. O modelo `Message` valida o texto e o escopo. A rota chama `Assistant.request`, que prepara a revisão e chama o executor interno `ask`.
3. O assistente remove o nome de chamada e fornece a hora local a `dispatch`. Cada módulo de ferramenta pode recusar o pedido devolvendo `None`.
4. `tasks.run` reconhece o comando e pede à memória que crie uma linha em `items`. Em `huli/changes.py`, `authorize` interrompe a primeira tentativa e devolve a prévia. Ao aprovar, uma segunda passagem confere a prévia, insere a linha e relê os campos com `verify`. Só então o ID volta para o cliente. Mesmo com o Ollama parado, o comando funciona.
5. Abra o outro cliente e digite `tarefas`. Confira o mesmo ID. O servidor é o ponto de compartilhamento.

**“Como organizar uma rotina de estudos?”**

1. A mesma rota recebe a mensagem. Nenhuma ferramenta a reconhece.
2. Em Local, o roteador escolhe o Ollama. A função `build` em `huli/brain/context.py` seleciona informações pertinentes do banco. O motor transforma o pedido em mensagens para o modelo instalado.
3. Se o modelo falhar, entram as regras e uma indicação de como recuperar a conexão. As respostas de indisponibilidade ficam fora do histórico.
4. Em Trabalho, uma tarefa pública elegível pode abrir uma revisão. O primeiro pedido só gera uma proposta. A confirmação usa outra rota e a reserva mensal acontece antes da chamada externa. A voz segue exclusivamente os caminhos locais.

**Ensaio de falha da 6.4.1.** Em `tests/test_641.py`, procure `test_sql_aceito_sem_estado_esperado_falha_e_reverte`. Siga o gatilho que desfaz uma atualização e veja como a exceção sai do bloco de transação antes da resposta. Compare com `huli/intent.py`, que recusa pedidos ambíguos e filtra confirmações geradas. Para estudar o cancelamento, siga `request_id` de `liveChat` até `Generation.cancel` e rode `tests/test_641_http.py`. O teste fecha o socket de um servidor HTTP local durante duas etapas diferentes.

**Para observar a diferença**, abra as ferramentas do navegador em Rede, filtre por `/api/` e compare a aba de resposta dos dois pedidos. O cabeçalho de autenticação é confidencial. Ao compartilhar uma captura, use apenas a parte da resposta que você quer mostrar.

## Módulo por módulo

### Etapa 1 • iniciar e configurar

| Arquivo | O que faz e com quem conversa | Exercício de evolução |
| --- | --- | --- |
| `preparar.py` | Lê o exemplo e cria o arquivo privado com uma credencial aleatória. A abertura exclusiva protege uma configuração existente. | Execute duas vezes e confira que o token original continua válido. Depois projete uma rotação explícita. |
| `.env.example` e `huli/config.py` | Convertem texto em uma configuração imutável. Validam o fuso, o segredo, a voz e os valores monetários. | Experimente uma porta diferente e escreva um teste para uma tarifa negativa. |
| `personalidade.json` | Alimenta a saudação, o vocativo e a instrução de estilo do motor local. | Troque a forma de tratamento e compare uma resposta por regra com outra do modelo. |
| `servidor.py` | Inicia o Uvicorn e chama a fábrica da aplicação. O limite de concorrência ajuda a controlar a memória. | Meça a RAM em repouso e durante um pedido. Explique por que vários processos exigiriam uma fila de confirmações compartilhada. |
| `requirements.txt`, `requirements-dev.txt` e `.gitignore` | Definem dependências e separam arquivos de execução, teste e dados gerados. | Recrie o ambiente em outra pasta e rode o conjunto de testes do zero. |
| Os três `__init__.py` | Identificam os pacotes Python e facilitam importações relativas. | Leia as importações de `huli.skills.router` e desenhe quais módulos dependem dele. |

### Etapa 2 • clientes e HTTP

| Arquivo | O que faz e com quem conversa | Exercício de evolução |
| --- | --- | --- |
| `terminal.py` | Usa HTTP da biblioteca padrão, recebe o token sem eco e consulta avisos em uma thread. | Implemente um comando de cliente `/saude` reaproveitando `api("health")`. |
| `huli/api.py` | Protege as rotas, valida tipos e tamanhos, converte resultados em JSON ou WAV e serve a interface web. | Escreva um teste que envie um identificador negativo. A resposta esperada é 422. |
| `huli/assistant.py` | Coordena escopo, comandos, roteamento e histórico. | Siga uma mensagem privada no depurador até confirmar que não passa pela gravação automática. |
| `huli/web/index.html` | Define login, conversa, memória, consumo e caixas de revisão. | Navegue usando apenas Tab, Enter e Escape. Identifique o próximo controle que deveria receber foco. |
| `huli/web/style.css` | Ajusta a interface à largura disponível e ao teclado do celular. | Simule 320 px de largura e aumente o tamanho da fonte. Verifique se o envio permanece acessível. |
| `huli/web/app.js` | Faz chamadas autenticadas, apresenta respostas usando texto, gerencia a paginação e pergunta antes do envio externo. | Acrescente um indicador de reconexão. Evite repetir automaticamente operações de gravação. |

### Etapa 3 • memória e ferramentas

| Arquivo | O que faz e com quem conversa | Exercício de evolução |
| --- | --- | --- |
| `huli/memory.py` | Mantém as tabelas `memory`, `items` e `usage`. Cada operação tem conexão própria. SQL parametrizado transporta o conteúdo. | Cadastre cafezinho e café. Compare quais consultas encontram os dois e estude busca por radicais ou FTS5. |
| `huli/skills/router.py` | Percorre a tupla de ferramentas, coleta a primeira resposta e gera ajuda com os metadados. | Adicione o conversor de minutos da seção 10 do README. |
| `huli/skills/clock.py` | Recebe um horário já convertido e forma a resposta em português. | Adicione “que dia será amanhã?” e teste a passagem de dezembro para janeiro. |
| `huli/skills/reminders.py` | Interpreta datas, converte a hora para UTC e grava o aviso no banco. Os clientes consultam os vencidos. | Teste 23h59, um horário passado e uma data inválida. Planeje repetição semanal sem duplicar avisos. |
| `huli/skills/tasks.py` | Cria e conclui itens do tipo tarefa. | Compare a ordem antes e depois de priorizar uma tarefa. |
| `huli/skills/notes.py` | Salva e remove textos identificados como notas. | Acompanhe a busca por palavra no módulo de organização. |
| `huli/skills/calculator.py` | Converte a expressão em árvore sintática e percorre apenas nós autorizados. Usa números decimais. | Inspecione a árvore de `2 + 3 * 4`. Teste a rejeição de funções e de expoentes. |
| `huli/skills/memories.py` | Permite gerir fatos, preferências e histórico por frases. O painel usa as rotas HTTP para os mesmos registros. | Corrija um fato no terminal e recarregue a aba Memória. Depois teste uma consulta a um ID inexistente. |

### Etapa 4 • três motores e uma decisão de custo

| Arquivo | O que faz e com quem conversa | Exercício de evolução |
| --- | --- | --- |
| `huli/brain/engines.py` | Define `Engine.answer`. Regras respondem sem rede, Ollama recebe contexto do servidor e OpenAI recebe só o texto público revisado. | Faça um motor de teste que devolva uma frase determinística e injete-o em `bot.brain.local`. |
| `huli/brain/router.py` | Decide elegibilidade por escopo, marcadores pessoais e tipo de tarefa. Guarda propostas temporárias e consome cada ticket uma vez. | Liste vinte pedidos de exemplo com resultado esperado. Meça quantos devem permanecer locais e teste a expiração. |
| `huli/brain/budget.py` | Calcula valores em milionésimos de dólar. Uma transação de escrita serializa a verificação de saldo e a reserva. | Execute o teste concorrente e explique por que consultar o saldo fora da transação permitiria ultrapassar o teto. |
| `huli/brain/transport.py` | Centraliza POST, limites de resposta e falhas de transporte. Evita repasse automático para outro destino. | Simule tempo esgotado e JSON incompleto. Confirme que o cliente não repete uma cobrança. |

Para calcular à mão, suponha tarifas didáticas de US$ 1 e US$ 2 por milhão de tokens. Vinte tokens de entrada e oito de saída custam 36 milionésimos de dólar. Compare com `test_confirm_once_and_cost`. O valor reservado pode ser maior, pois considera a saída máxima antes de saber quantos tokens serão gerados.

### Etapa 5 • ouvir e falar

| Arquivo | O que faz e com quem conversa | Exercício de evolução |
| --- | --- | --- |
| `huli/web/voice.js` | Seleciona reconhecimento no aparelho ou envia uma gravação ao servidor. Usa voz local do navegador ou reproduz o WAV. | Teste o microfone negado e uma aba sem voz pt-BR. Verifique as mensagens e a retomada da digitação. |
| `huli/voice.py` | Expõe o contrato de reconhecimento e síntese. O adaptador converte para PCM mono a 16 kHz, transcreve com whisper.cpp e sintetiza com eSpeak NG. | Cronometre dez frases com o modelo tiny e depois base. Escolha pelo tempo e pelo número de palavras transcritas corretamente. |

Use uma frase curta e conhecida, como “HULI, que horas são?”. Primeiro valide a captura, depois o texto reconhecido, depois a resposta da ferramenta e por último o áudio de saída. Um erro de reconhecimento e um problema no roteador podem parecer iguais quando você só ouve o resultado final.

### Etapa 6 • operação e testes

| Arquivo | O que faz e com quem conversa | Exercício de evolução |
| --- | --- | --- |
| `backup.py` | Captura um SQLite consistente, verifica a cópia e aplica a retenção. | Abra uma cópia isolada, recupere um fato e altere-o. Confirme que o original continua independente. |
| `deploy/huli.service` | Define usuário, inicialização, permissões e reinício. | Reinicie o Ubuntu de teste e consulte o serviço e os registros antes de entrar pelo celular. |
| `deploy/huli-backup.service` e `.timer` | Verificam as montagens, fazem as duas cópias do banco e copiam documentos diariamente. | Crie um arquivo fictício e execute a unidade manualmente. Confira o destino e o próximo horário do timer. |
| `tests/conftest.py` | Cria dependências de teste com credencial aleatória, banco temporário e HTTP em processo. | Identifique o que é criado novamente para cada teste. |
| `tests/test_memory.py` | Exercita persistência, correção, exclusão e recuperação de contexto. | Acrescente textos acentuados, registros extensos e consultas sem coincidências. |
| `tests/test_skills.py` | Executa comandos com horário controlado. | Acrescente uma frase que costuma ditar e o resultado que gostaria de obter. |
| `tests/test_brain.py` | Substitui os provedores e verifica privacidade, consumo, concorrência e mudança de mês. | Simule uma resposta sem uso de tokens e confira a reserva pendente. |
| `tests/test_api.py` | Verifica os contratos HTTP, autenticação, ações, voz simulada e revisão de créditos. | Crie um teste de alteração de memória que confirme a resposta 404 no segundo acesso após apagar. |
| `tests/test_voice_backup.py` | Exercita retenção e restauração, ausência de modelo e conversão real pelo FFmpeg quando instalado. | Troque a amostra WAV sintética por um arquivo de teste gravado com autorização e compare os formatos. |

## Projeto de conclusão

Construa uma ferramenta de controle de manutenção. Comece com “abrir OS: revisar luz da garagem”, “listar OS” e “encerrar OS 7”. Use os IDs do banco, registre a nova ferramenta no roteador e cubra criação, consulta, encerramento e repetição. Valide no terminal, confira no celular, reinicie o servidor e abra uma cópia de segurança. O objetivo é acompanhar o registro por toda a arquitetura sem alterar o motor de linguagem.

## Laboratório 6.1

| Módulo | Ligação com a HULI | Exercício |
| --- | --- | --- |
| `atualizar_windows.py` e `ATUALIZAR_HULI.bat` | Aplicam a cópia do GitHub e preservam os dados locais. | Acompanhe o teste de reversão de uma falha de cópia. |
| `huli/connections.py` | Recebe comandos diretos antes do modelo e reutiliza a fila de aprovação das mãos. | Recuse um formulário e confirme que nenhum POST saiu. |
| `huli/internet.py` | Busca páginas HTTPS, extrai texto e consulta previsão. | Compare o HTML recebido com o texto visível em uma página com JavaScript. |
| `huli/routines.py` | Trabalha em uma thread do servidor e guarda avisos na mesma base da agenda. | Simule o relógio e uma interrupção do site, verificando que um aviso aparece uma única vez. |
| `conectar_google.py` e `huli/accounts.py` | Consentimento OAuth no notebook, consultas e ações nos provedores. | Teste somente agenda primeiro. Confira os campos da prévia de criação. |
| `huli/whatsapp.py` | Valida o webhook e registra textos por ID antes do resumo local. | Reenvie uma notificação simulada e confira a deduplicação. |
| `huli/voice.py` e `huli/xtts_local.py` | O Piper e o XTTS devolvem o mesmo tipo de WAV ao cliente. | Meça memória, latência e qualidade de cada opção. |
| `deploy/instalar-ubuntu.sh` | Instala o código e registra a unidade systemd. | Confirme o diretório gravável da conta de serviço e o acesso privado pelo celular. |
| `tests/test_upgrade.py` e `tests/test_connections.py` | Exercitam migração, integrações, aprovação e privacidade. | Substitua as respostas simuladas por novas amostras públicas de teste. |

## Laboratório de voz e monitoramento

| Componente | Como funciona | Experimento |
| --- | --- | --- |
| `capture.js`, `continuous.js` e `speech.py` | Microfone, detecção de pausa, WAV e transcrição sem ação automática | Diga uma frase antes do nome, chame Huli, continue e feche a aba |
| `instalar_escuta.py` e `cadastrar_voz.py` | Verificam a integridade do modelo e associam consentimento ao áudio local | Revogue um perfil e confira a lista depois de entrar novamente |
| `skills/projects.py` | Busca atualizações, agenda e tarefas na memória compartilhada | Compare perguntas sobre dois projetos com nomes diferentes |
| `desktop.py` | Consulta o catálogo do Windows, cria planos de movimentação e pede aprovação | Recuse a abertura e tente organizar uma pasta contendo nomes repetidos |
| `routines.py` e `central.js` | Armazenam e apresentam o resultado periódico dos dois sistemas | Mude o texto esperado e confira o histórico |
| `alerts.py` e `accounts.py` | Guardam a autorização e registram as tentativas de entrega | Simule um erro da Meta nos testes e verifique que o envio não é repetido |
| `deploy/ativar-servidor.sh` | Configura os complementos do Ubuntu | Confira a unidade, os caminhos e a VPN antes de migrar |

## Laboratório de conversa e memória • 6.4.1

Rode `python -m pytest tests/test_64.py -q` no ambiente virtual. Comece pelo cenário de parentesco e repita as perguntas em dois assuntos distintos.

| Arquivo | O que acompanhar | Exercício |
| --- | --- | --- |
| `huli/continuity.py` | A consulta por dia converte a meia-noite local em um intervalo UTC. Uma proposta de preferência expira na memória do processo. | Simule 23:59 e 00:01 em dias consecutivos. |
| `huli/relationships.py` e `huli/dialogue.py` | A relação identifica a pessoa. O assunto mantém por tempo limitado o ID da memória em foco. | Repita com dois familiares de mesmo nome e depois edite um deles. |
| `huli/memory.py` e `huli/brain/context.py` | A janela de contexto compacta pula pares repetidos. O histórico completo continua disponível. | Compare o que a tela exibe com as mensagens recebidas pelo motor. |
| `huli/skills/projects.py` | Os nomes dos projetos ligam atualizações e tarefas sem misturar nomes parecidos. | Cadastre Oficina e OficinaSul, conclua uma tarefa e confira o resultado. |
| `huli/planning.py` e `huli/routines.py` | A agenda compara intervalos. A marca de aviso evita repetição em cada ciclo do agendador. | Teste horários adjacentes, um compromisso sobre a meia-noite e a troca de prazo de uma tarefa. |
| `huli/web/voice.js`, `continuous.js` e `huli/speech.py` | O navegador cancela a reprodução e limita o uso do transcritor durante a fala. | Teste interromper primeiro com Esc e depois com o chamado, observando a retomada da escuta. |

## Laboratório de resposta progressiva

Execute `python -m pytest tests/test_633.py -q`. Para acompanhar a resposta progressiva, siga `_read_chat` em `huli/brain/transport.py` até `events` em `huli/api.py`. No navegador, `streamResult` recompõe uma linha por vez e `liveChat` exibe um rascunho temporário. Simule uma interrupção no teste e confira o que chega à memória.

Compare a janela de contexto de `huli/brain/context.py` nos modos leve e normal. Meça separadamente a primeira palavra e o fim da resposta. Em seguida, investigue os atalhos em `huli/skills/organization.py` e `huli/hands.py` que evitam a espera pelo modelo. Em `huli/internet.py`, acompanhe uma pesquisa sem resultados legíveis e, em `huli/routines.py`, confira como uma falha de conexão é registrada na Central.

Em `tests/test_local_records.py`, acompanhe uma pergunta sobre uma despesa com um valor antigo incorreto no histórico. O roteador chama `huli/skills/finances.py` e a consulta em `huli/skills/ledger.py` lê o SQLite. Teste com dois registros de mesmo nome e estorne um pelo ID. Compare o resultado com `huli/dialogue.py`, onde uma pergunta sobre uma lembrança recupera fatos e conversa. Para acompanhar a voz, siga um trecho de áudio de `huli/web/continuous.js` até `huli/speech.py` e veja como o texto retorna para a filtragem do nome antes do chat.

Siga uma mensagem que inclui um pedido de memória e uma pergunta. Em `huli/dialogue.py`, observe como `family_request` separa os nomes da conversa. Em `huli/assistant.py`, acompanhe a chamada de `set_profiles` antes da geração de texto. Veja em `huli/memory.py` como a transação mantém o mesmo ID depois de uma correção. Em `huli/brain/transport.py`, acompanhe os blocos até o fim da resposta. Compare os casos de demora, interrupção e modelo ausente em `tests/test_mixed_chat.py`. Como exercício, acrescente uma variação de pergunta regional e teste também uma frase parecida em que o nome deve ficar fora do perfil.

Comece com `python -m pytest tests/test_dialogue.py tests/test_actions.py -q` dentro do ambiente virtual. Abra dois assuntos em janelas diferentes, salve um fato e observe quais informações atravessam a mudança de assunto.

| Módulo | O que faz | Experimento |
| --- | --- | --- |
| `huli/memory.py` | Migra o SQLite, guarda o perfil por chave, os pares de conversa por assunto, os itens e o livro-caixa. | Corrija uma cidade, feche o servidor e verifique o ID ao voltar. |
| `huli/recall.py` | Atualiza o índice FTS5 por gatilhos e usa busca alternativa quando a extensão está indisponível. | Pesquise “portao”, edite a memória para “janela” e pesquise de novo. |
| `huli/dialogue.py` | Entende declarações curtas, referências a itens, fixação e pedidos de retomada. | Compare “priorize essa tarefa” logo após criá-la e após mudar de assunto. |
| `huli/brain/context.py` | Seleciona histórico e trechos antigos e prepara as instruções em português. | Diminua o limite de caracteres numa cópia de teste. Inspecione as mensagens enviadas ao modelo simulado. |
| `huli/brain/engines.py` | Chama o modelo local e revisa rascunhos curtos. | Interrompa a etapa de revisão em um teste. Confira se a primeira resposta foi preservada. |
| `huli/skills/organization.py` | Integra os prazos e a prioridade das tarefas à consulta de sete dias. | Teste uma semana entre dois anos e confira o fuso. |
| `huli/skills/schedule.py` e `huli/routines.py` | Controlam pedidos de horário, adiam avisos e geram lembretes diários no servidor. | Simule uma parada de três dias e confira a quantidade de avisos. |
| `huli/skills/shopping.py` | Evita repetir produtos pela comparação dos nomes sem acentos. | Experimente “café” e “cafe” na mesma lista. |
| `huli/skills/finances.py` | Converte reais em centavos, soma o mês, mantém estornos e calcula o valor disponível. | Compare um lançamento de R$ 0,01 com o orçamento já esgotado. |
| `huli/api.py`, `huli/web/app.js` e `terminal.py` | Transportam o assunto selecionado e permitem usar a mesma conversa em vários dispositivos. | Comece no terminal com `/assunto Obra` e retome pelo botão Geral no navegador. |

Ao criar outras ações, registre o módulo em `NEW_SKILLS` se quiser incluí-lo no catálogo. A lista `ACTIONS` de cada módulo fornece o nome e o exemplo editável. Atualize a contagem no painel e cubra o resultado efetivo do comando nos testes.
