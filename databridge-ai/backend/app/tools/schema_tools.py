from app.models.catalog import Catalog, ForeignKey, Index, Relationship, Table


class SchemaTools:
    def __init__(self, catalog: Catalog):
        self.catalog = catalog

    def list_databases(self) -> list[str]:
        return self.catalog.databases

    def list_schemas(self) -> list[str]:
        return self.catalog.schemas

    def list_tables(self) -> list[Table]:
        return [table for table in self.catalog.tables if table.kind == "table"]

    def list_views(self) -> list[Table]:
        return [table for table in self.catalog.tables if table.kind == "view"]

    def describe_table(self, name: str) -> Table:
        return self.catalog.table(name)

    def get_primary_keys(self, name: str) -> list[str]:
        return self.describe_table(name).primary_keys

    def get_foreign_keys(self, name: str) -> list[ForeignKey]:
        return self.describe_table(name).foreign_keys

    def get_indexes(self, name: str) -> list[Index]:
        return self.describe_table(name).indexes

    def find_related_tables(self, name: str) -> list[Relationship]:
        key = self.describe_table(name).key
        return [relation for relation in self.catalog.relationships if key in (relation.source, relation.target)]
