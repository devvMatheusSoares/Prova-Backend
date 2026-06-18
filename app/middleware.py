"""Middlewares da aplicação."""

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

logger = logging.getLogger("app.request")


class LoggingMiddleware(BaseHTTPMiddleware):
    """Middleware de logging estruturado de requisições.

    Para cada requisição registra, em formato ``chave=valor``: identificador da
    requisição, método HTTP, caminho, query string, status da resposta e tempo
    de execução em milissegundos. Também adiciona os cabeçalhos
    ``X-Request-ID`` e ``X-Process-Time-ms`` à resposta.
    """

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        inicio = time.perf_counter()

        try:
            response = await call_next(request)
        except Exception:
            duracao_ms = (time.perf_counter() - inicio) * 1000
            logger.exception(
                "request_id=%s method=%s path=%s status=500 duration_ms=%.2f erro=excecao_nao_tratada",
                request_id,
                request.method,
                request.url.path,
                duracao_ms,
            )
            raise

        duracao_ms = (time.perf_counter() - inicio) * 1000
        logger.info(
            "request_id=%s method=%s path=%s query=%s status=%s duration_ms=%.2f",
            request_id,
            request.method,
            request.url.path,
            request.url.query,
            response.status_code,
            duracao_ms,
        )
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Process-Time-ms"] = f"{duracao_ms:.2f}"
        return response
