"""Modelos ORM (SQLAlchemy) da aplicação."""

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Integer,
    Numeric,
    String,
    func,
    text,
)

from app.database import Base


class Produto(Base):
    """Representa um produto persistido na tabela ``produtos``.

    Atributos:
        id: Chave primária inteira gerada automaticamente pelo banco.
        nome: Nome do produto (3 a 100 caracteres, único e indexado).
        preco: Preço do produto (``Numeric(10, 2)`` — valor monetário exato).
        estoque: Quantidade em estoque (nunca negativa, padrão ``0``).
        ativo: Indica se o produto está ativo (padrão ``True``).
        created_at: Data/hora de criação (preenchida automaticamente).
        updated_at: Data/hora da última atualização (atualizada em cada update).
    """

    __tablename__ = "produtos"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    # ``unique=True`` + ``index=True`` cria um índice único — garante a
    # prevenção de duplicidade no banco e acelera buscas por nome.
    nome = Column(String(100), nullable=False, unique=True, index=True)
    # Numeric(10, 2): valores monetários exatos (sem erros de ponto flutuante).
    preco = Column(Numeric(10, 2), nullable=False)
    estoque = Column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    ativo = Column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    # Campos de auditoria preenchidos pelo banco/ORM automaticamente.
    created_at = Column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )

    def __repr__(self) -> str:
        """Retorna uma representação legível do produto para depuração."""
        return (
            f"Produto(id={self.id!r}, nome={self.nome!r}, "
            f"preco={self.preco!r}, estoque={self.estoque!r}, "
            f"ativo={self.ativo!r})"
        )
