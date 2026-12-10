# Resumo de Tarefas de Implementação de Erros Amigáveis

As tarefas estão ordenadas por dependência. Cada uma é uma entrega funcional e incremental, com
seus próprios testes.

**Fonte dos requisitos:** `../../.mine/erros_amigaveis.md` (raiz do repositório).
**Contexto técnico geral:** `tasks/prd.md` e `tasks/techspec.md`.
Os arquivos de tarefa só referenciam esses documentos e não repetem a implementação.

## Situação atual

- `/chat`: os erros viram o envelope `ApiResponse` nos handlers globais
  (`app/api/errors/handlers.py`). `DomainError` e `Exception` retornam 500 com a mensagem em
  inglês `"An unexpected error occurred."`. Um payload inválido retorna o 422 padrão do FastAPI
  (`{"detail": [...]}`), e o front não consegue exibir esse corpo.
- O front (`rag-front-server2.0/.../chatbot/services/chat-error.mapper.ts`) já exibe o campo
  `message` do envelope quando o status é diferente de 0 e trata o 429 à parte.
- `/whatsapp`: quando `SearchService.search` falha em background, o
  `WhatsAppMessageService.process` só registra o log e o usuário fica **sem resposta**.

## Regras de negócio decididas

- **Mensagens:** as 5 mensagens de `../../.mine/erros_amigaveis.md`, exatamente como estão escritas,
  ficam numa constante `Final[tuple[str, ...]]`. A cada erro, uma delas é sorteada com
  `random.choice`, para a resposta não ficar engessada. As mensagens não trazem detalhe técnico nem
  instrução de como resolver.
- **Onde ficam:** num módulo novo de domínio, `app/domain/friendly_errors.py`, porque a camada de
  API (handlers) e a de aplicação (WhatsApp) usam as mesmas mensagens. O módulo expõe
  `FRIENDLY_ERROR_MESSAGES` e `pick_friendly_error_message() -> str`. **Não** há nova seção no
  `env.json`.
- **Escopo:** só as rotas `/chat` e `/whatsapp`. Os erros de `POST`/`DELETE /companies` (consumidas
  pela rag-auth) e de `/health` **não mudam**.
- **`/chat`: quais erros mudam:**
  - 500 (`DomainError` genérico e `Exception` inesperada): mensagem amigável;
  - 422 (`RequestValidationError`, payload inválido): mensagem amigável no envelope `ApiResponse`
    (hoje é o corpo padrão do FastAPI);
  - 429 (`RateLimitError`): **mantém** `RATE_LIMIT_MESSAGE`, que sugere o WhatsApp;
  - 400 (`InappropriateContentError`) e 401 (`AuthenticationError`): não mudam (não ocorrem no
    `/chat` hoje).
- **`/chat`: formato:** o status HTTP e o envelope `{status_code, message, errors}` continuam os
  mesmos, e o código em `errors` (`internal_error`, `validation_error`) continua técnico e estável.
  Só o texto de `message` muda. Não há mudança no front nem no formato SSE.
- **`/whatsapp`:** se a busca falhar em `process`, o serviço envia **uma** mensagem amigável ao
  usuário pela Evolution API (`send_text`). O webhook continua respondendo 200 na hora. Se o
  próprio envio falhar, só o log do client já existente registra o erro; não há retentativa e
  nenhuma exceção é propagada. Um payload inválido no webhook (422) **não** muda, porque não há
  usuário para responder.
- **Sem cache:** a mensagem amigável **nunca** é gravada no cache exato (Redis) nem no cache
  semântico (Postgres). Também **não** é gravada no histórico.
- **Logs:** continuam como hoje (`logger.exception` com a causa). A mensagem amigável enviada, o
  texto do usuário, o número e a `apikey` **nunca** são registrados.

## Fora de escopo

- Mudar as mensagens de rate limit, de mensagem curta, de cumprimentos e de "não encontrado".
- Tornar as mensagens configuráveis via `env.json`.
- Mudar os erros de `/companies`, `/health` ou do webhook inválido.
- Mudanças no front, no formato SSE, em SQL, no Redis ou no Pinecone.
- Erros que ocorrem durante o stream SSE (hoje o stream só emite mensagens já resolvidas).

## Tarefas

- [x] 1.0 Catálogo de mensagens amigáveis e handlers de erro do `/chat`
- [x] 2.0 Mensagem amigável no WhatsApp em caso de falha e documentação
