"""Ferramenta de consulta à API de estoque."""

import os
import re

import httpx
from pydantic import BaseModel, Field


class ProdutoConsultado(BaseModel):
    codigo: str
    nome: str = Field(min_length=1)
    unidade: str = Field(min_length=1)
    quantidade_atual: int = Field(ge=0, strict=True)
    estoque_minimo: int = Field(ge=0, strict=True)


class ErroConsulta(Exception):
    """Falha prevista na consulta de estoque."""


def consultar_produto(codigo: str) -> ProdutoConsultado:
    """Recebe um código PRD-XXX e retorna os dados validados do produto."""
    if not re.fullmatch(r"PRD-[0-9]{3}", codigo):
        raise ErroConsulta("Use um código no formato PRD-001.")

    resposta = _buscar(f"/produtos/{codigo}", codigo)
    try:
        produto = ProdutoConsultado.model_validate(resposta.json())
    except ValueError as erro:
        raise ErroConsulta("A API retornou dados de produto inválidos.") from erro
    if produto.codigo != codigo:
        raise ErroConsulta("A API retornou um código diferente do solicitado.")
    return produto


def _buscar(caminho: str, codigo: str | None = None) -> httpx.Response:
    url = os.getenv("ESTOQUE_API_URL", "http://127.0.0.1:8000").rstrip("/")
    try:
        resposta = httpx.get(f"{url}{caminho}", timeout=5.0)
    except httpx.RequestError as erro:
        raise ErroConsulta("Não foi possível conectar à API de estoque. Confira se ela está rodando.") from erro

    if resposta.status_code == 404 and codigo is not None:
        raise ErroConsulta(f"Produto {codigo} não encontrado.")
    if resposta.status_code == 503:
        raise ErroConsulta("A API de estoque está temporariamente indisponível.")
    if resposta.status_code != 200:
        raise ErroConsulta(f"A consulta falhou (HTTP {resposta.status_code}).")
    return resposta


class Catalogo(BaseModel):
    produtos: list[ProdutoConsultado]


def listar_produtos() -> list[ProdutoConsultado]:
    """Consulta o catálogo e valida os dados dos produtos."""
    resposta = _buscar("/produtos")
    try:
        return Catalogo.model_validate_json(resposta.content).produtos
    except ValueError as erro:
        raise ErroConsulta("A API retornou um catálogo inválido.") from erro
