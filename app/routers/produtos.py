"""Rotas (endpoints) de produtos.

A camada de rotas apenas recebe a requisição, delega para a camada de serviços
e devolve a resposta. Os erros de domínio lançados pelos serviços são
convertidos em respostas HTTP padronizadas pelos *handlers* globais.
"""

from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app import services
from app.dependencies import ParametrosListagem, get_db, parametros_listagem
from app.schemas import ErroResponse, ProdutoCreate, ProdutoResponse, ProdutoUpdate

# Sem prefixo e com caminhos explícitos para manter compatibilidade total com
# o contrato e os testes já existentes.
router = APIRouter(tags=["Produtos"])

# Respostas de erro reutilizadas na documentação OpenAPI.
_RESP_VALIDACAO = {422: {"model": ErroResponse, "description": "Dados inválidos"}}
_RESP_NAO_ENCONTRADO = {404: {"model": ErroResponse, "description": "Produto não encontrado"}}
_RESP_DUPLICADO = {409: {"model": ErroResponse, "description": "Já existe produto com este nome"}}


@router.get(
    "/produtos",
    response_model=List[ProdutoResponse],
    status_code=status.HTTP_200_OK,
    summary="Listar produtos",
    response_description="Lista de produtos encontrados.",
    responses={**_RESP_VALIDACAO},
)
def listar_produtos(
    params: ParametrosListagem = Depends(parametros_listagem),
    db: Session = Depends(get_db),
) -> List[ProdutoResponse]:
    """Lista produtos com **paginação**, **busca por nome** e **ordenação**.

    - Paginação: ``skip`` e ``limit`` (com valor padrão e limite máximo).
    - Busca: ``nome`` realiza busca parcial (ILIKE), sem diferenciar caixa.
    - Ordenação: ``sort`` (campo) e ``order`` (``asc``/``desc``).
    """
    return services.listar_produtos(
        db,
        skip=params.skip,
        limit=params.limit,
        nome=params.nome,
        sort=params.sort,
        order=params.order,
    )


@router.post(
    "/produtos",
    response_model=ProdutoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Criar produto",
    response_description="Produto criado com sucesso.",
    responses={**_RESP_DUPLICADO, **_RESP_VALIDACAO},
)
def criar_produto(
    produto: ProdutoCreate,
    db: Session = Depends(get_db),
) -> ProdutoResponse:
    """Cria um novo produto.

    Retorna **409 Conflict** caso já exista um produto com o mesmo nome.
    """
    return services.criar_produto(db, produto)


@router.get(
    "/produtos/{produto_id}",
    response_model=ProdutoResponse,
    status_code=status.HTTP_200_OK,
    summary="Buscar produto por ID",
    response_description="Produto encontrado.",
    responses={**_RESP_NAO_ENCONTRADO},
)
def buscar_produto(
    produto_id: int,
    db: Session = Depends(get_db),
) -> ProdutoResponse:
    """Busca um único produto pelo seu identificador.

    Retorna **404 Not Found** caso o produto não exista.
    """
    return services.obter_produto(db, produto_id)


@router.patch(
    "/produtos/{produto_id}",
    response_model=ProdutoResponse,
    status_code=status.HTTP_200_OK,
    summary="Atualizar produto parcialmente",
    response_description="Produto atualizado com sucesso.",
    responses={**_RESP_NAO_ENCONTRADO, **_RESP_DUPLICADO, **_RESP_VALIDACAO},
)
def atualizar_produto(
    produto_id: int,
    dados: ProdutoUpdate,
    db: Session = Depends(get_db),
) -> ProdutoResponse:
    """Atualiza **apenas os campos enviados** de um produto existente.

    - **404** se o produto não existir.
    - **409** se o novo nome já pertencer a outro produto.
    - **422** se nenhum campo for informado ou os dados forem inválidos.
    """
    return services.atualizar_produto_parcial(db, produto_id, dados)


@router.delete(
    "/produtos/{produto_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remover produto",
    response_description="Produto removido (sem conteúdo).",
    responses={**_RESP_NAO_ENCONTRADO},
)
def remover_produto(
    produto_id: int,
    db: Session = Depends(get_db),
) -> None:
    """Remove um produto pelo seu identificador.

    Retorna **404 Not Found** caso o produto não exista.
    """
    services.remover_produto(db, produto_id)
    return None
