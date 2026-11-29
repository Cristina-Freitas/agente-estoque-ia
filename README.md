# Agente de Estoque IA

Consulte a quantidade disponível de um produto e veja quais itens estão abaixo do mínimo ou esgotados. O objetivo é facilitar a conferência do estoque e identificar o que precisa de reposição.

## 1. Problema e funcionalidades

O agente consulta um produto pelo código e lista itens disponíveis, abaixo do mínimo, com estoque normal ou esgotados. Cada resultado apresenta a quantidade disponível, o estoque mínimo e a situação do produto. Nas consultas individuais, o agente recomenda reposição quando o estoque está baixo ou esgotado.

## 2. Arquitetura e funcionamento

```mermaid
flowchart LR
    N["n8n local"] -->|"POST /consultar"| S["Serviço do agente"]
    S --> G["LangGraph e Gemini"]
    J["Notebook com Gradio"] --> G
    G -->|"Ferramenta Python / HTTPX"| A["API de Estoque"]
```

O Gemini classifica a intenção. O LangGraph mantém a pergunta, a rota, o código, o filtro e a resposta no estado do fluxo. As transições encaminham a execução para consulta individual, listagem ou resposta direta. A ferramenta Python busca os dados e o agente calcula a classificação a partir das quantidades retornadas.

| Componente | Localização e função |
|---|---|
| API de estoque | `api-estoque/` contém a API FastAPI com catálogo JSON. |
| Agente | `agente.py` define o grafo. `ferramentas.py` valida e consulta os dados por HTTP. |
| Serviço HTTP | `agente_servico.py` expõe `POST /consultar` para o n8n. |
| Notebook | `construcao_do_agente.ipynb` apresenta o grafo, os testes e a interface Gradio. |
| Automação | `n8n/` contém o JSON exportado do workflow **Agente de Estoque — Consulta e Listagem**. |

A API de Estoque foi disponibilizada pelo professor **Wanderson Souza** e está incluída neste projeto. [Repositório original da API](https://github.com/wangsouza/api-estoque).

## 3. Tecnologias utilizadas

| Tecnologia | Aplicação |
|---|---|
| Python, LangGraph e Gemini | Interpretação das perguntas e execução do fluxo do agente |
| FastAPI e Uvicorn | APIs locais de estoque e do agente |
| HTTPX e Pydantic | Comunicação HTTP e validação dos dados |
| Jupyter e Gradio | Demonstração interativa no notebook |
| Node.js e n8n | Execução local do workflow de automação |

## 4. Instalação e execução

### Pré-requisitos

Ambiente utilizado na demonstração: **Python 3.11**, **Node.js 24** com npm e **n8n local**. Os comandos abaixo usam Git Bash no Windows.

```bash
git clone https://github.com/Cristina-Freitas/agente-estoque-ia.git
cd agente-estoque-ia
python -m venv .venv
source .venv/Scripts/activate
python -m pip install -r requirements.txt -r api-estoque/requirements.txt ipykernel
```

Em Linux ou macOS, use `source .venv/bin/activate`. Se a versão da entrega estiver em uma branch específica, selecione-a após clonar o repositório.

Crie um arquivo `.env` na raiz com sua chave do Gemini. O Git ignora esse arquivo.

```dotenv
GOOGLE_API_KEY=sua_chave_aqui
GEMINI_MODEL=gemini-3.5-flash-lite
```

Defina `GEMINI_MODEL` com um modelo disponível para sua chave. Essa configuração permite usar o mesmo modelo no notebook e no serviço HTTP. A ferramenta usa a API em `http://127.0.0.1:8000` por padrão. A variável opcional `ESTOQUE_API_URL` permite alterar esse endereço.

### 4.1 Iniciar os serviços

Na raiz do projeto, mantenha cada componente em um terminal separado. Ative a mesma `.venv` nos terminais Python.

#### 1. API de estoque — porta 8000

```bash
python -m uvicorn app.main:app --app-dir api-estoque --host 127.0.0.1 --port 8000
```

O Swagger da API mostra a consulta individual e a listagem do catálogo. [Abrir Swagger da API](http://127.0.0.1:8000/docs).

#### 2. Serviço do agente — porta 8001

```bash
python -m uvicorn agente_servico:app --host 127.0.0.1 --port 8001
```

Use `POST /consultar` com um JSON que contenha o campo `pergunta`. [Abrir Swagger do agente](http://127.0.0.1:8001/docs).

#### 3. n8n local via npm — porta 5678

Esta é a configuração usada nos testes do projeto. Com Node.js e npm instalados, inicie o n8n pelo terminal com o comando abaixo. O HTTP Request do workflow usa `http://127.0.0.1:8001/consultar` para alcançar o serviço do agente na mesma máquina.

```bash
npx n8n@2.49.8
```

Abra o editor local e importe, pela opção **Import from File**, o JSON da pasta `n8n/`. O fluxo recebe a pergunta pelo **Webhook**, extrai o campo em **Edit Fields** e valida a entrada no nó **Code**. O **IF** encaminha a pergunta válida ao **HTTP Request**, que chama o serviço do agente. O ramo **False** devolve uma mensagem de orientação. [Abrir n8n local](http://localhost:5678).

No editor do workflow, clique em **Execute** e aguarde o Webhook escutar. Em outro terminal, envie:

```bash
curl -sS -X POST 'http://localhost:5678/webhook-test/consulta-estoque' -H 'Content-Type: application/json' -d '{"pergunta":"Qual e a situacao do estoque do PRD-002?"}'
```

Clique em **Execute** novamente antes de cada nova chamada à URL de teste.

#### Usar o workflow com Docker ou n8n Cloud

Em qualquer ambiente, importe o mesmo JSON da pasta `n8n/` e ajuste a **URL** do nó **HTTP Request** conforme a tabela. O método continua sendo `POST` e o corpo continua enviando o campo `pergunta`.

| Ambiente do n8n | URL no nó HTTP Request | Ajuste necessário |
|---|---|---|
| npm local | `http://127.0.0.1:8001/consultar` | Execute o n8n e o serviço do agente na mesma máquina. |
| Docker Desktop, com o agente no computador hospedeiro | `http://host.docker.internal:8001/consultar` | Se o container não alcançar o serviço, inicie o agente com `--host 0.0.0.0` e restrinja o acesso pela rede ou pelo firewall. |
| n8n e agente em containers na mesma rede Docker | `http://agente:8001/consultar` | Use o nome real do serviço no lugar de `agente`. O agente deve escutar em `0.0.0.0` dentro do container. |
| n8n Cloud | `https://seu-dominio/consultar` | Disponibilize o serviço do agente por HTTPS em um endereço alcançável pela nuvem, com autenticação configurada no serviço ou em um proxy e no nó HTTP Request. |

Em Docker ou na nuvem, `127.0.0.1` aponta para o ambiente do próprio n8n. O serviço do agente precisa alcançar a API de estoque por meio de `ESTOQUE_API_URL` quando ela estiver em outro ambiente. Para testar o Webhook, use a **Test URL** exibida na sua instância do n8n.

Referências: [n8n via npm](https://docs.n8n.io/hosting/installation/npm/) e [rede no Docker Desktop](https://docs.docker.com/desktop/features/networking/).

### 4.2 Interface no notebook

Abra `construcao_do_agente.ipynb` no VS Code, selecione a `.venv` como kernel e execute as células em ordem. A primeira célula instala as dependências do agente, da API e do Gradio. A seção **3.4** abre a interface de demonstração. Para testar pelo chat, mantenha a API de estoque na porta 8000 em execução.

## 5. Testes e evidências

| Cenário | Resultado observado |
|---|---|
| Consulta de `PRD-002` | Teclado USB, 40 unidades, mínimo de 15 e estoque normal. |
| Produto inexistente `PRD-999` | O agente informa que o produto não foi encontrado. |
| Pergunta sobre estoque mínimo | O agente explica o conceito pela rota `conceito`, sem acessar o catálogo. |

Os comandos, as entradas, os resultados esperados e observados e as capturas do n8n estão no [registro de evidências](docs/evidencias-testes.md). Como verificação complementar, os **55 testes da API fornecida** passaram no ambiente de desenvolvimento.

## 6. Limitações

O catálogo usa dados simulados. O agente realiza consultas e listagens de leitura. A interpretação das perguntas depende do Gemini e da disponibilidade da chave e do modelo configurado. O workflow foi validado com n8n local via npm. Docker e n8n Cloud exigem os ajustes de rede descritos acima.

## 7. Autora

**Cristina Freitas**

Projeto desenvolvido para o curso **Aperfeiçoamento em Agentes de IA**, no programa **SCTEC**.
