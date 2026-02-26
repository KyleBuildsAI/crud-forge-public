"""Generate Pydantic v2 schema code from introspected ModelInfo."""

from __future__ import annotations

from textwrap import dedent
from typing import Optional

from crud_forge.introspector import ColumnInfo, ModelInfo


# --------------------------------------------------------------------------- #
# Python-type to Pydantic-field-type mapping (as code strings)
# --------------------------------------------------------------------------- #

PYTHON_TYPE_IMPORTS: dict[str, str] = {
    "date": "from datetime import date",
    "datetime": "from datetime import datetime",
    "time": "from datetime import time",
    "Any": "from typing import Any",
}

PYDANTIC_TYPE_MAP: dict[str, str] = {
    "int": "int",
    "float": "float",
    "str": "str",
    "bool": "bool",
    "bytes": "bytes",
    "date": "date",
    "datetime": "datetime",
    "time": "time",
    "Any": "Any",
}


def _field_type(col: ColumnInfo, optional: bool = False) -> str:
    """Return the type annotation string for a column."""
    base = PYDANTIC_TYPE_MAP.get(col.python_type, "Any")
    if optional or col.nullable:
        return f"Optional[{base}]"
    return base


def _field_default(col: ColumnInfo, optional: bool = False) -> str:
    """Return the default value string for a field."""
    if optional:
        return " = None"
    if col.nullable:
        return " = None"
    if col.default is not None:
        return f" = {col.default}"
    return ""


def _collect_imports(models: list[ModelInfo]) -> set[str]:
    """Gather all necessary imports based on column types across models."""
    imports: set[str] = set()
    has_optional = False
    for model in models:
        for col in model.columns:
            imp = PYTHON_TYPE_IMPORTS.get(col.python_type)
            if imp:
                imports.add(imp)
            if col.nullable:
                has_optional = True
    if has_optional:
        imports.add("from typing import Optional")
    # Always need Optional for UpdateSchema
    imports.add("from typing import Optional")
    return imports


# --------------------------------------------------------------------------- #
# Schema code generation
# --------------------------------------------------------------------------- #

def generate_create_schema(model: ModelInfo) -> str:
    """Generate a CreateSchema: required fields only, no primary key."""
    lines = [f"class {model.class_name}Create(BaseModel):"]
    fields = model.non_pk_columns
    if not fields:
        lines.append("    pass")
        return "\n".join(lines)

    for col in fields:
        ftype = _field_type(col)
        default = _field_default(col)
        lines.append(f"    {col.name}: {ftype}{default}")

    return "\n".join(lines)


def generate_update_schema(model: ModelInfo) -> str:
    """Generate an UpdateSchema: all fields optional."""
    lines = [f"class {model.class_name}Update(BaseModel):"]
    fields = model.non_pk_columns
    if not fields:
        lines.append("    pass")
        return "\n".join(lines)

    for col in fields:
        ftype = _field_type(col, optional=True)
        lines.append(f"    {col.name}: {ftype} = None")

    return "\n".join(lines)


def generate_response_schema(model: ModelInfo) -> str:
    """Generate a ResponseSchema: all fields including pk."""
    lines = [f"class {model.class_name}Response(BaseModel):"]
    if not model.columns:
        lines.append("    pass")
        return "\n".join(lines)

    for col in model.columns:
        ftype = _field_type(col)
        default = _field_default(col)
        lines.append(f"    {col.name}: {ftype}{default}")

    lines.append("")
    lines.append("    model_config = ConfigDict(from_attributes=True)")

    return "\n".join(lines)


def generate_list_response(model: ModelInfo) -> str:
    """Generate a ListResponse schema with pagination metadata."""
    return dedent(f"""\
    class {model.class_name}ListResponse(BaseModel):
        items: list[{model.class_name}Response]
        total: int
        offset: int
        limit: int""")


def generate_schemas_for_model(model: ModelInfo) -> str:
    """Generate all four schema classes for a single model."""
    parts = [
        generate_create_schema(model),
        generate_update_schema(model),
        generate_response_schema(model),
        generate_list_response(model),
    ]
    return "\n\n\n".join(parts)


def generate_all_schemas(models: list[ModelInfo]) -> str:
    """Generate complete schema code for all models, including imports."""
    extra_imports = _collect_imports(models)
    import_lines = sorted(extra_imports)
    import_lines.insert(0, "from pydantic import BaseModel, ConfigDict")

    schema_blocks = [generate_schemas_for_model(m) for m in models]

    return "\n".join(import_lines) + "\n\n\n" + "\n\n\n".join(schema_blocks) + "\n"
