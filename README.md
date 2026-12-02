# Smart Inventory & Order Management System (Backend & SQL)

A production-structured Flask REST API and MySQL 8 relational database platform for managing products, categories, inventory, stock movements, customers, transactional customer orders, and SQL-aggregated business analytics.

---

## Architecture Overview

- **Application Layer**: Python 3.12+ / Flask 3 (Application Factory, Blueprints, Service Layer, Marshaling & Validation)
- **Data Layer**: MySQL 8 (`smart_inventory_db`) via SQLAlchemy 2 + PyMySQL + Flask-Migrate (Alembic)
- **Security**: Bcrypt password hashing, Flask-JWT-Extended (access + refresh tokens), role-based access control (`admin`, `staff`), CORS configuration, and parameterized ORM queries.

See [docs/DATABASE_ER_AND_API.md](docs/DATABASE_ER_AND_API.md) for the complete Mermaid ER diagram, table relationships, and REST API catalog.

---

## Folder Structure (Current Scope: SQL + Flask Backend)

```text
AWS_project/
├── database/
│   └── schema.sql                 # Normalized MySQL 8 DDL for smart_inventory_db
├── docs/
│   └── DATABASE_ER_AND_API.md     # ER diagram, table relationships & API endpoints
├── backend/
│   ├── app/
│   │   ├── __init__.py            # Flask factory, error handlers, JWT callbacks, CLI
│   │   ├── config.py              # Environment-based configuration
│   │   ├── extensions.py          # db, migrate, jwt, bcrypt, cors
│   │   ├── models/                # 8 relational SQLAlchemy models
│   │   ├── routes/                # Clean REST API blueprints
│   │   ├── services/              # Auth, inventory, transactional orders, SQL reports
│   │   └── utils/                 # Decorators, validators, standardized JSON responses
│   ├── migrations/                # Flask-Migrate / Alembic migrations
│   ├── tests/                     # Pytest integration suite
│   ├── .env.example
│   ├── pytest.ini
│   ├── requirements.txt
│   └── run.py
├── .gitignore
└── README.md
```

---

## Windows Local Setup Instructions

### 1. Create the MySQL 8 Database

Using MySQL Shell / MySQL Workbench / `mysql.exe`, run the schema script:

```powershell
& "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" -u root -p < database\schema.sql
```

*(Alternatively, create an empty database `smart_inventory_db` and let Flask-Migrate apply migrations in step 4.)*

### 2. Configure Python Virtual Environment

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your local MySQL credentials and secret keys:

```powershell
Copy-Item .env.example .env
```

Update `DB_USER`, `DB_PASSWORD`, `SECRET_KEY`, and `JWT_SECRET_KEY` inside `backend\.env`.

### 4. Run Database Migrations & Seed Admin User

```powershell
$env:FLASK_APP = "run.py"
.\.venv\Scripts\flask.exe db upgrade
.\.venv\Scripts\flask.exe seed-admin --username admin --email admin@smartinventory.local
```

### 5. Start the Flask Development Server

```powershell
.\.venv\Scripts\python.exe run.py
```

Verify health: `GET http://127.0.0.1:5000/api/health`

---

## Running Backend Tests (Pytest)

By default, tests run against an isolated in-memory SQLite database (with foreign keys enabled):

```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

To run the integration suite directly against MySQL 8, set `TEST_DATABASE_URL` in `backend\.env` or your shell (pointing to a dedicated test database such as `smart_inventory_test_db`):

```powershell
$env:TEST_DATABASE_URL = "mysql+pymysql://root:YOUR_PASSWORD@127.0.0.1:3306/smart_inventory_test_db?charset=utf8mb4"
.\.venv\Scripts\pytest.exe -v
```
