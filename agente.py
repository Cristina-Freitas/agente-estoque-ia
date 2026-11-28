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

from ferramentas import ErroConsulta, ProdutoConsultado, consultar_produto


class Decisao(BaseModel):
    rota: Literal["consulta", "conceito", "fora_do_escopo"]


class Estado(TypedDict, total=False):
    pergunta: str
    rota: str
    codigo: str
    resposta: str


def construir_grafo(
    modelo,
    ferramenta: Callable[[str], ProdutoConsultado] | None = None,
):
    classificador = modelo.with_structured_output(Decisao)

    def interpretar(estado: Estado) -> dict:
        pergunta = estado["pergunta"]
        decisao = classificador.invoke([
            ("system", "Classifique a pergunta. Use consulta para pedidos de dados reais "
             "sobre produtos ou estoque, conceito para dúvidas teóricas de estoque e "
             "fora_do_escopo para outros assuntos ou pedidos de alteração de dados."),
            ("human", pergunta),
        ])
        codigos = set(re.findall(r"\bPRD-[0-9]{3}\b", pergunta.upper()))
        codigo = next(iter(codigos)) if len(codigos) == 1 else ""
        return {"rota": decisao.rota, "codigo": codigo}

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

        if produto.quantidade_atual == 0:
            situacao = "esgotado"
        elif produto.quantidade_atual < produto.estoque_minimo:
            situacao = "baixo"
        else:
            situacao = "normal"

        recomendacao = " Recomendo repor o estoque." if situacao != "normal" else ""
        return {
            "resposta": (
                f"{produto.nome} ({produto.codigo}). "
                f"Quantidade atual: {produto.quantidade_atual} {produto.unidade}. "
                f"Estoque mínimo: {produto.estoque_minimo} {produto.unidade}. "
                f"Estoque {situacao}.{recomendacao}"
            )
        }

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
    grafo.add_node("responder", responder)
    grafo.add_edge(START, "interpretar")
    grafo.add_conditional_edges("interpretar", lambda estado: estado["rota"], {
        "consulta": "executar_consulta",
        "conceito": "responder",
        "fora_do_escopo": "responder",
    })
    grafo.add_edge("executar_consulta", END)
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
