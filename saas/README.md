# MT5 Bots SaaS

Plataforma web para comercializar o portfólio locked de snipers via MetaApi.

**Não altera** `live_portfolio.py` nem `run.sh` — entry points paralelos para cloud.

## Stack

- **Backend:** FastAPI + Supabase (PostgreSQL + Auth)
- **Worker:** orquestrador dinâmico + MetaApi
- **Frontend:** Astro + Tailwind (`web/`)

## Setup

```bash
cd saas
python -m venv .venv && source .venv/bin/activate
pip install -e .

cp .env.example .env
# Preencher SUPABASE_* e METAAPI_TOKEN
```

### Banco de dados

Rodar [`supabase/migrations/001_initial.sql`](supabase/migrations/001_initial.sql) no SQL Editor do Supabase.

### API

```bash
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
# Swagger: http://localhost:8000/docs
```

### Worker (dry-run por padrão)

```bash
python -m worker.main
```

### Frontend

```bash
cd web && npm install && npm run dev
```

## Arquitetura

```
Cliente (Astro) → FastAPI → Supabase
Worker → Supabase (service role) → MetaApi → MT5 do cliente
```

Bots locked rodam **apenas no worker** — IP protegida.
