DEFAULT_MODEL = "gemini-3.5-flash-lite"

EMPTY_VALUE = "-"

SUFIJO_BOLETA = "-26 AF"

SUPPORTED_EXTENSIONS = (".pdf", ".jpg", ".jpeg", ".png", ".webp")

COLS_BOLETA = (
    ("N° Boleta", "numero_boleta", 16),
    ("Suministro", "suministro", 13),
    ("N° de Orden", "numero_orden", 14),
    ("Cliente", "cliente", 20),
    ("Fecha", "fecha", 12),
    ("Hora", "hora", 10),
    ("Dirección", "direccion", 28),
    ("Distrito", "distrito", 16),
    ("N° de Serie", "numero_serie", 14),
    ("N° de Medidor", "numero_medidor", 14),
    ("Marca", "marca", 13),
    ("Estado", "estado", 12),
    ("Descripción", "descripcion", 42),
    ("Firma Cliente", "firma_cliente", 14),
    ("Revisión", "revision", 32),
)

COLS_MATERIAL = (
    ("Sección", "seccion", 32),
    ("N° Boleta / Ref.", "referencia", 16),
    ("Código", "codigo", 13),
    ("Material / Descripción", "material", 40),
    ("Unidad", "unidad", 10),
    ("Cantidad", "cantidad", 12),
    ("Observaciones", "observacion", 46),
)

TEXT_FIELDS = {
    "numero_boleta",
    "suministro",
    "numero_orden",
    "fecha",
    "hora",
    "numero_serie",
    "numero_medidor",
    "estado",
    "referencia",
    "codigo",
}
