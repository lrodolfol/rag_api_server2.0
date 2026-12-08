# Resumo de Tarefas de Implementação de Identificação de Cumprimentos

As tarefas estão ordenadas por dependência. Cada uma é uma entrega funcional e incremental, com
seus próprios testes.

**Fonte dos requisitos:** `../../.mine/identificar_cumprimeito/specify.md` (raiz do repositório).
**Precedente com o mesmo padrão:** `tasks/mensagem-curta/` (detector local antes do fluxo RAG).
**Contexto técnico geral:** `tasks/prd.md` e `tasks/techspec.md`.
Os arquivos de tarefa só referenciam esses documentos e não repetem a implementação.

## Regras de negócio decididas

- **Sem LLM:** a identificação é feita só com código local (biblioteca padrão). Ela não chama a
  OpenAI, não gera embedding e não adiciona dependências.
- **Categorias:** existem duas categorias, representadas por um enum (por exemplo,
  `MessageCategory`):
  - `GREETING`: as expressões da lista `GREETINGS` de `../../.mine/identificar_cumprimeito/specify.md`;
  - `THANKS`: as expressões da lista `THANKS` de `../../.mine/identificar_cumprimeito/specify.md`, que inclui as despedidas `bye` e
    `goodbye`.
- **Normalização antes da comparação:** converter para minúsculas, remover acentos (`olá` → `ola`,
  `e aí` → `e ai`, `agradeço` → `agradeco`), trocar pontuação, símbolos e emojis por espaço e
  colapsar os espaços. As listas também são comparadas na forma normalizada.
- **Regra de identificação: mensagem formada só por cumprimentos.** Depois de normalizada, a
  mensagem **inteira** precisa ser uma sequência de uma ou mais expressões conhecidas, de qualquer
  das duas listas, separadas por espaço.
  - É cumprimento: `"oi"`, `"Olá!!"`, `"OI"`, `"  bom dia  "`, `"oi, bom dia"`, `"Tudo bem?"`,
    `"e aí"`, `"eae"`, `"valeu!"`, `"Muito obrigado 🙏"`, `"obrigado pela ajuda"`, `"oi, obrigado"`.
  - **Não** é cumprimento (segue para o fluxo RAG): `"oi, quero uma pizzaria"`,
    `"bom dia, tem dentista no centro?"`, `"obrigado, e mecânico?"`, `"oiiii"` (não está na lista),
    `"pizzaria"`.
  - Para comparar frases de várias palavras (`"muito obrigado"`, `"como você está"`), a expressão
    mais longa tem prioridade. Uma solução simples é montar uma regex
    `^(?:expr)(?: (?:expr))*$` com as expressões normalizadas, ordenadas da maior para a menor e
    escapadas com `re.escape`.
- **Categoria de mensagem mista:** se a mensagem tiver pelo menos uma expressão de `THANKS`, a
  categoria é `THANKS`. Caso contrário, é `GREETING`. Exemplo: `"oi, obrigado"` → `THANKS`.
- **Respostas:** respostas por **categoria**, com **pelo menos 3** textos para cada uma, escolhidos
  aleatoriamente com `random.choice`.
  - `GREETING`: saudação e convite para o usuário dizer o que procura. Exemplo: "Olá! Me conta o
    que você está procurando que eu te ajudo a encontrar."
  - `THANKS`: agradecimento ou despedida, deixando a porta aberta. Exemplo: "Por nada! Se precisar
    de mais alguma coisa, é só chamar."
- **Onde ficam as listas:** constantes `Final` (tuplas) no módulo do classificador, como foi feito
  com `_INVALID_MESSAGE_RESPONSES`. **Não** há nova seção no `env.json`.
- **Ponto de verificação:** em `SearchService.search`, **depois** do teste de mensagem curta
  (`is_short_message`) e **antes** de fingerprint, cache exato, embedding, cache semântico,
  histórico, Pinecone e OpenAI.
- **Resposta ao cliente:** uma lista com **uma única** mensagem da categoria, entregue pelo mesmo
  stream SSE de hoje. A resposta **não** é concatenada com `_ANSWER_MESSAGES` e não usa
  `_NOT_FOUND_MESSAGES`.
- **Sem cache:** um cumprimento não consulta nem grava os caches exato e semântico.
- **Histórico:** um cumprimento **não** é gravado no histórico (Redis), nem a pergunta nem a
  resposta.
- **Rate limit:** continua sendo aplicado antes, na rota `/chat`. Um cumprimento também conta
  para o limite.
- **Payloads e contratos:** `OnlineChatSearchPayload`, `WhatsAppSearchPayload`, o formato SSE e as
  rotas não mudam.
- **Logs:** registrar que um cumprimento foi recebido, com o canal e a categoria. **Nunca**
  registrar o conteúdo da mensagem.

## Fora de escopo

- Tornar as listas ou as respostas configuráveis via `env.json`.
- Tolerar variações que não estão na lista (`"oiiii"`, `"obg"`, `"vlw"`, erros de digitação) ou
  usar similaridade/fuzzy matching. Novas variações são adicionadas na constante.
- Responder ao cumprimento **e** executar a busca na mesma mensagem (por exemplo,
  `"oi, quero uma pizzaria"` segue apenas para o fluxo RAG, como hoje).
- Respostas diferentes por expressão (por exemplo, "bom dia" respondendo com "bom dia").
- Mudanças nos contratos HTTP, no formato SSE, em SQL, no Redis ou no Pinecone.

## Tarefas

- [x] 1.0 Classificador de cumprimentos (`MessageClassifierService`)
- [x] 2.0 Integração no `SearchService` e documentação
