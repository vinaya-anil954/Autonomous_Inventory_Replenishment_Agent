# AIRA - Autonomous Inventory Replenishment Agent

AIRA is a FastAPI backend for autonomous inventory replenishment. It manages products, inventory, suppliers, safe stock, replenishment decisions, notifications, orders, policies, and role-based access control using PostgreSQL.

## Features

- JWT authentication with access and refresh tokens
- Supplier, product, SKU, inventory, and demand management
- Safe-stock calculations
- Autonomous replenishment scanning
- Policy-based RAG retrieval using pgvector
- Replenishment notification approval and rejection
- Supplier order acknowledgement
- Role-based authorization
- Swagger and ReDoc API documentation
- Consistent API response format

## Technology Stack

- FastAPI
- Python
- PostgreSQL
- SQLAlchemy
- Alembic
- pgvector
- Pydantic
- JWT and bcrypt
- Google Gemini and LangChain
- pytest and HTTPX
- APScheduler

## Project Structure

```text
.
├── README.md
└── backend
    ├── alembic/
    ├── app
    │   ├── core/
    │   ├── integrations/
    │   ├── models/
    │   ├── routers/
    │   ├── schemas/
    │   ├── services/
    │   ├── tests/
    │   └── utils/
    ├── .env.example
    ├── alembic.ini
    └── requirements.txt
