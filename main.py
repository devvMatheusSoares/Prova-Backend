"""Ponto de entrada da aplicação FastAPI."""

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI

from app.database import Base, engine
from app.exception_handlers import register_exception_handlers
from app.logging_config import configurar_logging
from app.middleware import LoggingMiddleware
from app.routers import health, produtos
from app.settings import settings

# Configura o logging antes de qualquer outra coisa.
configurar_logging()
logger = logging.getLogger(__name__)

# Tags exibidas e descritas na documentação OpenAPI.
_OPENAPI_TAGS = [
    {"name": "Produtos", "description": "Operações de gerenciamento de produtos."},
    {"name": "Health", "description": "Verificações de saúde da API e do banco."},
]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Gerencia o ciclo de vida da aplicação (inicialização e encerramento)."""
    logger.info("Iniciando a aplicação no ambiente '%s'.", settings.environment)
    if settings.auto_create_tables:
        # Conveniência para dev/testes. Em produção, prefira o Alembic.
        logger.info("Criando tabelas (auto_create_tables=True).")
        Base.metadata.create_all(bind=engine)
    yield
    logger.info("Encerrando a aplicação.")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=settings.app_description,
    lifespan=lifespan,
    openapi_tags=_OPENAPI_TAGS,
)

# Middleware de logging estruturado de requisições.
app.add_middleware(LoggingMiddleware)

# Handlers globais de exceção (respostas de erro padronizadas).
register_exception_handlers(app)

# Rotas da aplicação.
app.include_router(produtos.router)
app.include_router(health.router)
