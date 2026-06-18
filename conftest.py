"""Configuração e *fixtures* compartilhadas dos testes (pytest).

Este ``conftest.py`` cria um *engine* dedicado ao banco de dados de testes
(``db_test``, porta 5433), garante o isolamento total entre os testes
(criando e removendo todas as tabelas a cada teste) e sobrescreve a
dependência ``get_db`` para que a aplicação utilize a sessão de testes.

A URL do banco de testes vem das configurações centralizadas
(:mod:`app.settings`), lida da variável de ambiente ``TEST_DATABASE_URL``.
"""

from typing import Dict, Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.database import Base
from app.dependencies import get_db
from app.models import Produto  # noqa: F401 (garante o registro do modelo em Base)
from app.settings import settings
from main import app

# URL do banco EXCLUSIVO de testes (serviço db_test na porta 5433).
TEST_DATABASE_URL: str = settings.test_database_url

# Engine e fábrica de sessões dedicados aos testes.
engine = create_engine(TEST_DATABASE_URL, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    """Fornece um ``TestClient`` com banco de testes isolado.

    Passos executados:

    1. Cria todas as tabelas no banco de testes com ``Base.metadata.create_all``.
    2. Sobrescreve ``get_db`` (via ``dependency_overrides``) para usar a sessão
       de testes (``TestingSessionLocal``).
    3. Disponibiliza o ``TestClient`` através de ``yield``.
    4. Ao final, limpa as sobrescritas e remove todas as tabelas com
       ``Base.metadata.drop_all``, garantindo isolamento entre execuções.
    """
    Base.metadata.create_all(bind=engine)

    def override_get_db() -> Generator[Session, None, None]:
        """Sessão de banco de dados apontando para o banco de testes."""
        db: Session = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    test_client = TestClient(app)
    try:
        yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture()
def produto_existente(client: TestClient) -> Dict[str, object]:
    """Insere um produto válido e retorna os dados do produto criado.

    Depende da fixture ``client`` (portanto as tabelas já existem) e cria o
    produto através do próprio endpoint da API, retornando o JSON da resposta.
    """
    payload = {
        "nome": "Produto Existente",
        "preco": 99.90,
        "estoque": 10,
        "ativo": True,
    }
    resposta = client.post("/produtos", json=payload)
    assert resposta.status_code == 201
    return resposta.json()
