import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "historial.db"


def _conectar(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS lotes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT NOT NULL,
            archivos TEXT NOT NULL,
            n_boletas INTEGER NOT NULL,
            n_materiales INTEGER NOT NULL,
            errores INTEGER NOT NULL,
            boletas_json TEXT NOT NULL,
            materiales_json TEXT NOT NULL,
            excel_bytes BLOB NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS boletas_idx (
            numero_boleta TEXT PRIMARY KEY,
            lote_id INTEGER NOT NULL,
            fecha TEXT NOT NULL,
            suministro TEXT,
            numero_orden TEXT,
            fecha_boleta TEXT,
            direccion TEXT,
            distrito TEXT,
            estado TEXT,
            firma_cliente TEXT,
            fila_json TEXT NOT NULL,
            FOREIGN KEY (lote_id) REFERENCES lotes(id) ON DELETE CASCADE
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS archivos_idx (
            sha256 TEXT PRIMARY KEY,
            nombre TEXT NOT NULL,
            lote_id INTEGER NOT NULL,
            fecha TEXT NOT NULL,
            FOREIGN KEY (lote_id) REFERENCES lotes(id) ON DELETE CASCADE
        )
        """
    )
    conn.commit()
    return conn


def hash_archivo(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def obtener_fechas_boletas(db_path: Path = DB_PATH) -> dict[str, str]:
    with _conectar(db_path) as conn:
        rows = conn.execute("SELECT numero_boleta, fecha FROM boletas_idx").fetchall()
    return {r["numero_boleta"]: r["fecha"] for r in rows}


def buscar_archivos_duplicados(archivos: list, db_path: Path = DB_PATH) -> list[dict]:
    if not archivos:
        return []
    hashes = {hash_archivo(a.getvalue()): a.name for a in archivos}
    placeholders = ",".join("?" for _ in hashes)
    with _conectar(db_path) as conn:
        rows = conn.execute(
            f"SELECT sha256, lote_id, fecha FROM archivos_idx WHERE sha256 IN ({placeholders})",
            tuple(hashes.keys()),
        ).fetchall()
    return [
        {"nombre": hashes[r["sha256"]], "lote_id": r["lote_id"], "fecha": r["fecha"]}
        for r in rows
    ]


def marcar_boletas_duplicadas(
    boletas: list[dict],
    empty_value: str = "-",
    db_path: Path = DB_PATH,
) -> tuple[list[dict], list[dict]]:
    existentes = obtener_fechas_boletas(db_path)
    vistas_en_lote: set[str] = set()
    nuevas: list[dict] = []
    for b in boletas:
        num = str(b.get("numero_boleta") or "").strip()
        rev = str(b.get("revision") or "").strip()
        if num and num != empty_value and "ERROR" not in rev:
            if num in existentes:
                aviso = f"DUPLICADA (extraída el {existentes[num]})"
                b["revision"] = aviso if rev in ("", empty_value) else f"{rev} | {aviso}"
                continue
            if num in vistas_en_lote:
                aviso = "DUPLICADA (repetida en este lote)"
                b["revision"] = aviso if rev in ("", empty_value) else f"{rev} | {aviso}"
                continue
            vistas_en_lote.add(num)
        nuevas.append(b)
    return boletas, nuevas


def guardar_lote(
    boletas: list[dict],
    materiales: list[dict],
    excel_bytes: bytes,
    archivos: list,
    errores: int,
    empty_value: str = "-",
    db_path: Path = DB_PATH,
) -> int:
    fecha = datetime.now().strftime("%d/%m/%Y %H:%M")
    nombres = ", ".join(a.name for a in archivos)
    with _conectar(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO lotes (fecha, archivos, n_boletas, n_materiales, errores, boletas_json, materiales_json, excel_bytes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                fecha,
                nombres,
                len(boletas),
                len(materiales),
                errores,
                json.dumps(boletas, ensure_ascii=False),
                json.dumps(materiales, ensure_ascii=False),
                excel_bytes,
            ),
        )
        lote_id = int(cur.lastrowid)
        for a in archivos:
            conn.execute(
                "INSERT OR IGNORE INTO archivos_idx (sha256, nombre, lote_id, fecha) VALUES (?, ?, ?, ?)",
                (hash_archivo(a.getvalue()), a.name, lote_id, fecha),
            )
        for b in boletas:
            num = str(b.get("numero_boleta") or "").strip()
            rev = str(b.get("revision") or "").strip()
            if not num or num == empty_value or "ERROR" in rev or "DUPLICADA" in rev:
                continue
            conn.execute(
                """
                INSERT OR IGNORE INTO boletas_idx
                (numero_boleta, lote_id, fecha, suministro, numero_orden, fecha_boleta, direccion, distrito, estado, firma_cliente, fila_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    num,
                    lote_id,
                    fecha,
                    b.get("suministro", empty_value),
                    b.get("numero_orden", empty_value),
                    b.get("fecha", empty_value),
                    b.get("direccion", empty_value),
                    b.get("distrito", empty_value),
                    b.get("estado", empty_value),
                    b.get("firma_cliente", empty_value),
                    json.dumps(b, ensure_ascii=False),
                ),
            )
        conn.commit()
    return lote_id


def listar_lotes(db_path: Path = DB_PATH) -> list[dict]:
    with _conectar(db_path) as conn:
        rows = conn.execute(
            "SELECT id, fecha, archivos, n_boletas, n_materiales, errores FROM lotes ORDER BY id DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def cargar_lote(lote_id: int, db_path: Path = DB_PATH) -> tuple[bytes, list[dict], list[dict]] | None:
    with _conectar(db_path) as conn:
        row = conn.execute(
            "SELECT excel_bytes, boletas_json, materiales_json FROM lotes WHERE id = ?",
            (lote_id,),
        ).fetchone()
    if not row:
        return None
    return (
        bytes(row["excel_bytes"]),
        json.loads(row["boletas_json"]),
        json.loads(row["materiales_json"]),
    )


def listar_boletas_historial(filtro: str = "", db_path: Path = DB_PATH) -> list[dict]:
    termino = f"%{filtro.strip().upper()}%"
    with _conectar(db_path) as conn:
        if filtro.strip():
            rows = conn.execute(
                """
                SELECT fila_json, fecha AS fecha_extraccion FROM boletas_idx
                WHERE UPPER(numero_boleta) LIKE ? OR UPPER(suministro) LIKE ? OR UPPER(numero_orden) LIKE ? OR UPPER(direccion) LIKE ?
                ORDER BY rowid DESC
                """,
                (termino, termino, termino, termino),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT fila_json, fecha AS fecha_extraccion FROM boletas_idx ORDER BY rowid DESC"
            ).fetchall()
    resultado = []
    for r in rows:
        fila = json.loads(r["fila_json"])
        fila["fecha_extraccion"] = r["fecha_extraccion"]
        resultado.append(fila)
    return resultado


def listar_materiales_historial(db_path: Path = DB_PATH) -> list[dict]:
    with _conectar(db_path) as conn:
        rows = conn.execute("SELECT materiales_json FROM lotes ORDER BY id ASC").fetchall()
    materiales = []
    for r in rows:
        materiales.extend(json.loads(r["materiales_json"]))
    return materiales


def eliminar_lote(lote_id: int, db_path: Path = DB_PATH):
    with _conectar(db_path) as conn:
        conn.execute("DELETE FROM lotes WHERE id = ?", (lote_id,))
        conn.commit()
