"""Interface HTTP local do agente de estoque para o n8n."""

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field

from agente import construir_grafo
from ferramentas import consultar_produto

app = FastAPI(title="Agente de Estoque")


class Pergunta(BaseModel):
    pergunta: str = Field(min_length=1, max_length=2000)


@lru_cache(maxsize=1)
def obter_grafo():
    load_dotenv(Path(__file__).with_name(".env"))
    chave = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
    if not chave:
        raise HTTPException(503, "Configure a chave do Gemini no arquivo .env.")
    modelo = ChatGoogleGenerativeAI(
        model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
        api_key=chave,
        temperature=0,
        timeout=30,
        max_retries=1,
    )
    return construir_grafo(modelo, ferramenta=consultar_produto)


@app.post("/consultar")
def consultar(entrada: Pergunta):
    pergunta = entrada.pergunta.strip()
    if not pergunta:
        raise HTTPException(422, "Informe uma pergunta sobre estoque.")
    grafo = obter_grafo()
    estado = grafo.invoke({"pergunta": pergunta})
    return {
        "rota": estado["rota"],
        "codigo": estado.get("codigo", ""),
        "resposta": estado["resposta"],
    }
