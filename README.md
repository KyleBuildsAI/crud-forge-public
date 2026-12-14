# crud-forge

AI-assisted prototype &middot; [Download source](https://github.com/KyleBuildsAI/crud-forge-public/archive/refs/heads/main.zip)

Run the setup commands from the extracted project folder in a Python virtual environment.

Point at your SQLAlchemy models and generate a complete FastAPI CRUD API with pagination, filtering, sorting, and OpenAPI docs.

## Installation

```bash
pip install -e ".[format]"
```

## Quick Start

Given a `models.py` with SQLAlchemy models:

```python
from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.orm import declarative_base

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    email = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True)

class Post(Base):
    __tablename__ = "posts"
    id = Column(Integer, primary_key=True)
    title = Column(String(200), nullable=False)
    body = Column(String, nullable=True)
    user_id = Column(Integer, nullable=False)
```

Generate a full CRUD API:

```bash
crud-forge generate models.py -o app.py --prefix /api/v1
```

Run it:

```bash
uvicorn app:app --reload
```

Visit `http://localhost:8000/docs` for the interactive OpenAPI documentation.

## CLI Usage

### Generate

```bash
crud-forge generate models.py [OPTIONS]
```

| Option | Default | Description |
|---|---|---|
| `-o, --output` | `./app.py` | Output file path |
| `-p, --prefix` | (none) | URL prefix for routes (e.g. `/api/v1`) |
| `--format / --no-format` | `--format` | Format with black |
| `--no-delete` | off | Omit DELETE endpoints |
| `--db-url` | `sqlite:///./database.db` | Default database URL |

### Inspect

Preview what crud-forge sees in your models without generating code:

```bash
crud-forge inspect models.py
```

## What Gets Generated

For each SQLAlchemy model, crud-forge produces:

**Pydantic Schemas:**
- `CreateSchema` -- required fields only, no primary key
- `UpdateSchema` -- all fields optional (partial updates)
- `ResponseSchema` -- all fields, configured for ORM mode
- `ListResponse` -- paginated response with `items`, `total`, `offset`, `limit`

**FastAPI Routes:**
- `POST /resources` -- create
- `GET /resources/{id}` -- read one
- `GET /resources` -- list with pagination, filtering by column, sorting
- `PUT /resources/{id}` -- update
- `DELETE /resources/{id}` -- delete (optional)

**Extras:**
- `/health` endpoint
- Full OpenAPI / Swagger docs
- Database session dependency injection
- SQLite-safe connection args

## Supported Column Types

| SQLAlchemy Type | Python Type |
|---|---|
| Integer, BigInteger, SmallInteger | int |
| Float, Numeric | float |
| String, Text, Unicode, UnicodeText | str |
| Boolean | bool |
| Date | date |
| DateTime | datetime |
| Time | time |
| LargeBinary | bytes |
| JSON | Any |
| Enum, Uuid | str |

## Programmatic Usage

```python
from crud_forge.introspector import introspect_file
from crud_forge.generator import generate_app

# Introspect without generating
models = introspect_file("models.py")
for m in models:
    print(f"{m.class_name}: {len(m.columns)} columns")

# Generate full app
code = generate_app("models.py", prefix="/api/v1")
print(code)
```

## License

MIT
