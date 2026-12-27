import time
import re 
import pytesseract
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageOps

from core.prompts import PROMPT_BOLETA, PROMPT_MATERIAL
from core.validators import limpiar_json, normalizar_boleta, normalizar_material

MIME_MAP = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}

TRANSIENT_CODES = ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")
MAX_WORKERS = 1
MAX_IMAGE_SIDE = 1600
JPEG_QUALITY = 85

_MIN_INTERVALO = 4.2
_ultima_llamada = None
_RE_RETRY = re.compile(r"retry in ([\d.]+)s|['\"]retryDelay['\"]\s*:\s*['\"]([\d.]+)s['\"]", re.IGNORECASE)

def _corregir_angulo(img: Image.Image) -> tuple[Image.Image, bool]:
    rotada = img.getexif().get(274, 1) != 1
    if rotada:
        img = ImageOps.exif_transpose(img)
    try:
        muestra = img.convert("L")
        muestra.thumbnail((800, 800))
        osd = pytesseract.image_to_osd(
            muestra,
            output_type=pytesseract.Output.DICT,
        )
        angulo = int(osd.get("rotate", 0))
        conf = float(osd.get("orientation_conf", 0))
        if conf >= 1.5:
            if angulo in (90, 180, 270):
                return img.rotate(-angulo, expand=True), True
            return img, rotada
    except Exception:
        pass
    if img.width > img.height:
        return img.rotate(90, expand=True), True
    return img, rotada

def _espera_429(mensaje: str, intento: int) -> float:
    m = _RE_RETRY.search(mensaje)
    if m:
        return float(m.group(1) or m.group(2)) + 2.0
    return 20.0 * (intento + 1)


def _generar_con_pausa(client, model, contents, config=None, intentos=3):
    global _ultima_llamada
    for i in range(intentos):
        if _ultima_llamada is not None:
            faltan = _MIN_INTERVALO - (time.monotonic() - _ultima_llamada)
            if faltan > 0:
                time.sleep(faltan)
        _ultima_llamada = time.monotonic()
        try:
            return client.models.generate_content(
                model=model,
                contents=contents,
                config=config,
            )
        except Exception as e:
            texto = str(e)
            es_429 = getattr(e, "code", None) == 429 or "RESOURCE_EXHAUSTED" in texto
            es_diario = "PerDay" in texto or "per day" in texto.lower()
            if es_429 and not es_diario and i < intentos - 1:
                time.sleep(_espera_429(texto, i))
                continue
            raise

        
def contar_paginas(ruta: Path) -> int:
    if ruta.suffix.lower() != ".pdf":
        return 1
    import pypdfium2 as pdfium

    pdf = pdfium.PdfDocument(str(ruta))
    try:
        return len(pdf)
    finally:
        pdf.close()


def _optimizar_imagen_pil(img, corregir_angulo: bool = True) -> tuple[bytes, str]:
    if corregir_angulo:
        img, _ = _corregir_angulo(img)

    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGB")
    elif img.mode != "RGB":
        img = img.convert("RGB")

    w, h = img.size
    if max(w, h) > MAX_IMAGE_SIDE:
        escala = MAX_IMAGE_SIDE / float(max(w, h))
        img = img.resize((int(w * escala), int(h * escala)), Image.Resampling.LANCZOS)

    buf = BytesIO()
    img.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return buf.getvalue(), "image/jpeg"


def _optimizar_bytes(img_bytes: bytes, mime: str) -> tuple[bytes, str]:
    with Image.open(BytesIO(img_bytes)) as img:
        img, rotada = _corregir_angulo(img)
        if not rotada and len(img_bytes) < 350_000 and mime == "image/jpeg":
            return img_bytes, mime
        return _optimizar_imagen_pil(img, corregir_angulo=False)


def iterar_paginas(ruta: Path) -> Iterator[tuple[bytes, str]]:
    ext = ruta.suffix.lower()
    if ext == ".pdf":
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(str(ruta))
        try:
            for i in range(len(pdf)):
                bitmap = pdf[i].render(scale=1.6)
                yield _optimizar_imagen_pil(bitmap.to_pil())
        finally:
            pdf.close()
        return

    if ext not in MIME_MAP:
        raise ValueError(f"Formato no soportado: {ruta.name}")
    yield _optimizar_bytes(ruta.read_bytes(), MIME_MAP[ext])


def consultar_gemini(client, model: str, img_bytes: bytes, mime: str, prompt: str, reintentos: int = 2) -> dict:
    from google.genai import types

    for intento in range(reintentos + 1):
        try:
            resp = _generar_con_pausa(client,
                model=model,
                contents=[
                    prompt,
                    types.Part.from_bytes(data=img_bytes, mime_type=mime),
                ],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0,
                ),
            )
            return limpiar_json(resp.text)
        except Exception as exc:
            msg = str(exc)
            if not any(code in msg for code in TRANSIENT_CODES) or intento == reintentos:
                raise
            time.sleep(2 ** (intento + 1))


def _guardar_temporales(archivos: list, tmp_dir: Path, prefijo: str) -> list[Path]:
    rutas = []
    for idx, archivo in enumerate(archivos):
        nombre = Path(archivo.name).name
        ruta = tmp_dir / f"{prefijo}_{idx}_{nombre}"
        ruta.write_bytes(archivo.getvalue())
        rutas.append(ruta)
    return rutas


def _procesar_boleta_tarea(client, model: str, img_bytes: bytes, mime: str) -> dict:
    try:
        raw = consultar_gemini(client, model, img_bytes, mime, PROMPT_BOLETA)
        return normalizar_boleta(raw)
    except Exception as exc:
        return normalizar_boleta({"revision": f"ERROR al procesar: {exc}"})


def _procesar_material_tarea(client, model: str, img_bytes: bytes, mime: str) -> list[dict]:
    try:
        raw = consultar_gemini(client, model, img_bytes, mime, PROMPT_MATERIAL)
        ref = str(raw.get("referencia") or "").strip()
        items = raw.get("items") or []
        if not items:
            return [normalizar_material({"observacion": "Sin cantidades anotadas"}, ref)]
        return [normalizar_material(item, ref) for item in items]
    except Exception as exc:
        return [normalizar_material({"observacion": f"ERROR al procesar: {exc}"}, "")]


def procesar_archivos(
    client,
    model: str,
    boletas_files: list,
    materiales_files: list,
    tmp_dir: Path,
    on_progress: Callable[[float, str], None] | None = None,
) -> tuple[list[dict], list[dict]]:
    rutas_b = _guardar_temporales(boletas_files, tmp_dir, "b")
    rutas_m = _guardar_temporales(materiales_files, tmp_dir, "m")

    tareas = []
    for ruta in rutas_b:
        for img_bytes, mime in iterar_paginas(ruta):
            tareas.append(("boleta", img_bytes, mime))
    for ruta in rutas_m:
        for img_bytes, mime in iterar_paginas(ruta):
            tareas.append(("material", img_bytes, mime))

    total_paginas = max(len(tareas), 1)
    resultados_ordenados: list[tuple[str, object] | None] = [None] * len(tareas)
    hechas = 0

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futuros = {}
        for idx, (tipo, img_bytes, mime) in enumerate(tareas):
            if tipo == "boleta":
                fut = executor.submit(_procesar_boleta_tarea, client, model, img_bytes, mime)
            else:
                fut = executor.submit(_procesar_material_tarea, client, model, img_bytes, mime)
            futuros[fut] = (idx, tipo)

        for fut in as_completed(futuros):
            idx, tipo = futuros[fut]
            resultados_ordenados[idx] = (tipo, fut.result())
            hechas += 1
            if on_progress:
                etiqueta = "boleta" if tipo == "boleta" else "material"
                on_progress(hechas / total_paginas, f"Procesando {etiqueta} {hechas} de {total_paginas}...")

    boletas = []
    materiales = []
    for item in resultados_ordenados:
        if item is None:
            continue
        tipo, data = item
        if tipo == "boleta":
            boletas.append(data)
        else:
            materiales.extend(data)

    return boletas, materiales
