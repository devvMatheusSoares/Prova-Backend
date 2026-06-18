"""Configuração centralizada de logging."""

import logging

from app.settings import settings

_FORMATO_PADRAO = "%(asctime)s | %(levelname)s | %(name)s | %(message)s"


def configurar_logging() -> None:
    """Configura o logging global a partir das configurações da aplicação.

    O nível de log é lido de ``settings.log_level`` (variável ``LOG_LEVEL``).
    """
    nivel = getattr(logging, settings.log_level.upper(), logging.INFO)
    logging.basicConfig(level=nivel, format=_FORMATO_PADRAO)
