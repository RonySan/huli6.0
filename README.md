# HULI 6.4.1 • assistente pessoal em Python

Projeto educacional 6.4.1, para uma pessoa e vários aparelhos. O servidor mantém a conversa, os dados e as ferramentas. O navegador e o terminal chamam a mesma API. Comece pelo modo de regras se quiser estudar sem instalar modelos. O padrão de fábrica tenta o Ollama para conversas e continua aceitando comandos quando o modelo está indisponível.

**Ordem de leitura** — veja a árvore, faça o primeiro teste, abra os arquivos Python e siga [o roteiro de estudo](ROTEIRO.md). A [verificação por requisito](VERIFICACAO.md) registra o que foi testado e os limites desta versão.

## Atualizar a instalação existente no Windows

1. Feche a HULI com **Ctrl+C** na janela do servidor. Baixe o [ZIP do repositório](https://github.com/RonySan/huli6.0/archive/refs/heads/main.zip) e extraia em **Downloads**, separado da instalação atual.
2. Na pasta recém-extraída, abra **ATUALIZAR_HULI.bat**. O destino é `C:\huli-estudo-v1\huli-estudo-v1`. O atualizador instala dependências, testa a nova cópia, faz backup do código substituído, da configuração original e do SQLite existente em uma pasta irmã `_backup_huli_...`. Guarde essa pasta em particular. O arquivo legado `huli\web\app.js.txt` vai para o backup e o navegador passa a usar o `app.js` do projeto.
3. O atualizador mantém o token, o banco ativo e a personalidade. Em caso de falha de cópia, ele tenta restaurar os arquivos substituídos. Ele instala a voz brasileira Helena quando ainda não há voz neural configurada ou quando a voz é a Faber padrão. O instalador testa o som antes de atualizar o `.env`. Se o Ollama já estiver instalado, também tenta baixar o modelo local configurado quando ele estiver ausente. A escuta usa o faster-whisper na CPU. O atualizador baixa o modelo multilíngue base (cerca de 148 MB) e seus pacotes. Reserve espaço e internet para os downloads. Eventuais pendências aparecem no console.
4. Abra **INICIAR_HULI.bat** na pasta de destino, entre com o token de sempre e digite `rotinas`. Para testar as mãos, peça `Crie o arquivo teste.txt com Bom dia`, confira a prévia, aprove e peça `Leia o arquivo teste.txt`. Para receber uma mudança em Python ou `.env`, reinicie o processo do servidor. Uma recarga do Chrome atualiza a interface.

## O que mudou na 6.4.1 e como conferir no PC

Use **Local** e crie registros de teste. Em cada exemplo, substitua `N` pelo número que a própria HULI exibir. O mesmo ID pode identificar coisas diferentes em Memória e no caixa.

### 1. Conferir antes de confirmar

Na conversa por texto ou voz e no terminal, pedidos de alteração abrem a prévia que já existe para as mãos. Leia o conteúdo, o destino, o ID e o horário, quando houver. **Recusar** descarta a proposta. **Aprovar** permite uma tentativa durante dez minutos. Um pedido de créditos usa a revisão de dois minutos descrita na seção 4.

A HULI relê o estado do registro na mesma transação de escrita. Se a conferência falhar, a transação é revertida. Se houver falha de comunicação, consulte a lista antes de repetir. As mãos conferem o arquivo gravado ou o destino da movimentação. Para programas, a HULI informa o processo observado e se o Windows recebeu a solicitação. A janela deve ser conferida no PC.

Teste com `Tarefa: vistoria de ensaio`. Recuse, consulte `tarefas`, repita e aprove. Confira o novo ID. Tente também `dá baixa naquela tarefa lá` e um número inexistente. Confira a orientação ou o erro e releia a lista. Ações confusas devem ser reformuladas em um pedido de cada vez. Em conversa aberta, só considere comprovante o resultado da ferramenta. Uma resposta gerada pode conter erros de linguagem.

### 2. Testar as frases que falharam

| O que digitar | Como conferir |
| --- | --- |
| Logo após criar a tarefa, `vence sexta`. Depois, `a tarefa N vence sexta` ou `prazo da tarefa N para sexta` | Veja a data completa na prévia e na resposta. Confira `tarefas`. A forma curta precisa de uma tarefa em foco no assunto. |
| `prazo da tarefa N para 05/01` e `prazo da tarefa N para amanhã` | Consulte `tarefas` depois de aprovar cada alteração. Confira também `agenda da semana` se o vencimento estiver nos próximos sete dias. |
| `prazo da tarefa N para sexta ou sábado` e `a tarefa N vence 31/02` | O prazo anterior deve permanecer visível. |
| `Me lembre amanhã às 09:30 de revisar a janela`, depois `cancele o lembrete N` | Confira `lembretes`. Repita com um segundo lembrete e `apague o lembrete N`. Ambos saem dos pendentes. |
| `Compras: café de ensaio`, `lista de compras`, `marque o item N como comprado` | Consulte a lista e repita a última frase. Na segunda vez o item já estará fora das pendências. |
| `Anote: conferir portão lateral`, `busque portão nas minhas anotações`, `busque lavanda nas minhas notas` | A consulta procura somente nas notas locais. `Buscar nas anotações` pede a palavra que falta. |
| `Que horas são e que dia é hoje?` e `Que dia é hoje / que horas são?` | A origem é **relógio** mesmo com o Ollama parado. |

A semana é contada a partir de hoje, incluindo hoje. Em 02/01/2027, sábado, “sexta” resulta em 08/01/2027. O padrão sem hora é **23:59** no fuso configurado. Use dois dígitos em `DD/MM` para a próxima ocorrência válida ou `DD/MM/AAAA` para escolher o ano. Exemplo com hora explícita — `prazo da tarefa N para sexta às 15:30`.

### 3. Acompanhar ou interromper o Ollama

No Chrome, confira a versão no topo e peça `diagnóstico ollama`. Abra um assunto e pergunte “Que lanche simples vale levar numa caminhada? Responda em uma frase.” Cronometre do envio até aparecer o primeiro texto e até aparecer a resposta final. Repita com “E se chover?”. Acompanhe o contador e os blocos de texto. A fala começa após a resposta completa.

Peça uma história longa, use **Cancelar resposta** durante a espera e repita durante a geração. Envie `hora e data` logo depois. Reabra o assunto e confira que a resposta parcial ficou fora do histórico. O botão **Parar voz** interrompe a reprodução. Com o Ollama fechado, faça uma pergunta livre. A mensagem deve explicar a falha e os comandos disponíveis. Reabra o Ollama para retomar a conversa.

### 4. Conferir as fontes

Experimente `o que é o Ollama?`, `pesquise Java` e uma palavra inventada. Confira os termos inteiros no título e o endereço de cada fonte. Se houver várias opções, escolha pelo endereço. Se faltar correspondência confiável, use `leia https://ollama.com`. O filtro avalia a correspondência do título, e a veracidade do conteúdo ainda depende da fonte. Um termo de definição encontrado na memória recebe orientação de consulta local. Em **Privado**, repita a busca para conferir o bloqueio.

### 5. Guardar um fato

Abra o assunto `Oficina`. Diga `Guarde que o armário é verde` ou `Lembre que o armário é verde`. Confira a prévia, aprove e procure a linha do tipo **fato** em **Memória**. Pergunte `o que você sabe sobre o armário?` e `o que você sabe sobre Oficina?`. Use `fixe a memória N`, confira os fixados, depois `apagar memória N`. Repita a pergunta. A consulta de fatos ignora conversas antigas. As preferências explícitas e os campos de perfil continuam com seu tratamento específico.

### 6. Recarregar com a sessão válida

Em `http://127.0.0.1:8000` ou no endereço HTTPS privado, faça login, aperte **F5** na mesma aba e consulte `tarefas`. A sessão tem validade máxima de oito horas e termina ao sair ou reiniciar o servidor. O recarregamento volta à tela inicial da conversa. Use **Geral** para escolher novamente um assunto.

O token permanente vai no cabeçalho do login. O navegador usa uma prova temporária da aba em `sessionStorage` junto com um cookie aleatório `HttpOnly`, `SameSite=Strict`, restrito a `/api` e marcado `Secure` em HTTPS. As duas partes são obrigatórias. A HULI mantém as sessões na RAM. A barra de endereços, o histórico de navegação e o log da aplicação devem estar livres da credencial. Clique em **Sair**, recarregue e confira a tela de entrada. Em acesso HTTP fora do computador local ou se o armazenamento da aba estiver indisponível, a tela avisa que será preciso entrar de novo ao recarregar.

### Testes automatizados

Na pasta da instalação, abra o PowerShell. Os testes usam dados temporários e servidores de teste. Os ensaios manuais acima complementam a suíte.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q -W error
.\.venv\Scripts\python.exe -m pytest -q tests\test_641.py tests\test_641_http.py
```

Veja [a autoverificação e o resumo por arquivo](VERIFICACAO.md). A atualização preserva os valores configurados. Uma instalação nova vem com internet, resumo às **07:00** e monitor do MEDYNX ativos. HTTP 200 com conteúdo que o monitor não consegue conferir continua sendo **inconclusivo**.

## Primeiros minutos com a 6.4.1

**No notebook.** Feche o servidor anterior com **Ctrl+C**, mantenha o Ollama aberto e execute **INICIAR_HULI_LEVE.bat** na pasta da instalação. Essa opção usa `qwen3:4b-instruct` e baixa cerca de 2,5 GB no primeiro uso se o modelo estiver ausente. O modo leve vale para a janela atual. Para voltar ao modelo do `.env`, encerre o processo e abra **INICIAR_HULI.bat**. Depois de entrar, confira a versão no topo da conversa. Se necessário use **Ctrl+F5**. Envie “diagnóstico ollama” para ver qual modelo está ativo.

### O que experimentar na 6.4

| Pedido no modo Local | Comportamento |
| --- | --- |
| “Minha esposa se chama Lia.” Depois “Quem é a Lia?” | A HULI consulta o perfil. Você também pode dizer “Guarde que Lia é minha esposa”. |
| “Agende amanhã às 10h visita com Lia por 90 minutos.” Depois “Quem é a Lia?” e “E o que combinei com ela?” | A HULI procura o nome ou o parentesco nos compromissos locais futuros, lembretes e tarefas abertas. |
| “Guarde que ela gosta de teatro.” Depois “Do que ela gosta?” | Usa a pessoa que está em foco no assunto por até 30 minutos. Uma referência ambígua pode exigir que você repita o nome. O fato salvo menciona o nome da pessoa. |
| “Eu gosto de café forte.” | A HULI pergunta se pode guardar. Responda “sim” ou “não” no mesmo assunto em até dois minutos. O próximo pedido diferente descarta a proposta. Use “Minhas preferências” para consultar. |
| “O que conversamos ontem?” ou “O que falamos em 31/12/2026?” | Exibe até seis falas suas do histórico do assunto aberto, no fuso do servidor. Uma pergunta como “Continuando a conversa de ontem, como organizo a visita?” também leva trechos ao modelo local. |
| “Projeto Oficina: revisar o painel.” Depois “Tarefa: Oficina testar a bomba”, “Como anda o projeto Oficina?” e “E o que falta?” | Cruza as cinco últimas atualizações com até oito tarefas abertas contendo o nome completo do projeto. |
| “Agende amanhã às 11h reunião”, “Conflitos de agenda” | A HULI informa que o horário coincide com a visita do exemplo e mantém os dois compromissos. A consulta cobre sete dias incluindo hoje. Também aceita “hoje” ou “amanhã”. |
| “Por onde começo hoje?” ou “Minhas prioridades” | Sugere até três tarefas. Primeiro vêm os prazos vencidos, depois os prazos de hoje, as prioridades marcadas e as demais tarefas. |
| “Vc pode me mostrar minhas tarfeas?” | A HULI tolera pequenos erros em consultas locais conhecidas. Ordens de alteração continuam exigindo o comando reconhecido. |

Os exemplos de gravação criam registros reais. Use as informações da sua família e os horários que desejar. Uma relação por tipo pode ser atualizada. O nome anterior pode continuar em fatos e textos independentes, que você pode revisar na aba **Memória**. Os vínculos usam nomes e palavras inteiras. Pessoas com nomes iguais podem exigir conferência. A HULI tem um proprietário e os aparelhos autenticados compartilham o perfil.

**Resumos e prazos.** Na agenda local, o bloco padrão tem uma hora, incluindo compromissos antigos. Acrescente `por 30 minutos` ou `por 2 horas` para mudar a duração de um novo compromisso. A HULI verifica sobreposições locais, inclusive na passagem da meia-noite. A agenda do Google segue seu próprio fluxo. O resumo da manhã inclui conflitos e até oito tarefas ordenadas. Para mudar a hora, diga “resumo diário às 07:30”. Para interromper o resumo, diga “parar resumo diário”. Enquanto o servidor estiver ativo, a rotina também cria um aviso por tarefa vencida. Concluir a tarefa ou trocar o prazo encerra o aviso anterior. Avisos de prazos antigos podem aparecer na primeira execução.

**Teste uma conversa com contexto.** Abra um assunto novo, peça “Sugira um lanche simples para uma caminhada na praça” e depois “E se chover?”. Observe o contador enquanto o modelo carrega e o texto conforme é escrito. A voz lê a resposta final. A espera depende da CPU, da memória e do tamanho da conversa. Pedidos com ferramentas, rascunhos revisados e modelos legados que misturam reflexão e resposta mostram o resultado ao final.

**Comandos locais.** Troque o número pelo de uma tarefa aberta. `Prazo da tarefa 15 para amanhã` usa 23:59 do dia seguinte no fuso configurado. Para escolher outro horário, use `prazo da tarefa 15 para amanhã às 9h15`. Experimente `busque azul nos arquivos` na área de trabalho da HULI. A busca fica no servidor. Antes de aprovar uma escrita ou edição, role a prévia para conferir todo o conteúdo novo ou os dois trechos da substituição.

**Consultar o que foi registrado.** No modo Local, pergunte “O que você lembra do teste?” para buscar fatos e trechos da conversa. A busca dá prioridade aos fatos encontrados. O histórico respeita o assunto selecionado. Para ver o valor que entrou no caixa, pergunte “Quanto foi a despesa de teste?” ou “Qual foi o valor do lançamento 1?”. As consultas reconhecidas usam o banco local, inclusive com o Ollama ocupado ou desligado.

- “Quanto gastei hoje?”, “Qual é meu saldo?” e “Quanto recebi no mês passado?” consultam os lançamentos ativos. A data usa o fuso configurado. Sem período, o balanço usa o mês em curso.
- “Quanto gastei com mercado?” procura a descrição no mês atual. A busca por uma despesa específica, como “Qual foi o valor da despesa de mercado?”, procura também nos meses anteriores quando a pergunta omite o período. Se encontrar várias, a HULI mostra a quantidade, o total e até cinco delas. O caixa contém o que você registrou manualmente.
- Para conferir e retirar um lançamento dos totais, primeiro pergunte “Qual o valor do lançamento 1?”. Confira número, data, descrição e valor. Use “apagar lançamento 1” ou “estornar lançamento 1” com o número conferido. O estorno fica no histórico e repetir a ordem mantém os mesmos totais. Uma pergunta com ponto de interrogação apenas consulta o caixa. Para digitar um lançamento, use “Gastei 1 real em teste”. Quando usar voz, acompanhe a transcrição porque o reconhecimento pode omitir sinais de pontuação.
- Confira a origem ao lado da resposta. **Finanças** lê o caixa. **Memória** busca registros do proprietário. **Ollama** gera texto e ainda pode cometer erros em perguntas que escapem dessas regras. Para conferir uma cifra, abra o “balanço do mês” ou consulte o número do lançamento.


**Guardar nomes e continuar a conversa.** No modo **Local**, experimente “Grave que minha esposa se chama Ana e minha sogra se chama Lia. Que prato levo para a festa?” Depois pergunte “Como se chamam minha esposa e minha sogra?”. A HULI grava os nomes reconhecidos no SQLite antes de consultar o Ollama. A pergunta sobre os nomes funciona mesmo com o modelo desligado. Também valem pedidos informais como “aliás, grava aí o nome da minha esposa é Ana”.

Se a versão antiga respondeu “entendi” sem criar um fato no perfil, envie os nomes uma vez no modo Local. A atualização mantém os dados existentes e deixa para você confirmar os fatos ausentes. Repetir o mesmo nome reutiliza o registro. Para corrigir, diga “Minha sogra se chama Eva”. Há um campo por parentesco. Para vários familiares do mesmo tipo, use fatos separados. Em uma mensagem que mistura um nome com uma ação, o trecho restante vai apenas para a conversa local. Peça uma ação em uma mensagem separada.

**Testar o Ollama.** Digite “diagnóstico ollama” no modo **Local**. A HULI verifica se o modelo está instalado, solicita uma resposta curta sem usar seu histórico e mostra quantos segundos o teste levou. A primeira chamada pode incluir a carga do modelo. Repita para medir com o modelo já carregado. Se a conexão falhar, abra o Ollama e confira a porta e o resultado de `ollama list`. Se faltar o modelo, use o comando de download que aparecer. Se houver demora, consulte a seção 2. Se aparecer um erro HTTP, anote o número. Quando o modelo está indisponível, as regras locais conseguem responder a comandos e a algumas perguntas simples, como uma sugestão de acompanhamento para uma festa.

### Usar a memória e a conversa

No modo **Local**, clique em **Geral**, digite um nome como `Obra` e escolha **Abrir**. Converse, depois volte ao mesmo assunto pelo celular. O menu mostra assuntos que têm pelo menos uma troca salva. Assuntos com o mesmo nome reutilizam o histórico. No terminal, digite `/assunto Obra`, `/assuntos` ou `/assunto` para voltar a Geral. Os comandos simples têm registros próprios. Para testar a conversa livre, use o Ollama ligado com o modelo selecionado no arquivo de configuração.

| Experimente em sequência | O que observar |
| --- | --- |
| “Moro em Campinas.” → “Na verdade, agora moro em Santos.” → “Onde eu moro?” | A cidade é atualizada no mesmo registro. Confira o ID na aba Memória. |
| “Me chame de Rô.” → “Qual o meu nome?” | O nome de uso tem prioridade sobre o arquivo de personalidade nas conversas locais. |
| “Minha esposa se chama Ana.” → “Como se chama minha esposa?” | O modo Local guarda declarações diretas de nome de uso, cidade, esposa, marido, filho, filha, mãe, pai, sogra ou sogro. Há um campo por tipo. Para mais pessoas, use fatos separados com `Guarde:`. |
| “O portão da obra é azul.” → “Qual era a cor dele?” → “Onde paramos?” | O modelo recebe a conversa deste assunto. A última pergunta exibe até quatro trocas recentes. |
| “Anote: revisar o portão” → “Transforme essa nota em tarefa” → “Priorize essa tarefa” | A referência ao item dura até 30 minutos, com um único item em foco por assunto. Quando faltar uma referência, use o número exibido na lista. |
| “Me lembre de ligar para o cliente” → “Amanhã às 9h” → “Adie esse lembrete por 15 minutos” | A pergunta fica pendente em RAM por até cinco minutos no modo Local. Responda na próxima mensagem do mesmo assunto. Diga “cancelar” para descartar. |

Use **Memória** para buscar palavras, escolher o tipo e fixar, corrigir ou apagar um registro. A busca do painel inclui todos os assuntos. Também funcionam `busque nas memórias portão`, `fixe a memória 4`, `memórias fixadas`, `desfixe a memória 4`, `o que você sabe sobre mim?` e `guarde isso`. Este último copia para uma nota a última resposta de conversa gravada no assunto. Os números de exemplo devem ser substituídos pelos IDs reais.

**Privacidade.** Fatos, projetos, preferências e listas são compartilhados pelo proprietário. Cada assunto tem seu histórico de conversas. Os modos Privado e Trabalho dispensam a recuperação automática dessa memória e a gravação de conversas. Comandos explícitos de gravação continuam salvando seus respectivos dados. Trocar o modo limpa a conversa visível. Para reler o histórico, selecione o assunto novamente no modo Local.

**Redação.** Pedidos curtos de escrita ou revisão que a HULI identifica podem passar por uma segunda leitura no Ollama local. Isso aumenta o tempo de espera na CPU. O limite desta etapa é de 1.000 caracteres no pedido e 1.100 no rascunho. Se a revisão falhar, a HULI recupera o primeiro rascunho. Algumas afirmações categóricas sobre estado de produtos, conclusão de serviços ou garantias podem gerar uma pergunta de confirmação. A verificação cobre frases específicas.

**Qualidade.** O modelo pode errar referências ou alterar um detalhe ao reescrever. Confira datas, valores e compromissos antes de usar um rascunho. Se uma resposta ficar vaga, mencione o assunto pelo nome. A etiqueta `regras` indica que os comandos básicos estão disponíveis. Para conversa aberta, confira `HULI_ENGINE=ollama`, abra o Ollama e use `ollama list` para verificar o modelo. O padrão é `qwen3:8b`. Com o servidor em execução, recarregar a página atualiza apenas o navegador.

### As 20 ações novas

Clique em **Ações** para escolher um exemplo. Ajuste o texto, os números e os horários antes de enviar. A lista também aparece ao digitar `ações`. Todos os exemplos funcionam localmente, inclusive com o motor de regras.

| Nº | Ação | Pedido de exemplo |
| --- | --- | --- |
| 1 | Criar tarefas em lote | `Crie tarefas: revisar proposta; testar agenda; ligar para o cliente` |
| 2 | Definir prioridade | `Priorize a tarefa 1` |
| 3 | Definir prazo | `Prazo da tarefa 1 amanhã às 16:30` |
| 4 | Reabrir tarefa | `Reabra a tarefa 1` |
| 5 | Encontrar atrasos | `Tarefas atrasadas` |
| 6 | Buscar anotações | `Buscar notas sobre portão` |
| 7 | Editar uma nota | `Edite a nota 2: confirmar orçamento do portão` |
| 8 | Transformar nota em tarefa | `Transforme a nota 2 em tarefa` |
| 9 | Consultar sete dias | `Agenda da semana` |
| 10 | Lembrar por intervalo | `Me lembre daqui a 20 minutos de ligar` |
| 11 | Adiar um lembrete | `Adie o lembrete 3 por 15 minutos` |
| 12 | Repetir todos os dias | `Me lembre todo dia às 08:00 de conferir a agenda` |
| 13 | Adicionar produtos | `Compras: arroz, café e leite` |
| 14 | Consultar a lista | `Lista de compras` |
| 15 | Marcar como comprado | `Marque como comprado café` |
| 16 | Registrar uma despesa | `Gastei R$ 49,90 em mercado` |
| 17 | Registrar uma entrada | `Recebi R$ 250,00 por serviço` |
| 18 | Fechar o balanço do mês | `Balanço do mês` |
| 19 | Controlar o orçamento | `Orçamento do mês: 2.500,00` |
| 20 | Estornar lançamento | `Estornar lançamento 1` |

- A lista em lote aceita até 20 tarefas. A conversão de uma nota conserva o original e evita criar outra tarefa pendente com texto igual. Use `retire a prioridade da tarefa 1` para voltar à ordem normal.
- A agenda mostra os sete dias locais a partir de hoje e até 50 compromissos, prazos e lembretes já criados. O prazo de uma tarefa aparece na lista e na semana. Use um lembrete se quiser um aviso. Ao adiar um lembrete vencido, o intervalo começa agora. Cada ID pode gerar só uma tentativa de alerta automático no WhatsApp.
- O agendador verifica as recorrências a cada 30 segundos. Enquanto o servidor estiver desligado, os dias perdidos se acumulam em um único aviso por recorrência ao voltar. Use `recorrências` e `cancelar recorrência 1`. Os lembretes já emitidos podem ser dispensados normalmente.
- Em compras use vírgulas para separar os itens. `Comprei café` também marca um produto presente na lista. A comparação ignora acentos e maiúsculas.
- O controle financeiro é um registro manual local, com valores em centavos e mês do servidor. O balanço totaliza todos os lançamentos ativos do mês e mostra os 15 mais recentes. O limite vale para o mês corrente. O estorno pelo número exclui o lançamento dos totais e mantém a linha para conferência. Estas ações são independentes do orçamento da API e de contas bancárias.

### Conversar por voz

Abra a conversa e clique em **Ativar escuta contínua**. Autorize o microfone e diga **“Huli, que horas são?”**. Espere a resposta terminar e, quando aparecer a mensagem de continuação, diga **“Minhas tarefas”**. Deixe **Ouvir respostas** marcado para receber a resposta em voz alta. Após cada resposta a HULI espera mais uma frase por até 60 segundos. Diga “pausar” para voltar à espera do nome ou “parar” para desligar durante a conversa. Em espera, use “Huli, parar”. O botão **Desligar microfone** funciona a qualquer momento. A escuta termina ao ocultar a aba, mudar de seção ou sair.

**Interromper a voz.** Use **Parar voz** ou **Esc** a qualquer momento da leitura. Na escuta contínua, diga **“Huli, silêncio”** enquanto ela estiver falando. A HULI tenta reconhecer o chamado e uma ordem curta de interrupção. Nesse período, os trechos captados servem somente para parar a reprodução. Espere a mensagem **“Ouvindo a continuação”** para dar o próximo comando. O resultado varia com o ruído, o eco e a carga da CPU.

**Ajustar o chamado.** A escuta ajusta o limiar do microfone ao ruído entre as falas. Se a transcrição do seu jeito de pronunciar HULI variar, acrescente ao objeto de `personalidade.json` a propriedade `"chamados": ["Hully", "Uli"]`. Use até cinco palavras, cada uma com 3 a 24 letras. Reinicie a HULI. Esse recurso reconhece variações do chamado. A autenticação do aparelho continua sendo feita pelo token.

Com o microfone ativo, o navegador envia os trechos com fala ao servidor privado para reconhecer o chamado. Cada trecho dura até 29 segundos. A rota de transcrição não executa comandos, registra histórico ou aciona serviços pagos. A frase precisa começar pelo nome do perfil para abrir a conversa. A fala seguinte já conta como pedido durante o intervalo de continuidade. Em um ambiente compartilhado, qualquer voz próxima pode ser reconhecida. Desligue a escuta quando terminar. A confirmação de ações continua pelos botões do painel ou pelo terminal autenticado.

Em uma instalação manual do Windows use os dois comandos abaixo para preparar a escuta. O modelo é carregado em RAM no primeiro uso. Para computadores com menos memória, mantenha o microfone manual e a voz do navegador. A escuta também pode usar um whisper.cpp já configurado.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-escuta.txt
.\.venv\Scripts\python.exe instalar_escuta.py
```

Reinicie e abra **Central** para confirmar o estado da escuta. Para usar outra pasta com um modelo multilíngue compatível, defina `HULI_ESCUTA` no `.env`. O instalador verifica os arquivos do [modelo base](https://huggingface.co/Systran/faster-whisper-base) baixados pela revisão indicada no código.

### Projetos e compromissos

| Pedido | Resultado |
| --- | --- |
| `Projeto MEDYNX: validar a agenda da clínica` | Salva uma atualização com data e ID, editável em Memória |
| `Meus projetos` | Lista os projetos registrados |
| `Resumo do projeto MEDYNX` | Mostra registros recentes e tarefas abertas que mencionam o projeto |
| `Agende amanhã às 14:00 visita técnica` | Gera compromisso local e avisos |
| `Próximos compromissos` | Consulta os próximos 15 compromissos e lembretes locais |

O motor local recebe trechos dos projetos mencionados e até oito compromissos relevantes para perguntas de agenda. Os registros de projetos seguem o formato `Nome: atualização`. Ao corrigir pelo painel, mantenha esse formato. Para apagar um registro, use o ID em `apagar memória 4`, substituindo 4 pelo ID correspondente.

### Programas e organização de arquivos

A abertura atua no computador Windows que está executando o servidor da HULI, na sessão gráfica do usuário. A lista combina o menu Iniciar e os registros App Paths. Programas portáteis ou sem registro podem ficar de fora. Quando a HULI estiver no Ubuntu, a abertura no notebook dependerá de um cliente Windows de controle, previsto para uma etapa posterior.

- `Listar programas` mostra os nomes que o Windows forneceu.
- `Abra o VS Code`, `abra o Spotify`, `abra o Chrome` e `abra o Bloco de Notas` exibem o destino para aprovação. Se houver mais de um resultado, use o nome completo. O texto do usuário funciona como busca. O programa abre sem argumentos adicionais.
- `Organize os arquivos` separa até 50 arquivos da raiz da área de trabalho em Documentos, Imagens, Áudio, Vídeos e Compactados. Para uma subpasta, use `organize os arquivos em Entrada`.
- `Renomeie teste.txt para notas.txt` e `mova notas.txt para Documentos/notas.txt` mostram uma prévia antes de agir. Use uma pasta local com suporte a links físicos, como NTFS. Se o destino existir ou a origem mudar, a operação é cancelada e a HULI tenta desfazer os movimentos já realizados. Arquivos ficam dentro da área definida por `HULI_WORKSPACE`.

### Central de monitoramento

Para confirmar a saúde do MEDYNX, cadastre um endereço HTTPS público do seu aplicativo que devolva HTTP 2xx com `{"ok":true}` ou `{"status":"ok"}` e preencha **Texto esperado** com `json:ok`. Quando os dois campos existem, ambos precisam indicar sucesso. Uma página de verificação do navegador recebe o estado inconclusivo. O endereço inicial do site pode exigir JavaScript. A rota de saúde precisa existir no próprio MEDYNX.

Abra **Central**. Para o OSSisten, preencha o endereço HTTPS público. No MEDYNX você pode trocar o endereço inicial por uma rota de saúde pública própria. Selecione um trecho estável da resposta como “Entrar” ou “ok”, escolha o intervalo entre 5 e 1.440 minutos e use **Salvar e ativar**. O cadastro do painel prevalece sobre o endereço do `.env`. Também é possível fornecer `HULI_OSSISTEN_URL` antes do primeiro cadastro.

Use **Verificar agora**, **Atualizar** e **Pausar**. As oito últimas leituras mostram data, tempo de resposta e resultado. A contagem de 24 horas mostra verificações positivas, inconclusivas e falhas, incluindo as consultas manuais. Uma alternância entre desafios do navegador e ausência de resposta continua inconclusiva e gera um único aviso enquanto durar essa situação. O histórico detalhado é mantido por sete dias. Falha de conexão, texto esperado ausente e páginas com desafio JavaScript recebem indicadores próprios. O teste externo verifica o conteúdo público acessível. Verificar banco, login e funções internas exige uma rota de saúde oferecida pelo próprio serviço. Use somente um endereço público sem chaves ou dados pessoais.

### Avisos automáticos no WhatsApp Business

Configure a conta da Meta conforme a seção de contas abaixo. Acrescente ao `.env` o número de destino com DDI e DDD em `HULI_WA_DESTINO` e o nome de um modelo de utilidade aprovado em `HULI_WA_MODELO`. O modelo deve ser em português brasileiro, sem variáveis, cabeçalho de mídia ou botões dinâmicos. Sugestão de texto para aprovação na Meta: “Você tem novos avisos na HULI. Consulte o painel privado para ver os detalhes.”

Reinicie. Em **Central**, use **Revisar ativação**, confira na Meta o texto exato do modelo, confira número e modelo na prévia e aprove. Use `desativar alertas WhatsApp` para revogar. A permissão cobre envios automáticos desse modelo para avisos de monitoramento, lembretes, compromissos e resumo com vencimento após a autorização. O conteúdo do banco fica local. Os eventos são agrupados com intervalo mínimo de cinco minutos entre solicitações. A HULI registra a tentativa antes da chamada e evita reenviar automaticamente em caso de resposta incerta. Confira o estado da última tentativa na Central. Autorize novamente depois de mudar o número de destino, o ID da linha ou o modelo. Mensagens avulsas continuam exigindo aprovação individual.

## Árvore do projeto

```text
HULI-6.4.1/
├── .env.example
├── .gitignore
├── ATIVAR_VOZ_FEMININA.bat
├── ATUALIZAR_HULI.bat
├── INICIAR_HULI.bat
├── INICIAR_HULI_LEVE.bat
├── README.md
├── ROTEIRO.md
├── VERIFICACAO.md
├── atualizar_windows.py
├── backup.py
├── cadastrar_voz.py
├── conectar_google.py
├── deploy/
│   ├── ativar-servidor.sh
│   ├── huli-backup.service
│   ├── huli-backup.timer
│   ├── huli.service
│   └── instalar-ubuntu.sh
├── huli/
│   ├── __init__.py
│   ├── accounts.py
│   ├── alerts.py
│   ├── api.py
│   ├── assistant.py
│   ├── brain/
│   │   ├── __init__.py
│   │   ├── budget.py
│   │   ├── context.py
│   │   ├── engines.py
│   │   ├── router.py
│   │   └── transport.py
│   ├── changes.py
│   ├── config.py
│   ├── connections.py
│   ├── continuity.py
│   ├── desktop.py
│   ├── dialogue.py
│   ├── hands.py
│   ├── intent.py
│   ├── internet.py
│   ├── memory.py
│   ├── planning.py
│   ├── recall.py
│   ├── relationships.py
│   ├── routines.py
│   ├── sessions.py
│   ├── skills/
│   │   ├── __init__.py
│   │   ├── calculator.py
│   │   ├── clock.py
│   │   ├── finances.py
│   │   ├── ledger.py
│   │   ├── memories.py
│   │   ├── notes.py
│   │   ├── organization.py
│   │   ├── projects.py
│   │   ├── reminders.py
│   │   ├── router.py
│   │   ├── schedule.py
│   │   ├── shopping.py
│   │   └── tasks.py
│   ├── speech.py
│   ├── voice.py
│   ├── web/
│   │   ├── app.js
│   │   ├── capture.js
│   │   ├── central.js
│   │   ├── continuous.js
│   │   ├── index.html
│   │   ├── style.css
│   │   └── voice.js
│   ├── whatsapp.py
│   └── xtts_local.py
├── iniciar_huli.py
├── instalar_escuta.py
├── instalar_helena.py
├── personalidade.json
├── preparar.py
├── requirements-dev.txt
├── requirements-escuta.txt
├── requirements-google.txt
├── requirements-voz.txt
├── requirements-xtts.txt
├── requirements.txt
├── servidor.py
├── terminal.py
└── tests/
    ├── conftest.py
    ├── test_62.py
    ├── test_633.py
    ├── test_64.py
    ├── test_641.py
    ├── test_641_http.py
    ├── test_actions.py
    ├── test_api.py
    ├── test_brain.py
    ├── test_connections.py
    ├── test_dialogue.py
    ├── test_hands.py
    ├── test_local_records.py
    ├── test_memory.py
    ├── test_mixed_chat.py
    ├── test_skills.py
    ├── test_upgrade.py
    └── test_voice_backup.py
```

## 1. Primeiro teste no Windows

Para uma instalação nova, extraia o ZIP de modo que exista `C:\huli-estudo-v1\huli-estudo-v1\servidor.py`. Abra `INICIAR_HULI.bat` nessa pasta ou siga o caminho manual abaixo. Este projeto tem pasta, ambiente e banco próprios. Use Python 3.12 de 64 bits com o inicializador `py`. Execute os comandos no **PowerShell**. Os caminhos abaixo usam o Python do ambiente diretamente, inclusive quando a ativação de scripts do PowerShell está restrita.

```powershell
cd C:\huli-estudo-v1\huli-estudo-v1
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
cd C:\huli-estudo-v1\huli-estudo-v1
.\.venv\Scripts\python.exe terminal.py
```

Digite `ajuda` no terminal. Use `sair` para fechar o cliente e Ctrl+C na janela do servidor para encerrá-lo. Nas próximas vezes, rode apenas `.\.venv\Scripts\python.exe servidor.py` na pasta do projeto. Para usar outra porta, altere `HULI_PORT` e passe a URL correspondente a `terminal.py --url`.

**Teste rápido sem modelo.** Ajuste `HULI_ENGINE=rules` em `.env` e reinicie. Para o modo completo, siga a próxima seção. As quatro dependências de execução são FastAPI (API e validação), Uvicorn (servidor), python-dotenv (configuração) e tzdata (fusos, inclusive no Windows). SQLite, HTTP de saída e o terminal usam a biblioteca padrão. O instalador também inclui pytest para o comando “Rode os testes”. HTTPX é adicional para a suíte da própria HULI.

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
| [Qwen3 4B Instruct](https://ollama.com/library/qwen3:4b-instruct), cerca de 2,5 GB | Notebook limitado ou voz com muita espera | Menor latência provável, com mais chances de perder detalhes em tarefas complexas. |

Os tamanhos são dos modelos publicados. A memória de execução também inclui o contexto e as estruturas de inferência. Planeje para CPU e RAM, sem contar com aceleração da RX 550 de 4 GB. O desempenho depende da geração exata do Ryzen 5, do contexto e de outros serviços. A HULI limita a uma geração local por vez, pede uma janela de 4.096 tokens para entradas curtas sem ferramentas ou de 8.192 nos demais casos, até 768 de saída e desliga a etapa extra de reflexão do Qwen3 para favorecer conversa. Em conversas curtas, a HULI reduz o histórico e as referências enviadas ao modelo local. O navegador mostra os blocos de texto enquanto chegam. Somente a resposta concluída entra no histórico. O limite padrão de 90 segundos vale para a espera por dados, incluindo o início da geração. A HULI também verifica um limite de cinco minutos a cada linha recebida. Uma resposta interrompida fica fora do histórico. Aumente `HULI_OLLAMA_TIMEOUT` até 300 se necessário. Modelos médios locais geralmente têm menor capacidade que grandes modelos de nuvem, especialmente em raciocínio longo e código amplo.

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

**O que fica no banco.** Um arquivo SQLite atende os aparelhos autenticados do mesmo proprietário. A migração guarda conversas antigas em Geral. A busca textual percorre todo o banco com FTS5, quando disponível, ou por varredura. Para conversa curta, o contexto adicional usa até 1.500 caracteres, com até 720 para as trocas recentes e o restante para referências. Os dados continuam completos no SQLite. Na janela ampla, a entrada do modelo recebe até 12 pares recentes, limitados a 7.200 caracteres somados, até três trechos anteriores do assunto e uma seleção de fatos, preferências, itens e projetos. O espaço diminui em pedidos extensos. Uma memória fixada ganha prioridade dentro desses limites. O modelo recebe referências como dados. A busca é por palavras e depende dos termos do pedido. Conversas locais anteriores que mencionem uma informação corrigida podem ser editadas ou apagadas individualmente. A limpeza de memórias cobre fatos, preferências, projetos e histórico, preservando listas, finanças, agenda, recorrências, consumo de API e backups existentes.

### Mãos fase 1: arquivos e comandos com aprovação

A HULI ganhou as primeiras mãos: ela trabalha numa **pasta de trabalho**, por padrão `data/area_de_trabalho` dentro do projeto (mude com `HULI_WORKSPACE` no `.env` e reinicie). A pasta é o diretório de execução dos comandos. Coloque ali os projetos e textos que você quer que ela leia, escreva e teste.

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

Em pedidos como “leia os dados e grave um resumo”, o Ollama local pode consultar o arquivo e propor a escrita. Depois da decisão, a própria ferramenta apresenta o resultado conferido.

**Limites das mãos.** A leitura e a escrita da HULI validam caminhos dentro da pasta de trabalho. Os comandos passam por uma lista e pedem aprovação. O processo tem um ambiente reduzido e limite de 60 segundos. O pytest executa código Python com as permissões do processo e pode acessar arquivos e rede. Aprove testes apenas de projetos que conhece. Uma leitura direta fica fora do histórico. Uma resposta gerada pelo modelo local pode incluir trechos lidos e ficar no histórico. Use o modo Privado para evitar esse registro.

Para testar: reinicie a HULI, escreva `liste os arquivos`, depois `crie o arquivo teste.txt com olá, sou a HULI` e aprove na tela. Em seguida peça `leia o arquivo teste.txt`.

### Mãos fase 2 • internet e rotinas

| Pedido | O que acontece |
| --- | --- |
| `Tempo em São Paulo` | Temperatura, sensação e previsão de chuva da Open-Meteo |
| `Pesquise Python` ou `preço de cafeteira francesa` | Até cinco links e trechos públicos encontrados |
| `Leia a página https://example.org` | Extrai texto estático. Não usa login nem executa JavaScript |
| `Compare https://example.org e https://example.com` | Prioriza preços identificados como Pix ou à vista e ignora formatos comuns de parcela. Calcula a diferença com um preço inequívoco por página. Confira a oferta e o frete |
| `MEDYNX está no ar?` ou `status https://example.org` | Testa resposta pública. HTTP 200 com verificação de navegador é inconclusivo para o aplicativo |
| `Vigie https://example.org a cada 30 minutos` | Registra um monitor persistente de estado HTTP e texto visível, com intervalo entre 5 e 1.440 minutos |
| `Rotinas` e `parar monitor 1` | Lista horário, última resposta e IDs dos monitores ativos, ou desativa um deles |
| `Resumo do dia` e `resumo diário às 07:15` | Mostra ou agenda o resumo de compromissos, lembretes do dia e tarefas abertas |
| `Parar resumo diário` | Desativa o resumo na base compartilhada |
| `Agende amanhã às 15:30 visita` ou `agende 25/12/2030 às 14:00 visita` | Agenda local, com avisos na véspera e na hora. Se já faltarem menos de 24 horas e for amanhã, o primeiro aviso é imediato |
| `Agenda amanhã` e `agenda hoje` | Consulta compromissos locais e, se autorizado, Google Agenda |
| `Envie formulário https://example.org/contato \| tema=Teste&texto=Bom+dia` | Exemplo de sintaxe. Use um endpoint real seu que aceite POST de formulário. Toda escrita externa pede aprovação |

A cada 30 segundos o processo verifica o que venceu. O padrão de `HULI_MORNING` é `07:00` no fuso configurado. Após reinício, o resumo atrasado chega uma vez no mesmo dia. A preferência salva por comando prevalece sobre o arquivo. O monitor inicial usa `HULI_MEDYNX_URL=https://medynx.site.je/?i=1` a cada 15 minutos. Uma primeira falha, mudança ou recuperação cria aviso na HULI. O monitor guarda o estado e uma impressão do texto. Em páginas que exigem navegador, prefira apontar para um endpoint público de saúde que retorne só o estado do serviço. Para desligar o monitor inicial, deixe o endereço vazio no `.env`. Avisos ficam no banco até a consulta e dispensa pelo painel ou terminal.

**Privacidade das consultas.** Em modo Local, comandos explícitos de busca enviam os termos ao DuckDuckGo ou, se preencher `HULI_BRAVE_KEY`, à API Brave. Se o DuckDuckGo não retornar resultados legíveis, a HULI pode consultar a Wikipédia em português para buscas gerais, indicando a fonte. Para buscas de preço e atualidades há filtros que pulam essa alternativa. Se a leitura falhar, um link permite abrir a busca no Google com um clique. O clima envia a cidade à Open-Meteo. Use dados públicos. Sites recebem a consulta HTTPS e podem limitar robôs, exigir navegador ou mudar seu formato. O modo Privado bloqueia consultas externas daquele pedido. Rotinas já agendadas continuam independentes. Para desligar os conectores de internet, monitores e contas use `HULI_INTERNET=false`. Para uso totalmente offline, mantenha também `HULI_OPENAI_ENABLED=false` e um motor local. Fontes [Open-Meteo](https://open-meteo.com/en/docs) e [Brave](https://api-dashboard.search.brave.com/documentation/services/web-search).

### Google Agenda e Gmail

1. No Google Cloud, habilite as APIs desejadas e configure a tela de consentimento e o usuário de teste. Crie um cliente OAuth para computador e salve o JSON fora do projeto.
2. No notebook, com o navegador disponível, rode os comandos abaixo. Use somente `--gmail` ou `--agenda` para autorizar uma integração. Para as duas, autorize ambas na mesma execução.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-google.txt
.\.venv\Scripts\python.exe conectar_google.py "C:\privado\cliente.json" --agenda --gmail
```

3. Confirme as permissões no navegador. Defina `HULI_GOOGLE_FILE=data/google-token.json` no `.env` e reinicie. No servidor sem tela, transfira o arquivo por canal privado para `/var/lib/huli/google-token.json`, com proprietário `huli` e permissão 600, e configure esse caminho absoluto. Para desconectar, remova o caminho, apague o arquivo e revogue a autorização na conta Google.

Experimente `agenda Google`, `agende no Google amanhã às 15:30 reunião`, `resumir e-mails`, `rascunhe e-mail para pessoa@example.org | Reunião | Podemos conversar amanhã?`. Para entregar um texto revisado use `envie e-mail para pessoa@example.org | Assunto | Corpo`. Cada escrita abre uma prévia de uso único válida por dez minutos. O agendamento Google cria um evento de uma hora com aviso 24 h antes. O resumo usa os trechos das cinco últimas mensagens da caixa de entrada. O Ollama produz o resumo local sem ferramentas e sem reaproveitar o histórico. Com o motor de regras ou indisponibilidade do modelo, a HULI mostra os trechos.

Referências [OAuth para computador](https://developers.google.com/identity/protocols/oauth2/native-app), [eventos](https://developers.google.com/workspace/calendar/api/v3/reference/events/insert) e [permissões Gmail](https://developers.google.com/workspace/gmail/api/auth/scopes).

### WhatsApp Business • API oficial da Meta

Cadastre seu aplicativo e número na [plataforma da Meta](https://developers.facebook.com/documentation/business-messaging/whatsapp/overview/). Preencha `HULI_WA_PHONE_ID` com o ID do telefone, `HULI_WA_TOKEN` com um token autorizado para mensagens e `HULI_WA_VERSION` com a versão Graph ativa da conta. Reinicie. O comando `envie WhatsApp para +5511999999999 | Confirmo o horário` prepara uma mensagem de texto para o número internacional. Confira o destinatário e o conteúdo antes de aprovar. Use dentro da janela de atendimento permitida pela Meta. O envio de modelos pré-aprovados para iniciar conversas fica para outra fase. Aceitação da API ainda depende da entrega ao destinatário. Tarifas do provedor são independentes do orçamento da OpenAI.

Para receber textos, preencha também `HULI_WA_APP_SECRET` e `HULI_WA_VERIFY_TOKEN`, escolhendo um token de verificação próprio. Habilite a assinatura de `messages` na Meta. O endereço de retorno precisa de HTTPS público acessível pela Meta. Encaminhe exclusivamente o caminho exato `/webhooks/whatsapp` (GET de verificação e POST assinado) pelo seu proxy. Mantenha o painel e `/api/` privados na VPN. O Tailscale Serve privado atende seus dispositivos. A integração de saída funciona sem webhook.

`Resumir WhatsApp` usa os dez últimos textos recebidos desde a conexão. A caixa local mantém até cem mensagens, ignora reentregas recentes pelo ID e trata o conteúdo como dados. `Apagar mensagens WhatsApp` limpa essa caixa local. `Ajuda contas` mostra a sintaxe. Guarde o `.env`, a autorização Google, os áudios e os backups em armazenamento privado.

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

**Voz feminina Helena em português brasileiro**

1. No Windows, encerre o servidor com **Ctrl+C**. Extraia o pacote de voz em Downloads e abra `ATIVAR_VOZ_FEMININA.bat`. O pacote reconhece a instalação em `C:\huli-estudo-v1\huli-estudo-v1`. Para outro caminho, coloque o arquivo BAT e `instalar_helena.py` junto de `servidor.py` e execute o BAT.
2. A primeira ativação precisa da internet. O instalador usa o Piper do ambiente da HULI e baixa os dois arquivos do [modelo Helena de brunodbarros](https://huggingface.co/brunodbarros/piper-tts-pt_BR-helena-medium), publicado sob licença MIT. São cerca de 64 MB de voz. Ele verifica os arquivos, gera uma frase em WAV e guarda uma cópia privada `.env.antes-helena-...` antes de alterar a configuração.
3. Abra `INICIAR_HULI.bat` na instalação original, atualize a página, marque **Ouvir respostas** e mantenha **Voz padrão** se houver seletor de perfis. Experimente “Que horas são?”. O servidor sintetiza localmente as respostas do notebook e do celular.
4. A ativação manual seleciona Helena inclusive quando havia uma amostra XTTS ativa. Os perfis cadastrados continuam disponíveis no seletor. Para recuperar a voz anterior, feche o servidor e copie apenas as linhas `HULI_PIPER_MODEL`, `HULI_PIPER_BIN` e `HULI_VOICE_SAMPLE` do backup para o `.env`. Reinicie o servidor.

No Ubuntu, o complemento `sudo bash deploy/ativar-servidor.sh voz` instala a voz em `/var/lib/huli/vozes`. O atualizador geral e o complemento preservam a seleção de uma voz personalizada. Para configurar Helena manualmente, use `HULI_PIPER_MODEL` com o caminho do arquivo `pt_BR-helena-medium.onnx` e mantenha o arquivo `.onnx.json` ao lado. O modo `HULI_VOICE=browser` permite ditado local e usa o Piper configurado para responder.

**Voz personalizada local.** A integração XTTS usa mais RAM e pode demorar na CPU. Para cada pessoa que autorizar, guarde uma amostra WAV limpa em pasta privada fora da área de trabalho, com nomes separados. O perfil ativo é o caminho da amostra. Revise a licença e obtenha o [XTTS v2](https://huggingface.co/coqui/XTTS-v2) antes de usar. Armazene no mesmo diretório privado `config.json`, `model.pth`, `vocab.json` e `speakers_xtts.pth`. Em um ambiente Python 3.12 separado, instale a distribuição de CPU do PyTorch e as dependências.

```powershell
py -3.12 -m venv .voz-xtts
.\.voz-xtts\Scripts\python.exe -m pip install torch==2.7.1 torchaudio==2.7.1 --index-url https://download.pytorch.org/whl/cpu
.\.voz-xtts\Scripts\python.exe -m pip install -r requirements-xtts.txt
```

Defina `HULI_XTTS_PYTHON` com o caminho absoluto desse Python, `HULI_XTTS_MODEL` com o diretório do modelo, `HULI_VOICE_SAMPLE` com o WAV escolhido e `HULI_VOICE_CONSENT=true` apenas com autorização dessa pessoa. Reinicie a HULI. Para mudar de pessoa, redefina o consentimento e selecione o outro arquivo autorizado. Para voltar ao Piper, limpe a amostra, redefina o consentimento para `false` e reinicie. Remova gravações caso o consentimento seja retirado. A síntese acontece em processo local a cada trecho, com limite de 90 segundos. Consulte a [documentação do XTTS](https://coqui-tts.readthedocs.io/en/latest/models/xtts.html).

**Dois ou mais perfis de voz.** Depois de configurar o Python e o modelo XTTS conforme acima, mantenha `HULI_VOICE_SAMPLE` vazio para manter o Piper como padrão. Para cada locutor autorizado, grave um WAV privado de 3 a 30 segundos fora da área de trabalho. Execute no servidor onde os arquivos ficarão disponíveis, usando os nomes e caminhos reais.

```powershell
.\.venv\Scripts\python.exe cadastrar_voz.py Perfil1 C:\Vozes\pessoa1.wav
.\.venv\Scripts\python.exe cadastrar_voz.py Perfil2 C:\Vozes\pessoa2.wav
```

O comando pede confirmação individual e vincula a permissão ao conteúdo do arquivo. Entre novamente no painel e selecione a voz junto à escuta contínua. Para revogar, por exemplo, execute `.\.venv\Scripts\python.exe cadastrar_voz.py Perfil2 --remover`. A alteração vale na próxima síntese. Remova separadamente o WAV original. Uma troca no conteúdo do arquivo exige novo cadastro. No Ubuntu, configure permissões de leitura para o usuário huli e os caminhos locais correspondentes.

Referências — [Web Speech API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API/Using_the_Web_Speech_API), [captura de áudio](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia), [whisper.cpp](https://github.com/ggml-org/whisper.cpp), [eSpeak NG](https://github.com/espeak-ng/espeak-ng), [FFmpeg](https://ffmpeg.org/download.html).

## 6. API em uma página

O HTML e seus arquivos estáticos são públicos. Todas as rotas de `/api/`, inclusive saúde, exigem autenticação. No terminal ou em integrações use `Authorization: Bearer TOKEN`. No navegador, o login usa esse cabeçalho e as consultas seguintes usam o cookie de sessão e a prova no cabeçalho `X-Huli-Session`. JSON usa `Content-Type: application/json`. Os clientes devem enviar o tamanho do corpo. O servidor aceita até 128.000 bytes no JSON e 6.000.000 bytes no áudio, convertido até 45 segundos. Arquivos temporários são removidos ao concluir o processamento.

| Método e rota | Corpo ou parâmetro | Retorno |
| --- | --- | --- |
| POST /api/session | `{}` com a credencial permanente | Cookie e prova temporária para a aba |
| DELETE /api/session | Sessão ativa | Revoga a sessão e remove o cookie |
| POST /api/chat/cancel | `request_id` da geração em andamento | `cancelled` informa se a solicitação foi interrompida |
| GET /api/actions | — | Catálogo dos exemplos que o botão Ações usa |
| GET /api/topics | — | Assuntos com histórico e quantidade de trocas |
| POST /api/history | `{"topic":"Obra"}` | Até 20 trocas recentes para exibição, limitadas a 64 mil caracteres. Use nome vazio para Geral. |
| POST /api/memories/search | `{"query":"revisão","kind":"fato","pinned":false}` | Até 20 registros por página. Envie `before` com o último ID para continuar. |
| PUT /api/memories/4/pin | `{"enabled":true}` | Fixa ou desafixa a memória |
| GET /api/central | — | Sistemas, amostras e estado dos alertas |
| PUT /api/monitors | `label`, `url`, `minutes` e `expected` opcional | Configura MEDYNX ou OSSisten |
| POST /api/transcribe | WAV PCM mono 16 kHz | Só transcreve. Durante a leitura, o cliente usa `?interrupt=true` para favorecer comandos curtos de interrupção. |
| GET /api/health | — | Processo, acesso ao banco, perfil e capacidade de voz. A disponibilidade do Ollama é verificada ao conversar. |
| POST /api/chat?stream=true | Mesmo corpo do chat e `request_id` opcional de 32 dígitos hexadecimais minúsculos aleatórios para cancelar | NDJSON com uma linha por evento. `delta` traz texto provisório, `waiting` indica espera e `result` traz a resposta final completa. Trate `error` ou desconexão como interrupção e confira o estado antes de repetir uma ação. |
| POST /api/chat | `{"text":"oi","scope":"local","topic":"Obra","audio":false}` | `text`, `source` e, quando solicitado, `audio_wav` em base64 ou `audio_warning`. Pode haver `proposal` (créditos) ou `hand_proposal` (mãos ou registro local). |
| POST /api/audio | Corpo binário WAV, WebM, MP4, Ogg, FLAC ou MP3 com MIME de áudio. Opções `?scope=local&reply_audio=true&topic=Obra` | Transcrição em `transcript`, texto, origem e WAV quando disponível. Aceita só local ou private. |
| POST /api/speech | `{"text":"Olá","profile":""}` até 2.000 caracteres | Binário audio/wav do sintetizador instalado |
| POST /api/decision | `ticket` da proposta e `action` igual a `cancel`, `local` ou `public_work_confirmed` | Decisão única, restrita ao texto revisado |
| GET /api/hands/pending | — | Pedidos das mãos aguardando aprovação, com a prévia exata |
| POST /api/hands/decision | `ticket` do pedido e `action` igual a `approve` ou `refuse` | Executa só se aprovado; decisão única |
| GET /api/memories | `?limit=20&before=50` opcional | Registros em ordem decrescente de ID |
| PATCH ou DELETE /api/memories/4 | PATCH recebe `{"text":"novo conteúdo"}` | Corrige ou apaga o ID |
| DELETE /api/memories?confirm=APAGAR | Confirmação obrigatória | Quantidade de registros excluídos |
| GET /api/reminders/due | — | Até 30 avisos vencidos e pendentes |
| GET /api/usage | — | Totais, reservas e limite do mês |

Se vier `hand_proposal`, mostre a prévia integral e peça a decisão do usuário. Só então chame `/api/hands/decision`. As rotas autenticadas de edição direta do painel recebem a decisão explícita do cliente. Ao criar outro cliente, exiba o registro e peça autorização antes de chamar essas rotas.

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

### Ativar recursos no servidor particular

Primeiro instale a aplicação conforme a próxima seção. Com o Ollama e o Tailscale instalados, execute na pasta extraída os recursos que desejar. A conta da VPN pode pedir autenticação. Antes de ativar as cópias, confirme a montagem dos dois discos conforme a seção 8.

```bash
sudo bash deploy/ativar-servidor.sh voz ollama vpn
sudo bash deploy/ativar-servidor.sh backup
```

O recurso `voz` instala a transcrição e a síntese local, `ollama` baixa o modelo configurado, `vpn` ativa Tailscale Serve na porta local da HULI e `backup` testa uma cópia e habilita o timer. O serviço da HULI usa um único processo e inicia junto com o Ubuntu. Para migrar perfis e dados, transfira a base e os arquivos privados por canal seguro. Refaça caminhos absolutos de voz e contas no Ubuntu. A instalação no PC pode continuar sendo usada até a transferência.

### Aplicação e serviço

**Instalação guiada por script em Ubuntu Server 24.04 LTS.** Em uma cópia nova extraída do GitHub, instale os pré-requisitos abaixo e execute o instalador. Ele prepara a conta do serviço, os diretórios de dados, um ambiente Python e a inicialização automática. A seção de Ollama e a seção 9 completam o modelo e o acesso remoto. Para importar a memória, pare a HULI, instale o backup da base conforme indicado abaixo e inicie o serviço novamente.

```bash
sudo apt update
sudo apt install -y python3 python3-venv rsync ca-certificates curl zstd
sudo bash deploy/instalar-ubuntu.sh
```

**Instalação manual alternativa**

Copie o ZIP pelo seu meio privado de transferência para a pasta pessoal do usuário administrativo no servidor. Pelo terminal local ou SSH, execute uma vez os passos abaixo. A conta de serviço tem acesso de leitura ao código e grava em `/var/lib/huli`.

```bash
sudo apt update
sudo apt install -y python3 python3-venv unzip curl less rsync ca-certificates zstd
sudo useradd --system --user-group --home-dir /var/lib/huli --shell /usr/sbin/nologin huli
sudo install -d -o huli -g huli -m 700 /var/lib/huli
sudo install -d -m 755 /opt/huli
cd ~
unzip huli6.0-main.zip
sudo rsync -a --chown=root:root --exclude=.env --exclude=.venv --exclude=data huli6.0-main/ /opt/huli/
cd /opt/huli
sudo python3 -m venv .venv
sudo .venv/bin/python -m pip install -r requirements.txt
sudo .venv/bin/python preparar.py
sudo chown root:huli .env
sudo chmod 640 .env
sudoedit /opt/huli/.env
```

Ajuste `HULI_WORKSPACE=/var/lib/huli/area_de_trabalho` e `HULI_DB=/var/lib/huli/huli.sqlite3`. Mantenha `HULI_HOST=127.0.0.1` e `HULI_PORT=8000`. O serviço usa esses caminhos. Para mudar a pasta de dados, atualize também `ReadWritePaths` nas unidades. A configuração pode ser diferente da usada no notebook. O código é o mesmo.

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

Recomendação para a HULI 6.4.1 — **Tailscale Serve com HTTPS privado**. O servidor escuta em 127.0.0.1. A rede privada termina o HTTPS e encaminha a solicitação para a porta local. Não abra portas 8000 ou 11434 no roteador. Mantenha o Ollama restrito ao computador que roda a HULI.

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
| 2. Voz personalizada | Estude áudio PCM, síntese local, licenças e autorização de cada participante. Avalie os perfis do XTTS e a latência de cada voz, registre a autorização individual e teste a remoção da amostra. | Trocar o adaptador altera o WAV e mantém o contrato dos clientes. |
| 3. Visão | Estude captura pontual, resolução, descarte de imagens e modelos multimodais locais. Comece por objetos sobre uma mesa. | Uma foto autorizada é descrita e descartada após o pedido. |
| 4. Casa conectada | Estude MQTT ou Home Assistant, lista de dispositivos, autorização por ação, confirmação e repetição segura. Comece por um sensor e uma lâmpada. | A ação muda um único dispositivo autorizado e deixa registro sem segredos. |
| 5. Modelo e memória | Estude busca textual FTS5, avaliação de relevância, resumo local e quantização. Compare precisão e memória antes de adicionar vetores. | Perguntas antigas encontram os fatos corretos em um conjunto de testes conhecido. |
| 6. Aplicativo próprio | Estude PWA, armazenamento seguro do token, notificações, gravação e acessibilidade em Android e iOS. Acrescente perfis e isolamento antes de compartilhar o servidor. | O celular recebe um aviso com tela bloqueada e o usuário pode revogar o aparelho. |
