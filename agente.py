"""Grafo de interpretação de perguntas sobre estoque."""

import os
import re
from collections.abc import Callable
from pathlib import Path
from typing import Literal, TypedDict

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from ferramentas import ErroConsulta, ProdutoConsultado, consultar_produto, listar_produtos


Filtro = Literal["todos", "disponiveis", "abaixo_do_minimo", "normal", "esgotados"]


class Decisao(BaseModel):
    rota: Literal["consulta", "listagem", "conceito", "fora_do_escopo"]
    filtro: Filtro = "todos"


class Estado(TypedDict, total=False):
    pergunta: str
    rota: str
    codigo: str
    resposta: str
    filtro: Filtro


def situacao_estoque(produto: ProdutoConsultado) -> str:
    if produto.quantidade_atual == 0:
        return "esgotado"
    if produto.quantidade_atual < produto.estoque_minimo:
        return "baixo"
    return "normal"


def formatar_listagem(filtro: Filtro) -> str:
    filtros = {
        "todos": lambda produto: True,
        "disponiveis": lambda produto: produto.quantidade_atual > 0,
        "abaixo_do_minimo": lambda produto: produto.quantidade_atual < produto.estoque_minimo,
        "normal": lambda produto: situacao_estoque(produto) == "normal",
        "esgotados": lambda produto: situacao_estoque(produto) == "esgotado",
    }
    produtos = [produto for produto in listar_produtos() if filtros[filtro](produto)]
    if not produtos:
        return "Nenhum produto corresponde ao filtro solicitado."
    linhas = [
        f"- **{produto.codigo} · {produto.nome}** — disponível: {produto.quantidade_atual} "
        f"{produto.unidade}, mínimo: {produto.estoque_minimo} {produto.unidade}, "
        f"estoque {situacao_estoque(produto)}."
        for produto in produtos
    ]
    return f"**Produtos encontrados: {len(produtos)}**\n\n" + "\n".join(linhas)


def construir_grafo(
    modelo,
    ferramenta: Callable[[str], ProdutoConsultado] | None = None,
):
    classificador = modelo.with_structured_output(Decisao)

    def interpretar(estado: Estado) -> dict:
        pergunta = estado["pergunta"]
        decisao = classificador.invoke([
            ("system", "Classifique a pergunta. Use consulta para pedidos de dados reais "
             "de um produto ou de códigos específicos. Use listagem para pedidos de vários "
             "produtos por situação, sem códigos específicos. Na rota listagem, indique o filtro: "
             "todos para o catálogo inteiro, disponiveis para produtos em estoque, "
             "abaixo_do_minimo para produtos abaixo do mínimo, normal para estoque normal "
             "ou em dia e esgotados para sem estoque. Use conceito para dúvidas teóricas e "
             "fora_do_escopo para outros assuntos ou pedidos de alteração de dados."),
            ("human", pergunta),
        ])
        codigos = set(re.findall(r"\bPRD-[0-9]{3}\b", pergunta.upper()))
        codigo = next(iter(codigos)) if len(codigos) == 1 else ""
        return {"rota": decisao.rota, "codigo": codigo, "filtro": decisao.filtro}

    def executar_consulta(estado: Estado) -> dict:
        codigo = estado["codigo"]
        if not codigo:
            return {"resposta": "Informe um único código de produto, como PRD-001."}
        if ferramenta is None:
            return {"resposta": f"Consulta ao produto {codigo} identificada. "
                                "A chamada à API será integrada na próxima etapa."}
        try:
            produto = ferramenta(codigo)
        except ErroConsulta as erro:
            return {"resposta": str(erro)}

        situacao = situacao_estoque(produto)

        recomendacao = " Recomendo repor o estoque." if situacao != "normal" else ""
        return {
            "resposta": (
                f"{produto.nome} ({produto.codigo}). "
                f"Quantidade atual: {produto.quantidade_atual} {produto.unidade}. "
                f"Estoque mínimo: {produto.estoque_minimo} {produto.unidade}. "
                f"Estoque {situacao}.{recomendacao}"
            )
        }

    def executar_listagem(estado: Estado) -> dict:
        if ferramenta is None:
            return {"resposta": "Listagem identificada. A API é usada no grafo integrado."}
        try:
            return {"resposta": formatar_listagem(estado["filtro"])}
        except ErroConsulta as erro:
            return {"resposta": str(erro)}

    def responder(estado: Estado) -> dict:
        if estado["rota"] == "fora_do_escopo":
            return {"resposta": "Posso ajudar com consultas e conceitos de estoque."}
        mensagem = modelo.invoke([
            ("system", "Explique o conceito de estoque em português, brevemente. "
             "Não invente dados de produtos nem afirme ter consultado uma API."),
            ("human", estado["pergunta"]),
        ])
        return {"resposta": mensagem.text}

    grafo = StateGraph(Estado)
    grafo.add_node("interpretar", interpretar)
    grafo.add_node("executar_consulta", executar_consulta)
    grafo.add_node("executar_listagem", executar_listagem)
    grafo.add_node("responder", responder)
    grafo.add_edge(START, "interpretar")
    grafo.add_conditional_edges("interpretar", lambda estado: estado["rota"], {
        "consulta": "executar_consulta",
        "listagem": "executar_listagem",
        "conceito": "responder",
        "fora_do_escopo": "responder",
    })
    grafo.add_edge("executar_consulta", END)
    grafo.add_edge("executar_listagem", END)
    grafo.add_edge("responder", END)
    return grafo.compile()


def main():
    load_dotenv(Path(__file__).with_name(".env"))
    chave = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not chave:
        raise SystemExit("Configure sua chave Gemini no arquivo .env na raiz do projeto.")
    pergunta = input("Pergunta sobre estoque: ").strip()
    if not pergunta:
        raise SystemExit("Digite uma pergunta para executar o agente.")

    modelo = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        api_key=chave,
        temperature=0,
        timeout=30,
        max_retries=1,
    )
    estado = construir_grafo(modelo, ferramenta=consultar_produto).invoke({"pergunta": pergunta})
    print(f"Rota: {estado['rota']}")
    print(estado["resposta"])


if __name__ == "__main__":
    main()
