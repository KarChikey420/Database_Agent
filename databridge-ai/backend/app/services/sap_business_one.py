from app.models.catalog import Catalog

TERMS = {
    "ocrd": ["business partners", "customers", "vendors", "supplier master"],
    "oitm": ["item master", "SKU", "product master"],
    "ordr": ["sales orders", "order header", "sales report"],
    "rdr1": ["sales order lines", "sales details", "ordered quantity"],
    "oinv": ["AR invoice", "sales invoice", "customer outstanding", "open invoice"],
    "inv1": ["invoice lines", "invoice detail", "invoiced items"],
    "opor": ["purchase orders", "purchase history", "supplier report"],
    "por1": ["purchase order lines", "purchased items", "purchase quantity"],
    "oitw": ["item warehouse", "warehouse report", "stock on hand", "available inventory"],
    "oinm": ["inventory transactions", "stock ledger", "stock register", "inventory movements"],
}


def vocabulary(catalog: Catalog, configured: dict[str, list[str]], include_sap: bool) -> dict[str, list[str]]:
    result = {}
    for table in catalog.tables:
        terms = configured.get(table.key, [])
        if include_sap:
            terms = terms + TERMS.get(table.name.casefold(), [])
            if table.name.startswith("@"):
                terms = terms + ["user-defined table"]
            if any(column.name.upper().startswith("U_") for column in table.columns):
                terms = terms + ["user-defined fields"]
        if terms:
            result[table.key] = terms
    return result
