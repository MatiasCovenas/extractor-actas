from io import BytesIO

from openpyxl import Workbook
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from core.config import COLS_BOLETA, COLS_MATERIAL, EMPTY_VALUE, TEXT_FIELDS


def _aplicar_estilo_tabla(ws, cols, rows, is_boleta: bool = False):
    header_fill = PatternFill("solid", fgColor="1F3864")
    zebra_fill = PatternFill("solid", fgColor="F2F5F9")
    thin = Side(style="thin", color="D0D7DE")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    for c_idx, (titulo, _, ancho) in enumerate(cols, 1):
        cell = ws.cell(row=1, column=c_idx, value=titulo)
        cell.fill = header_fill
        cell.font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = border
        ws.column_dimensions[get_column_letter(c_idx)].width = ancho
    ws.row_dimensions[1].height = 28

    for r_idx, row in enumerate(rows, 2):
        fill = zebra_fill if r_idx % 2 == 1 else None
        for c_idx, (_, key, _) in enumerate(cols, 1):
            raw_val = row.get(key, "")
            if raw_val is None or str(raw_val).strip() == "":
                val = EMPTY_VALUE
            elif key == "cantidad" and str(raw_val).strip() != EMPTY_VALUE:
                val = float(raw_val) if "." in str(raw_val) else int(raw_val)
            else:
                val = raw_val
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.font = Font(name="Calibri", size=10, color="1E293B")
            cell.border = border
            if fill:
                cell.fill = fill
            if key in TEXT_FIELDS:
                cell.number_format = "@"
            wrap = key in {"descripcion", "direccion", "revision", "observacion", "material", "seccion"}
            horiz = (
                "center"
                if val == EMPTY_VALUE or key in {"firma_cliente", "fecha", "hora", "unidad", "codigo"}
                else "right"
                if key == "cantidad"
                else "left"
            )
            cell.alignment = Alignment(horizontal=horiz, vertical="center", wrap_text=wrap)

    max_row = max(len(rows) + 1, 2)
    last_col = get_column_letter(len(cols))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{last_col}{max_row}"

    if is_boleta:
        firma_col = get_column_letter([k for _, k, _ in cols].index("firma_cliente") + 1)
        rev_col = get_column_letter([k for _, k, _ in cols].index("revision") + 1)
        dv = DataValidation(type="list", formula1='"SI,NO"', allow_blank=False)
        ws.add_data_validation(dv)
        dv.add(f"{firma_col}2:{firma_col}{max(max_row, 500)}")
        ws.conditional_formatting.add(
            f"{firma_col}2:{firma_col}{max_row}",
            CellIsRule(
                operator="equal",
                formula=['"SI"'],
                fill=PatternFill("solid", fgColor="DCFCE7"),
                font=Font(color="166534", bold=True),
            ),
        )
        ws.conditional_formatting.add(
            f"{firma_col}2:{firma_col}{max_row}",
            CellIsRule(
                operator="equal",
                formula=['"NO"'],
                fill=PatternFill("solid", fgColor="FEE2E2"),
                font=Font(color="991B1B", bold=True),
            ),
        )
        # Evita resaltar en amarillo las celdas marcadas con "-" (sin observación).
        ws.conditional_formatting.add(
            f"{rev_col}2:{rev_col}{max_row}",
            FormulaRule(
                formula=[f'AND(LEN(TRIM({rev_col}2))>0,TRIM({rev_col}2)<>"{EMPTY_VALUE}")'],
                fill=PatternFill("solid", fgColor="FEF3C7"),
            ),
        )


def exportar_excel_bytes(boletas: list[dict], materiales: list[dict]) -> bytes:
    wb = Workbook()
    primera = True
    if boletas:
        ws_b = wb.active
        ws_b.title = "Boletas"
        _aplicar_estilo_tabla(ws_b, COLS_BOLETA, boletas, is_boleta=True)
        primera = False
    if materiales:
        ws_m = wb.active if primera else wb.create_sheet("Material del Cliente")
        ws_m.title = "Material del Cliente"
        _aplicar_estilo_tabla(ws_m, COLS_MATERIAL, materiales, is_boleta=False)
        primera = False
    if primera:
        ws_b = wb.active
        ws_b.title = "Boletas"
        _aplicar_estilo_tabla(ws_b, COLS_BOLETA, [], is_boleta=True)

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()
