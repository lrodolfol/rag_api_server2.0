# Tarefa 1.0: Catálogo de mensagens amigáveis e handlers de erro do `/chat`

<critical>Ler os arquivos `../../.mine/erros_amigaveis.md` (raiz), `tasks/erros-amigaveis/tasks.md`, `tasks/prd.md` e `tasks/techspec.md`, se você não ler esses arquivos sua tarefa será invalidada</critical>

## Visão Geral

Hoje, quando o `/chat` falha, o usuário recebe `"An unexpected error occurred."` (500) ou o corpo
padrão do FastAPI (422), que o front não consegue exibir. Esta tarefa cria o catálogo de
mensagens amigáveis e faz os handlers globais usarem uma dessas mensagens, sorteada, **apenas**
nas respostas de erro do `/chat`. O status HTTP e o envelope `ApiResponse` não mudam.

<skills>
### Conformidade com Skills Padrões

- `.claude/code_patterns/architecture.md` (mensagens no domínio; handlers na camada de API)
- `.claude/code_patterns/error-handling.md` (nada de detalhe interno exposto; logs mantidos)
- `.claude/code_patterns/api.md` (envelope `ApiResponse` e status HTTP preservados)
- `.claude/code_patterns/python-conventions.md` (tipagem, constantes `Final`, métodos com menos de 30 linhas)
- `.claude/code_patterns/testing.md`
</skills>

<requirements>
- Criar `app/domain/friendly_errors.py` com:
  - `FRIENDLY_ERROR_MESSAGES: Final[tuple[str, ...]]` com as 5 mensagens de
    `../../.mine/erros_amigaveis.md`, exatamente como estão escritas;
  - `pick_friendly_error_message() -> str`, que retorna `random.choice(FRIENDLY_ERROR_MESSAGES)`.
- Exportar `FRIENDLY_ERROR_MESSAGES` e `pick_friendly_error_message` em `app/domain/__init__.py`
  (atualizar `__all__`).
- Em `app/api/errors/handlers.py`:
  - criar um helper pequeno que diz se a request é do chat (por exemplo,
    `_is_chat_request(request: Request) -> bool`, comparando `request.url.path` com `"/chat"`);
  - `_handle_domain_error` e `_handle_unexpected_error`: se a request é do chat, usar
    `pick_friendly_error_message()` como `message`. Nas outras rotas, manter
    `INTERNAL_ERROR_MESSAGE`. O status (500), o código `internal_error` e o `logger.exception`
    continuam iguais;
  - registrar um handler para `RequestValidationError` (`fastapi.exceptions`): no `/chat`, retornar
    422 com o envelope, a mensagem amigável e o código `validation_error` (constante `Final`). Nas
    outras rotas, delegar para `fastapi.exception_handlers.request_validation_exception_handler`,
    para que `/companies` e `/whatsapp` mantenham o corpo 422 atual;
  - **não** mudar os handlers de `RateLimitError`, `InappropriateContentError` e
    `AuthenticationError`;
  - atualizar a docstring do módulo.
- Não mudar `app/api/routes/chat.py`, o formato SSE nem o front.
</requirements>

## Subtarefas

- [x] 1.1 Criar `app/domain/friendly_errors.py` e exportar em `app/domain/__init__.py`.
- [x] 1.2 Criar o helper que identifica a request do `/chat`.
- [x] 1.3 Usar a mensagem amigável em `_handle_domain_error` e `_handle_unexpected_error` só no `/chat`.
- [x] 1.4 Criar e registrar o handler de `RequestValidationError` (amigável no `/chat`, padrão do FastAPI nas outras rotas).
- [x] 1.5 Criar os testes unitários.
- [x] 1.6 Criar os testes de integração da API.
- [x] 1.7 Rodar os testes, o lint e o type checking dentro do `.venv`.

## Detalhes de Implementação

As regras completas estão em `tasks/erros-amigaveis/tasks.md`, nas seções "Regras de negócio
decididas" e "Fora de escopo".

Dicas:
- Ao registrar `Exception`, o Starlette usa o `ServerErrorMiddleware`, mas a `request` continua
  disponível no handler. Por isso, `request.url.path` funciona nos dois handlers de 500.
- Hoje os handlers recebem `_: Request`. Renomeie o parâmetro para `request` apenas nos handlers
  que passam a usá-lo.
- Para escolher a mensagem, um helper como `_internal_error_message(request) -> str` evita repetir
  o `if` nos dois handlers.
- Nos testes, para não depender do sorteio, verifique se `message` **pertence** a
  `FRIENDLY_ERROR_MESSAGES`. Também é possível usar `monkeypatch` em `random.choice`.
- Para forçar um 500 no `/chat` nos testes de integração, sobrescreva a dependência
  `get_search_service` (`app.dependency_overrides`) com um fake que lança `RuntimeError` ou
  `VectorRepositoryError`. Use o mesmo padrão de `tests/integration/api/test_search_api.py`.
  Lembre que o `TestClient` precisa de `raise_server_exceptions=False` para devolver o 500.

## Critérios de Sucesso

- `/chat` com falha inesperada ou `DomainError` genérico → 500, `errors == ["internal_error"]` e
  `message` em `FRIENDLY_ERROR_MESSAGES`.
- `/chat` com payload inválido (por exemplo, sem `message`) → 422, envelope `ApiResponse`,
  `errors == ["validation_error"]` e `message` em `FRIENDLY_ERROR_MESSAGES`.
- `/chat` acima do limite → 429 com `RATE_LIMIT_MESSAGE` (inalterado).
- `/companies` com falha → 500 com `"An unexpected error occurred."` (inalterado), e um payload
  inválido em `/companies` ou `/whatsapp` → o 422 padrão do FastAPI (inalterado).
- Nenhuma resposta de erro expõe stack trace, nome de exceção ou detalhe de provedor.
- A suíte completa passa, sem erros de lint e de type checking.

## Testes da Tarefa

- [x] Testes de unidade:
  - `tests/unit/domain/test_friendly_errors.py`: o catálogo tem as 5 mensagens do `.mine`, e
    `pick_friendly_error_message` sempre retorna um item do catálogo (parametrizado ou com
    `monkeypatch`);
  - `tests/unit/api/test_error_handlers.py` (novo): o helper de rota identifica `/chat` e rejeita
    `/companies`, `/whatsapp` e `/chatbot`. Os handlers de 500 e 422 retornam a mensagem certa para
    cada rota.
- [x] Testes de integração: em `tests/integration/api/test_search_api.py` (ou num arquivo novo na
  mesma pasta), cobrir via `TestClient` os 500, 422 e 429 do `/chat`. Também cobrir o 500 de
  `/companies` e o 422 de `/whatsapp`, que não devem mudar.
- [ ] Testes E2E: não se aplica.

<critical>SEMPRE CRIE E EXECUTE OS TESTES DA TAREFA ANTES DE CONSIDERÁ-LA FINALIZADA</critical>

## Arquivos relevantes

- `app/domain/friendly_errors.py` (novo)
- `app/domain/__init__.py`
- `app/api/errors/handlers.py`
- `app/infrastructure/rate_limit/limiter.py` (somente leitura: `RATE_LIMIT_MESSAGE`)
- `app/api/routes/chat.py` (somente leitura)
- `tests/unit/domain/test_friendly_errors.py` (novo)
- `tests/unit/api/test_error_handlers.py` (novo)
- `tests/integration/api/test_search_api.py`
