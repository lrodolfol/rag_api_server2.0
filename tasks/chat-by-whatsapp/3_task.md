# Tarefa 3.0: Cliente de envio de mensagens da EvolutionAPI

<critical>Ler os arquivos `../../.mine/chat-by-whatsapp/chat-por-whatsapp.md`, `tasks/chat-by-whatsapp/tasks.md`, `tasks/prd.md` e `tasks/techspec.md`, se você não ler esses arquivos sua tarefa será invalidada</critical>

## Visão Geral

Cria o componente de infraestrutura que envia uma mensagem de texto para a EvolutionAPI
(`POST {base_url}/message/sendText/{instance}`), conforme o exemplo `curl` da spec (seção 2).
Ele valida se o envio deu certo e registra o erro em log quando não deu, sem lançar exceção para
quem chamou. Esta tarefa não conecta o cliente à rota (isso é a tarefa 5.0).

<skills>
### Conformidade com Skills Padrões

- `.claude/code_patterns/architecture.md` (HTTP externo somente na infraestrutura)
- `.claude/code_patterns/python-conventions.md` (async, tipagem, métodos < 30 linhas)
- `.claude/code_patterns/error-handling.md` (não engolir exceções em silêncio: logar)
- `.claude/code_patterns/security.md` (nunca logar `apikey`, texto ou número)
- `.claude/code_patterns/testing.md`
</skills>

<requirements>
- Novo pacote `app/infrastructure/evolution/` com `__init__.py` exportando o cliente.
- Classe `EvolutionApiClient` recebendo `EvolutionApiConfig` (tarefa 1.0) no construtor.
- Método assíncrono `send_text(instance: str, api_key: str, number: str, text: str) -> bool`:
  - URL: `base_url` da configuração + path fixo `"/message/sendText/{instance}"`
    (constante `Final` no módulo; tratar barra final do `base_url`);
  - headers `Content-Type: application/json` e `apikey: <api_key>`;
  - corpo JSON `{"number": number, "text": text}`;
  - timeout de `config.timeout_seconds`;
  - usa `httpx.AsyncClient` (já está no `requirements.txt`; **não** adicionar dependência),
    aberto por operação com `async with`, igual ao padrão por operação do PostgreSQL;
  - retorna `True` para status 2xx;
  - status fora de 2xx → `logger.error` com status e instância, retorna `False`;
  - `httpx.HTTPError` (timeout, conexão etc.) → `logger.error` com o tipo do erro e instância,
    retorna `False`.
- Nunca registrar `api_key`, `text`, `number` nem o corpo da resposta nos logs.
- Mover `httpx` em `requirements.txt` para a seção de dependências de runtime, se hoje estiver
  marcado apenas como dependência de teste.
</requirements>

## Subtarefas

- [x] 3.1 Criar `app/infrastructure/evolution/client.py` com `EvolutionApiClient.send_text`.
- [x] 3.2 Exportar no `__init__.py` do pacote.
- [x] 3.3 Conferir `httpx` no `requirements.txt` como dependência de runtime.
- [x] 3.4 Testes de unidade com transporte HTTP simulado.
- [x] 3.5 Teste de integração do cliente contra um servidor HTTP falso.

## Detalhes de Implementação

- Formato da requisição: `chat-por-whatsapp.md`, seção 2 (exemplo `curl`).
- Para testes, injetar um `httpx.MockTransport` (ex.: parâmetro opcional `transport` no
  construtor) em vez de chamar a rede.

## Critérios de Sucesso

- Uma chamada gera exatamente a requisição do exemplo `curl` (URL, headers e corpo).
- Falhas de rede ou status de erro nunca propagam exceção; sempre geram log de erro e `False`.
- Nenhum dado sensível aparece nos logs (verificado em teste com `caplog`).

## Testes da Tarefa

- [x] Testes de unidade (`tests/unit/evolution/test_client.py`):
  - status 200/201 → `True`, URL, headers e corpo corretos;
  - `base_url` com e sem barra final → mesma URL;
  - status 401/500 → `False` + log de erro;
  - `httpx.ConnectError` e `httpx.TimeoutException` → `False` + log de erro;
  - logs não contêm `apikey`, texto nem número.
- [x] Testes de integração (`tests/integration/evolution/test_client_integration.py`): cliente
  montado a partir da configuração real (`env.example.json`) com `MockTransport`, verificando a URL final.
- [ ] Testes E2E: não aplicável.

<critical>SEMPRE CRIE E EXECUTE OS TESTES DA TAREFA ANTES DE CONSIDERÁ-LA FINALIZADA</critical>

## Arquivos relevantes

- `app/infrastructure/evolution/__init__.py`
- `app/infrastructure/evolution/client.py`
- `app/infrastructure/config/models.py`
- `requirements.txt`
- `tests/unit/evolution/test_client.py`
- `tests/integration/evolution/test_client_integration.py`
