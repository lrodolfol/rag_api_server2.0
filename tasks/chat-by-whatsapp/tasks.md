# Resumo de Tarefas de Implementação do Chat por WhatsApp (EvolutionAPI)

Tarefas ordenadas por dependência (dependências antes dos dependentes). Cada tarefa é um
entregável funcional incremental com seus próprios testes.

**Fonte dos requisitos:** `../../.mine/chat-by-whatsapp/chat-por-whatsapp.md`.
**Contexto técnico geral:** `tasks/prd.md` (seção "Busca de informações") e `tasks/techspec.md`
(item 2 — fluxo de busca WhatsApp e histórico `users_histotic_whatsapp`).
Os arquivos de tarefa apenas referenciam esses documentos — não repetem a implementação.

## Regras de negócio decididas

- **Contrato da rota:** `POST /whatsapp` passa a receber o webhook da EvolutionAPI (payload de
  exemplo em `chat-por-whatsapp.md`, seção 1) e **deixa de responder em SSE**. A rota responde
  `200` imediatamente com o envelope padrão (`ApiResponse`) e processa a mensagem em
  **background** (`fastapi.BackgroundTasks`), para que a EvolutionAPI não reenvie o webhook por
  timeout.
- **Webhooks ignorados** (respondem `200`, não processam, apenas log em nível `info`/`debug`):
  1. `event` diferente de `messages.upsert`;
  2. `data.key.fromMe == true` (evita responder a si mesmo e entrar em loop);
  3. mensagens sem texto em `data.message.conversation` (áudio, imagem, figurinha etc.);
  4. mensagens de grupo (`remoteJid` terminando em `@g.us`).
- **Dados extraídos do payload:**
  - texto: `data.message.conversation`;
  - número: `data.key.remoteJid` sem o sufixo `@s.whatsapp.net`. Se o `remoteJid` terminar em
    `@lid` (endereçamento LID), usar `data.key.remoteJidAlt`, também sem o sufixo;
  - id da mensagem: `data.key.id`;
  - instância: `instance` (vai no path da URL de envio);
  - chave de autenticação: `apikey` (campo **minúsculo** no payload; enviada no header `apikey`
    da requisição de resposta).
- **Deduplicação:** o `data.key.id` fica em **memória do processo** com TTL de **5 minutos**.
  Mensagem já vista dentro do TTL é ignorada (log + `200`). A marcação acontece **antes** de
  iniciar o processamento. Não é compartilhada entre múltiplos workers (limitação aceita).
- **Resposta do RAG:** vem de `SearchService.search(HistoryChannel.WHATSAPP, numero, texto)`,
  sem alteração no serviço. O número (sem sufixo) continua sendo a chave do histórico.
- **Envio:** **um** `POST {evolution_api.base_url}/message/sendText/{instance}` por item da
  lista devolvida por `search`, em sequência e na ordem, com corpo `{"number": ..., "text": ...}`
  e header `apikey`. O host vem da configuração; o path `/message/sendText/{instance}` é fixo no
  código.
- **Validação do envio:** status HTTP fora de 2xx, timeout ou erro de conexão → log de erro
  (status e instância) e segue para o próximo item. Falhas de envio **nunca** derrubam a aplicação.
- **Falha no `search`** (ex.: `OpenIaException`, erro do Pinecone) dentro do background: log de
  erro com `logger.exception`; nenhuma mensagem é enviada ao usuário.
- **Logs:** nunca registrar a `apikey`, o texto da mensagem, a resposta nem o número completo.
  Usar no máximo um prefixo curto (8 caracteres) do id da mensagem.
- **Camadas:**
  - domínio: modelo do payload (`WhatsAppSearchPayload`) e extração dos dados;
  - infraestrutura: cliente HTTP da EvolutionAPI (`httpx`, já presente no `requirements.txt`) e
    registro em memória de mensagens processadas;
  - aplicação: `WhatsAppMessageService` orquestra filtro → deduplicação → `search` → envio;
  - API: rota fina que valida o payload e agenda o processamento.

## Fora de escopo (ponto de atenção)

- Validar a autenticidade do webhook recebido (ex.: comparar `apikey` com um segredo do
  ambiente). A `apikey` é usada como chegou, conforme a spec.
- Mensagens `extendedTextMessage` (texto com citação/link), mídia e grupos.
- Deduplicação compartilhada entre workers/instâncias (exigiria Redis).
- Mensagem de fallback ao usuário quando o `search` falha.
- Configuração da EvolutionAPI em UAT e PROD (somente o `base_url` mudará em `env.json`).

## Tarefas

- [x] 1.0 Configuração da EvolutionAPI
- [x] 2.0 Payload do webhook da EvolutionAPI
- [x] 3.0 Cliente de envio de mensagens da EvolutionAPI
- [x] 4.0 Deduplicação de mensagens em memória (TTL 5 min)
- [x] 5.0 Orquestração do atendimento e refatoração da rota `/whatsapp`
