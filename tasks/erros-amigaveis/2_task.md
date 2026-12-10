# Tarefa 2.0: Mensagem amigável no WhatsApp em caso de falha e documentação

<critical>Ler os arquivos `../../.mine/erros_amigaveis.md` (raiz), `tasks/erros-amigaveis/tasks.md`, `tasks/prd.md` e `tasks/techspec.md`, se você não ler esses arquivos sua tarefa será invalidada</critical>

## Visão Geral

Hoje, quando a busca de uma mensagem do WhatsApp falha em background, o
`WhatsAppMessageService.process` só registra o log, e o usuário fica sem resposta. Esta tarefa faz
o serviço enviar **uma** mensagem amigável do catálogo da tarefa 1.0 pela Evolution API. A
mensagem nunca vai para cache nem para o histórico. A tarefa também atualiza a documentação.

**Depende de:** tarefa 1.0 (`pick_friendly_error_message`).

<skills>
### Conformidade com Skills Padrões

- `.claude/code_patterns/architecture.md` (rota fina; a regra fica no serviço de aplicação)
- `.claude/code_patterns/error-handling.md` (a falha não é engolida em silêncio: log + aviso ao usuário)
- `.claude/code_patterns/security.md` (não registrar texto, número, `apikey` nem a mensagem enviada)
- `.claude/code_patterns/python-conventions.md` (tipagem, métodos com menos de 30 linhas)
- `.claude/code_patterns/testing.md`
</skills>

<requirements>
- Em `app/application/whatsapp/service.py`, no `except` de `process`:
  - manter o `logger.exception("WhatsApp search failed: ...")`;
  - enviar `[pick_friendly_error_message()]` com o `_send_all` que já existe (ou com uma única
    chamada a `send_text`) e depois retornar;
  - o envio da mensagem amigável **não** pode propagar exceção. Hoje `EvolutionApiClient.send_text`
    já registra e absorve as falhas. Confirme isso lendo o client. Se não for assim, proteja o
    envio para que `process` nunca lance exceção;
  - manter `process` com menos de 30 linhas. Se precisar, extraia um método privado, como
    `_send_friendly_error(payload)`.
- A mensagem amigável **não** passa pelo `SearchService`. Assim, ela não é gravada no cache exato,
  no cache semântico nem no histórico.
- `accept`, a rota `app/api/routes/whatsapp.py` e o 422 do webhook **não** mudam.
- Atualizar a documentação:
  - a docstring de `app/application/whatsapp/service.py` (a falha agora gera um aviso ao usuário);
  - `CLAUDE.md` do repositório, se ele descrever o fluxo de erros. Caso contrário, não há mudança.
- Marcar as tarefas 1.0 e 2.0 como concluídas em `tasks/erros-amigaveis/tasks.md` ao final.
</requirements>

## Subtarefas

- [x] 2.1 Ler `EvolutionApiClient.send_text` e confirmar como ele trata as falhas de envio.
- [x] 2.2 Enviar a mensagem amigável no `except` de `process`.
- [x] 2.3 Atualizar as docstrings e a documentação.
- [x] 2.4 Criar os testes unitários.
- [x] 2.5 Criar o teste de integração.
- [x] 2.6 Rodar a suíte completa, o lint e o type checking dentro do `.venv`.

## Detalhes de Implementação

As regras completas estão em `tasks/erros-amigaveis/tasks.md`, nas seções "Regras de negócio
decididas" e "Fora de escopo".

Dicas:
- Os testes de `tests/unit/whatsapp/test_whatsapp_message_service.py` já têm fakes do
  `SearchService` e do `EvolutionApiClient`. Reaproveite esses fakes e faça o fake da busca lançar
  uma exceção.
- Para provar que não há cache nem histórico, basta mostrar que, na falha, nada além de
  `send_text` é chamado. O fake da busca é o único ponto que toca os caches.

## Critérios de Sucesso

- Quando a busca lança qualquer exceção, `send_text` é chamado **uma vez**, com a mesma instância,
  a mesma `apikey` e o mesmo número do payload, e com um texto de `FRIENDLY_ERROR_MESSAGES`.
- Se `send_text` também falhar, `process` não lança exceção.
- No caminho de sucesso, o comportamento é o de hoje (as mesmas mensagens, na mesma ordem).
- Os logs não contêm a mensagem amigável, o texto do usuário, o número nem a `apikey`.
- A suíte completa passa, sem erros de lint e de type checking.

## Testes da Tarefa

- [x] Testes de unidade: em `tests/unit/whatsapp/test_whatsapp_message_service.py`:
  - a busca falha → uma única chamada a `send_text`, com a mensagem pertencendo a
    `FRIENDLY_ERROR_MESSAGES`;
  - a busca falha e `send_text` também falha → `process` retorna sem exceção;
  - o caminho de sucesso continua igual (teste existente).
- [x] Testes de integração: em `tests/integration/api/test_whatsapp_api.py`, com o `SearchService`
  sobrescrito para falhar, o webhook responde 200 e o client da Evolution (fake) recebe uma
  mensagem amigável.
- [ ] Testes E2E: não se aplica.

<critical>SEMPRE CRIE E EXECUTE OS TESTES DA TAREFA ANTES DE CONSIDERÁ-LA FINALIZADA</critical>

## Arquivos relevantes

- `app/application/whatsapp/service.py`
- `app/infrastructure/evolution/` (somente leitura: `send_text`)
- `app/domain/friendly_errors.py` (da tarefa 1.0)
- `tests/unit/whatsapp/test_whatsapp_message_service.py`
- `tests/integration/api/test_whatsapp_api.py`
- `CLAUDE.md`
