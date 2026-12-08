# Tarefa 2.0: Integração no `SearchService` e documentação

<critical>Ler os arquivos `../../.mine/identificar_cumprimeito/specify.md` (raiz), `tasks/cumprimentos/tasks.md`, `tasks/prd.md` e `tasks/techspec.md`, se você não ler esses arquivos sua tarefa será invalidada</critical>

## Visão Geral

Com o classificador da tarefa 1.0 pronto, esta tarefa faz o `SearchService` responder aos
cumprimentos **logo no início** do fluxo, sem consultar cache, histórico, Pinecone ou OpenAI. O
cliente recebe uma única resposta aleatória da categoria (`GREETING` ou `THANKS`), pelo mesmo
stream SSE das rotas `/chat` e `/whatsapp`. Essa resposta **não** é concatenada com
`_ANSWER_MESSAGES`.

A tarefa também atualiza a documentação que descreve o fluxo de busca.

**Depende de:** tarefa 1.0.

<skills>
### Conformidade com Skills Padrões

- `.claude/code_patterns/architecture.md` (rotas finas; a regra fica no serviço de aplicação)
- `.claude/code_patterns/python-conventions.md` (tipagem, métodos com menos de 30 linhas)
- `.claude/code_patterns/api.md` (o contrato SSE e o envelope de erro não mudam)
- `.claude/code_patterns/security.md` (não registrar o conteúdo da mensagem em logs)
- `.claude/code_patterns/testing.md`
</skills>

<requirements>
- Em `app/application/search/service.py`:
  - o `SearchService` passa a usar um `MessageClassifierService`. Como o classificador não tem
    dependências, ele pode ser criado no `__init__` do serviço **ou** recebido como parâmetro
    opcional (`message_classifier: MessageClassifierService | None = None`). Não mude
    `app/api/dependencies.py` sem necessidade, e não quebre os testes que já constroem o serviço;
  - em `search()`, **depois** de `is_short_message` e **antes** de `build_fingerprint`, chamar
    `classify(question)`. Se retornar uma categoria, registrar um log `info` com o canal e a
    categoria (sem o conteúdo) e retornar `[reply_for(category)]`;
  - nesse caso, **não** chamar `build_fingerprint`, o cache exato, o embedding, o cache semântico,
    o histórico (leitura ou gravação), o Pinecone nem a OpenAI, e **não** usar
    `_ANSWER_MESSAGES` nem `_NOT_FOUND_MESSAGES`;
  - manter `search()` com menos de 30 linhas. Se precisar, extraia um método privado pequeno, como
    `_greeting_reply`, no mesmo estilo de `_short_message_reply`;
  - atualizar a docstring do módulo, incluindo o novo passo do fluxo logo depois da mensagem curta.
- As rotas `app/api/routes/chat.py` e `app/api/routes/whatsapp.py` **não** devem precisar de
  mudança. O rate limit do `/chat` continua sendo aplicado antes do serviço.
- Não mudar os payloads, o formato SSE, `sse_response` nem os contratos públicos.
- Atualizar a documentação de funcionalidades:
  - `tasks/techspec.md`, itens 2.5 e 3.6 (onde já está descrita a mensagem curta): descrever que
    uma mensagem formada só por cumprimentos ou agradecimentos recebe uma resposta aleatória da
    categoria, sem LLM e sem `_ANSWER_MESSAGES`, e não vai para o histórico nem para os caches;
  - marcar as tarefas concluídas em `tasks/cumprimentos/tasks.md`.
</requirements>

## Subtarefas

- [x] 2.1 Disponibilizar o `MessageClassifierService` dentro do `SearchService`.
- [x] 2.2 Adicionar a verificação de cumprimento em `SearchService.search`, depois da mensagem curta.
- [x] 2.3 Atualizar a docstring do módulo `service.py`.
- [x] 2.4 Criar os testes unitários do serviço.
- [x] 2.5 Criar os testes de integração das rotas `/chat` e `/whatsapp`.
- [x] 2.6 Criar o cenário E2E.
- [x] 2.7 Atualizar `tasks/techspec.md` (itens 2.5 e 3.6).
- [x] 2.8 Rodar os testes, o lint e o type checking dentro do `.venv`.

## Detalhes de Implementação

As regras completas estão em `tasks/cumprimentos/tasks.md`, na seção "Regras de negócio
decididas", nos itens "Ponto de verificação", "Resposta ao cliente", "Sem cache", "Histórico",
"Rate limit" e "Logs". O retorno usa o mesmo tipo de hoje (`list[str]`), então a camada SSE
(`app/api/patterns/streaming.py`) emite um único evento sem nenhuma alteração. O fluxo da mensagem
curta (`_short_message_reply`) é a referência direta: o cumprimento segue o mesmo formato.

## Critérios de Sucesso

- Para `"oi"` e `"bom dia!"`, `search()` retorna uma lista com 1 item, e esse item pertence às
  respostas de `GREETING`.
- Para `"obrigado"` e `"valeu"`, `search()` retorna uma lista com 1 item, e esse item pertence às
  respostas de `THANKS`.
- Nenhum desses retornos contém um texto de `_ANSWER_MESSAGES` ou de `_NOT_FOUND_MESSAGES`.
- Para um cumprimento, os mocks de OpenAI, Pinecone, Redis (histórico e cache) e cache semântico
  **não** são chamados.
- Uma mensagem curta (`"..."`) continua recebendo `_INVALID_MESSAGE_RESPONSES`, e o classificador
  não altera esse comportamento.
- Para `"oi, quero uma pizzaria"`, o fluxo RAG atual é executado normalmente, e os testes
  existentes de `tests/unit/search/test_search_service.py` continuam passando sem alteração.
- `POST /chat` e `POST /whatsapp` com um cumprimento retornam `200`, `text/event-stream` e
  exatamente um evento `data: {"message": "<resposta da categoria>"}`.
- Nenhum log contém o texto da mensagem recebida.
- A suíte completa passa, sem erros de lint e de type checking.

## Testes da Tarefa

- [x] Testes de unidade: em `tests/unit/search/test_search_service.py`:
  - um teste parametrizado com cumprimentos e agradecimentos, que verifica o retorno de 1 item da
    categoria correta;
  - asserções `assert_not_called` / `assert_not_awaited` para OpenAI, Pinecone, histórico, cache
    exato e cache semântico;
  - um teste que garante que o resultado não contém itens de `_ANSWER_MESSAGES`;
  - um caso misto (`"oi, quero uma pizzaria"`), que verifica que o fluxo normal continua sendo
    executado;
  - um caso de mensagem curta, que verifica que a ordem das verificações foi mantida.
- [x] Testes de integração: em `tests/integration/api/test_search_api.py`:
  - `/chat` e `/whatsapp` com um cumprimento: status, `media_type`, quantidade de eventos e texto
    pertencente às respostas da categoria;
  - o rate limit do `/chat` continua contando os cumprimentos.
- [x] Testes E2E: em `tests/integration/api/test_e2e_flows.py`, adicionar um cenário de cumprimento
  (`"oi"`), seguido de uma mensagem válida e de um agradecimento (`"obrigado"`) do mesmo usuário. O
  histórico só pode conter o turno da mensagem válida.

<critical>SEMPRE CRIE E EXECUTE OS TESTES DA TAREFA ANTES DE CONSIDERÁ-LA FINALIZADA</critical>

## Arquivos relevantes

- `app/application/search/service.py`
- `app/application/text_processing/__init__.py` (somente leitura: origem do classificador)
- `app/api/dependencies.py` (somente leitura, a não ser que o classificador seja injetado)
- `app/api/routes/chat.py` e `app/api/routes/whatsapp.py` (somente leitura: não devem mudar)
- `app/api/patterns/streaming.py` (somente leitura)
- `tests/unit/search/test_search_service.py`
- `tests/integration/api/test_search_api.py`
- `tests/integration/api/test_e2e_flows.py`
- `tasks/techspec.md`
- `tasks/cumprimentos/tasks.md`
