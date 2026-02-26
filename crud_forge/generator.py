"""Orchestrate code generation: introspect models, generate schemas + routes, produce app.py."""

from __future__ import annotations

import subprocess
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from crud_forge.introspector import ModelInfo, introspect_file
from crud_forge.route_gen import generate_all_routes
from crud_forge.schema_gen import generate_all_schemas


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _find_template_dir() -> Path:
    """Locate the templates directory shipped with crud-forge."""
    # Check relative to this file first (installed package)
    pkg_templates = Path(__file__).resolve().parent.parent / "templates"
    if pkg_templates.is_dir():
        return pkg_templates
    # Fallback: current working directory
    cwd_templates = Path.cwd() / "templates"
    if cwd_templates.is_dir():
        return cwd_templates
    raise FileNotFoundError(
        "Cannot find templates directory. Expected at: "
        f"{pkg_templates} or {cwd_templates}"
    )


def _collect_model_imports(models: list[ModelInfo]) -> list[str]:
    """Determine which extra imports the generated code needs based on column types."""
    needs: set[str] = set()
    for model in models:
        for col in model.columns:
            if col.python_type == "date":
                needs.add("from datetime import date")
            elif col.python_type == "datetime":
                needs.add("from datetime import datetime")
            elif col.python_type == "time":
                needs.add("from datetime import time")
            elif col.python_type == "Any":
                needs.add("from typing import Any")
    return sorted(needs)


def format_with_black(code: str) -> str:
    """Format Python code using black. Returns original code if black is unavailable."""
    try:
        import black

        mode = black.Mode(line_length=100, target_versions={black.TargetVersion.PY311})
        return black.format_str(code, mode=mode)
    except ImportError:
        # Try subprocess fallback
        try:
            result = subprocess.run(
                ["black", "--line-length", "100", "--quiet", "-"],
                input=code,
                capture_output=True,
                text=True,
                timeout=30,
            )
            if result.returncode == 0:
                return result.stdout
        except (FileNotFoundError, subprocess.TimeoutExpired):
            pass
    return code


# --------------------------------------------------------------------------- #
# Main generation pipeline
# --------------------------------------------------------------------------- #

def generate_app(
    model_file: str | Path,
    output_file: str | Path | None = None,
    prefix: str = "",
    include_delete: bool = True,
    use_black: bool = True,
    database_url: str = "sqlite:///./database.db",
) -> str:
    """
    Full pipeline: introspect models, generate schemas and routes, render app.py.

    Args:
        model_file: Path to the Python file containing SQLAlchemy models.
        output_file: If provided, write generated code to this file.
        prefix: URL prefix for all routes (e.g. '/api/v1').
        include_delete: Whether to generate DELETE endpoints.
        use_black: Whether to format the output with black.
        database_url: Default database URL for the generated app.

    Returns:
        The generated Python source code as a string.
    """
    model_path = Path(model_file).resolve()
    models = introspect_file(model_path)

    if not models:
        raise ValueError(f"No SQLAlchemy models found in {model_path}")

    # Generate code fragments
    schema_code = generate_all_schemas(models)
    route_code = generate_all_routes(models, prefix=prefix, include_delete=include_delete)
    extra_imports = _collect_model_imports(models)
    model_class_names = [m.class_name for m in models]

    # Render via Jinja2 template
    template_dir = _find_template_dir()
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=select_autoescape([]),
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = env.get_template("app.py.j2")

    code = template.render(
        schema_code=schema_code,
        route_code=route_code,
        extra_imports=extra_imports,
        model_class_names=model_class_names,
        model_file=model_path.name,
        database_url=database_url,
        prefix=prefix,
    )

    if use_black:
        code = format_with_black(code)

    if output_file:
        out = Path(output_file)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(code, encoding="utf-8")

    return code


def generate_app_from_models(
    models: list[ModelInfo],
    prefix: str = "",
    include_delete: bool = True,
    use_black: bool = True,
    database_url: str = "sqlite:///./database.db",
) -> str:
    """
    Generate app code from pre-introspected ModelInfo objects.

    Useful when you already have ModelInfo and don't need to load from a file.
    """
    if not models:
        raise ValueError("No models provided")

    schema_code = generate_all_schemas(models)
    route_code = generate_all_routes(models, prefix=prefix, include_delete=include_delete)
    extra_imports = _collect_model_imports(models)
    model_class_names = [m.class_name for m in models]

    template_dir = _find_template_dir()
    env = Environment(
        loader=FileSystemLoader(str(template_dir)),
        autoescape=select_autoescape([]),
        keep_trailing_newline=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = env.get_template("app.py.j2")

    code = template.render(
        schema_code=schema_code,
        route_code=route_code,
        extra_imports=extra_imports,
        model_class_names=model_class_names,
        model_file="models",
        database_url=database_url,
        prefix=prefix,
    )

    if use_black:
        code = format_with_black(code)

    return code
