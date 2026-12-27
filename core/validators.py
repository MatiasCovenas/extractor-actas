import json
import re

from core.config import COLS_BOLETA, EMPTY_VALUE, SUFIJO_BOLETA


def limpiar_json(texto: str) -> dict:
    if not texto or not texto.strip():
        raise ValueError("Respuesta vacía del modelo.")
    limpio = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto.strip(), flags=re.IGNORECASE)
    data = json.loads(limpio)
    if not isinstance(data, dict):
        raise ValueError("La respuesta JSON no es un objeto.")
    return data


def _valor_o_guion(valor: str) -> str:
    txt = str(valor or "").strip()
    return txt if txt else EMPTY_VALUE


def solo_numeros(valor) -> str:
    return re.sub(r"\D", "", str(valor or ""))


def solo_cantidad(valor) -> str:
    limpio = re.sub(r"[^0-9.,]", "", str(valor or "")).replace(",", ".")
    if not limpio:
        return ""
    partes = limpio.split(".")
    if len(partes) > 1:
        entero = "".join(partes[:-1])
        decimal = partes[-1]
        if decimal:
            return f"{entero}.{decimal}" if entero else f"0.{decimal}"
        return entero
    return partes[0]


def solo_letras(valor) -> str:
    limpio = re.sub(r"[^A-Za-zÁÉÍÓÚÜÑáéíóúüñ\s]", "", str(valor or ""))
    return re.sub(r"\s+", " ", limpio).strip()


def normalizar_numero_boleta(valor) -> str:
    txt = str(valor or "").strip()
    if not txt or txt == EMPTY_VALUE:
        return ""
    txt = re.sub(r"\s+", " ", txt).upper()
    if re.fullmatch(r"(?:-\s*)?26(?:\s*A\.?\s*F\.?)?\.?", txt):
        return ""
    base = re.sub(r"(?:\s*-\s*26|\s+26)(?:\s*A\.?\s*F\.?)?\.?$", "", txt).strip()
    base = re.sub(r"\s+A\.?\s*F\.?\.?$", "", base).strip()
    base = re.sub(r"\s*-\s*$", "", base).strip()
    if not base or not re.search(r"\d", base):
        return ""
    return f"{base}{SUFIJO_BOLETA}"


def normalizar_hora(valor) -> str:
    txt = str(valor or "").strip()
    if not txt or txt == EMPTY_VALUE:
        return ""
    match = re.fullmatch(
        r"(\d{1,2})\s*[:.,;\-hH\s]\s*(\d{2})(?:\s*(a\.?\s*m\.?|p\.?\s*m\.?))?",
        txt,
        flags=re.IGNORECASE,
    )
    if not match:
        match = re.fullmatch(
            r"(\d{1,2})(\d{2})(?:\s*(a\.?\s*m\.?|p\.?\s*m\.?))?",
            txt,
            flags=re.IGNORECASE,
        )
    if match:
        hora, minuto, sufijo = match.groups()
        if 0 <= int(hora) <= 23 and 0 <= int(minuto) <= 59:
            base = f"{int(hora):02d}:{minuto}"
            return f"{base} {sufijo.strip()}" if sufijo else base
    return re.sub(r"(?<=\d)[.,;](?=\d)", ":", txt)


def normalizar_firma(valor) -> str:
    txt = str(valor or "").strip().lower()
    return "SI" if txt in {"si", "sí", "s", "yes", "true", "firmado"} else "NO"


def normalizar_boleta(raw: dict) -> dict:
    row = {key: str(raw.get(key) or "").strip() for _, key, _ in COLS_BOLETA}
    row["numero_boleta"] = normalizar_numero_boleta(row["numero_boleta"])
    row["hora"] = normalizar_hora(row["hora"])
    row["numero_medidor"] = solo_numeros(row["numero_medidor"])
    row["marca"] = solo_letras(row["marca"])
    row["estado"] = solo_numeros(row["estado"])
    row["firma_cliente"] = normalizar_firma(raw.get("firma_cliente"))

    if row["numero_serie"] and not row["numero_medidor"]:
        row["numero_medidor"] = solo_numeros(row["numero_serie"])
        row["numero_serie"] = ""
    elif row["numero_serie"] and row["numero_medidor"] and not row["estado"]:
        row["estado"] = row["numero_medidor"]
        row["numero_medidor"] = solo_numeros(row["numero_serie"])
        row["numero_serie"] = ""
    return {key: _valor_o_guion(val) for key, val in row.items()}


def normalizar_material(item: dict, referencia: str) -> dict:
    return {
        "seccion": _valor_o_guion(item.get("seccion")),
        "referencia": _valor_o_guion(solo_numeros(referencia)),
        "codigo": _valor_o_guion(solo_numeros(item.get("codigo"))),
        "material": _valor_o_guion(item.get("material")),
        "unidad": _valor_o_guion(item.get("unidad")),
        "cantidad": _valor_o_guion(solo_cantidad(item.get("cantidad"))),
        "observacion": _valor_o_guion(item.get("observacion")),
    }
