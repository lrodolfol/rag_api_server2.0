# Chat por whatsapp

Esse projeto terá o servidor da `EvolutionAPI` para que seja possível receber mensagens do WhatsApp, processá-las e enviar uma resposta.
O servidor da `EvolutionAPI` já esta configurada em DEV e será configurada em UAT e PROD futuramente.
Porém isso não empede que seja possivel criar feature para essa comunicação. pois somente o endereço e apiKey serão diferentes e deve permanecer nos arquivos de configurações.


## Contexto
O projeto já possui um endpoint para receber mensagens da integração com a `EvolutionAPI` dentro de `@app/api/routes/whatsapp.py`,
no método `search_whatsapp`


## Tarefa

1. Ler o payload
- Refatorar o metodo `search_whatsapp` para que ele consiga receber a mensagem do WhatsApp, processá-la e enviar uma resposta.
- A classe 'WhatsAppSearchPayload' deve ser alterada para os parametros abaixo para representar o payload do request que chega da EvolutionAPI.
- Exemplo de payload do request que chega da EvolutionAPI:
```json{
	"event": "messages.upsert",
	"instance": "teste01",
	"data": {
		"key": {
			"remoteJid": "553598509829@s.whatsapp.net",
			"remoteJidAlt": "553598509829@s.whatsapp.net",
			"fromMe": false,
			"id": "AC3839886AD6C436B434B2FEDA6C70F5",
			"participant": "",
			"addressingMode": "lid"
		},
		"pushName": "Rodolfo",
		"status": "DELIVERY_ACK",
		"message": {
			"conversation": "Paz do semhor",
			"messageContextInfo": {
				"threadId": [],
				"deviceListMetadata": {
					"senderKeyIndexes": [],
					"recipientKeyIndexes": [],
					"senderKeyHash": {
						"0": 95,
						"1": 226,
						"2": 126,
						"3": 177,
						"4": 172,
						"5": 227,
						"6": 222,
						"7": 162,
						"8": 86,
						"9": 25
					},
					"senderTimestamp": {
						"low": 1795910462,
						"high": 0,
						"unsigned": true
					},
					"recipientKeyHash": {
						"0": 8,
						"1": 116,
						"2": 214,
						"3": 231,
						"4": 219,
						"5": 153,
						"6": 249,
						"7": 81,
						"8": 119,
						"9": 0
					},
					"recipientTimestamp": {
						"low": 1795966924,
						"high": 0,
						"unsigned": true
					}
				},
				"deviceListMetadataVersion": 2,
				"messageSecret": {
					"0": 217,
					"1": 60,
					"2": 192,
					"3": 75,
					"4": 181,
					"5": 121,
					"6": 247,
					"7": 212,
					"8": 3,
					"9": 4,
					"10": 84,
					"11": 21,
					"12": 64,
					"13": 115,
					"14": 23,
					"15": 123,
					"16": 2,
					"17": 145,
					"18": 169,
					"19": 6,
					"20": 122,
					"21": 248,
					"22": 255,
					"23": 31,
					"24": 140,
					"25": 1,
					"26": 80,
					"27": 66,
					"28": 110,
					"29": 163,
					"30": 165,
					"31": 54
				}
			}
		},
		"messageType": "conversation",
		"messageTimestamp": 1795975697,
		"instanceId": "f9b1af4c-eef6-423f-8279-297a67820a45",
		"source": "android"
	},
	"destination": "http://host.docker.internal:8000/health2",
	"date_time": "2026-11-29T15:08:18.020Z",
	"sender": "553591743986@s.whatsapp.net",
	"server_url": "http://localhost:3030",
	"apikey": "#Sojesussalva1"
}
```

Dados importantes do payload para processamento:
- {request}.get('data').get('message').get('conversation') # Mensagem recebida do WhatsApp
- {request}.get('data').('key').get('remoteJid') # Número do remetente da mensagem
- {request}.get('apiKey') # Chave de autenticação da EvolutionAPI, que deve ser enviada no header da requisição para enviar a resposta da mensagem.
- {request}.get('data').get('key').get('id') # key da mensagem. deixe em memória com TTL de 5min para evitar que a mesma mensagem seja processada mais de uma vez.

2. Enviar a resposta
- A resposta deve ser enviada para o endpoint da EvolutionAPI, que é configurado no arquivo de configuração do projeto, no campo `evolution_api_url`.
- Use a chave de autenticação da EvolutionAPI, que é enviada no payload do request, para enviar a resposta da mensagem.
- Use o número do remetente da mensagem, que é enviado no payload do request, para enviar a resposta da mensagem.
- Mantenha o host da EvolutionAPI dinamica no arquivo `env.example.json` e `env.json` e o endpoint fixo no código.
- As respostas do RAG vem de `service.search`
- Crie outro service para enviar a resposta da mensagem para a EvolutionAPI. Mantenha a segregação de responsabilidades.
- Valide se a resposta para EvolutionAPI foi enviada com sucesso. Do contrario, logue o erro.

Exemplo curl de envio de resposta para a EvolutionAPI:
```bash
curl --request POST \
  --url http://localhost:3030/message/sendText/teste01 \
  --header 'Content-Type: application/json' \
  --header 'apiKey: #Sojesussalva1' \
  --data '{
  "number": "553598509829",
  "text": "Esse é um exemplo em curl para responder a mensagem!"
}'
```
