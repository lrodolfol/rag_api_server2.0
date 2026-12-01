# Tarefa 4.0: Deduplicação de mensagens em memória (TTL 5 min)

<critical>Ler os arquivos `../../.mine/chat-by-whatsapp/chat-por-whatsapp.md`, `tasks/chat-by-whatsapp/tasks.md`, `tasks/prd.md` e `tasks/techspec.md`, se você não ler esses arquivos sua tarefa será invalidada</critical>

## Visão Geral

A EvolutionAPI pode entregar o mesmo webhook mais de uma vez. Esta tarefa cria um registro em
memória do processo que guarda o id da mensagem (`data.key.id`) por 5 minutos e informa se ela
já foi vista, para que a mesma mensagem não seja respondida duas vezes. Esta tarefa não conecta
o registro à rota (isso é a tarefa 5.0).

<skills>
### Conformidade com Skills Padrões

- `.claude/code_patterns/architecture.md` (estado em memória na infraestrutura)
- `.claude/code_patterns/python-conventions.md` (async, tipagem, métodos < 30 linhas)
- `.claude/code_patterns/testing.md` (relógio injetado para testes determinísticos)
</skills>

<requirements>
- Novo pacote `app/infrastructure/message_dedup/` com a classe
  `InMemoryProcessedMessageRegistry` exportada no `__init__.py`.
- Construtor com `ttl_seconds: int = 300` (constante `Final` `PROCESSED_MESSAGE_TTL_SECONDS`) e
  `time_source: Callable[[], float] = time.monotonic`.
- Método assíncrono `mark_if_new(message_id: str) -> bool`:
  - retorna `True` e registra o id quando ele não existe ou já expirou;
  - retorna `False` quando o id já foi registrado dentro do TTL;
  - verificação e registro feitos de forma atômica com `asyncio.Lock`.
- Ids expirados são removidos (limpeza a cada chamada) para o dicionário não crescer sem limite.
- Sem dependência nova; sem Redis.
</requirements>

## Subtarefas

- [x] 4.1 Criar `app/infrastructure/message_dedup/registry.py` com `InMemoryProcessedMessageRegistry`.
- [x] 4.2 Exportar no `__init__.py` do pacote.
- [x] 4.3 Testes de unidade com relógio falso.
- [x] 4.4 Teste de integração de chamadas concorrentes.

## Detalhes de Implementação

- Siga o padrão de `InMemoryRateLimiter` em `app/infrastructure/rate_limit/limiter.py`
  (`time_source` injetado, `asyncio.Lock`, dicionário em memória).
- Requisito original: `chat-por-whatsapp.md`, seção 1 (id da mensagem com TTL de 5 min).

## Critérios de Sucesso

- O mesmo id dentro de 5 minutos é detectado como repetido; após 5 minutos volta a ser novo.
- Ids expirados não ficam acumulados na memória.

## Testes da Tarefa

- [x] Testes de unidade (`tests/unit/message_dedup/test_registry.py`):
  - primeiro `mark_if_new` → `True`; segundo dentro do TTL → `False`;
  - após o TTL (relógio avançado) → `True` de novo;
  - ids diferentes são independentes;
  - ids expirados são removidos do estado interno.
- [x] Testes de integração (`tests/integration/message_dedup/test_registry_integration.py`):
  várias chamadas concorrentes (`asyncio.gather`) com o mesmo id → exatamente uma devolve `True`.
- [ ] Testes E2E: não aplicável.

<critical>SEMPRE CRIE E EXECUTE OS TESTES DA TAREFA ANTES DE CONSIDERÁ-LA FINALIZADA</critical>

## Arquivos relevantes

- `app/infrastructure/message_dedup/__init__.py`
- `app/infrastructure/message_dedup/registry.py`
- `app/infrastructure/rate_limit/limiter.py` (referência de padrão)
- `tests/unit/message_dedup/test_registry.py`
- `tests/integration/message_dedup/test_registry_integration.py`
