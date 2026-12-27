import tempfile
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

from core import extractor
from core.exporter import exportar_excel_bytes
from core.validators import (
    limpiar_json,
    normalizar_boleta,
    normalizar_firma,
    normalizar_hora,
    normalizar_material,
    solo_cantidad,
    solo_letras,
    solo_numeros,
)


class FakeUpload:
    def __init__(self, name: str, data: bytes):
        self.name = name
        self._data = data

    def getvalue(self) -> bytes:
        return self._data


def main():
    assert solo_numeros("M-0012A34B") == "001234"
    assert solo_cantidad("12,5 m") == "12.5"
    assert solo_cantidad("300 und") == "300"
    assert solo_cantidad(".5") == "0.5"
    assert solo_cantidad("sin dato") == ""
    assert solo_letras("EL5T3R - 12") == "ELTR"
    assert solo_letras("ABB  PERÚ 2026") == "ABB PERÚ"
    assert normalizar_hora("10.50") == "10:50"
    assert normalizar_hora("10:50") == "10:50"
    assert normalizar_hora("10 50") == "10:50"
    assert normalizar_hora("8.05") == "08:05"
    assert normalizar_hora("1050") == "10:50"
    assert normalizar_hora("10h50") == "10:50"
    assert normalizar_hora("10.50 pm") == "10:50 pm"
    assert normalizar_hora("") == ""
    assert normalizar_firma("SI") == "SI"
    assert normalizar_firma("Sí") == "SI"
    assert normalizar_firma("") == "NO"
    assert limpiar_json('```json\n{"estado": "0042"}\n```') == {"estado": "0042"}

    boleta = normalizar_boleta(
        {
            "numero_boleta": "0019345",
            "suministro": "778061",
            "numero_orden": "401959859",
            "cliente": "",
            "fecha": "24/12/26",
            "hora": "10.50",
            "direccion": "AV LA VICTORIA",
            "distrito": "Puente Piedra",
            "numero_serie": "",
            "numero_medidor": "AB452561Z",
            "marca": "Itr0n 99",
            "estado": "25A50",
            "firma_cliente": "SI",
        }
    )
    assert "archivo" not in boleta and "pagina" not in boleta
    assert boleta["cliente"] == "-"
    assert boleta["numero_serie"] == "-"
    assert boleta["descripcion"] == "-"
    assert boleta["revision"] == "-"
    assert boleta["hora"] == "10:50"
    assert boleta["numero_medidor"] == "452561"
    assert boleta["marca"] == "Itrn"
    assert boleta["estado"] == "2550"
    assert boleta["numero_boleta"] == "0019345-26 AF"
    assert boleta["firma_cliente"] == "SI"

    mat = normalizar_material(
        {
            "seccion": "Material del cliente - PLUZ ENERGÍA",
            "codigo": "A0350306B",
            "material": "CABLE 3X16MM2",
            "unidad": "m",
            "cantidad": "12,5 m",
            "observacion": "",
        },
        "BOLETA 0019350",
    )
    assert "archivo" not in mat and "pagina" not in mat
    assert mat["referencia"] == "0019350"
    assert mat["codigo"] == "0350306"
    assert mat["cantidad"] == "12.5"
    assert mat["observacion"] == "-"

    mat_vacio = normalizar_material({"seccion": "", "codigo": "", "cantidad": ""}, "")
    assert all(v == "-" for v in mat_vacio.values())

    wb_b = load_workbook(BytesIO(exportar_excel_bytes([boleta], [])))
    assert wb_b.sheetnames == ["Boletas"]
    ws_b = wb_b["Boletas"]
    headers_b = [ws_b.cell(1, c).value for c in range(1, ws_b.max_column + 1)]
    assert "Archivo" not in headers_b and "Página" not in headers_b
    assert headers_b[0] == "N° Boleta"
    assert ws_b["D2"].value == "-"
    assert ws_b["F2"].value == "10:50"
    assert ws_b["F2"].number_format == "@"
    assert ws_b["I2"].value == "-"
    assert ws_b["J2"].value == "452561"
    assert ws_b["J2"].number_format == "@"
    assert ws_b["O2"].value == "-"
    cf_formulas = [rule.formula[0] for cf in ws_b.conditional_formatting for rule in cf.rules]
    assert any('TRIM(O2)<>"-"' in f for f in cf_formulas), cf_formulas

    wb_m = load_workbook(BytesIO(exportar_excel_bytes([], [mat, mat_vacio])))
    assert wb_m.sheetnames == ["Material del Cliente"]
    ws_m = wb_m["Material del Cliente"]
    headers_m = [ws_m.cell(1, c).value for c in range(1, ws_m.max_column + 1)]
    assert "Archivo" not in headers_m and "Página" not in headers_m
    assert headers_m[0] == "Sección"
    assert ws_m["C2"].value == "0350306"
    assert ws_m["C2"].number_format == "@"
    assert ws_m["F2"].value == 12.5
    assert ws_m["G2"].value == "-"
    assert ws_m["F3"].value == "-"

    wb_both = load_workbook(BytesIO(exportar_excel_bytes([boleta], [mat])))
    assert wb_both.sheetnames == ["Boletas", "Material del Cliente"]

    eventos = []
    def fake_gemini(client, model, img_bytes, mime, prompt):
        if "RESULTADO DE LA INSPECCIÓN" in prompt:
            return {"numero_medidor": "X0012", "marca": "HEX1NG", "estado": "00O9", "hora": "10.50", "firma_cliente": "SI"}
        return {"referencia": "REF-009", "items": [{"codigo": "A012", "cantidad": "4,5"}]}

    with patch.object(extractor, "consultar_gemini", side_effect=fake_gemini), tempfile.TemporaryDirectory() as tmp:
        bs, ms = extractor.procesar_archivos(
            client=None,
            model="gemini-3.5-flash-lite",
            boletas_files=[FakeUpload("b1.jpg", b"fake")],
            materiales_files=[FakeUpload("m1.png", b"fake")],
            tmp_dir=Path(tmp),
            on_progress=lambda p, txt: eventos.append((p, txt)),
        )
    assert len(bs) == 1 and bs[0]["hora"] == "10:50" and bs[0]["cliente"] == "-"
    assert len(ms) == 1 and ms[0]["referencia"] == "009" and ms[0]["codigo"] == "012" and ms[0]["observacion"] == "-"
    assert len(eventos) == 2 and eventos[-1][0] == 1.0

    print("check OK")


if __name__ == "__main__":
    main()
