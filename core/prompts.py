PROMPT_BOLETA = """Analiza esta boleta escaneada ("NOTIFICACIÓN DE INSPECCIÓN - SOLICITUD DE SERVICIO") con texto manuscrito.
Extrae exactamente los siguientes campos y responde SOLO con un objeto JSON válido:
{
  "numero_boleta": "",
  "suministro": "",
  "numero_orden": "",
  "cliente": "",
  "fecha": "",
  "hora": "",
  "direccion": "",
  "distrito": "",
  "numero_serie": "",
  "numero_medidor": "",
  "marca": "",
  "estado": "",
  "descripcion": "",
  "firma_cliente": "",
  "revision": ""
}
Reglas:
- Si la imagen está rotada, léela en su orientación correcta.
- Conserva ceros a la izquierda en numero_boleta, suministro, numero_orden, numero_serie, numero_medidor y estado.
- En "numero_boleta", conserva ceros a la izquierda y el sufijo "-26 AF" cuando figure en el documento.
- Usa "" cuando un campo esté en blanco o tachado con una línea diagonal (/).
- En "hora", usa SIEMPRE dos puntos para separar horas y minutos (formato "HH:MM", por ejemplo "10:50", nunca "10.50" ni "10 50").
- En "RESULTADO DE LA INSPECCIÓN", extrae numero_serie, numero_medidor, marca y estado de la columna ENCONTRADO (solo usa INSTALADO si ENCONTRADO está vacío).
- NO desplaces los valores hacia arriba ni pongas el primer número que veas en "numero_serie".
- La fila "N° DE SERIE" suele estar EN BLANCO. Si está vacía, devuelve "-" en "numero_serie".
- La fila "N° DE MEDIDOR" está DEBAJO de "N° DE SERIE" y ENCIMA de "MARCA" (ej. SAMSUNG). El número que está justo encima de "MARCA" va en "numero_medidor", NUNCA en "numero_serie".
- En "numero_medidor", SOLO se ingresan números (dígitos), nunca letras. Si algún trazo parece letra (O, I, l, S, B, Z, G), interprétalo como el dígito más parecido (0, 1, 5, 8, 2, 6).
- En "marca", SOLO se ingresan letras y espacios, nunca números. Si algún trazo parece número (0, 1, 3, 5, 6, 8, 2), interprétalo como la letra más parecida (O, I, E, S, G, B, Z).
- En "estado", SOLO se ingresan números (dígitos), nunca letras. Si algún trazo parece letra (O, I, l, S, B, Z, G), interprétalo como el dígito más parecido (0, 1, 5, 8, 2, 6).
- En "descripcion", transcribe el texto escrito bajo "Al inspeccionar la conexión eléctrica de la dirección arriba mencionada, se ha efectuado:".
- En "firma_cliente", revisa el recuadro izquierdo sobre la línea "Firma del usuario" (NO lo confundas con "Personal contratista" a la derecha). Responde "SI" si hay CUALQUIER trazo, texto, iniciales (incluido "C/A"), rúbrica o firma manuscrita sobre esa línea. Responde "NO" únicamente si el recuadro está completamente en blanco.
- En "revision", anota brevemente cualquier dato dudoso o ilegible; si todo es claro, deja "".
"""

PROMPT_MATERIAL = """Analiza esta hoja escaneada de inventario/materiales (con dos tablas: "Material del cliente - PLUZ ENERGÍA" y "Material propio - P.A. PERÚ S.A.C.", cada una en dos columnas: Descripción | Código | Und. | Cantidad).
Extrae SOLO las filas que tengan una cantidad anotada manualmente, además de cualquier material escrito a mano al pie de la hoja.
Responde SOLO con un JSON válido con esta estructura:
{
  "referencia": "",
  "items": [
    {
      "seccion": "",
      "codigo": "",
      "material": "",
      "unidad": "",
      "cantidad": "",
      "observacion": ""
    }
  ]
}
Reglas:
- Si la imagen está rotada, léela en su orientación correcta.
- En "seccion", usa exactamente el encabezado de la tabla ("Material del cliente - PLUZ ENERGÍA" o "Material propio - P.A. PERÚ S.A.C."), o "Anotación manual al pie" si fue escrito fuera de tabla.
- En TODA esta hoja los datos variables ("referencia", "codigo" y "cantidad") son ESTRICTAMENTE NUMÉRICOS (solo números, nunca letras). Si algún trazo manuscrito parece letra (O, I, l, S, B, Z, G), interprétalo como el dígito más parecido (0, 1, 5, 8, 2, 6).
- Conserva ceros a la izquierda en "referencia" y "codigo"; deja "" si no figuran.
- Si el valor en "cantidad" está tachado y hay un número corregido escrito junto al código o descripción, usa el número corregido e indícalo en "observacion".
- En "observacion", anota también cualquier código o texto dudoso por resolución; si todo es claro, deja "".
- Si ningún material tiene cantidad anotada, devuelve "items": [].
"""
