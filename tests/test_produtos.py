"""Suíte de testes da API de Produtos.

Cobre os casos obrigatórios (CRUD, persistência, isolamento), os casos de
validação de regras de negócio (parametrizados), o endpoint de saúde e as
melhorias de produção: paginação, busca/ordenação, duplicidade (409), PATCH,
auditoria, serialização monetária (Decimal), readiness com banco, falha de
banco/rollback e casos extremos.

Os testes utilizam o ``TestClient`` do FastAPI sobre um banco PostgreSQL
exclusivo de testes, com tabelas recriadas a cada teste (isolamento total).
"""

import time
from datetime import datetime
from typing import Dict

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.settings import settings

# ---------------------------------------------------------------------------
# Endpoint de saúde (liveness)
# ---------------------------------------------------------------------------


def test_health_check(client: TestClient) -> None:
    """O endpoint /health deve responder 200 com {"status": "ok"}."""
    resposta = client.get("/health")
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "ok"}


# ---------------------------------------------------------------------------
# Casos obrigatórios
# ---------------------------------------------------------------------------


def test_listar_produtos_banco_vazio(client: TestClient) -> None:
    """Com o banco vazio, GET /produtos deve retornar 200 e lista vazia."""
    resposta = client.get("/produtos")
    assert resposta.status_code == 200
    assert resposta.json() == []


def test_criar_produto(client: TestClient) -> None:
    """POST /produtos deve criar um produto e retornar 201 com os dados."""
    payload = {"nome": "Mouse Gamer", "preco": 150.0, "estoque": 5, "ativo": True}
    resposta = client.post("/produtos", json=payload)
    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["nome"] == "Mouse Gamer"
    # Valores monetários são serializados como string decimal com 2 casas.
    assert corpo["preco"] == "150.00"
    assert corpo["estoque"] == 5
    assert corpo["ativo"] is True
    # Campos de auditoria devem estar presentes.
    assert "created_at" in corpo
    assert "updated_at" in corpo


def test_criar_produto_gera_id(client: TestClient) -> None:
    """O produto criado deve possuir um ID inteiro gerado automaticamente."""
    payload = {"nome": "Monitor", "preco": 1200.0}
    resposta = client.post("/produtos", json=payload)
    assert resposta.status_code == 201
    corpo = resposta.json()
    assert "id" in corpo
    assert isinstance(corpo["id"], int)
    assert corpo["id"] >= 1


def test_criar_produto_valores_padrao(client: TestClient) -> None:
    """Sem estoque/ativo no payload, devem ser aplicados os padrões (0 e True)."""
    payload = {"nome": "Cadeira", "preco": 300.0}
    resposta = client.post("/produtos", json=payload)
    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["estoque"] == 0
    assert corpo["ativo"] is True


def test_criar_produto_remove_espacos_do_nome(client: TestClient) -> None:
    """Espaços extras no nome devem ser removidos/normalizados automaticamente."""
    payload = {"nome": "   Teclado    Sem   Fio   ", "preco": 99.9}
    resposta = client.post("/produtos", json=payload)
    assert resposta.status_code == 201
    assert resposta.json()["nome"] == "Teclado Sem Fio"


def test_persistencia_apos_criacao(client: TestClient) -> None:
    """O produto criado deve persistir e ser recuperável por GET /produtos/{id}."""
    payload = {"nome": "Headset", "preco": 250.0, "estoque": 3}
    criado = client.post("/produtos", json=payload).json()

    resposta = client.get(f"/produtos/{criado['id']}")
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["id"] == criado["id"]
    assert corpo["nome"] == "Headset"
    assert corpo["estoque"] == 3


def test_listar_produtos_apos_criacao(client: TestClient) -> None:
    """Após criar um produto, GET /produtos deve listá-lo."""
    client.post("/produtos", json={"nome": "Webcam", "preco": 199.9})
    resposta = client.get("/produtos")
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert len(corpo) == 1
    assert corpo[0]["nome"] == "Webcam"


def test_criar_multiplos_produtos(client: TestClient) -> None:
    """Vários produtos criados devem ser todos retornados na listagem."""
    client.post("/produtos", json={"nome": "Produto A", "preco": 10.0})
    client.post("/produtos", json={"nome": "Produto B", "preco": 20.0})
    client.post("/produtos", json={"nome": "Produto C", "preco": 30.0})

    resposta = client.get("/produtos")
    assert resposta.status_code == 200
    nomes = [produto["nome"] for produto in resposta.json()]
    assert nomes == ["Produto A", "Produto B", "Produto C"]


def test_buscar_produto_por_id(client: TestClient) -> None:
    """GET /produtos/{id} deve retornar 200 e o produto correto."""
    criado = client.post(
        "/produtos", json={"nome": "Impressora", "preco": 800.0}
    ).json()
    resposta = client.get(f"/produtos/{criado['id']}")
    assert resposta.status_code == 200
    assert resposta.json()["id"] == criado["id"]


def test_buscar_produto_inexistente(client: TestClient) -> None:
    """GET /produtos/{id} inexistente deve retornar 404 padronizado."""
    resposta = client.get("/produtos/9999")
    assert resposta.status_code == 404
    corpo = resposta.json()
    assert corpo["success"] is False
    assert corpo["message"] == "Produto não encontrado"


def test_remover_produto(client: TestClient) -> None:
    """DELETE /produtos/{id} de um produto existente deve retornar 204."""
    criado = client.post(
        "/produtos", json={"nome": "Produto Removível", "preco": 50.0}
    ).json()
    resposta = client.delete(f"/produtos/{criado['id']}")
    assert resposta.status_code == 204
    assert resposta.content == b""


def test_remover_produto_e_verificar_exclusao(client: TestClient) -> None:
    """Após remover, o produto não deve mais ser encontrado (404)."""
    criado = client.post(
        "/produtos", json={"nome": "Produto Temporário", "preco": 75.0}
    ).json()

    assert client.delete(f"/produtos/{criado['id']}").status_code == 204

    resposta = client.get(f"/produtos/{criado['id']}")
    assert resposta.status_code == 404
    assert resposta.json()["message"] == "Produto não encontrado"


def test_remover_produto_inexistente(client: TestClient) -> None:
    """DELETE /produtos/{id} inexistente deve retornar 404 padronizado."""
    resposta = client.delete("/produtos/9999")
    assert resposta.status_code == 404
    assert resposta.json()["message"] == "Produto não encontrado"


# ---------------------------------------------------------------------------
# Isolamento entre execuções
# ---------------------------------------------------------------------------


def test_isolamento_um_cria_produto(client: TestClient) -> None:
    """Cria um produto. Combinado ao teste seguinte, comprova o isolamento."""
    client.post("/produtos", json={"nome": "Produto Isolado", "preco": 12.0})
    resposta = client.get("/produtos")
    assert len(resposta.json()) == 1


def test_isolamento_dois_banco_vazio(client: TestClient) -> None:
    """O banco deve estar vazio novamente, provando o isolamento entre testes."""
    resposta = client.get("/produtos")
    assert resposta.status_code == 200
    assert resposta.json() == []


# ---------------------------------------------------------------------------
# Fixture produto_existente
# ---------------------------------------------------------------------------


def test_produto_existente_fixture(
    client: TestClient, produto_existente: Dict[str, object]
) -> None:
    """A fixture produto_existente deve inserir um produto recuperável via API."""
    assert produto_existente["id"] >= 1
    resposta = client.get(f"/produtos/{produto_existente['id']}")
    assert resposta.status_code == 200
    assert resposta.json()["nome"] == "Produto Existente"


# ---------------------------------------------------------------------------
# Casos limítrofes válidos (boundaries)
# ---------------------------------------------------------------------------


def test_nome_no_limite_minimo(client: TestClient) -> None:
    """Nome com exatamente 3 caracteres deve ser aceito."""
    resposta = client.post("/produtos", json={"nome": "ABC", "preco": 10.0})
    assert resposta.status_code == 201
    assert resposta.json()["nome"] == "ABC"


def test_nome_no_limite_maximo(client: TestClient) -> None:
    """Nome com exatamente 100 caracteres deve ser aceito."""
    nome = "A" * 100
    resposta = client.post("/produtos", json={"nome": nome, "preco": 10.0})
    assert resposta.status_code == 201
    assert resposta.json()["nome"] == nome


# ---------------------------------------------------------------------------
# Cobertura da dependência get_db
# ---------------------------------------------------------------------------


def test_get_db_fornece_e_fecha_sessao() -> None:
    """get_db deve fornecer uma Session e fechá-la ao encerrar o gerador."""
    gerador = get_db()
    db = next(gerador)
    assert isinstance(db, Session)
    # Ao avançar o gerador, o bloco finally é executado (db.close()).
    with pytest.raises(StopIteration):
        next(gerador)


# ---------------------------------------------------------------------------
# Casos de validação (parametrizados) -> devem retornar 422
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "payload",
    [
        pytest.param({"nome": "", "preco": 10.0}, id="nome-vazio"),
        pytest.param({"nome": " ", "preco": 10.0}, id="nome-apenas-espacos"),
        pytest.param({"nome": "AB", "preco": 10.0}, id="nome-menor-que-3"),
        pytest.param({"nome": "A" * 101, "preco": 10.0}, id="nome-maior-que-100"),
        pytest.param({"nome": "Produto Válido", "preco": 0}, id="preco-zero"),
        pytest.param({"nome": "Produto Válido", "preco": -10}, id="preco-negativo"),
        pytest.param(
            {"nome": "Produto Válido", "preco": 10.0, "estoque": -1},
            id="estoque-negativo",
        ),
        pytest.param({"preco": 10.0}, id="nome-ausente"),
        pytest.param({"nome": "Produto Válido"}, id="preco-ausente"),
    ],
)
def test_criar_produto_payload_invalido(
    client: TestClient, payload: Dict[str, object]
) -> None:
    """Payloads que violam as regras de negócio devem retornar 422."""
    resposta = client.post("/produtos", json=payload)
    assert resposta.status_code == 422


def test_erro_validacao_tem_formato_padronizado(client: TestClient) -> None:
    """Erros de validação devem seguir o envelope padronizado da API."""
    resposta = client.post("/produtos", json={"nome": "AB", "preco": 10.0})
    assert resposta.status_code == 422
    corpo = resposta.json()
    assert corpo["success"] is False
    assert "message" in corpo
    assert isinstance(corpo["details"], list)


# ---------------------------------------------------------------------------
# Valores monetários (Decimal) e serialização
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "preco_enviado, preco_esperado",
    [
        pytest.param(10, "10.00", id="inteiro"),
        pytest.param(99.9, "99.90", id="uma-casa"),
        pytest.param(249.90, "249.90", id="duas-casas"),
        pytest.param(10.999, "11.00", id="arredonda-para-cima"),
    ],
)
def test_preco_serializado_como_string_duas_casas(
    client: TestClient, preco_enviado: float, preco_esperado: str
) -> None:
    """O preço deve ser sempre serializado como string com duas casas decimais."""
    resposta = client.post(
        "/produtos", json={"nome": f"Item {preco_enviado}", "preco": preco_enviado}
    )
    assert resposta.status_code == 201
    assert resposta.json()["preco"] == preco_esperado


# ---------------------------------------------------------------------------
# Auditoria (created_at / updated_at)
# ---------------------------------------------------------------------------


def test_campos_auditoria_preenchidos(client: TestClient) -> None:
    """created_at e updated_at devem ser preenchidos e parseáveis."""
    corpo = client.post("/produtos", json={"nome": "Auditado", "preco": 10.0}).json()
    criado_em = datetime.fromisoformat(corpo["created_at"])
    atualizado_em = datetime.fromisoformat(corpo["updated_at"])
    assert atualizado_em >= criado_em


# ---------------------------------------------------------------------------
# Paginação
# ---------------------------------------------------------------------------


def _criar_varios(client: TestClient, quantidade: int) -> None:
    """Cria ``quantidade`` produtos com nomes distintos."""
    for indice in range(quantidade):
        resposta = client.post(
            "/produtos",
            json={"nome": f"Produto {indice:03d}", "preco": 10.0 + indice},
        )
        assert resposta.status_code == 201


def test_paginacao_limit(client: TestClient) -> None:
    """O parâmetro limit deve restringir a quantidade de itens retornados."""
    _criar_varios(client, 5)
    resposta = client.get("/produtos?limit=2")
    assert resposta.status_code == 200
    assert len(resposta.json()) == 2


def test_paginacao_skip(client: TestClient) -> None:
    """O parâmetro skip deve pular os primeiros registros."""
    _criar_varios(client, 5)
    resposta = client.get("/produtos?skip=2")
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert len(corpo) == 3
    assert corpo[0]["nome"] == "Produto 002"


def test_paginacao_limit_padrao(client: TestClient) -> None:
    """Sem limit, a listagem deve respeitar o limite padrão das configurações."""
    _criar_varios(client, settings.default_page_limit + 5)
    resposta = client.get("/produtos")
    assert resposta.status_code == 200
    assert len(resposta.json()) == settings.default_page_limit


def test_paginacao_limit_excede_maximo_retorna_422(client: TestClient) -> None:
    """Um limit acima do máximo permitido deve ser rejeitado (422)."""
    resposta = client.get(f"/produtos?limit={settings.max_page_limit + 1}")
    assert resposta.status_code == 422


def test_paginacao_skip_negativo_retorna_422(client: TestClient) -> None:
    """Um skip negativo deve ser rejeitado (422)."""
    resposta = client.get("/produtos?skip=-1")
    assert resposta.status_code == 422


def test_paginacao_skip_alem_do_total_retorna_vazio(client: TestClient) -> None:
    """Um skip maior que o total de registros deve retornar lista vazia."""
    _criar_varios(client, 2)
    resposta = client.get("/produtos?skip=10")
    assert resposta.status_code == 200
    assert resposta.json() == []


# ---------------------------------------------------------------------------
# Busca por nome (ILIKE)
# ---------------------------------------------------------------------------


def test_busca_por_nome_parcial(client: TestClient) -> None:
    """A busca por nome deve ser parcial (ILIKE), retornando correspondências."""
    client.post("/produtos", json={"nome": "Mouse Gamer", "preco": 150.0})
    client.post("/produtos", json={"nome": "Teclado Mecânico", "preco": 250.0})
    client.post("/produtos", json={"nome": "Mousepad XL", "preco": 50.0})

    resposta = client.get("/produtos?nome=mouse")
    assert resposta.status_code == 200
    nomes = sorted(produto["nome"] for produto in resposta.json())
    assert nomes == ["Mouse Gamer", "Mousepad XL"]


def test_busca_case_insensitive(client: TestClient) -> None:
    """A busca por nome não deve diferenciar maiúsculas de minúsculas."""
    client.post("/produtos", json={"nome": "Mouse Gamer", "preco": 150.0})
    resposta = client.get("/produtos?nome=MOUSE")
    assert resposta.status_code == 200
    assert len(resposta.json()) == 1


def test_busca_sem_resultado(client: TestClient) -> None:
    """Uma busca sem correspondências deve retornar lista vazia."""
    client.post("/produtos", json={"nome": "Mouse Gamer", "preco": 150.0})
    resposta = client.get("/produtos?nome=inexistente")
    assert resposta.status_code == 200
    assert resposta.json() == []


# ---------------------------------------------------------------------------
# Ordenação
# ---------------------------------------------------------------------------


def test_ordenacao_por_nome_ascendente(client: TestClient) -> None:
    """sort=nome deve ordenar os produtos por nome em ordem crescente."""
    client.post("/produtos", json={"nome": "Cadeira", "preco": 10.0})
    client.post("/produtos", json={"nome": "Abajur", "preco": 20.0})
    client.post("/produtos", json={"nome": "Banqueta", "preco": 30.0})

    resposta = client.get("/produtos?sort=nome&order=asc")
    assert resposta.status_code == 200
    nomes = [produto["nome"] for produto in resposta.json()]
    assert nomes == ["Abajur", "Banqueta", "Cadeira"]


def test_ordenacao_por_preco_descendente(client: TestClient) -> None:
    """sort=preco&order=desc deve ordenar do maior para o menor preço."""
    client.post("/produtos", json={"nome": "Barato", "preco": 10.0})
    client.post("/produtos", json={"nome": "Caro", "preco": 30.0})
    client.post("/produtos", json={"nome": "Médio", "preco": 20.0})

    resposta = client.get("/produtos?sort=preco&order=desc")
    assert resposta.status_code == 200
    precos = [produto["preco"] for produto in resposta.json()]
    assert precos == ["30.00", "20.00", "10.00"]


def test_ordenacao_invalida_retorna_422(client: TestClient) -> None:
    """Um campo de ordenação não permitido deve ser rejeitado (422)."""
    resposta = client.get("/produtos?sort=campo_invalido")
    assert resposta.status_code == 422


# ---------------------------------------------------------------------------
# Prevenção de duplicidade (409)
# ---------------------------------------------------------------------------


def test_criar_produto_duplicado_retorna_409(client: TestClient) -> None:
    """Criar um produto com nome já existente deve retornar 409."""
    client.post("/produtos", json={"nome": "Produto Único", "preco": 10.0})
    resposta = client.post("/produtos", json={"nome": "Produto Único", "preco": 20.0})
    assert resposta.status_code == 409
    assert resposta.json()["success"] is False


def test_duplicado_nao_altera_banco(client: TestClient) -> None:
    """Após uma tentativa de duplicidade (409), o banco deve permanecer intacto."""
    client.post("/produtos", json={"nome": "Produto Único", "preco": 10.0})
    client.post("/produtos", json={"nome": "Produto Único", "preco": 20.0})

    resposta = client.get("/produtos")
    assert resposta.status_code == 200
    assert len(resposta.json()) == 1


# ---------------------------------------------------------------------------
# PATCH (atualização parcial)
# ---------------------------------------------------------------------------


def test_patch_atualiza_apenas_preco(client: TestClient) -> None:
    """PATCH deve atualizar apenas o campo enviado, mantendo os demais."""
    criado = client.post(
        "/produtos", json={"nome": "Notebook", "preco": 3000.0, "estoque": 5}
    ).json()

    resposta = client.patch(f"/produtos/{criado['id']}", json={"preco": 2500.0})
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["preco"] == "2500.00"
    assert corpo["nome"] == "Notebook"
    assert corpo["estoque"] == 5


def test_patch_atualiza_nome_e_estoque(client: TestClient) -> None:
    """PATCH deve permitir atualizar múltiplos campos enviados."""
    criado = client.post("/produtos", json={"nome": "Antigo", "preco": 10.0}).json()
    resposta = client.patch(
        f"/produtos/{criado['id']}", json={"nome": "Novo Nome", "estoque": 42}
    )
    assert resposta.status_code == 200
    corpo = resposta.json()
    assert corpo["nome"] == "Novo Nome"
    assert corpo["estoque"] == 42


def test_patch_produto_inexistente_retorna_404(client: TestClient) -> None:
    """PATCH em produto inexistente deve retornar 404."""
    resposta = client.patch("/produtos/9999", json={"preco": 10.0})
    assert resposta.status_code == 404
    assert resposta.json()["message"] == "Produto não encontrado"


def test_patch_nome_duplicado_retorna_409(client: TestClient) -> None:
    """PATCH que altera o nome para um já existente deve retornar 409."""
    client.post("/produtos", json={"nome": "Produto A", "preco": 10.0})
    criado_b = client.post("/produtos", json={"nome": "Produto B", "preco": 20.0}).json()

    resposta = client.patch(f"/produtos/{criado_b['id']}", json={"nome": "Produto A"})
    assert resposta.status_code == 409


def test_patch_corpo_vazio_retorna_422(client: TestClient) -> None:
    """PATCH sem nenhum campo informado deve retornar 422."""
    criado = client.post("/produtos", json={"nome": "Produto", "preco": 10.0}).json()
    resposta = client.patch(f"/produtos/{criado['id']}", json={})
    assert resposta.status_code == 422


def test_patch_atualiza_updated_at(client: TestClient) -> None:
    """Após um PATCH, updated_at deve avançar e created_at deve permanecer igual."""
    criado = client.post("/produtos", json={"nome": "Temporal", "preco": 10.0}).json()
    created_at_original = criado["created_at"]
    updated_at_original = criado["updated_at"]

    # Pequena pausa para garantir diferença de timestamp.
    time.sleep(0.01)

    atualizado = client.patch(f"/produtos/{criado['id']}", json={"preco": 20.0}).json()

    assert atualizado["created_at"] == created_at_original
    assert datetime.fromisoformat(atualizado["updated_at"]) >= datetime.fromisoformat(
        updated_at_original
    )


# ---------------------------------------------------------------------------
# Health check de readiness (API + banco)
# ---------------------------------------------------------------------------


def test_readiness_saudavel(client: TestClient) -> None:
    """GET /health/ready deve indicar saúde quando o banco está disponível."""
    resposta = client.get("/health/ready")
    assert resposta.status_code == 200
    assert resposta.json() == {"status": "healthy", "database": "connected"}


def test_readiness_falha_de_banco_retorna_503(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Se o banco falhar, /health/ready deve retornar 503 (unhealthy)."""

    def execute_quebrado(self, *args, **kwargs):
        raise SQLAlchemyError("falha simulada de banco")

    monkeypatch.setattr(Session, "execute", execute_quebrado)
    resposta = client.get("/health/ready")
    assert resposta.status_code == 503
    assert resposta.json() == {"status": "unhealthy", "database": "disconnected"}


# ---------------------------------------------------------------------------
# Falha de banco / rollback de transação
# ---------------------------------------------------------------------------


def test_falha_de_banco_ao_criar_retorna_500(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Falha inesperada no commit deve resultar em 500 padronizado (com rollback)."""

    def commit_quebrado(self, *args, **kwargs):
        raise SQLAlchemyError("falha simulada no commit")

    monkeypatch.setattr(Session, "commit", commit_quebrado)
    resposta = client.post("/produtos", json={"nome": "Falha DB", "preco": 10.0})
    assert resposta.status_code == 500
    assert resposta.json()["success"] is False


# ---------------------------------------------------------------------------
# Casos extremos
# ---------------------------------------------------------------------------


def test_preco_no_limite_maximo(client: TestClient) -> None:
    """O maior preço permitido por Numeric(10, 2) deve ser aceito."""
    resposta = client.post(
        "/produtos", json={"nome": "Item Caríssimo", "preco": 99999999.99}
    )
    assert resposta.status_code == 201
    assert resposta.json()["preco"] == "99999999.99"


def test_preco_acima_do_maximo_retorna_422(client: TestClient) -> None:
    """Um preço acima do limite de Numeric(10, 2) deve ser rejeitado (422)."""
    resposta = client.post(
        "/produtos", json={"nome": "Item Impossível", "preco": 100000000}
    )
    assert resposta.status_code == 422


def test_preco_minimo_acima_de_zero(client: TestClient) -> None:
    """Um preço pequeno e positivo (0.01) deve ser aceito."""
    resposta = client.post("/produtos", json={"nome": "Centavo", "preco": 0.01})
    assert resposta.status_code == 201
    assert resposta.json()["preco"] == "0.01"


def test_nome_com_caractere_de_controle_e_sanitizado(client: TestClient) -> None:
    """Caracteres de controle no nome devem ser removidos (sanitização)."""
    resposta = client.post("/produtos", json={"nome": "Mou\u0000se", "preco": 10.0})
    assert resposta.status_code == 201
    assert resposta.json()["nome"] == "Mouse"
