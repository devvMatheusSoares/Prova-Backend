"""Configuração de conexão com o banco de dados PostgreSQL.

Concentra a criação do *engine* do SQLAlchemy, da fábrica de sessões
(``SessionLocal``) e da classe base declarativa (``Base``).

A URL de conexão é obtida das configurações centralizadas
(:mod:`app.settings`), que por sua vez a leem da variável de ambiente
``DATABASE_URL`` — nunca fixada diretamente no código.
"""

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import declarative_base, sessionmaker

from app.settings import settings

# ``pool_pre_ping`` evita o uso de conexões que já foram encerradas pelo banco.
engine: Engine = create_engine(settings.database_url, pool_pre_ping=True)

# Fábrica de sessões usada tanto pela aplicação quanto pelos testes.
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Classe base da qual todos os modelos ORM herdam.
Base = declarative_base()
