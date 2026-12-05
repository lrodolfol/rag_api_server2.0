# Tarefa 2.0: Validação do `x-api-key` nas rotas de `/companies`

<critical>Ler os arquivos `.mine/autenticacao/autenticacao.md`, `tasks/autenticacao/tasks.md`, `tasks/prd.md` e `tasks/techspec.md`, se você não ler esses arquivos sua tarefa será invalidada</critical>

## Visão Geral

Hoje qualquer pessoa pode chamar `POST /companies` e `DELETE /companies`. Esta tarefa exige o
header `x-api-key` nessas duas rotas e compara o valor com `RAG_API_KEY` (configurado na tarefa
1.0). Quando a chave falta ou está errada, a API responde 401 com o envelope padrão e não executa
nada.

Depois disso, o `user_code` do corpo passa a identificar o cliente com segurança, porque a chamada
veio do `rag-auth`.

**Depende da tarefa 1.0.**

<skills>
### Conformidade com Skills Padrões

- `.claude/code_patterns/security.md` (nunca logar a chave; tratar input externo como não confiável)
- `.claude/code_patterns/error-handling.md` (exceção de domínio + handler global, sem vazar detalhes)
- `.claude/code_patterns/api.md` (envelope `ApiResponse`, rotas finas)
- `.claude/code_patterns/architecture.md` (validação HTTP na camada `app/api`)
- `.claude/code_patterns/python-conventions.md`
- `.claude/code_patterns/testing.md`
</skills>

<requirements>
- Criar a exceção de domínio `AuthenticationError(DomainError)` em `app/domain/exceptions.py` e
  exportá-la em `app/domain/__init__.py`.
- Registrar um handler em `app/api/errors/handlers.py` que transforma `AuthenticationError` em
  **401** com o envelope `ApiResponse`, mensagem genérica e código `unauthorized`. Registrar esse
  handler **antes** do handler genérico de `DomainError`, como já é feito com `RateLimitError`.
- Criar uma dependência FastAPI assíncrona (por exemplo `require_api_key`) na camada `app/api`
  (por exemplo em `app/api/security.py` ou em `app/api/dependencies.py`) que:
  - lê o header `x-api-key` com `fastapi.Header`;
  - recebe a configuração da chave por uma dependência própria (por exemplo `get_auth_config`),
    para que os testes possam sobrescrevê-la com `app.dependency_overrides` sem carregar o
    `env.json` real;
  - compara os valores com `hmac.compare_digest`;
  - lança `AuthenticationError` quando o header está ausente, vazio ou diferente;
  - registra um log de aviso de recusa **sem** o valor recebido, sem a chave e sem `user_code`.
- Aplicar a dependência **só** no router de `app/api/routes/registration.py`, por exemplo com
  `APIRouter(tags=["registration"], dependencies=[Depends(require_api_key)])`. As assinaturas e os
  corpos dos handlers não mudam.
- **Não** alterar `/health`, `/chat`, o webhook do WhatsApp, o `Dockerfile` nem o CORS.
- **Não** ler nem validar o header `Authorization`.
- Atualizar os testes existentes que chamam `/companies` para enviarem uma chave válida (por
  exemplo com uma fixture que sobrescreve a dependência da chave e um header padrão no
  `TestClient`). Não remova cenários existentes.
- Atualizar a docstring de `registration.py` e do `handlers.py` para citar a autenticação.
</requirements>

## Subtarefas

- [x] 2.1 Criar `AuthenticationError` e exportá-la.
- [x] 2.2 Criar o handler 401 e registrá-lo antes do handler de `DomainError`.
- [x] 2.3 Criar a dependência da configuração da chave e a dependência `require_api_key`.
- [x] 2.4 Aplicar a dependência ao router de `registration.py`.
- [x] 2.5 Ajustar os testes existentes de `/companies` para enviarem a chave.
- [x] 2.6 Criar os testes unitários, de integração e E2E.
- [x] 2.7 Rodar os testes, o lint e o type checking dentro do `.venv`.

## Detalhes de Implementação

As regras de status, ordem, logs e escopo estão em `tasks/autenticacao/tasks.md`, seção "Regras de
negócio decididas". Siga o padrão já usado para `RateLimitError` em `app/api/errors/handlers.py`
(exceção de domínio com mensagem segura e um `_envelope` com status e código próprios).

Como a dependência fica no router, o FastAPI a resolve antes de chamar o handler. Assim, uma chamada
sem chave válida não chega a `RegistrationService.register` nem a `DeletionService.delete`.

Use `get_secret_value()` só no ponto da comparação. Não guarde o valor em variáveis de módulo nem o
coloque em mensagens.

## Critérios de Sucesso

- `POST /companies` e `DELETE /companies` com `x-api-key` correta mantêm o comportamento atual
  (201 e 200).
- Sem o header, com header vazio ou com valor errado, as duas rotas respondem **401** com
  `{"status_code": 401, "message": <genérica>, "errors": ["unauthorized"]}` e o serviço **não** é
  chamado.
- O header `Authorization` não muda o resultado: ausente ou com qualquer valor, só a `x-api-key`
  decide.
- `GET /health`, `POST /chat` e o webhook do WhatsApp continuam respondendo sem `x-api-key`.
- Corpo sem `user_code` (ou com `user_code` vazio) continua respondendo 422 quando a chave é válida.
- Nenhum log contém o valor da chave (verificar com `caplog`).
- A suíte completa passa, sem erros de lint e de type checking.

## Testes da Tarefa

- [x] Testes de unidade: testar `require_api_key` isoladamente (chave correta não lança; ausente,
  vazia e errada lançam `AuthenticationError`) e verificar com `caplog` que o valor recebido e a
  chave não aparecem no log. Testar que `AuthenticationError` é uma `DomainError` em
  `tests/unit/domain/test_exceptions.py`.
- [x] Testes de integração: em `tests/integration/api/` (por exemplo um novo
  `test_authentication_api.py`), usar `TestClient` com os serviços falsos já existentes e validar,
  para `POST` e `DELETE /companies`: 401 sem header, 401 com chave errada, sucesso com a chave certa,
  serviço não chamado nos casos de 401, `Authorization` ignorado e 422 sem `user_code`. Validar
  também que `/health` responde 200 sem header.
- [x] Testes E2E: em `tests/integration/api/test_e2e_flows.py`, garantir que o fluxo de cadastro e
  exclusão funciona com a chave e é bloqueado sem ela.

<critical>SEMPRE CRIE E EXECUTE OS TESTES DA TAREFA ANTES DE CONSIDERÁ-LA FINALIZADA</critical>

## Arquivos relevantes

- `app/domain/exceptions.py`
- `app/domain/__init__.py`
- `app/api/errors/handlers.py`
- `app/api/dependencies.py` (ou o novo `app/api/security.py`)
- `app/api/routes/registration.py`
- `tests/unit/domain/test_exceptions.py`
- `tests/unit/api/` (novo teste da dependência)
- `tests/integration/api/test_registration_api.py`
- `tests/integration/api/test_deletion_api.py`
- `tests/integration/api/test_e2e_flows.py`
- `tests/integration/api/test_authentication_api.py` (novo)
