# Validação e evidências dos testes do agente

Os testes usam a API de estoque na porta 8000, o serviço do agente na porta 8001 e o n8n local na porta 5678.

## 1. Consulta individual com estoque normal

**Entrada:** `{"pergunta":"Qual e a situacao do estoque do PRD-002?"}`

**Resultado esperado:** rota `consulta`, código `PRD-002` e situação de estoque normal.

**Resultado observado:** o Webhook retornou a consulta do Teclado USB com 40 unidades disponíveis e mínimo de 15.

**Evidência técnica — saída do terminal após o POST ao Webhook:**

```json
{"rota":"consulta","codigo":"PRD-002","resposta":"Teclado USB (PRD-002). Quantidade atual: 40 un. Estoque mínimo: 15 un. Estoque normal."}
```

![Ramo True executado na consulta ao PRD-002](prd-002-fluxo-n8n.png)

![Entrada e resposta do PRD-002 no HTTP Request](prd-002-n8n.png)

## 2. Produto inexistente

**Entrada:** `{"pergunta":"Qual e a situacao do estoque do PRD-999?"}`

**Resultado esperado:** informar que o produto não foi encontrado, sem apresentar saldo.

**Resultado observado:** o Webhook retornou a rota `consulta`, o código `PRD-999` e a mensagem de produto não encontrado. O chat exibiu a mesma mensagem.

**Evidência técnica — saída do POST ao Webhook:**

```json
{"rota":"consulta","codigo":"PRD-999","resposta":"Produto PRD-999 não encontrado."}
```

![Resposta do HTTP Request no n8n](prd-999-n8n.png)

![Produto não encontrado no chat](prd-999-chat.png)

## 3. Pergunta conceitual

**Entrada:** `{"pergunta":"O que é estoque mínimo?"}`

**Resultado esperado:** responder pela rota `conceito`, sem código de produto e sem consultar a API de estoque.

**Resultado observado:** o Webhook retornou `rota: conceito` e `codigo: ""`. O agente explicou que manter uma quantidade mínima ajuda a evitar a falta de produtos em caso de atraso na reposição ou aumento na demanda.

**Evidência técnica:** o HTTP Request do n8n chamou o serviço do agente na porta 8001. O código em [agente.py](../agente.py) encaminha a rota `conceito` diretamente ao nó `responder`, que chama o Gemini e encerra a execução sem passar pelos nós de consulta ou listagem. O painel do chat indica que nenhuma consulta de produto foi realizada. As capturas mostram a rota e o resultado. A verificação do acesso à porta 8000 foi feita pela inspeção do código do grafo.

![Rota conceito e resposta no n8n](conceito-n8n.png)

![Resposta conceitual no chat e painel sem consulta](conceito-chat.png)

## Complementar — Indisponibilidade simulada da API

**Entrada:** `{"pergunta":"Qual e a situacao do estoque do PRD-503?"}`

**Resultado esperado:** o código reservado simula indisponibilidade na API de estoque. O agente informa a falha sem retornar quantidades.

**Resultado observado:** o Webhook recebeu a pergunta, o workflow seguiu pelo ramo True e devolveu a mensagem de indisponibilidade ao terminal.

**Evidência técnica — saída do POST ao Webhook:**

```json
{"rota":"consulta","codigo":"PRD-503","resposta":"A API de estoque está temporariamente indisponível."}
```

![Entrada e resposta do PRD-503 no nó HTTP Request do n8n](prd-503-n8n.png)

O print abaixo mostra o workflow de seis nós. O ramo True encaminha a pergunta válida ao HTTP Request, que chama o agente.

![Workflow no n8n com o ramo True executado](workflow-n8n.png)

## Complementar — Validação de pergunta vazia

**Entrada:** `{"pergunta":""}`

**Resultado esperado:** o IF segue pelo ramo False e o Webhook devolve uma orientação. O nó HTTP Request fica sem executar.

**Resultado observado:** a execução seguiu pelo ramo False e o terminal recebeu a mensagem de validação.

**Evidência técnica — saída do terminal após o POST ao Webhook:**

```json
{"resposta":"Envie uma pergunta sobre estoque com até 2.000 caracteres."}
```

![Ramo False executado, com HTTP Request em cinza](pergunta-vazia-fluxo-n8n.png)

![Entrada vazia, valida false e mensagem de orientação](pergunta-vazia-n8n.png)

## Reprodução no workflow de seis nós

Com os três serviços em execução e o workflow de consulta e listagem aberto no n8n, clique em **Execute** antes de enviar cada entrada para o Webhook de teste. No Git Bash, use:

```bash
curl -sS -X POST 'http://localhost:5678/webhook-test/consulta-estoque' -H 'Content-Type: application/json' -d '{"pergunta":"Qual e a situacao do estoque do PRD-002?"}'
```

Para os demais casos, substitua o JSON após `-d` pela entrada correspondente. Confira a saída no terminal e o ramo executado no editor do n8n.

## Validação complementar da API com pytest

A suíte existente da API de estoque foi executada na raiz do projeto, com a `.venv` ativa.

```bash
python -m pytest api-estoque/tests -q
```

**Resultado observado no terminal:**

```text
55 passed in 3.36s
```
