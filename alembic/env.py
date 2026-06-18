"""Ambiente de execução das migrações do Alembic.

A URL do banco e os metadados dos modelos são obtidos da própria aplicação,
garantindo uma única fonte de verdade para a configuração e para o schema.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# Importa a Base/metadados e os modelos da aplicação.
from app.database import Base
from app.models import Produto  # noqa: F401 (registra o modelo nos metadados)
from app.settings import settings

# Objeto de configuração do Alembic (lê o alembic.ini).
config = context.config

# Define a URL de conexão a partir das configurações centralizadas.
config.set_main_option("sqlalchemy.url", settings.database_url)

# Configuração de logging do Alembic.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Metadados de destino usados pelo autogenerate.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Executa as migrações no modo 'offline' (gera SQL sem conectar)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Executa as migrações no modo 'online' (conectado ao banco)."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
