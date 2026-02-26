"""Typer CLI for crud-forge: generate FastAPI CRUD apps from SQLAlchemy models."""

from __future__ import annotations

from pathlib import Path

import typer

from crud_forge import __version__

app = typer.Typer(
    name="crud-forge",
    help="Generate a complete FastAPI CRUD API from SQLAlchemy models.",
    add_completion=False,
)


def version_callback(value: bool) -> None:
    if value:
        typer.echo(f"crud-forge {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        "-v",
        help="Show version and exit.",
        callback=version_callback,
        is_eager=True,
    ),
) -> None:
    """crud-forge: Point at SQLAlchemy models, get a full CRUD API."""
    pass


@app.command()
def generate(
    model_file: Path = typer.Argument(
        ...,
        help="Path to Python file containing SQLAlchemy model classes.",
        exists=True,
        readable=True,
        resolve_path=True,
    ),
    output: Path = typer.Option(
        None,
        "--output",
        "-o",
        help="Output file path. Defaults to 'app.py' in the current directory.",
    ),
    prefix: str = typer.Option(
        "",
        "--prefix",
        "-p",
        help="URL prefix for all routes (e.g. '/api/v1').",
    ),
    format_code: bool = typer.Option(
        True,
        "--format/--no-format",
        help="Format the generated code with black.",
    ),
    no_delete: bool = typer.Option(
        False,
        "--no-delete",
        help="Omit DELETE endpoints from the generated API.",
    ),
    database_url: str = typer.Option(
        "sqlite:///./database.db",
        "--db-url",
        help="Default database URL for the generated app.",
    ),
) -> None:
    """
    Generate a complete FastAPI CRUD application from SQLAlchemy models.

    Introspects all model classes found in MODEL_FILE, generates Pydantic
    schemas, CRUD route handlers, and a runnable FastAPI app with pagination,
    filtering, sorting, and full OpenAPI documentation.
    """
    from crud_forge.generator import generate_app

    if output is None:
        output = Path.cwd() / "app.py"

    # Strip trailing slashes from prefix
    clean_prefix = prefix.rstrip("/") if prefix else ""

    typer.echo(f"Introspecting models in: {model_file}")

    try:
        code = generate_app(
            model_file=model_file,
            output_file=output,
            prefix=clean_prefix,
            include_delete=not no_delete,
            use_black=format_code,
            database_url=database_url,
        )
    except FileNotFoundError as exc:
        typer.secho(f"Error: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)
    except ValueError as exc:
        typer.secho(f"Error: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)
    except Exception as exc:
        typer.secho(f"Unexpected error: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)

    line_count = len(code.splitlines())
    typer.secho(f"Generated {line_count} lines -> {output}", fg=typer.colors.GREEN)
    typer.echo("Run with: uvicorn app:app --reload")


@app.command()
def inspect(
    model_file: Path = typer.Argument(
        ...,
        help="Path to Python file containing SQLAlchemy model classes.",
        exists=True,
        readable=True,
        resolve_path=True,
    ),
) -> None:
    """
    Inspect SQLAlchemy models without generating code.

    Prints discovered models, columns, types, and relationships.
    """
    from crud_forge.introspector import introspect_file

    typer.echo(f"Inspecting: {model_file}\n")

    try:
        models = introspect_file(model_file)
    except Exception as exc:
        typer.secho(f"Error: {exc}", fg=typer.colors.RED, err=True)
        raise typer.Exit(code=1)

    if not models:
        typer.secho("No SQLAlchemy models found.", fg=typer.colors.YELLOW)
        raise typer.Exit()

    for model in models:
        typer.secho(f"Model: {model.class_name}", fg=typer.colors.CYAN, bold=True)
        typer.echo(f"  Table: {model.table_name}")
        typer.echo(f"  Primary keys: {', '.join(model.primary_keys)}")
        typer.echo(f"  Columns ({len(model.columns)}):")
        for col in model.columns:
            flags = []
            if col.is_primary_key:
                flags.append("PK")
            if col.is_foreign_key:
                flags.append(f"FK->{col.foreign_key_target}")
            if not col.nullable:
                flags.append("NOT NULL")
            flag_str = f" [{', '.join(flags)}]" if flags else ""
            typer.echo(f"    {col.name}: {col.python_type} ({col.sa_type}){flag_str}")

        if model.relationships:
            typer.echo(f"  Relationships ({len(model.relationships)}):")
            for rel in model.relationships:
                typer.echo(f"    {rel.name} -> {rel.target_model} ({rel.kind})")

        typer.echo()

    typer.secho(f"Found {len(models)} model(s).", fg=typer.colors.GREEN)


if __name__ == "__main__":
    app()
