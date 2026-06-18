"""Dependências da aplicação (injeção de dependência do FastAPI)."""

from dataclasses import dataclass
from typing import Generator, Optional

from fastapi import Query
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.settings import settings

# Colunas pelas quais a listagem pode ser ordenada (validadas via regex).
ORDENACOES_PERMITIDAS = "id|nome|preco|estoque|created_at|updated_at"


def get_db() -> Generator[Session, None, None]:
    """Fornece uma sessão de banco de dados por requisição.

    A sessão é criada no início da requisição e garantidamente fechada ao
    final (mesmo em caso de exceção), através do bloco ``finally``. Esta função
    é injetada nos endpoints via ``Depends(get_db)``.
    """
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@dataclass
class ParametrosListagem:
    """Agrupa os parâmetros de paginação, busca e ordenação da listagem."""

    skip: int
    limit: int
    nome: Optional[str]
    sort: Optional[str]
    order: str


def parametros_listagem(
    skip: int = Query(
        default=0,
        ge=0,
        description="Quantidade de registros a pular (paginação).",
    ),
    limit: int = Query(
        default=settings.default_page_limit,
        ge=1,
        le=settings.max_page_limit,
        description=(
            "Quantidade máxima de registros a retornar "
            f"(padrão {settings.default_page_limit}, máximo {settings.max_page_limit})."
        ),
    ),
    nome: Optional[str] = Query(
        default=None,
        min_length=1,
        max_length=100,
        description="Filtra por nome (busca parcial, sem diferenciar maiúsculas).",
    ),
    sort: Optional[str] = Query(
        default=None,
        pattern=f"^({ORDENACOES_PERMITIDAS})$",
        description="Campo de ordenação. Ex.: nome, preco, estoque, created_at.",
    ),
    order: str = Query(
        default="asc",
        pattern="^(asc|desc)$",
        description="Direção da ordenação: 'asc' (crescente) ou 'desc'.",
    ),
) -> ParametrosListagem:
    """Constrói e valida os parâmetros de listagem da rota ``GET /produtos``."""
    return ParametrosListagem(skip=skip, limit=limit, nome=nome, sort=sort, order=order)
