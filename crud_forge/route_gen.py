"""Generate FastAPI route functions from introspected ModelInfo."""

from __future__ import annotations

from textwrap import dedent, indent

from crud_forge.introspector import ModelInfo


def _snake(name: str) -> str:
    """Convert CamelCase to snake_case."""
    result: list[str] = []
    for i, ch in enumerate(name):
        if ch.isupper() and i > 0:
            result.append("_")
        result.append(ch.lower())
    return "".join(result)


def _filter_params(model: ModelInfo) -> str:
    """Generate query-parameter arguments for filterable columns."""
    params: list[str] = []
    for col in model.filterable_columns:
        if col.is_primary_key:
            continue
        type_str = f"Optional[{col.python_type}]"
        params.append(f"    {col.name}: {type_str} = Query(None),")
    return "\n".join(params)


def _filter_logic(model: ModelInfo) -> str:
    """Generate the filtering if-blocks applied to the query."""
    lines: list[str] = []
    for col in model.filterable_columns:
        if col.is_primary_key:
            continue
        if col.python_type == "str":
            lines.append(
                f"    if {col.name} is not None:\n"
                f"        query = query.filter({model.class_name}.{col.name}.ilike(f\"%{{{col.name}}}%\"))"
            )
        else:
            lines.append(
                f"    if {col.name} is not None:\n"
                f"        query = query.filter({model.class_name}.{col.name} == {col.name})"
            )
    return "\n".join(lines)


def _sort_columns(model: ModelInfo) -> str:
    """Build the Enum-like list of sortable column names for the docstring."""
    names = [col.name for col in model.columns]
    return ", ".join(names)


def generate_create_route(model: ModelInfo, prefix: str) -> str:
    """Generate POST endpoint to create a resource."""
    snake = _snake(model.class_name)
    pk = model.pk_column
    pk_name = pk.name if pk else "id"

    return dedent(f"""\
    @router.post("{prefix}/{snake}s", response_model={model.class_name}Response, status_code=201)
    def create_{snake}(payload: {model.class_name}Create, db: Session = Depends(get_db)):
        \"\"\"Create a new {model.class_name}.\"\"\"
        obj = {model.class_name}(**payload.model_dump())
        db.add(obj)
        db.commit()
        db.refresh(obj)
        return obj""")


def generate_get_by_id_route(model: ModelInfo, prefix: str) -> str:
    """Generate GET endpoint to retrieve a single resource by primary key."""
    snake = _snake(model.class_name)
    pk = model.pk_column
    pk_name = pk.name if pk else "id"
    pk_type = pk.python_type if pk else "int"

    return dedent(f"""\
    @router.get("{prefix}/{snake}s/{{{pk_name}}}", response_model={model.class_name}Response)
    def get_{snake}({pk_name}: {pk_type}, db: Session = Depends(get_db)):
        \"\"\"Retrieve a single {model.class_name} by {pk_name}.\"\"\"
        obj = db.query({model.class_name}).filter({model.class_name}.{pk_name} == {pk_name}).first()
        if obj is None:
            raise HTTPException(status_code=404, detail="{model.class_name} not found")
        return obj""")


def generate_list_route(model: ModelInfo, prefix: str) -> str:
    """Generate GET endpoint to list resources with pagination, filtering, and sorting."""
    snake = _snake(model.class_name)
    filter_params = _filter_params(model)
    filter_logic = _filter_logic(model)
    sortable = _sort_columns(model)

    params_block = ""
    if filter_params:
        params_block = "\n" + filter_params

    logic_block = ""
    if filter_logic:
        logic_block = "\n" + filter_logic

    return dedent(f"""\
    @router.get("{prefix}/{snake}s", response_model={model.class_name}ListResponse)
    def list_{snake}s(
        offset: int = Query(0, ge=0),
        limit: int = Query(20, ge=1, le=100),
        sort_by: Optional[str] = Query(None, description="Sort by column: {sortable}"),
        sort_desc: bool = Query(False),{params_block}
        db: Session = Depends(get_db),
    ):
        \"\"\"List {model.class_name} records with pagination, filtering, and sorting.\"\"\"
        query = db.query({model.class_name}){logic_block}
        total = query.count()
        if sort_by:
            col = getattr({model.class_name}, sort_by, None)
            if col is not None:
                query = query.order_by(col.desc() if sort_desc else col.asc())
        items = query.offset(offset).limit(limit).all()
        return {model.class_name}ListResponse(items=items, total=total, offset=offset, limit=limit)""")


def generate_update_route(model: ModelInfo, prefix: str) -> str:
    """Generate PUT endpoint to update a resource."""
    snake = _snake(model.class_name)
    pk = model.pk_column
    pk_name = pk.name if pk else "id"
    pk_type = pk.python_type if pk else "int"

    return dedent(f"""\
    @router.put("{prefix}/{snake}s/{{{pk_name}}}", response_model={model.class_name}Response)
    def update_{snake}({pk_name}: {pk_type}, payload: {model.class_name}Update, db: Session = Depends(get_db)):
        \"\"\"Update an existing {model.class_name}.\"\"\"
        obj = db.query({model.class_name}).filter({model.class_name}.{pk_name} == {pk_name}).first()
        if obj is None:
            raise HTTPException(status_code=404, detail="{model.class_name} not found")
        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(obj, field, value)
        db.commit()
        db.refresh(obj)
        return obj""")


def generate_delete_route(model: ModelInfo, prefix: str) -> str:
    """Generate DELETE endpoint to remove a resource."""
    snake = _snake(model.class_name)
    pk = model.pk_column
    pk_name = pk.name if pk else "id"
    pk_type = pk.python_type if pk else "int"

    return dedent(f"""\
    @router.delete("{prefix}/{snake}s/{{{pk_name}}}", status_code=204)
    def delete_{snake}({pk_name}: {pk_type}, db: Session = Depends(get_db)):
        \"\"\"Delete a {model.class_name}.\"\"\"
        obj = db.query({model.class_name}).filter({model.class_name}.{pk_name} == {pk_name}).first()
        if obj is None:
            raise HTTPException(status_code=404, detail="{model.class_name} not found")
        db.delete(obj)
        db.commit()
        return None""")


def generate_routes_for_model(
    model: ModelInfo,
    prefix: str = "",
    include_delete: bool = True,
) -> str:
    """Generate all CRUD routes for a single model."""
    parts = [
        generate_create_route(model, prefix),
        generate_get_by_id_route(model, prefix),
        generate_list_route(model, prefix),
        generate_update_route(model, prefix),
    ]
    if include_delete:
        parts.append(generate_delete_route(model, prefix))

    return "\n\n\n".join(parts)


def generate_all_routes(
    models: list[ModelInfo],
    prefix: str = "",
    include_delete: bool = True,
) -> str:
    """Generate route code for all models."""
    blocks = [
        generate_routes_for_model(m, prefix=prefix, include_delete=include_delete)
        for m in models
    ]
    return "\n\n\n".join(blocks) + "\n"
