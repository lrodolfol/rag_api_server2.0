# Autenticação em chamadas recebidas

Essa aplicação não possui autenticação própria e todas chamadas podem ser feitas sem autenticação. 

Os endpoints dentro de `@app/api/routes/registration.py` e `@app/api/routes/health.py` já recebem headers para autenticação e devem ser lidos para processamento

| header|valor |
| ---|--- |
| x-api-key|chave fixa em variavel de ambiente |
| Authorization|Bearer {token} |

Além dos headers, o corpo de toda chamada leva user_code, que é o código de acesso do cliente.


## Tarefa
1. Validar x-api-key (obrigatório). Hoje é a autenticação que vale.
- Ler o RAG_API_KEY(variavel de ambiente). O valor tem que ser o mesmo configurado no rag-auth.
- Se o header estiver ausente ou diferente, responder 401 ou 403.
- Nunca registrar o valor dela em log.

2. Identificar o cliente pelo user_code do corpo
- Ele vale porque a chamada já veio autenticada pela x-api-key da api de autenticação, ou seja, saiu do rag-auth, que validou o JWT antes de chamar.
