# Tarefa 5.0: Orquestração do atendimento e refatoração da rota `/whatsapp`

<critical>Ler os arquivos `../../.mine/chat-by-whatsapp/chat-por-whatsapp.md`, `tasks/chat-by-whatsapp/tasks.md`, `tasks/prd.md` e `tasks/techspec.md`, se você não ler esses arquivos sua tarefa será invalidada</critical>

## Visão Geral

Junta as peças das tarefas 1.0 a 4.0. Um novo serviço de aplicação (`WhatsAppMessageService`)
decide se a mensagem deve ser processada, deduplica, chama o RAG (`SearchService.search`) e envia
cada mensagem da resposta pela EvolutionAPI. A rota `search_whatsapp` passa a receber o webhook,
responder `200` imediatamente e agendar esse processamento em background. A resposta da rota
**deixa de ser SSE**.

<skills>
### Conformidade com Skills Padrões

- `.claude/code_patterns/architecture.md` (rota fina; orquestração na aplicação)
- `.claude/code_patterns/api.md` (envelope `ApiResponse`, status codes)
- `.claude/code_patterns/python-conventions.md` (async, tipagem, métodos < 30 linhas)
- `.claude/code_patterns/error-handling.md` (falhas em background logadas, nunca silenciosas)
- `.claude/code_patterns/security.md` (nunca logar `apikey`, texto ou número)
- `.claude/code_patterns/testing.md`
</skills>

<requirements>
- Novo pacote `app/application/whatsapp/` com `WhatsAppMessageService`, recebendo no construtor
  `SearchService`, `EvolutionApiClient` e `InMemoryProcessedMessageRegistry`.
- Método `async accept(payload: WhatsAppSearchPayload) -> bool` (chamado na rota, rápido):
  - `payload.should_process` falso → log do motivo e `False`;
  - `registry.mark_if_new(payload.message_id)` falso → log "mensagem duplicada" (prefixo de 8
    caracteres do id) e `False`;
  - caso contrário `True`.
- Método `async process(payload: WhatsAppSearchPayload) -> None` (executado em background):
  - `messages = await search_service.search(HistoryChannel.WHATSAPP, payload.number, payload.text)`;
  - para cada item, em ordem: `await client.send_text(payload.instance,
    payload.apikey.get_secret_value(), payload.number, item)`;
  - envio com falha (`False`) é logado pelo cliente; o serviço segue para o próximo item;
  - qualquer exceção do `search` → `logger.exception` e encerra sem enviar nada (nunca propaga).
- Rota `search_whatsapp` em `app/api/routes/whatsapp.py`:
  - recebe `payload: WhatsAppSearchPayload`, `background_tasks: BackgroundTasks` e o serviço via
    `Depends`;
  - se `await service.accept(payload)` → `background_tasks.add_task(service.process, payload)`;
  - sempre responde `200` com o envelope padrão `ApiResponse` (sem dados sensíveis);
  - remover `StreamingResponse`, `sse_response` e `SSE_OPENAPI_RESPONSES` **desta rota**
    (o módulo de streaming continua sendo usado pelo chat online);
  - atualizar a docstring do módulo.
- `app/api/dependencies.py`:
  - `_evolution_client()` e `_processed_message_registry()` com `@lru_cache` (o registro **precisa**
    ser único por processo para a deduplicação funcionar);
  - `get_whatsapp_message_service()` reaproveitando `get_search_service()`.
- `SearchService` **não** é alterado.
</requirements>

## Subtarefas

- [x] 5.1 Criar `app/application/whatsapp/service.py` com `accept` e `process`, e o `__init__.py`.
- [x] 5.2 Registrar os providers em `app/api/dependencies.py`.
- [x] 5.3 Refatorar `search_whatsapp` para webhook + `BackgroundTasks` + `ApiResponse`.
- [x] 5.4 Testes de unidade do `WhatsAppMessageService` (dependências simuladas).
- [x] 5.5 Atualizar os testes de API/E2E existentes que chamam `/whatsapp` com o payload antigo
  (`tests/integration/api/test_e2e_flows.py`, `tests/integration/api/test_search_api.py`).
- [x] 5.6 Testes de integração da rota com o payload da spec.

## Detalhes de Implementação

- Fluxo completo e regras: `tasks/chat-by-whatsapp/tasks.md`, "Regras de negócio decididas".
- Pipeline RAG: `app/application/search/service.py` (`search` devolve `list[str]`).
- Envelope de resposta e handlers globais: `app/api/patterns/` e `app/api/errors/`.
- Payload de exemplo para os testes: `chat-por-whatsapp.md`, seção 1.

## Critérios de Sucesso

- Um webhook de texto válido gera uma chamada `search` e um `send_text` por mensagem, na ordem.
- O mesmo webhook enviado duas vezes em 5 minutos gera apenas um processamento.
- Webhooks ignorados (evento diferente, `fromMe`, grupo, sem texto) respondem `200` e não chamam
  `search` nem `send_text`.
- Falha no `search` ou no envio não derruba a aplicação e gera log de erro.
- A rota responde sem aguardar o RAG.
- Todos os testes que já existiam continuam passando (após ajuste do payload na rota `/whatsapp`).

## Testes da Tarefa

- [x] Testes de unidade (`tests/unit/whatsapp/test_whatsapp_message_service.py`):
  - `accept` falso para mensagem ignorada e para id duplicado; verdadeiro para mensagem nova;
  - `process` chama `search` com `HistoryChannel.WHATSAPP`, número e texto corretos;
  - `process` chama `send_text` uma vez por item, na ordem, com instância e `apikey` do payload;
  - um `send_text` com `False` não interrompe os seguintes;
  - exceção no `search` → log de erro, nenhum `send_text`, sem exceção propagada.
- [x] Testes de integração (`tests/integration/api/test_whatsapp_api.py`), com `TestClient` e
  `dependency_overrides` (search e cliente EvolutionAPI simulados):
  - payload da spec → `200` e um envio por mensagem;
  - mesmo payload duas vezes → apenas um processamento;
  - `fromMe`, grupo, evento diferente e sem texto → `200` sem processamento;
  - payload inválido (sem `data.key`) → `422` no envelope padrão.
- [x] Testes E2E: ajustar o fluxo WhatsApp em `tests/integration/api/test_e2e_flows.py` para o novo
  payload, verificando que o histórico é gravado no canal `WHATSAPP` e que o envio foi chamado.

<critical>SEMPRE CRIE E EXECUTE OS TESTES DA TAREFA ANTES DE CONSIDERÁ-LA FINALIZADA</critical>

## Arquivos relevantes

- `app/application/whatsapp/__init__.py`
- `app/application/whatsapp/service.py`
- `app/api/routes/whatsapp.py`
- `app/api/dependencies.py`
- `app/application/search/service.py` (somente leitura)
- `tests/unit/whatsapp/test_whatsapp_message_service.py`
- `tests/integration/api/test_whatsapp_api.py`
- `tests/integration/api/test_e2e_flows.py`
- `tests/integration/api/test_search_api.py`
