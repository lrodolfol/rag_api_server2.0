# Tarefa 1.0: Configuração da EvolutionAPI

<critical>Ler os arquivos `../../.mine/chat-by-whatsapp/chat-por-whatsapp.md`, `tasks/chat-by-whatsapp/tasks.md`, `tasks/prd.md` e `tasks/techspec.md`, se você não ler esses arquivos sua tarefa será invalidada</critical>

## Visão Geral

O envio das respostas precisa saber o host da EvolutionAPI, que muda entre DEV, UAT e PROD.
Esta tarefa cria a seção tipada `evolution_api` na configuração (`base_url` e `timeout_seconds`)
e a adiciona em `env.json` e `env.example.json`. Nenhuma lógica de envio é implementada aqui.
A `apikey` **não** entra na configuração: ela chega no payload de cada webhook.

<skills>
### Conformidade com Skills Padrões

- `.claude/code_patterns/architecture.md` (configuração isolada na camada de infraestrutura)
- `.claude/code_patterns/python-conventions.md` (tipagem, modelos Pydantic, métodos < 30 linhas)
- `.claude/code_patterns/error-handling.md` (configuração inválida falha com `ConfigError` claro)
- `.claude/code_patterns/security.md` (nenhum host ou chave fixo no código)
- `.claude/code_patterns/testing.md`
</skills>

<requirements>
- Novo modelo `EvolutionApiConfig` em `app/infrastructure/config/models.py` com
  `base_url: str` (não vazio, `Field(min_length=1)`) e `timeout_seconds: float` (maior que 0,
  `Field(gt=0)`).
- `AppConfig` ganha o campo `evolution_api: EvolutionApiConfig`.
- Exportar o modelo em `app/infrastructure/config/__init__.py`, seguindo o padrão atual.
- Adicionar a seção `evolution_api` dentro de `dev` e `prod` em `env.json` **e**
  `env.example.json`. Em `dev`, `base_url` = `http://localhost:3030` (exemplo da spec) e
  `timeout_seconds` = `10`. Em `prod`, mesmo formato (valor será ajustado quando o servidor existir).
- **Não** alterar `SECRET_ENV_VARS` (não há segredo nesta seção).
- Nenhum host da EvolutionAPI fixo no código-fonte.
</requirements>

## Subtarefas

- [x] 1.1 Criar `EvolutionApiConfig` e adicioná-lo em `AppConfig`.
- [x] 1.2 Exportar o modelo no `__init__.py` do pacote de configuração.
- [x] 1.3 Atualizar `env.json` e `env.example.json` (`dev` e `prod`).
- [x] 1.4 Atualizar as fixtures de configuração dos testes existentes (ex.: `_section` em
  `tests/unit/config/test_loader.py`, `tests/conftest.py` e qualquer fixture que monta `AppConfig`)
  para incluir a nova seção.
- [x] 1.5 Testes de unidade do modelo.
- [x] 1.6 Testes de integração do loader com os arquivos JSON reais.

## Detalhes de Implementação

- Siga o padrão de `FingerPrintConfig` e `SemanticCacheConfig` em
  `app/infrastructure/config/models.py`.
- A conversão de `ValidationError` em `ConfigError` já existe em `app/infrastructure/config/loader.py`.
- Requisito de host dinâmico: `chat-por-whatsapp.md`, seção 2 ("Mantenha o host da EvolutionAPI
  dinâmico...").

## Critérios de Sucesso

- `get_config().evolution_api` devolve valores tipados em `dev` e `prod`.
- A aplicação não sobe sem a seção, com `base_url` vazio ou com `timeout_seconds <= 0`, com mensagem clara.
- Todos os testes que já existiam continuam passando.

## Testes da Tarefa

- [x] Testes de unidade (`tests/unit/config/test_models.py` e `tests/unit/config/test_loader.py`):
  - `EvolutionApiConfig` válido.
  - Falha com campo ausente, `base_url` vazio e `timeout_seconds` igual a 0 ou negativo.
- [x] Testes de integração (`tests/integration/config/test_config_integration.py`):
  - `env.json` e `env.example.json` carregam `evolution_api` em `dev` e `prod`.
  - Seção `evolution_api` removida → `ConfigError`.
- [ ] Testes E2E: não aplicável.

<critical>SEMPRE CRIE E EXECUTE OS TESTES DA TAREFA ANTES DE CONSIDERÁ-LA FINALIZADA</critical>

## Arquivos relevantes

- `app/infrastructure/config/models.py`
- `app/infrastructure/config/__init__.py`
- `env.json`
- `env.example.json`
- `tests/conftest.py`
- `tests/unit/config/test_models.py`
- `tests/unit/config/test_loader.py`
- `tests/integration/config/test_config_integration.py`
