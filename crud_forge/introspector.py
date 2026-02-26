"""Introspect SQLAlchemy model classes to extract schema information."""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import sqlalchemy as sa
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import DeclarativeBase, RelationshipProperty


# --------------------------------------------------------------------------- #
# Data structures
# --------------------------------------------------------------------------- #

@dataclass
class ColumnInfo:
    """Metadata for a single database column."""
    name: str
    python_type: str
    sa_type: str
    nullable: bool = True
    is_primary_key: bool = False
    is_foreign_key: bool = False
    foreign_key_target: Optional[str] = None
    default: Optional[str] = None
    server_default: bool = False

    @property
    def is_required(self) -> bool:
        return not self.nullable and not self.is_primary_key and self.default is None and not self.server_default


@dataclass
class RelationshipInfo:
    """Metadata for a SQLAlchemy relationship."""
    name: str
    target_model: str
    kind: str  # "one-to-many", "many-to-one", "many-to-many"
    back_populates: Optional[str] = None
    foreign_keys: list[str] = field(default_factory=list)


@dataclass
class ModelInfo:
    """Complete metadata for a SQLAlchemy model class."""
    class_name: str
    table_name: str
    columns: list[ColumnInfo] = field(default_factory=list)
    relationships: list[RelationshipInfo] = field(default_factory=list)
    primary_keys: list[str] = field(default_factory=list)

    @property
    def pk_column(self) -> Optional[ColumnInfo]:
        """Return the first (usually only) primary key column."""
        for col in self.columns:
            if col.is_primary_key:
                return col
        return None

    @property
    def non_pk_columns(self) -> list[ColumnInfo]:
        return [c for c in self.columns if not c.is_primary_key]

    @property
    def required_columns(self) -> list[ColumnInfo]:
        return [c for c in self.columns if c.is_required]

    @property
    def filterable_columns(self) -> list[ColumnInfo]:
        """Columns suitable for query-parameter filtering."""
        return [c for c in self.columns if c.python_type in ("str", "int", "float", "bool")]


# --------------------------------------------------------------------------- #
# SA type -> Python type mapping
# --------------------------------------------------------------------------- #

SA_TYPE_MAP: dict[type, str] = {
    sa.Integer: "int",
    sa.BigInteger: "int",
    sa.SmallInteger: "int",
    sa.Float: "float",
    sa.Numeric: "float",
    sa.String: "str",
    sa.Text: "str",
    sa.Unicode: "str",
    sa.UnicodeText: "str",
    sa.Boolean: "bool",
    sa.Date: "date",
    sa.DateTime: "datetime",
    sa.Time: "time",
    sa.LargeBinary: "bytes",
    sa.JSON: "Any",
    sa.Enum: "str",
    sa.Uuid: "str",
}


def _map_sa_type(sa_col_type: Any) -> str:
    """Map a SQLAlchemy column type instance to a Python type string."""
    for sa_cls, py_type in SA_TYPE_MAP.items():
        if isinstance(sa_col_type, sa_cls):
            return py_type
    return "Any"


# --------------------------------------------------------------------------- #
# Introspection
# --------------------------------------------------------------------------- #

def _introspect_column(col: sa.Column) -> ColumnInfo:
    """Extract metadata from a single SQLAlchemy Column."""
    fk_target = None
    if col.foreign_keys:
        fk_target = str(next(iter(col.foreign_keys)).target_fullname)

    return ColumnInfo(
        name=col.name,
        python_type=_map_sa_type(col.type),
        sa_type=type(col.type).__name__,
        nullable=col.nullable if col.nullable is not None else True,
        is_primary_key=col.primary_key,
        is_foreign_key=bool(col.foreign_keys),
        foreign_key_target=fk_target,
        default=repr(col.default.arg) if col.default is not None and col.default.arg is not None else None,
        server_default=col.server_default is not None,
    )


def _classify_relationship(rel: RelationshipProperty) -> str:
    """Determine if a relationship is one-to-many, many-to-one, or many-to-many."""
    if rel.secondary is not None:
        return "many-to-many"
    if rel.uselist is False:
        return "many-to-one"
    return "one-to-many"


def _introspect_relationship(rel: RelationshipProperty) -> RelationshipInfo:
    """Extract metadata from a SQLAlchemy relationship."""
    target = rel.mapper.class_.__name__ if rel.mapper else str(rel.argument)
    return RelationshipInfo(
        name=rel.key,
        target_model=target,
        kind=_classify_relationship(rel),
        back_populates=rel.back_populates,
    )


def introspect_model(model_cls: type) -> ModelInfo:
    """Introspect a single SQLAlchemy model class and return ModelInfo."""
    mapper = sa_inspect(model_cls)
    table = mapper.mapped_table

    columns = [_introspect_column(col) for col in table.columns]
    relationships = [_introspect_relationship(rel) for rel in mapper.relationships]
    primary_keys = [col.name for col in table.columns if col.primary_key]

    return ModelInfo(
        class_name=model_cls.__name__,
        table_name=str(table.name),
        columns=columns,
        relationships=relationships,
        primary_keys=primary_keys,
    )


def load_models_from_file(file_path: str | Path) -> list[type]:
    """Dynamically import a Python file and return all SQLAlchemy model classes found."""
    path = Path(file_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Model file not found: {path}")

    module_name = f"_crud_forge_models_{path.stem}"
    spec = importlib.util.spec_from_file_location(module_name, str(path))
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot create module spec for {path}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)

    models: list[type] = []
    for attr_name in dir(module):
        attr = getattr(module, attr_name)
        if (
            isinstance(attr, type)
            and attr_name != "Base"
            and not attr_name.startswith("_")
            and hasattr(attr, "__tablename__")
        ):
            # Verify it descends from a declarative base
            try:
                sa_inspect(attr)
                models.append(attr)
            except Exception:
                continue

    return models


def introspect_file(file_path: str | Path) -> list[ModelInfo]:
    """Load a model file and introspect all models found in it."""
    models = load_models_from_file(file_path)
    return [introspect_model(m) for m in models]
