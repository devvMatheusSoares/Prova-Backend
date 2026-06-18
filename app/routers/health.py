"""Rotas de verificação de saúde (health checks).

Seguindo o padrão de orquestradores (ex.: Kubernetes), há duas verificações:

* ``GET /health``        — *liveness*: indica que a aplicação está no ar.
* ``GET /health/ready``  — *readiness*: valida também a conexão com o banco.
"""

import logging

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.dependencies import get_db

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    summary="Liveness check",
    response_description="Aplicação no ar.",
)
def health() -> dict:
    """Verificação simples de que a aplicação está respondendo."""
    return {"status": "ok"}


@router.get(
    "/health/ready",
    summary="Readiness check",
    response_description="Aplicação e banco de dados disponíveis.",
)
def readiness(db: Session = Depends(get_db)):
    """Verifica a saúde da API **e** a conectividade com o banco de dados.

    Retorna ``200`` com ``{"status": "healthy", "database": "connected"}`` se o
    banco responder, ou ``503`` com ``{"status": "unhealthy", ...}`` caso
    contrário.
    """
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("Readiness falhou: banco de dados indisponível.")
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unhealthy", "database": "disconnected"},
        )
    return {"status": "healthy", "database": "connected"}
