from collections import defaultdict
import re

from app.models.catalog import Column, Relationship, Table


def normalized(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.casefold())


def stem(name: str) -> str:
    return name.removesuffix("s") if not name.endswith("ies") else name[:-3] + "y"


def type_family(column: Column) -> str:
    data_type = column.type.upper().split("(", 1)[0].split(" ", 1)[0]
    if "INT" in data_type or data_type == "SERIAL":
        return "integer"
    if "CHAR" in data_type or data_type in {"TEXT", "STRING"}:
        return "text"
    return data_type


def discover_relationships(tables: list[Table]) -> list[Relationship]:
    available = {table.key for table in tables}
    relations: list[Relationship] = []
    destination_keys: dict[tuple[str, str, str], list[tuple[Table, str]]] = defaultdict(list)
    linked = set()
    for table in tables:
        for fk in table.foreign_keys:
            target = f"{fk.target_schema}.{fk.target_table}"
            if target in available:
                relations.append(Relationship(source=table.key, target=target, source_columns=fk.columns,
                                              target_columns=fk.target_columns, verified=True, reason="Declared foreign key"))
                linked.update((table.key, name) for name in fk.columns)
        candidates = {index.columns[0] for index in table.indexes if index.unique and len(index.columns) == 1}
        if len(table.primary_keys) == 1:
            candidates.add(table.primary_keys[0])
        for column in table.columns:
            if column.name not in candidates:
                continue
            name = normalized(column.name)
            stemmed = stem(normalized(table.name))
            aliases = {name} if name not in {"id", "key", "code"} else {stemmed + name}
            for alias in aliases:
                destination_keys[table.schema_name, alias, type_family(column)].append((table, column.name))
    for table in tables:
        key_names = set(table.primary_keys)
        for column in table.columns:
            if column.name in key_names or (table.key, column.name) in linked:
                continue
            name = normalized(column.name)
            if name in {"id", "key", "code", "name", "status", "type", "date"}:
                continue
            matches = [(target, target_column) for target, target_column in
                       destination_keys.get((table.schema_name, name, type_family(column)), []) if target.key != table.key]
            if len(matches) == 1:
                target, target_column = matches[0]
                relations.append(Relationship(source=table.key, target=target.key, source_columns=[column.name],
                                              target_columns=[target_column], verified=False,
                                              reason="Matching name and type against a unique key"))
    return relations
