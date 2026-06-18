"""Schemas Pydantic (v2) para validação de entrada e serialização de saída.

Regras de negócio concentradas aqui:

* ``nome``: obrigatório, sanitizado (sem espaços extras nem caracteres de
  controle), entre 3 e 100 caracteres.
* ``preco``: ``Decimal`` obrigatório, estritamente maior que zero, com no
  máximo duas casas decimais e dentro do limite de ``Numeric(10, 2)``.
* ``estoque``: padrão ``0``, nunca negativo e dentro do limite de ``int``.
* ``ativo``: padrão ``True``.

Valores monetários são serializados como *string* decimal com duas casas
(ex.: ``"249.90"``) para preservar a precisão e evitar erros de ponto
flutuante na resposta da API.
"""

from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

# Limites derivados de Numeric(10, 2) e do inteiro do PostgreSQL.
PRECO_MAXIMO = Decimal("99999999.99")
ESTOQUE_MAXIMO = 2_147_483_647


def sanitizar_nome(valor: str) -> str:
    """Normaliza e valida o nome do produto.

    Remove espaços nas extremidades, colapsa espaços internos em um único e
    descarta caracteres de controle/não imprimíveis (sanitização de entrada).
    Em seguida valida o comprimento (3 a 100 caracteres) sobre o texto já
    normalizado.
    """
    normalizado = " ".join(valor.split())
    normalizado = "".join(caractere for caractere in normalizado if caractere.isprintable())
    if len(normalizado) < 3:
        raise ValueError("O nome deve ter no mínimo 3 caracteres.")
    if len(normalizado) > 100:
        raise ValueError("O nome deve ter no máximo 100 caracteres.")
    return normalizado


def validar_preco(valor: Decimal) -> Decimal:
    """Valida o preço e o normaliza para duas casas decimais."""
    if valor <= 0:
        raise ValueError("O preço deve ser maior que zero.")
    if valor > PRECO_MAXIMO:
        raise ValueError("O preço excede o valor máximo permitido (99999999.99).")
    return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def validar_estoque(valor: int) -> int:
    """Valida o estoque (não negativo e dentro do limite de inteiro)."""
    if valor < 0:
        raise ValueError("O estoque não pode ser negativo.")
    if valor > ESTOQUE_MAXIMO:
        raise ValueError("O estoque excede o valor máximo permitido.")
    return valor


class ProdutoBase(BaseModel):
    """Campos comuns e regras de validação de um produto."""

    nome: str = Field(
        ...,
        description="Nome do produto (3 a 100 caracteres, sem espaços extras).",
    )
    preco: Decimal = Field(
        ...,
        description="Preço do produto. Deve ser maior que zero (até 2 casas).",
    )
    estoque: int = Field(
        default=0,
        description="Quantidade em estoque. Não pode ser negativa.",
    )
    ativo: bool = Field(
        default=True,
        description="Indica se o produto está ativo.",
    )

    @field_validator("nome")
    @classmethod
    def _validar_nome(cls, valor: str) -> str:
        return sanitizar_nome(valor)

    @field_validator("preco")
    @classmethod
    def _validar_preco(cls, valor: Decimal) -> Decimal:
        return validar_preco(valor)

    @field_validator("estoque")
    @classmethod
    def _validar_estoque(cls, valor: int) -> int:
        return validar_estoque(valor)


class ProdutoCreate(ProdutoBase):
    """Schema utilizado na criação de um produto (corpo do ``POST``)."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "nome": "Teclado Mecânico",
                "preco": "249.90",
                "estoque": 15,
                "ativo": True,
            }
        }
    )


class ProdutoUpdate(BaseModel):
    """Schema para atualização parcial (``PATCH``).

    Todos os campos são opcionais; apenas os campos efetivamente enviados serão
    atualizados. Campos enviados explicitamente como ``null`` são rejeitados,
    pois as colunas correspondentes não aceitam valores nulos.
    """

    nome: Optional[str] = Field(default=None, description="Novo nome do produto.")
    preco: Optional[Decimal] = Field(default=None, description="Novo preço.")
    estoque: Optional[int] = Field(default=None, description="Novo estoque.")
    ativo: Optional[bool] = Field(default=None, description="Novo status ativo.")

    model_config = ConfigDict(
        json_schema_extra={"example": {"preco": "199.90", "estoque": 30}}
    )

    @field_validator("nome")
    @classmethod
    def _validar_nome(cls, valor: Optional[str]) -> Optional[str]:
        if valor is None:
            raise ValueError("O nome não pode ser nulo.")
        return sanitizar_nome(valor)

    @field_validator("preco")
    @classmethod
    def _validar_preco(cls, valor: Optional[Decimal]) -> Optional[Decimal]:
        if valor is None:
            raise ValueError("O preço não pode ser nulo.")
        return validar_preco(valor)

    @field_validator("estoque")
    @classmethod
    def _validar_estoque(cls, valor: Optional[int]) -> Optional[int]:
        if valor is None:
            raise ValueError("O estoque não pode ser nulo.")
        return validar_estoque(valor)


class ProdutoResponse(BaseModel):
    """Schema de saída retornado pela API ao representar um produto."""

    id: int = Field(..., description="Identificador único do produto.")
    nome: str = Field(..., description="Nome do produto.")
    preco: Decimal = Field(..., description="Preço do produto (string decimal).")
    estoque: int = Field(..., description="Quantidade em estoque.")
    ativo: bool = Field(..., description="Indica se o produto está ativo.")
    created_at: datetime = Field(..., description="Data/hora de criação.")
    updated_at: datetime = Field(..., description="Data/hora da última atualização.")

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "example": {
                "id": 1,
                "nome": "Teclado Mecânico",
                "preco": "249.90",
                "estoque": 15,
                "ativo": True,
                "created_at": "2026-06-18T12:00:00+00:00",
                "updated_at": "2026-06-18T12:00:00+00:00",
            }
        },
    )

    @field_serializer("preco")
    def serializar_preco(self, valor: Decimal) -> str:
        """Garante a serialização do preço como string com duas casas."""
        return f"{valor:.2f}"


class ErroResponse(BaseModel):
    """Formato padronizado das respostas de erro da API."""

    success: bool = Field(default=False, description="Sempre ``false`` em erros.")
    message: str = Field(..., description="Mensagem legível do erro.")
    detail: str = Field(..., description="Alias de ``message`` (compatibilidade).")
    details: List[dict] = Field(
        default_factory=list, description="Lista de detalhes do erro (quando houver)."
    )

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": False,
                "message": "Produto não encontrado",
                "detail": "Produto não encontrado",
                "details": [],
            }
        }
    )
