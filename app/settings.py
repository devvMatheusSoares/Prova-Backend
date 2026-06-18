"""Configurações centralizadas da aplicação (Pydantic Settings).

Todas as configurações ficam concentradas aqui e são carregadas a partir de
variáveis de ambiente (ou de um arquivo ``.env``). Isso evita valores fixos
espalhados pelo código, facilita a troca de ambientes (desenvolvimento,
testes, produção) e melhora a manutenibilidade.

As variáveis de ambiente têm prioridade sobre os valores padrão definidos
abaixo. Exemplos de variáveis lidas: ``DATABASE_URL``, ``TEST_DATABASE_URL``,
``ENVIRONMENT``, ``LOG_LEVEL``, ``AUTO_CREATE_TABLES``, ``DEFAULT_PAGE_LIMIT``
e ``MAX_PAGE_LIMIT``.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Conjunto tipado de configurações da aplicação."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Metadados da aplicação (usados na documentação OpenAPI) ---
    app_name: str = "API de Produtos"
    app_version: str = "2.0.0"
    app_description: str = (
        "API REST para gerenciamento de produtos utilizando FastAPI e PostgreSQL."
    )

    # --- Ambiente de execução ---
    # Valores esperados: "development" | "testing" | "production".
    environment: str = "development"
    debug: bool = False

    # --- Banco de dados ---
    database_url: str = "postgresql://postgres:postgres@localhost:5432/produtos_db"
    test_database_url: str = (
        "postgresql://postgres:postgres@localhost:5433/produtos_test_db"
    )

    # Cria as tabelas automaticamente na inicialização (útil em dev/testes).
    # Em produção, recomenda-se desativar e usar as migrações do Alembic.
    auto_create_tables: bool = True

    # --- Logging ---
    log_level: str = "INFO"

    # --- Paginação (proteção contra limites excessivos) ---
    default_page_limit: int = 20
    max_page_limit: int = 100


@lru_cache
def get_settings() -> Settings:
    """Retorna a instância única (cacheada) de configurações."""
    return Settings()


# Instância compartilhada por toda a aplicação.
settings: Settings = get_settings()
