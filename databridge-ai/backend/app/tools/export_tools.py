import csv
from io import BytesIO, StringIO

from openpyxl import Workbook

from app.models.agent import QueryResult, Scalar
from app.utils.errors import AppError


def safe_cell(value: Scalar) -> Scalar:
    if isinstance(value, str) and value.lstrip("\x00\t\r\n ").startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def export_results(result: QueryResult, file_type: str, row_limit: int) -> tuple[bytes, str, str]:
    if len(result.rows) > row_limit or not 1 <= len(result.columns) <= 1024:
        raise AppError(422, "export_limits", "The export exceeds the configured row or column limit.")
    for row in result.rows:
        if len(row) != len(result.columns):
            raise AppError(422, "export_shape", "Each row must match the result columns.")
    content = ([safe_cell(value) for value in row] for row in [result.columns, *result.rows])
    if file_type == "csv":
        buffer = StringIO(newline="")
        csv.writer(buffer).writerows(content)
        return buffer.getvalue().encode("utf-8-sig"), "text/csv", "results.csv"
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("Results")
    for row in content:
        sheet.append(row)
    output = BytesIO()
    try:
        workbook.save(output)
    except ValueError:
        raise AppError(422, "export_values_invalid", "One or more values cannot be exported to Excel.") from None
    return output.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "results.xlsx"
