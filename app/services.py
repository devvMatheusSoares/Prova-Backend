"""Camada de serviços: regras de acesso e manipulação de dados.

Isola a lógica de negócio das rotas (controllers), facilitando testes e
manutenção. As operações de escrita registram *logs*, tratam erros de banco
com *rollback* e lançam exceções de domínio (traduzidas para HTTP pelos
handlers globais). Consultas usam paginação, filtro e ordenação no próprio
banco, evitando carregar dados desnecessários.
"""

import logging
from typing import List, Optional

from sqlalchemy import asc, desc
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.exceptions import (
    AtualizacaoVaziaError,
    ErroBancoDadosError,
    ProdutoDuplicadoError,
    ProdutoNaoEncontradoError,
)
from app.models import Produto
from app.schemas import ProdutoCreate, ProdutoUpdate

logger = logging.getLogger(__name__)

# Mapa de colunas ordenáveis (evita ordenar por entrada arbitrária do usuário).
_COLUNAS_ORDENACAO = {
    "id": Produto.id,
    "nome": Produto.nome,
    "preco": Produto.preco,
    "estoque": Produto.estoque,
    "created_at": Produto.created_at,
    "updated_at": Produto.updated_at,
}


def _montar_termo_busca(nome: str) -> str:
    """Monta o termo de busca parcial, escapando curingas de LIKE/ILIKE."""
    limpo = nome.strip()
    for caractere in ("\\", "%", "_"):
        limpo = limpo.replace(caractere, f"\\{caractere}")
    return f"%{limpo}%"


def listar_produtos(
    db: Session,
    *,
    skip: int = 0,
    limit: int = 20,
    nome: Optional[str] = None,
    sort: Optional[str] = None,
    order: str = "asc",
) -> List[Produto]:
    """Lista produtos com paginação, busca por nome e ordenação opcionais."""
    consulta = db.query(Produto)

    if nome:
        # ILIKE = busca parcial sem diferenciar maiúsculas/minúsculas (Postgres).
        consulta = consulta.filter(Produto.nome.ilike(_montar_termo_busca(nome), escape="\\"))

    coluna = _COLUNAS_ORDENACAO.get(sort or "id", Produto.id)
    consulta = consulta.order_by(desc(coluna) if order == "desc" else asc(coluna))

    return consulta.offset(skip).limit(limit).all()


def buscar_produto(db: Session, produto_id: int) -> Optional[Produto]:
    """Busca um produto pelo ``id``; retorna ``None`` se não existir."""
    return db.query(Produto).filter(Produto.id == produto_id).first()


def obter_produto(db: Session, produto_id: int) -> Produto:
    """Obtém um produto pelo ``id`` ou lança ``ProdutoNaoEncontradoError``."""
    produto = buscar_produto(db, produto_id)
    if produto is None:
        raise ProdutoNaoEncontradoError(produto_id)
    return produto


def _existe_nome(db: Session, nome: str, ignorar_id: Optional[int] = None) -> bool:
    """Verifica (de forma eficiente) se já existe produto com o nome dado."""
    subconsulta = db.query(Produto.id).filter(Produto.nome == nome)
    if ignorar_id is not None:
        subconsulta = subconsulta.filter(Produto.id != ignorar_id)
    return bool(db.query(subconsulta.exists()).scalar())


def criar_produto(db: Session, dados: ProdutoCreate) -> Produto:
    """Cria e persiste um novo produto, evitando nomes duplicados."""
    if _existe_nome(db, dados.nome):
        raise ProdutoDuplicadoError(dados.nome)

    produto = Produto(**dados.model_dump())
    db.add(produto)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        logger.warning("Conflito de unicidade ao criar produto (nome=%r).", dados.nome)
        raise ProdutoDuplicadoError(dados.nome)
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Erro de banco ao criar produto.")
        raise ErroBancoDadosError() from exc

    db.refresh(produto)
    logger.info("Produto criado (id=%s, nome=%r).", produto.id, produto.nome)
    return produto


def atualizar_produto_parcial(
    db: Session, produto_id: int, dados: ProdutoUpdate
) -> Produto:
    """Atualiza parcialmente um produto (apenas os campos enviados)."""
    produto = obter_produto(db, produto_id)

    alteracoes = dados.model_dump(exclude_unset=True)
    if not alteracoes:
        raise AtualizacaoVaziaError()

    if "nome" in alteracoes and _existe_nome(db, alteracoes["nome"], ignorar_id=produto_id):
        raise ProdutoDuplicadoError(alteracoes["nome"])

    for campo, valor in alteracoes.items():
        setattr(produto, campo, valor)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        logger.warning("Conflito de unicidade ao atualizar produto (id=%s).", produto_id)
        raise ProdutoDuplicadoError(alteracoes.get("nome"))
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Erro de banco ao atualizar produto.")
        raise ErroBancoDadosError() from exc

    db.refresh(produto)
    logger.info(
        "Produto atualizado (id=%s, campos=%s).", produto_id, list(alteracoes.keys())
    )
    return produto


def remover_produto(db: Session, produto_id: int) -> None:
    """Remove um produto pelo ``id`` ou lança ``ProdutoNaoEncontradoError``."""
    produto = obter_produto(db, produto_id)
    db.delete(produto)
    try:
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        logger.exception("Erro de banco ao remover produto.")
        raise ErroBancoDadosError() from exc

    logger.info("Produto removido (id=%s).", produto_id)
