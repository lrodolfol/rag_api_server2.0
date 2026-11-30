# Tarefa 2.0: Payload do webhook da EvolutionAPI

<critical>Ler os arquivos `../../.mine/chat-by-whatsapp/chat-por-whatsapp.md`, `tasks/chat-by-whatsapp/tasks.md`, `tasks/prd.md` e `tasks/techspec.md`, se você não ler esses arquivos sua tarefa será invalidada</critical>

## Visão Geral

Hoje o `WhatsAppSearchPayload` espera `{"number", "text", "delay", "linkPreview"}`. A EvolutionAPI
envia um webhook bem diferente (exemplo em `chat-por-whatsapp.md`, seção 1). Esta tarefa troca o
modelo para representar esse webhook e expõe, de forma tipada, os dados que o fluxo precisa:
texto, número, id da mensagem, instância, `apikey` e se a mensagem deve ou não ser processada.
Somente o domínio é alterado; a rota é ajustada na tarefa 5.0.

<skills>
### Conformidade com Skills Padrões

- `.claude/code_patterns/architecture.md` (modelos no domínio, sem imports de infraestrutura)
- `.claude/code_patterns/python-conventions.md` (tipagem, modelos Pydantic, métodos < 30 linhas)
- `.claude/code_patterns/api.md` (validação do payload na borda da API)
- `.claude/code_patterns/security.md` (`apikey` como `SecretStr`, nunca em `repr`/log)
- `.claude/code_patterns/testing.md`
</skills>

<requirements>
- Reescrever `WhatsAppSearchPayload` em `app/domain/search.py` com submodelos Pydantic apenas
  para os campos usados:
  - raiz: `event: str`, `instance: str` (não vazio), `apikey: SecretStr`, `data`;
  - `data.key`: `remote_jid` (alias `remoteJid`), `remote_jid_alt` (alias `remoteJidAlt`,
    opcional), `from_me` (alias `fromMe`), `id`;
  - `data.message`: opcional, com `conversation: str | None`.
- Campos extras do webhook (`messageContextInfo`, `status`, `date_time`, etc.) são **ignorados**
  (comportamento padrão `extra="ignore"`), não modelados.
- Propriedades/métodos tipados no modelo (nomes sugeridos):
  - `text -> str | None`: `data.message.conversation` sem espaços nas pontas, `None` se vazio;
  - `number -> str`: número sem sufixo, aplicando a regra `@lid` → `remoteJidAlt` de `tasks.md`;
  - `message_id -> str`;
  - `is_group -> bool`: `remoteJid` termina em `@g.us`;
  - `should_process -> bool`: `True` somente se `event == "messages.upsert"`, `from_me` falso,
    não é grupo e há texto (regras em "Webhooks ignorados" de `tasks.md`).
- Constantes (`"messages.upsert"`, sufixos `@s.whatsapp.net`, `@lid`, `@g.us`) como `Final`
  no módulo, sem strings mágicas espalhadas.
- O domínio **não** pode importar `httpx` nem nada de `app.infrastructure`
  (há teste em `tests/unit/domain/test_no_infrastructure_imports.py`).
- Manter a exportação em `app/domain/__init__.py` e `app/api/schemas.py`.
</requirements>

## Subtarefas

- [x] 2.1 Criar os submodelos (`key`, `message`, `data`) e reescrever `WhatsAppSearchPayload`.
- [x] 2.2 Implementar `text`, `number`, `message_id`, `is_group` e `should_process`.
- [x] 2.3 Reescrever os testes de `WhatsAppSearchPayload` em `tests/unit/domain/test_search.py`
  (os atuais testam o formato antigo).
- [x] 2.4 Teste de integração que valida o payload de exemplo completo da spec.

## Detalhes de Implementação

- Payload de exemplo e campos importantes: `chat-por-whatsapp.md`, seção 1.
- Atenção: a spec cita `apiKey`, mas no payload real o campo é `apikey` (minúsculo).
- Padrão de alias com `ConfigDict(populate_by_name=True)` já usado no modelo atual.

## Critérios de Sucesso

- O JSON de exemplo da spec é validado sem erro e devolve texto `"Paz do semhor"`, número
  `"553598509829"` e id `"AC3839886AD6C436B434B2FEDA6C70F5"`.
- `should_process` é `False` para cada um dos quatro casos ignorados.
- `apikey` não aparece no `repr` do modelo.

## Testes da Tarefa

- [x] Testes de unidade (`tests/unit/domain/test_search.py`):
  - payload válido de texto → dados extraídos corretamente;
  - `remoteJid` com `@lid` → número vem de `remoteJidAlt`;
  - `should_process` falso para: evento diferente, `fromMe` verdadeiro, grupo, sem `message`,
    `conversation` vazio/só espaços;
  - payload sem `instance`/`data.key` → `ValidationError`;
  - `apikey` mascarada no `repr`.
- [x] Testes de integração (`tests/integration/domain/`): payload completo da spec (com
  `messageContextInfo`) validado via `model_validate`.
- [ ] Testes E2E: não aplicável.

<critical>SEMPRE CRIE E EXECUTE OS TESTES DA TAREFA ANTES DE CONSIDERÁ-LA FINALIZADA</critical>

## Arquivos relevantes

- `app/domain/search.py`
- `app/domain/__init__.py`
- `app/api/schemas.py`
- `tests/unit/domain/test_search.py`
- `tests/unit/domain/test_no_infrastructure_imports.py`
- `tests/integration/domain/`
