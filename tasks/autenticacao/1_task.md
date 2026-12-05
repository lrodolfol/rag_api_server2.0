# Tarefa 1.0: Configuração da chave `RAG_API_KEY`

<critical>Ler os arquivos `.mine/autenticacao/autenticacao.md`, `tasks/autenticacao/tasks.md`, `tasks/prd.md` e `tasks/techspec.md`, se você não ler esses arquivos sua tarefa será invalidada</critical>

## Visão Geral

A API precisa conhecer a chave que o `rag-auth` envia no header `x-api-key`. Esta tarefa coloca
essa chave na configuração tipada da aplicação, lendo o valor da variável de ambiente
`RAG_API_KEY`. Se ela não existir, a aplicação não inicia.

Esta tarefa **não** valida nenhuma requisição. Ela só entrega a configuração, já testada. A tarefa
2.0 usa essa configuração nas rotas.

<skills>
### Conformidade com Skills Padrões

- `.claude/code_patterns/security.md` (segredo só em variável de ambiente e nunca em log)
- `.claude/code_patterns/architecture.md` (configuração fica em `app/infrastructure/config`)
- `.claude/code_patterns/python-conventions.md` (tipagem, `SecretStr`, constantes `Final`)
- `.claude/code_patterns/testing.md`
</skills>

<requirements>
- Criar o modelo `AuthConfig` em `app/infrastructure/config/models.py`, com:
  - `api_key: SecretStr`, o valor de `RAG_API_KEY`;
  - `header_name: str`, o nome do header (`"x-api-key"`). Esse valor é dinâmico e não sensível,
    então vem do `env.json`.
- Adicionar o campo `auth: AuthConfig` em `AppConfig`.
- Registrar `("auth", "api_key"): "RAG_API_KEY"` em `SECRET_ENV_VARS`
  (`app/infrastructure/config/loader.py`).
- Adicionar a seção `"auth": {"header_name": "x-api-key"}` em **todos** os ambientes de
  `env.json` e de `env.example.json`. **Não** colocar a chave no arquivo.
- Adicionar `RAG_API_KEY=""` no `.env.example`. **Nunca** commitar um valor real.
- Exportar `AuthConfig` em `app/infrastructure/config/__init__.py` (atualizar `__all__`).
- Atualizar a docstring do módulo `models.py` para citar a nova seção.
- O valor da chave nunca aparece em log, `repr` ou mensagem de erro. O `SecretStr` já garante isso,
  então não converta o valor para `str` fora do ponto de comparação (tarefa 2.0).
</requirements>

## Subtarefas

- [x] 1.1 Criar `AuthConfig` e o campo `auth` em `AppConfig`.
- [x] 1.2 Registrar `RAG_API_KEY` em `SECRET_ENV_VARS`.
- [x] 1.3 Atualizar `env.json`, `env.example.json` e `.env.example`.
- [x] 1.4 Exportar `AuthConfig` no pacote de configuração.
- [x] 1.5 Atualizar os testes que montam `AppConfig` ou dicionários de configuração para incluir
  a seção `auth` e a variável `RAG_API_KEY`.
- [x] 1.6 Criar os testes unitários e de integração.
- [x] 1.7 Rodar os testes, o lint e o type checking dentro do `.venv`.

## Detalhes de Implementação

Siga o mesmo padrão dos outros segredos (por exemplo `("redis", "password"): "REDIS_PASSWORD"`).
O loader já falha com `ConfigError` quando a seção não existe no arquivo ou quando a variável está
ausente ou vazia, então não é preciso criar uma validação nova. As regras estão em
`tasks/autenticacao/tasks.md`, seção "Regras de negócio decididas".

Atenção: `env.json` tem caracteres acentuados. Abra e salve o arquivo em UTF-8.

## Critérios de Sucesso

- Com `RAG_API_KEY` definida, `get_config().auth.api_key.get_secret_value()` retorna o valor da
  variável e `get_config().auth.header_name` retorna `"x-api-key"`.
- Sem `RAG_API_KEY` (ou com valor vazio), `get_config()` lança `ConfigError` citando o **nome** da
  variável, nunca um valor.
- `repr(config.auth)` não mostra o valor da chave.
- Nenhum valor real de chave aparece em `env.json`, `env.example.json`, `.env.example` ou nos testes
  (use valores falsos como `"test-api-key"`).
- A suíte completa passa, sem erros de lint e de type checking.

## Testes da Tarefa

- [x] Testes de unidade: em `tests/unit/config/test_models.py`, validar `AuthConfig` (valor
  mascarado no `repr`) e que `AppConfig` sem a seção `auth` é rejeitado. Em
  `tests/unit/config/test_loader.py`, validar que `RAG_API_KEY` é injetada e que a ausência dela
  gera `ConfigError`.
- [x] Testes de integração: em `tests/integration/config/test_config_integration.py`, carregar um
  arquivo de configuração completo com a seção `auth` e `RAG_API_KEY` definida via `monkeypatch`, e
  validar o resultado de `get_config()` (lembre de chamar `get_config.cache_clear()`).
- [ ] Testes E2E: não se aplica. O fluxo HTTP é coberto na tarefa 2.0.

<critical>SEMPRE CRIE E EXECUTE OS TESTES DA TAREFA ANTES DE CONSIDERÁ-LA FINALIZADA</critical>

## Arquivos relevantes

- `app/infrastructure/config/models.py`
- `app/infrastructure/config/loader.py`
- `app/infrastructure/config/__init__.py`
- `env.json`
- `env.example.json`
- `.env.example`
- `tests/unit/config/test_models.py`
- `tests/unit/config/test_loader.py`
- `tests/integration/config/test_config_integration.py`
