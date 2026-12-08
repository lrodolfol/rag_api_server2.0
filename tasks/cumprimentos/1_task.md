# Tarefa 1.0: Classificador de cumprimentos (`MessageClassifierService`)

<critical>Ler os arquivos `../../.mine/identificar_cumprimeito/specify.md` (raiz), `tasks/cumprimentos/tasks.md`, `tasks/prd.md` e `tasks/techspec.md`, se você não ler esses arquivos sua tarefa será invalidada</critical>

## Visão Geral

Hoje toda mensagem com 2 letras ou mais segue para o fluxo RAG completo, inclusive mensagens que
são só cumprimentos, como `"oi"`, `"bom dia"` ou `"obrigado"`. Esta tarefa cria um classificador
local e tipado. Ele diz se uma mensagem é só cumprimento (e de qual categoria) e devolve uma
resposta aleatória para aquela categoria, **sem chamar LLM**.

Esta tarefa **não** muda o fluxo de busca. Ela só entrega o classificador, já testado. A tarefa
2.0 faz a integração.

<skills>
### Conformidade com Skills Padrões

- `.claude/code_patterns/architecture.md` (regra de texto sem dependência de infraestrutura)
- `.claude/code_patterns/python-conventions.md` (tipagem, enum, constantes `Final`, métodos com menos de 30 linhas)
- `.claude/code_patterns/testing.md`
</skills>

<requirements>
- Criar o módulo `app/application/text_processing/message_classifier.py`, ao lado de
  `message_validator.py` (detector de mensagem curta), com:
  - um enum `MessageCategory` com os membros `GREETING` e `THANKS`;
  - as constantes `GREETINGS` e `THANKS` (`Final[tuple[str, ...]]`) com **todas** as expressões
    das listas de `specify.md`;
  - as constantes de respostas por categoria (por exemplo, `GREETING_RESPONSES` e
    `THANKS_RESPONSES`), com **pelo menos 3** textos em português cada, no tom das mensagens já
    existentes em `app/application/search/service.py`;
  - a classe `MessageClassifierService`, com:
    - `classify(message: str) -> MessageCategory | None`: retorna a categoria quando a mensagem é
      só cumprimento, ou `None` quando não é;
    - `reply_for(category: MessageCategory) -> str`: retorna uma resposta aleatória da categoria.
- Seguir as regras de "Normalização", "Regra de identificação" e "Categoria de mensagem mista"
  descritas em `tasks/cumprimentos/tasks.md`, na seção "Regras de negócio decididas".
- Montar a regex (ou a estrutura de comparação) **uma única vez**, na carga do módulo ou no
  `__init__`, e não a cada chamada.
- Usar apenas a biblioteca padrão (`re`, `unicodedata`, `random`, `enum`). Não adicione
  dependências.
- Exportar `MessageCategory` e `MessageClassifierService` em
  `app/application/text_processing/__init__.py`, atualizando `__all__` e a docstring do pacote.
- O classificador não registra logs e não lança exceções para nenhuma `str`, inclusive `""`.
</requirements>

## Subtarefas

- [x] 1.1 Criar o enum `MessageCategory` e as constantes de expressões e respostas.
- [x] 1.2 Criar a função de normalização (minúsculas, sem acento, sem pontuação/emoji, espaços colapsados).
- [x] 1.3 Criar `MessageClassifierService.classify` com a regra "mensagem só de cumprimentos" e a prioridade de `THANKS`.
- [x] 1.4 Criar `MessageClassifierService.reply_for`.
- [x] 1.5 Exportar o enum e a classe em `app/application/text_processing/__init__.py`.
- [x] 1.6 Criar os testes unitários parametrizados.
- [x] 1.7 Criar o teste de integração do pacote.
- [x] 1.8 Rodar os testes, o lint e o type checking dentro do `.venv`.

## Detalhes de Implementação

As regras completas e os exemplos estão em `tasks/cumprimentos/tasks.md`, nas seções "Regras de
negócio decididas" e "Fora de escopo".

Dicas:
- Para remover os acentos: `unicodedata.normalize("NFKD", texto)` e descartar os caracteres
  combinantes (`unicodedata.combining(char)`).
- Para trocar pontuação e emojis por espaço: manter só os caracteres em que `char.isalnum()` é
  verdadeiro e trocar o resto por `" "`. Depois, use `" ".join(texto.split())`.
- Aplique a **mesma** normalização às expressões das listas e à mensagem. Assim, `"olá"` e `"ola"`
  viram a mesma entrada, e `"tudo bem?"` vira `"tudo bem"`.
- Para descobrir a categoria de uma mensagem mista, verifique se alguma expressão de `THANKS`
  aparece na sequência reconhecida. Por exemplo, faça uma segunda regex só com as expressões de
  `THANKS` e use `re.search` com limites de palavra.
- `normalize_text` (`text_processor.py`) só remove linhas em branco e **não** serve para esta
  comparação. Não altere essa função.

## Critérios de Sucesso

- `classify` retorna `GREETING` para `"oi"`, `"Olá!!"`, `"OI"`, `"  bom dia  "`, `"oi, bom dia"`,
  `"Tudo bem?"`, `"e aí"`, `"como você está?"`, `"hello"`.
- `classify` retorna `THANKS` para `"obrigado"`, `"valeu!"`, `"Muito obrigado 🙏"`,
  `"obrigado pela ajuda"`, `"agradeço pela atenção"`, `"bye"`, `"oi, obrigado"`.
- `classify` retorna `None` para `""`, `"pizzaria"`, `"oi, quero uma pizzaria"`,
  `"bom dia, tem dentista no centro?"`, `"obrigado, e mecânico?"`, `"oiiii"`.
- Todas as expressões de `GREETINGS` e `THANKS` de `../../.mine/identificar_cumprimeito/specify.md` são reconhecidas na categoria
  correta.
- `reply_for` sempre retorna um texto que pertence às respostas da categoria pedida, e cada
  categoria tem pelo menos 3 respostas.
- Nenhuma dependência nova foi adicionada.
- A suíte completa passa, sem erros de lint e de type checking.

## Testes da Tarefa

- [x] Testes de unidade: em `tests/unit/text_processing/test_message_classifier.py`:
  - um teste parametrizado com **todas** as expressões de `GREETINGS` → `GREETING`;
  - um teste parametrizado com **todas** as expressões de `THANKS` → `THANKS`;
  - um teste parametrizado com variações de maiúsculas, acentos, pontuação, emojis, espaços nas
    pontas e combinações (`"oi, bom dia"`, `"oi, obrigado"`);
  - um teste parametrizado com os casos que **não** são cumprimento (`None`);
  - um teste que verifica que `reply_for` retorna um item da categoria e que cada categoria tem
    pelo menos 3 respostas.
- [x] Testes de integração: em `tests/integration/text_processing/`, importar `MessageCategory` e
  `MessageClassifierService` pelo pacote `app.application.text_processing` e validar um
  cumprimento, um agradecimento e uma mensagem comum. Assim, a exportação pública fica garantida.
- [ ] Testes E2E: não se aplica. O fluxo HTTP é coberto na tarefa 2.0.

<critical>SEMPRE CRIE E EXECUTE OS TESTES DA TAREFA ANTES DE CONSIDERÁ-LA FINALIZADA</critical>

## Arquivos relevantes

- `app/application/text_processing/message_classifier.py` (novo)
- `app/application/text_processing/__init__.py`
- `app/application/text_processing/message_validator.py` (somente leitura: referência de estilo)
- `tests/unit/text_processing/test_message_classifier.py` (novo)
- `tests/integration/text_processing/test_text_processing_integration.py`
