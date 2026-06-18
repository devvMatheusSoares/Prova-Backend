"""Exceções de domínio da aplicação.

Estas exceções são lançadas pela camada de serviços e desacopladas do
framework web. Os *handlers* globais (em ``app/exception_handlers.py``) são os
responsáveis por traduzi-las para respostas HTTP padronizadas. Esse desenho
respeita o princípio da inversão de dependência (SOLID): a regra de negócio
não conhece detalhes de HTTP.
"""

from typing import Optional


class ProdutoError(Exception):
    """Exceção base para erros relacionados a produtos."""


class ProdutoNaoEncontradoError(ProdutoError):
    """Lançada quando um produto não é encontrado pelo ``id``."""

    def __init__(self, produto_id: Optional[int] = None) -> None:
        self.produto_id = produto_id
        super().__init__("Produto não encontrado")


class ProdutoDuplicadoError(ProdutoError):
    """Lançada ao tentar criar/atualizar um produto com nome já existente."""

    def __init__(self, nome: Optional[str] = None) -> None:
        self.nome = nome
        super().__init__("Já existe um produto com este nome")


class AtualizacaoVaziaError(ProdutoError):
    """Lançada quando um PATCH não informa nenhum campo para atualizar."""

    def __init__(self) -> None:
        super().__init__("Informe ao menos um campo para atualização")


class ErroBancoDadosError(ProdutoError):
    """Lançada quando ocorre uma falha inesperada ao acessar o banco."""

    def __init__(self) -> None:
        super().__init__("Erro ao acessar o banco de dados")
