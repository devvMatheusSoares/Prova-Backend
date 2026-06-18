# API de Produtos

API REST para gerenciamento de produtos, construída com **FastAPI**, **SQLAlchemy** e **PostgreSQL**, com foco em qualidade, organização e boas práticas próximas a um ambiente de produção.

---

## Sumário

- [Arquitetura](#arquitetura)
- [Fluxo de uma requisição](#fluxo-de-uma-requisição)
- [Estrutura de pastas](#estrutura-de-pastas)
- [Stack e requisitos](#stack-e-requisitos)
- [Como executar](#como-executar)
- [Configuração (variáveis de ambiente)](#configuração-variáveis-de-ambiente)
- [Endpoints](#endpoints)
- [Paginação, busca e ordenação](#paginação-busca-e-ordenação)
- [Formato padrão de erros](#formato-padrão-de-erros)
- [Migrações com Alembic](#migrações-com-alembic)
- [Como testar](#como-testar)
- [Decisões de projeto](#decisões-de-projeto)
- [Melhorias implementadas](#melhorias-implementadas)

---

## Arquitetura

O projeto adota uma arquitetura em camadas, com responsabilidades bem separadas (Clean Code + SOLID):

| Camada | Arquivo(s) | Responsabilidade |
| --- | --- | --- |
| **Rotas (API)** | `app/routers/` | Recebem a requisição, delegam para os serviços e devolvem a resposta. Sem regra de negócio. |
| **Serviços** | `app/services.py` | Regras de negócio e acesso a dados. Lançam exceções de domínio (sem conhecer HTTP). |
| **Schemas** | `app/schemas.py` | Validação/sanitização de entrada e serialização de saída (Pydantic v2). |
| **Modelos (ORM)** | `app/models.py` | Mapeamento objeto-relacional (SQLAlchemy). |
| **Configuração** | `app/settings.py` | Configurações centralizadas via Pydantic Settings. |
| **Infra/Suporte** | `app/database.py`, `app/dependencies.py`, `app/middleware.py`, `app/exception_handlers.py`, `app/logging_config.py`, `app/exceptions.py` | Conexão, injeção de dependências, logging, tratamento global de erros. |

Princípio central: **a regra de negócio não depende do framework web**. Os serviços lançam exceções de domínio (`app/exceptions.py`) e os *handlers* globais (`app/exception_handlers.py`) as traduzem em respostas HTTP padronizadas.

## Fluxo de uma requisição

```
Cliente
  │
  ▼
LoggingMiddleware  ── registra método, rota, status e duração; adiciona X-Request-ID
  │
  ▼
Rota (app/routers)  ── valida entrada (schemas) e injeta a sessão de banco (get_db)
  │
  ▼
Serviço (app/services)  ── regra de negócio + acesso ao banco (ORM)
  │
  ├── sucesso ──► Schema de resposta (ProdutoResponse) ──► JSON
  │
  └── exceção de domínio ──► Handler global ──► JSON de erro padronizado
```

## Estrutura de pastas

```
.
├── app/
│   ├── __init__.py
│   ├── settings.py            # Configurações centralizadas (Pydantic Settings)
│   ├── database.py            # Engine, SessionLocal e Base do SQLAlchemy
│   ├── models.py              # Modelo ORM Produto (Numeric, índices, auditoria)
│   ├── schemas.py             # Schemas de entrada/saída + validações e sanitização
│   ├── dependencies.py        # get_db e parâmetros de listagem (paginação/busca)
│   ├── services.py            # Regras de negócio e acesso a dados
│   ├── exceptions.py          # Exceções de domínio
│   ├── exception_handlers.py  # Handlers globais (respostas de erro padronizadas)
│   ├── middleware.py          # Middleware de logging estruturado
│   ├── logging_config.py      # Configuração do logging
│   └── routers/
│       ├── __init__.py
│       ├── produtos.py        # Endpoints de produtos
│       └── health.py          # Health checks (liveness e readiness)
├── alembic/
│   ├── env.py                 # Ambiente de migração (usa app/settings e app/models)
│   ├── script.py.mako
│   └── versions/
│       └── 0001_initial_create_produtos.py
├── tests/
│   ├── __init__.py
│   └── test_produtos.py       # Suíte de testes (CRUD, paginação, PATCH, etc.)
├── conftest.py                # Fixtures de teste (banco isolado por teste)
├── main.py                    # Cria o app FastAPI, middleware, handlers e rotas
├── alembic.ini
├── docker-compose.yml         # db (5432), db_test (5433) e api (8000)
├── Dockerfile
├── pytest.ini
├── requirements.txt
├── .env.example
├── .dockerignore
└── .gitignore
```

## Stack e requisitos

- Python 3.11+
- FastAPI, SQLAlchemy 2, Pydantic v2, Pydantic Settings
- PostgreSQL 16
- Alembic (migrações)
- Docker e Docker Compose

## Como executar

A forma recomendada é via Docker Compose, que sobe o banco de desenvolvimento, o banco de testes e a API.

```bash
# 1. Subir tudo (API + bancos)
docker compose up -d --build

# 2. Acompanhar os logs da API
docker compose logs -f api

# 3. Acessar a documentação interativa
#    Swagger UI:  http://localhost:8000/docs
#    ReDoc:       http://localhost:8000/redoc
```

A API sobe em `http://localhost:8000`. Por padrão (`AUTO_CREATE_TABLES=true`), as tabelas são criadas automaticamente na inicialização. Em produção, defina `AUTO_CREATE_TABLES=false` e utilize as migrações do Alembic.

### Execução local (sem Docker para a API)

```bash
# Suba apenas os bancos via Docker
docker compose up -d db db_test

# Crie o ambiente e instale as dependências
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Configure as variáveis (copie o exemplo)
cp .env.example .env

# Rode a API
uvicorn main:app --reload
```

## Configuração (variáveis de ambiente)

Todas as configurações são centralizadas em `app/settings.py` (Pydantic Settings) e podem ser definidas por variáveis de ambiente ou pelo arquivo `.env`.

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql://postgres:postgres@localhost:5432/produtos_db` | URL do banco de desenvolvimento. |
| `TEST_DATABASE_URL` | `postgresql://postgres:postgres@localhost:5433/produtos_test_db` | URL do banco de testes. |
| `ENVIRONMENT` | `development` | Ambiente: `development`, `testing` ou `production`. |
| `DEBUG` | `false` | Ativa modo de depuração. |
| `AUTO_CREATE_TABLES` | `true` | Cria as tabelas na inicialização (use `false` em produção). |
| `LOG_LEVEL` | `INFO` | Nível de log (`DEBUG`, `INFO`, `WARNING`, ...). |
| `DEFAULT_PAGE_LIMIT` | `20` | Limite padrão de itens por página. |
| `MAX_PAGE_LIMIT` | `100` | Limite máximo de itens por página. |

## Endpoints

| Método | Rota | Descrição | Status de sucesso |
| --- | --- | --- | --- |
| `GET` | `/produtos` | Lista produtos (paginação, busca e ordenação). | `200` |
| `POST` | `/produtos` | Cria um produto. | `201` |
| `GET` | `/produtos/{id}` | Busca um produto por ID. | `200` |
| `PATCH` | `/produtos/{id}` | Atualiza parcialmente um produto. | `200` |
| `DELETE` | `/produtos/{id}` | Remove um produto. | `204` |
| `GET` | `/health` | Liveness (aplicação no ar). | `200` |
| `GET` | `/health/ready` | Readiness (aplicação + banco). | `200` / `503` |

### Exemplos (curl)

```bash
# Criar um produto
curl -X POST http://localhost:8000/produtos \
  -H "Content-Type: application/json" \
  -d '{"nome": "Teclado Mecânico", "preco": 249.90, "estoque": 15}'

# Listar com paginação
curl "http://localhost:8000/produtos?skip=0&limit=20"

# Buscar por nome (parcial, sem diferenciar maiúsculas)
curl "http://localhost:8000/produtos?nome=teclado"

# Ordenar por preço (decrescente)
curl "http://localhost:8000/produtos?sort=preco&order=desc"

# Buscar por ID
curl http://localhost:8000/produtos/1

# Atualizar parcialmente (apenas o preço)
curl -X PATCH http://localhost:8000/produtos/1 \
  -H "Content-Type: application/json" \
  -d '{"preco": 199.90}'

# Remover
curl -X DELETE http://localhost:8000/produtos/1

# Readiness (API + banco)
curl http://localhost:8000/health/ready
```

Exemplo de resposta de um produto:

```json
{
  "id": 1,
  "nome": "Teclado Mecânico",
  "preco": "249.90",
  "estoque": 15,
  "ativo": true,
  "created_at": "2026-06-18T12:00:00+00:00",
  "updated_at": "2026-06-18T12:00:00+00:00"
}
```

## Paginação, busca e ordenação

A rota `GET /produtos` aceita os seguintes parâmetros de query:

| Parâmetro | Tipo | Padrão | Descrição |
| --- | --- | --- | --- |
| `skip` | inteiro ≥ 0 | `0` | Quantidade de registros a pular. |
| `limit` | inteiro 1..`MAX_PAGE_LIMIT` | `DEFAULT_PAGE_LIMIT` | Máximo de registros a retornar. |
| `nome` | texto | — | Busca parcial por nome (ILIKE, sem diferenciar caixa). |
| `sort` | `id`,`nome`,`preco`,`estoque`,`created_at`,`updated_at` | `id` | Campo de ordenação. |
| `order` | `asc`,`desc` | `asc` | Direção da ordenação. |

Valores fora do permitido (ex.: `limit` acima do máximo, `skip` negativo, `sort` inválido) retornam **422**.

## Formato padrão de erros

Todos os erros seguem um envelope padronizado:

```json
{
  "success": false,
  "message": "Produto não encontrado",
  "detail": "Produto não encontrado",
  "details": []
}
```

- `message`/`detail`: mensagem legível (o campo `detail` é mantido por compatibilidade).
- `details`: lista de detalhes por campo em erros de validação, no formato `{"campo": "...", "mensagem": "..."}`.

Principais códigos: **404** (não encontrado), **409** (nome duplicado), **422** (validação) e **500** (erro interno).

## Migrações com Alembic

O Alembic usa a mesma configuração da aplicação (URL e metadados vêm de `app/settings.py` e `app/models.py`).

```bash
# Aplicar todas as migrações (criar/atualizar o schema)
alembic upgrade head

# Gerar automaticamente uma nova migração a partir das mudanças nos modelos
alembic revision --autogenerate -m "descrição da mudança"

# Reverter a última migração
alembic downgrade -1

# Ver o estado/histórico
alembic current
alembic history
```

> Em produção, defina `AUTO_CREATE_TABLES=false` e gerencie o schema exclusivamente pelo Alembic.

## Como testar

Os testes utilizam um banco PostgreSQL **exclusivo de testes** (`db_test`, porta 5433), com as tabelas recriadas a cada teste (isolamento total).

```bash
# 1. Subir o banco de testes
docker compose up -d db_test

# 2. Rodar a suíte
pytest -v

# 3. Rodar com cobertura
pytest --cov=app --cov-report=term-missing
```

A suíte cobre CRUD, persistência, isolamento, validações, paginação, busca, ordenação, duplicidade (409), PATCH, auditoria, serialização monetária, readiness do banco, falha de banco/rollback e casos extremos.

## Decisões de projeto

- **Valores monetários como string decimal**: o preço usa `Decimal` (coluna `Numeric(10,2)`) e é serializado como string com duas casas (ex.: `"249.90"`). Isso preserva a precisão e evita os erros de arredondamento típicos de ponto flutuante (`float`) no transporte JSON.
- **Health checks separados (liveness x readiness)**: `/health` apenas confirma que a aplicação responde; `/health/ready` valida também a conectividade com o banco (padrão usado por orquestradores como o Kubernetes).
- **Índice único em `nome`**: garante a prevenção de duplicidade no banco e acelera as buscas por nome. A camada de serviço também faz uma verificação prévia para retornar **409** de forma clara, com `IntegrityError` como rede de segurança contra condições de corrida.
- **Busca parcial (ILIKE)**: para catálogos muito grandes, a busca com curinga inicial (`%termo%`) não aproveita índices B-Tree; nesse cenário, a abordagem recomendada em produção é um índice de trigramas (`pg_trgm`).

## Melhorias implementadas

1. **Valores monetários**: `float` → `Decimal` com `Numeric(10,2)` e serialização precisa.
2. **Paginação**: `skip`/`limit` com valor padrão e limite máximo configuráveis.
3. **Filtros e busca**: busca parcial por nome (ILIKE) e ordenação por múltiplos campos.
4. **Prevenção de duplicidade**: verificação de nome + índice único, retornando **409**.
5. **Tratamento global de exceções**: handlers padronizando o corpo de erro.
6. **PATCH**: atualização parcial apenas dos campos enviados.
7. **Auditoria**: `created_at` e `updated_at` preenchidos automaticamente.
8. **Health check profissional**: readiness validando API + banco.
9. **Alembic**: migrações configuradas, com migração inicial e comandos documentados.
10. **Configurações centralizadas**: `app/settings.py` com Pydantic Settings.
11. **Logging profissional**: middleware com método, rota, status e tempo de execução.
12. **Performance**: índices em campos consultados e consultas otimizadas (paginação no banco, `EXISTS` para checagem).
13. **Testes adicionais**: paginação, busca, duplicidade, PATCH, health, rollback e casos extremos.
14. **Documentação OpenAPI**: descrições, exemplos e respostas de erro nos endpoints.
15. **Qualidade de código**: camadas bem definidas, funções pequenas e reaproveitamento (sem duplicação).
16. **Segurança**: sanitização de entradas, validações extras e tratamento adequado de erros internos.
17. **README profissional**: arquitetura, fluxo, estrutura, execução, testes, migrações e exemplos.
