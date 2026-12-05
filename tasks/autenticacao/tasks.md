# Resumo de Tarefas de Implementação de Autenticação por `x-api-key`

As tarefas estão ordenadas por dependência. Cada uma é uma entrega funcional e incremental, com
seus próprios testes.

**Fonte dos requisitos:** `.mine/autenticacao/autenticacao.md`.
**Contexto técnico geral:** `tasks/prd.md` e `tasks/techspec.md`.
Os arquivos de tarefa só referenciam esses documentos e não repetem a implementação.

## Contexto

Hoje a API não tem autenticação própria. As chamadas de cadastro e exclusão de empresas chegam
pelo `rag-auth`, que já validou o JWT do usuário e repassa dois headers:

| header          | valor                                          |
| --------------- | ---------------------------------------------- |
| `x-api-key`     | chave fixa, igual à configurada no `rag-auth`  |
| `Authorization` | `Bearer {token}`                               |

## Regras de negócio decididas

- **Variável de ambiente:** a chave esperada vem de `RAG_API_KEY`. Ela é um segredo: entra na
  configuração como `SecretStr`, pelo mesmo mecanismo de `SECRET_ENV_VARS` do
  `app/infrastructure/config/loader.py`. **Nunca** fica em `env.json` nem no código.
- **Falha na inicialização:** se `RAG_API_KEY` estiver ausente ou vazia, o carregamento da
  configuração falha com `ConfigError`, igual aos outros segredos.
- **Rotas protegidas:** apenas `POST /companies` e `DELETE /companies`
  (`app/api/routes/registration.py`).
- **Rotas públicas (sem mudança):**
  - `GET /health`: continua aberta, porque o `HEALTHCHECK` do `Dockerfile` chama essa rota sem
    headers.
  - `POST /chat` e a rota de webhook do WhatsApp continuam como estão.
- **Validação:** o header `x-api-key` é obrigatório e precisa ser **exatamente igual** a
  `RAG_API_KEY`. A comparação usa `hmac.compare_digest` (tempo constante).
- **Resposta de erro:** header ausente, vazio ou diferente gera **sempre 401**, com o envelope
  padrão `ApiResponse`. A mensagem é genérica (por exemplo `"Unauthorized"`), com o código de erro
  `unauthorized`. A resposta não diz se o header faltou ou se estava errado.
- **Ordem:** a validação da chave acontece **antes** de qualquer processamento do corpo pelo
  serviço. Uma chamada sem chave válida nunca chega ao `RegistrationService` nem ao
  `DeletionService`.
- **Logs:** pode registrar que uma chamada foi recusada e qual rota foi chamada. **Nunca** registrar
  o valor recebido no header, o valor de `RAG_API_KEY` nem o `user_code`.
- **`Authorization: Bearer`:** é ignorado. Não é lido nem validado, porque o `rag-auth` já validou
  o JWT antes de chamar esta API.
- **Identificação do cliente:** é feita pelo `user_code` do corpo. Ele é confiável porque a chamada
  passou pela `x-api-key`, ou seja, veio do `rag-auth`. Os modelos `CompanyRegistrationRequest` e
  `CompanyDeletionRequest` (`app/domain/company.py`) **já exigem** `user_code` com
  `min_length=1`, então não há mudança de contrato. Só é preciso garantir isso com testes.

## Fora de escopo

- Validar o JWT (`Authorization: Bearer`) nesta API.
- Proteger `/health`, `/chat` e o webhook do WhatsApp.
- Rotação de chaves ou várias chaves válidas ao mesmo tempo.
- Mudar o `Dockerfile` ou a configuração de CORS (`X-API-KEY` já está em `allow_headers`).
- Mudar os payloads de `/companies`.

## Tarefas

- [x] 1.0 Configuração da chave `RAG_API_KEY`
- [x] 2.0 Validação do `x-api-key` nas rotas de `/companies`
