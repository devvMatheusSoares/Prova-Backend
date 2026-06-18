"""Handlers globais de exceções (respostas de erro padronizadas).

Centraliza a tradução de exceções (de domínio, de validação e inesperadas)
para o formato padrão::

    {"success": false, "message": "...", "detail": "...", "details": [...]}

O campo ``detail`` espelha ``message`` para manter compatibilidade com o
contrato anterior da API.
"""

import logging
from typing import List, Optional

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.exceptions import (
    AtualizacaoVaziaError,
    ErroBancoDadosError,
    ProdutoDuplicadoError,
    ProdutoNaoEncontradoError,
)

logger = logging.getLogger(__name__)


def _resposta_erro(
    status_code: int, message: str, details: Optional[List[dict]] = None
) -> JSONResponse:
    """Monta uma resposta de erro no formato padronizado."""
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "message": message,
            "detail": message,
            "details": details or [],
        },
    )


def _formatar_detalhes(erros: List[dict]) -> List[dict]:
    """Converte os erros de validação do Pydantic em ``{campo, mensagem}``."""
    return [
        {
            "campo": ".".join(str(parte) for parte in erro.get("loc", [])),
            "mensagem": erro.get("msg", ""),
        }
        for erro in erros
    ]


def register_exception_handlers(app: FastAPI) -> None:
    """Registra todos os handlers globais de exceção na aplicação."""

    @app.exception_handler(ProdutoNaoEncontradoError)
    async def _produto_nao_encontrado(request: Request, exc: ProdutoNaoEncontradoError):
        logger.info("Recurso não encontrado: %s", exc)
        return _resposta_erro(status.HTTP_404_NOT_FOUND, str(exc))

    @app.exception_handler(ProdutoDuplicadoError)
    async def _produto_duplicado(request: Request, exc: ProdutoDuplicadoError):
        logger.info("Conflito de duplicidade: %s", exc)
        return _resposta_erro(status.HTTP_409_CONFLICT, str(exc))

    @app.exception_handler(AtualizacaoVaziaError)
    async def _atualizacao_vazia(request: Request, exc: AtualizacaoVaziaError):
        return _resposta_erro(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc))

    @app.exception_handler(ErroBancoDadosError)
    async def _erro_banco(request: Request, exc: ErroBancoDadosError):
        logger.error("Erro de banco de dados: %s", exc)
        return _resposta_erro(status.HTTP_500_INTERNAL_SERVER_ERROR, str(exc))

    @app.exception_handler(RequestValidationError)
    async def _erro_validacao_requisicao(request: Request, exc: RequestValidationError):
        return _resposta_erro(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Erro de validação nos dados enviados",
            _formatar_detalhes(exc.errors()),
        )

    @app.exception_handler(ValidationError)
    async def _erro_validacao_pydantic(request: Request, exc: ValidationError):
        return _resposta_erro(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Erro de validação nos dados enviados",
            _formatar_detalhes(exc.errors()),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_exception(request: Request, exc: StarletteHTTPException):
        mensagem = exc.detail if isinstance(exc.detail, str) else "Erro na requisição"
        return _resposta_erro(exc.status_code, mensagem)

    @app.exception_handler(Exception)
    async def _erro_interno(request: Request, exc: Exception):
        logger.exception("Erro interno não tratado.")
        return _resposta_erro(
            status.HTTP_500_INTERNAL_SERVER_ERROR, "Erro interno do servidor"
        )
