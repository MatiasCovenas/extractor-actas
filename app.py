import os
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote     

import streamlit as st

from core.config import COLS_BOLETA, COLS_MATERIAL, DEFAULT_MODEL, EMPTY_VALUE, SUPPORTED_EXTENSIONS
from core.exporter import exportar_excel_bytes
from core.extractor import procesar_archivos
from core.history import (
    buscar_archivos_duplicados,
    cargar_lote,
    eliminar_lote,
    guardar_lote,
    listar_boletas_historial,
    listar_lotes,
    listar_materiales_historial,
    marcar_boletas_duplicadas,
)

MODO_BOLETAS = "Solo boletas"
MODO_MATERIALES = "Solo material del cliente"
MODO_AMBOS = "Ambos"

CAPTIONS_MODO = [
    "Inspecciones, medidores y firmas",
    "Inventario, códigos y cantidades",
    "Reporte completo en 2 hojas",
]

BOTON_TEXTO = {
    MODO_BOLETAS: "Procesar boletas",
    MODO_MATERIALES: "Procesar materiales",
    MODO_AMBOS: "Procesar documentos",
}


def _svg_uri(svg: str) -> str:
    return f'url("data:image/svg+xml,{quote(svg, safe="")}")'


_ICONS = {
    "logo": _svg_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="#FFFFFF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
        '<path d="M14 2v6h6"/><path d="M8 13h8"/><path d="M8 17h5"/></svg>'
    ),
    "doc": _svg_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="#60A5FA" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
        '<path d="M14 2v6h6"/><path d="M9 13h6"/><path d="M9 17h4"/></svg>'
    ),
    "box": _svg_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="#2DD4BF" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M21 8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16Z"/>'
        '<path d="m3.3 7 8.7 5 8.7-5"/><path d="M12 22V12"/></svg>'
    ),
    "check": _svg_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="#34D399" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">'
        '<circle cx="12" cy="12" r="9"/><path d="m9 12 2 2 4-4"/></svg>'
    ),
    "check-sm": _svg_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="#34D399" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="m5 12 5 5L20 7"/></svg>'
    ),
    "warn": _svg_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="#FBBF24" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="m10.3 3.9-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.7-3.1l-8-14a2 2 0 0 0-3.4 0Z"/>'
        '<path d="M12 9v4"/><path d="M12 17h.01"/></svg>'
    ),
    "refresh": _svg_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="#60A5FA" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M3 12a9 9 0 0 1 15-6.7L21 8"/><path d="M21 3v5h-5"/>'
        '<path d="M21 12a9 9 0 0 1-15 6.7L3 16"/><path d="M8 16H3v5"/></svg>'
    ),
    "sheet": _svg_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="#38BDF8" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/><path d="M9 9v12"/></svg>'
    ),
    "layers": _svg_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="#94A3B8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="m12 2 10 5-10 5L2 7l10-5Z"/><path d="m2 12 10 5 10-5"/><path d="m2 17 10 5 10-5"/></svg>'
    ),
    "minus-box": _svg_uri(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        'stroke="#94A3B8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<rect x="3" y="3" width="18" height="18" rx="3"/><path d="M8 12h8"/></svg>'
    ),
}

ESTILOS_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&family=JetBrains+Mono:wght@500;600&display=swap');

:root {{
    --bg-base: #070B14;
    --surface: rgba(15, 23, 42, 0.72);
    --surface-strong: rgba(15, 23, 42, 0.9);
    --inset: rgba(6, 10, 19, 0.62);
    --border: rgba(148, 163, 184, 0.14);
    --border-bright: rgba(148, 163, 184, 0.24);
    --text-primary: #F8FAFC;
    --text-body: #CBD5E1;
    --text-muted: #94A3B8;
    --text-dim: #64748B;
    --blue: #3B82F6;
    --blue-deep: #2563EB;
    --cyan: #38BDF8;
    --teal: #14B8A6;
    --emerald: #10B981;
    --amber: #F59E0B;
}}

#MainMenu, footer, header[data-testid="stHeader"],
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],
[data-testid="stHeaderActionElements"], .stAppDeployButton {{
    display: none !important;
}}

html, body, .stApp, [data-testid="stAppViewContainer"] {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    color: var(--text-body);
    background-color: var(--bg-base) !important;
    background-image:
        radial-gradient(64% 48% at 10% -6%, rgba(37, 99, 235, 0.19), transparent 62%),
        radial-gradient(50% 42% at 92% 4%, rgba(20, 184, 166, 0.11), transparent 60%),
        radial-gradient(rgba(148, 163, 184, 0.085) 1px, transparent 1px) !important;
    background-size: 100% 100%, 100% 100%, 26px 26px !important;
    background-attachment: fixed !important;
}}

.block-container {{
    padding-top: 1.35rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1080px !important;
}}

@keyframes fadeUp {{
    from {{ opacity: 0; transform: translateY(6px); }}
    to {{ opacity: 1; transform: translateY(0); }}
}}

@keyframes softPulse {{
    0%, 100% {{ box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.45); }}
    50% {{ box-shadow: 0 0 0 6px rgba(16, 185, 129, 0); }}
}}

.accent-hook {{ display: block; height: 0; margin: 0; padding: 0; }}

/* Iconos vectoriales vía data-URI: inmunes a sanitización HTML */
.ico {{
    display: inline-block;
    width: 18px;
    height: 18px;
    background-repeat: no-repeat;
    background-position: center;
    background-size: contain;
    flex-shrink: 0;
}}
.ico-xs {{ width: 13px; height: 13px; }}
.ico-sm {{ width: 15px; height: 15px; }}
.ico-logo {{ width: 19px; height: 19px; background-image: {_ICONS["logo"]}; }}
.ico-doc {{ background-image: {_ICONS["doc"]}; }}
.ico-box {{ background-image: {_ICONS["box"]}; }}
.ico-check {{ background-image: {_ICONS["check"]}; }}
.ico-check-sm {{ background-image: {_ICONS["check-sm"]}; }}
.ico-warn {{ background-image: {_ICONS["warn"]}; }}
.ico-refresh {{ background-image: {_ICONS["refresh"]}; }}
.ico-sheet {{ background-image: {_ICONS["sheet"]}; }}
.ico-layers {{ background-image: {_ICONS["layers"]}; }}
.ico-minus-box {{ background-image: {_ICONS["minus-box"]}; }}

/* Cabecera superior compacta */
.topbar {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 1rem;
    flex-wrap: wrap;
    padding: 0.65rem 0.9rem;
    margin-bottom: 1.5rem;
    background: rgba(15, 23, 42, 0.56);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid var(--border);
    border-radius: 14px;
    box-shadow: 0 8px 24px rgba(2, 6, 23, 0.25), inset 0 1px 0 rgba(255, 255, 255, 0.05);
    animation: fadeUp 0.28s ease;
}}
.brand-wrap {{
    display: flex;
    align-items: center;
    gap: 0.7rem;
}}
.brand-mark {{
    width: 34px;
    height: 34px;
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    background: linear-gradient(135deg, #2563EB 0%, #0EA5E9 100%);
    box-shadow: 0 4px 14px rgba(37, 99, 235, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.28);
}}
.brand-text {{
    display: flex;
    align-items: center;
    gap: 0.55rem;
    flex-wrap: wrap;
}}
.brand-name {{
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-size: 0.96rem;
    font-weight: 700;
    color: var(--text-primary);
    letter-spacing: -0.015em;
}}
.brand-badge {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.64rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    color: #7DD3FC;
    background: rgba(14, 165, 233, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.26);
    padding: 0.14rem 0.48rem;
    border-radius: 999px;
}}

.stepper {{
    display: flex;
    align-items: center;
    gap: 0.45rem;
}}
.step-item {{
    display: inline-flex;
    align-items: center;
    gap: 0.4rem;
    padding: 0.26rem 0.7rem 0.26rem 0.34rem;
    border-radius: 999px;
    font-size: 0.76rem;
    font-weight: 500;
    color: var(--text-dim);
    background: rgba(148, 163, 184, 0.05);
    border: 1px solid rgba(148, 163, 184, 0.12);
}}
.step-num {{
    width: 20px;
    height: 20px;
    border-radius: 999px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.68rem;
    font-weight: 600;
    background: rgba(148, 163, 184, 0.14);
    color: var(--text-muted);
}}
.step-item.active {{
    color: #DBEAFE;
    font-weight: 600;
    background: rgba(37, 99, 235, 0.16);
    border-color: rgba(59, 130, 246, 0.42);
    box-shadow: 0 0 18px rgba(37, 99, 235, 0.16);
}}
.step-item.active .step-num {{
    background: linear-gradient(135deg, #3B82F6, #2563EB);
    color: #FFFFFF;
}}
.step-item.done {{
    color: #A7F3D0;
    background: rgba(16, 185, 129, 0.1);
    border-color: rgba(16, 185, 129, 0.28);
}}
.step-item.done .step-num {{
    background: rgba(16, 185, 129, 0.22);
}}
.step-line {{
    width: 20px;
    height: 1.5px;
    background: linear-gradient(90deg, rgba(59, 130, 246, 0.35), rgba(148, 163, 184, 0.18));
    border-radius: 2px;
}}

/* Jerarquía de encabezados */
.hero-block {{
    margin-bottom: 1.2rem;
    animation: fadeUp 0.32s ease;
}}
.eyebrow-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.42rem;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.67rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: #93C5FD;
    background: rgba(59, 130, 246, 0.1);
    border: 1px solid rgba(59, 130, 246, 0.26);
    padding: 0.2rem 0.62rem;
    border-radius: 999px;
    margin-bottom: 0.62rem;
}}
.eyebrow-dot {{
    width: 6px;
    height: 6px;
    border-radius: 999px;
    background: #60A5FA;
}}
.page-heading {{
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-size: 1.72rem;
    font-weight: 700;
    line-height: 1.18;
    letter-spacing: -0.025em;
    color: var(--text-primary);
    margin: 0 0 0.38rem 0;
}}
.page-heading-sm {{
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-size: 1.48rem;
    font-weight: 700;
    line-height: 1.2;
    letter-spacing: -0.022em;
    color: var(--text-primary);
    margin: 0 0 0.3rem 0;
}}
.page-sub {{
    font-size: 0.91rem;
    color: var(--text-muted);
    margin: 0;
    line-height: 1.5;
}}
.eyebrow-plain {{
    display: flex;
    align-items: center;
    gap: 0.45rem;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.68rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-dim);
    margin: 0 0 0.55rem 0;
}}

/* Tarjetas glassmórficas para st.container(border=True) */
[data-testid="stVerticalBlockBorderWrapper"] {{
    background: var(--surface) !important;
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid var(--border) !important;
    border-radius: 15px !important;
    padding: 0.35rem 0.45rem !important;
    box-shadow: 0 12px 32px rgba(2, 6, 23, 0.36), inset 0 1px 0 rgba(255, 255, 255, 0.055);
    position: relative;
    overflow: hidden;
    animation: fadeUp 0.34s ease;
}}
[data-testid="stVerticalBlockBorderWrapper"]:has(.accent-blue) {{
    border-top: 2px solid rgba(59, 130, 246, 0.72) !important;
    background-image: radial-gradient(75% 45% at 0% 0%, rgba(59, 130, 246, 0.09), transparent 65%) !important;
}}
[data-testid="stVerticalBlockBorderWrapper"]:has(.accent-teal) {{
    border-top: 2px solid rgba(20, 184, 166, 0.72) !important;
    background-image: radial-gradient(75% 45% at 0% 0%, rgba(20, 184, 166, 0.09), transparent 65%) !important;
}}
[data-testid="stVerticalBlockBorderWrapper"]:has(.accent-emerald) {{
    border-top: 2px solid rgba(16, 185, 129, 0.78) !important;
    background-image: radial-gradient(60% 70% at 8% 0%, rgba(16, 185, 129, 0.11), transparent 65%) !important;
}}
[data-testid="stVerticalBlockBorderWrapper"]:has(.accent-amber) {{
    border-top: 2px solid rgba(245, 158, 11, 0.78) !important;
    background-image: radial-gradient(60% 70% at 8% 0%, rgba(245, 158, 11, 0.11), transparent 65%) !important;
}}
[data-testid="stVerticalBlockBorderWrapper"]:has(.accent-action) {{
    background: rgba(15, 23, 42, 0.84) !important;
    border-color: var(--border-bright) !important;
    padding: 0.1rem 0.45rem !important;
}}
[data-testid="stVerticalBlockBorderWrapper"]:has(.accent-side) {{
    background: rgba(15, 23, 42, 0.58) !important;
    border-top: 2px solid rgba(56, 189, 248, 0.45) !important;
}}

/* Selector de modo tipo tarjetas interactivas */
[data-testid="stRadio"] > label {{
    margin-bottom: 0.35rem !important;
}}
[data-testid="stRadio"] > label p {{
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.68rem !important;
    font-weight: 600 !important;
    letter-spacing: 0.08em !important;
    text-transform: uppercase !important;
    color: var(--text-dim) !important;
}}
[data-testid="stRadio"] div[role="radiogroup"] {{
    display: flex !important;
    flex-wrap: wrap !important;
    gap: 0.75rem !important;
    width: 100% !important;
}}
[data-testid="stRadio"] div[role="radiogroup"] > label {{
    flex: 1 1 200px !important;
    display: flex !important;
    align-items: flex-start !important;
    gap: 0.65rem !important;
    margin: 0 !important;
    padding: 0.85rem 1rem !important;
    background: rgba(15, 23, 42, 0.62) !important;
    backdrop-filter: blur(10px);
    border: 1px solid var(--border) !important;
    border-radius: 12px !important;
    box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
    transition: border-color 0.18s ease, background 0.18s ease, transform 0.18s ease, box-shadow 0.18s ease !important;
    cursor: pointer !important;
}}
[data-testid="stRadio"] div[role="radiogroup"] > label:hover {{
    border-color: rgba(96, 165, 250, 0.42) !important;
    background: rgba(30, 41, 59, 0.72) !important;
    transform: translateY(-1px);
}}
[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) {{
    background: linear-gradient(145deg, rgba(37, 99, 235, 0.22), rgba(14, 165, 233, 0.08)) !important;
    border-color: rgba(59, 130, 246, 0.72) !important;
    box-shadow: 0 8px 22px rgba(37, 99, 235, 0.18), inset 0 1px 0 rgba(147, 197, 253, 0.2) !important;
}}
[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) > div:first-child {{
    border-color: #3B82F6 !important;
}}
[data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) > div:first-child div {{
    background-color: #3B82F6 !important;
    box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.24);
}}
[data-testid="stRadio"] div[role="radiogroup"] > label [data-testid="stMarkdownContainer"] p {{
    font-size: 0.92rem !important;
    font-weight: 600 !important;
    color: var(--text-primary) !important;
    line-height: 1.25 !important;
    margin: 0 !important;
}}
[data-testid="stRadio"] div[role="radiogroup"] > label > div:last-child > div:nth-child(2),
[data-testid="stRadio"] div[role="radiogroup"] > label [data-testid="stCaptionContainer"] p {{
    font-size: 0.76rem !important;
    color: var(--text-muted) !important;
    font-weight: 400 !important;
    line-height: 1.35 !important;
    margin-top: 0.18rem !important;
}}

/* Encabezado interno de tarjetas de carga */
.card-head {{
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 0.7rem;
    margin-bottom: 0.72rem;
}}
.card-head-left {{
    display: flex;
    align-items: center;
    gap: 0.7rem;
}}
.icon-badge {{
    width: 38px;
    height: 38px;
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
}}
.icon-badge-blue {{
    background: rgba(59, 130, 246, 0.14);
    border: 1px solid rgba(96, 165, 250, 0.28);
}}
.icon-badge-teal {{
    background: rgba(20, 184, 166, 0.14);
    border: 1px solid rgba(45, 212, 191, 0.28);
}}
.icon-badge-emerald {{
    background: rgba(16, 185, 129, 0.14);
    border: 1px solid rgba(52, 211, 153, 0.3);
}}
.icon-badge-amber {{
    background: rgba(245, 158, 11, 0.14);
    border: 1px solid rgba(251, 191, 36, 0.32);
}}
.icon-badge-sky {{
    background: rgba(56, 189, 248, 0.12);
    border: 1px solid rgba(56, 189, 248, 0.26);
}}
.card-title {{
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-size: 0.99rem;
    font-weight: 700;
    color: var(--text-primary);
    margin: 0 0 0.12rem 0;
    line-height: 1.25;
}}
.card-desc {{
    font-size: 0.8rem;
    color: var(--text-muted);
    margin: 0;
    line-height: 1.4;
}}
.sheet-tag {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.66rem;
    font-weight: 600;
    padding: 0.18rem 0.5rem;
    border-radius: 6px;
    white-space: nowrap;
    flex-shrink: 0;
}}
.sheet-tag-blue {{
    color: #93C5FD;
    background: rgba(59, 130, 246, 0.12);
    border: 1px solid rgba(59, 130, 246, 0.25);
}}
.sheet-tag-teal {{
    color: #5EEAD4;
    background: rgba(20, 184, 166, 0.12);
    border: 1px solid rgba(20, 184, 166, 0.25);
}}

/* Dropzone de archivos estilizado */
[data-testid="stFileUploader"] {{
    margin-top: 0.1rem;
}}
[data-testid="stFileUploaderDropzone"] {{
    background: var(--inset) !important;
    border: 1.5px dashed rgba(96, 165, 250, 0.34) !important;
    border-radius: 12px !important;
    padding: 1.25rem 1.05rem !important;
    transition: border-color 0.2s ease, background 0.2s ease !important;
}}
[data-testid="stFileUploaderDropzone"]:hover {{
    border-color: rgba(59, 130, 246, 0.72) !important;
    background: rgba(30, 58, 138, 0.14) !important;
}}
[data-testid="stFileUploaderDropzoneInstructions"] span,
[data-testid="stFileUploaderDropzoneInstructions"] small {{
    color: var(--text-muted) !important;
}}
[data-testid="stFileUploader"] button {{
    background: rgba(30, 41, 59, 0.9) !important;
    border: 1px solid rgba(148, 163, 184, 0.28) !important;
    color: var(--text-primary) !important;
    border-radius: 8px !important;
    font-size: 0.82rem !important;
    font-weight: 600 !important;
    transition: border-color 0.15s ease, background 0.15s ease !important;
}}
[data-testid="stFileUploader"] button:hover {{
    border-color: rgba(96, 165, 250, 0.6) !important;
    background: rgba(37, 99, 235, 0.22) !important;
}}
[data-testid="stFileUploaderFile"] {{
    background: rgba(15, 23, 42, 0.8) !important;
    border: 1px solid rgba(148, 163, 184, 0.15) !important;
    border-radius: 8px !important;
    padding: 0.35rem 0.6rem !important;
    margin-top: 0.35rem !important;
}}
[data-testid="stFileUploaderFileName"] {{
    color: var(--text-body) !important;
    font-size: 0.82rem !important;
}}

.card-meta-row {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.6rem;
    flex-wrap: wrap;
    margin-top: 0.6rem;
}}
.fmt-group {{
    display: flex;
    align-items: center;
    gap: 0.32rem;
    flex-wrap: wrap;
}}
.fmt-chip {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.64rem;
    font-weight: 600;
    color: var(--text-muted);
    background: rgba(148, 163, 184, 0.08);
    border: 1px solid rgba(148, 163, 184, 0.16);
    padding: 0.12rem 0.42rem;
    border-radius: 5px;
}}
.file-ready-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.32rem;
    font-size: 0.74rem;
    font-weight: 600;
    color: #6EE7B7;
    background: rgba(16, 185, 129, 0.12);
    border: 1px solid rgba(16, 185, 129, 0.3);
    padding: 0.15rem 0.56rem;
    border-radius: 999px;
}}

/* Panel lateral de columnas de salida */
.col-chips {{
    display: flex;
    flex-wrap: wrap;
    gap: 0.35rem;
    margin: 0.55rem 0 0.85rem 0;
}}
.col-chip {{
    font-size: 0.72rem;
    font-weight: 500;
    color: #CBD5E1;
    background: rgba(8, 13, 23, 0.62);
    border: 1px solid rgba(148, 163, 184, 0.16);
    padding: 0.2rem 0.5rem;
    border-radius: 6px;
}}
.guide-divider {{
    height: 1px;
    background: rgba(148, 163, 184, 0.14);
    margin: 0.65rem 0;
}}
.guide-row {{
    display: flex;
    align-items: center;
    gap: 0.55rem;
    font-size: 0.79rem;
    color: var(--text-muted);
    padding: 0.25rem 0;
    line-height: 1.4;
}}
.guide-row strong {{ color: var(--text-primary); font-weight: 600; }}
.guide-code {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.74rem;
    color: #E2E8F0;
    background: rgba(148, 163, 184, 0.16);
    padding: 0.04rem 0.34rem;
    border-radius: 4px;
}}

/* Barra inferior de acción */
.ready-status {{
    display: flex;
    align-items: center;
    gap: 0.6rem;
    padding: 0.48rem 0.2rem 0.35rem 0.2rem;
    font-size: 0.86rem;
    color: var(--text-muted);
}}
.ready-status strong {{ color: var(--text-primary); font-weight: 600; }}
.status-dot {{
    width: 8px;
    height: 8px;
    border-radius: 999px;
    flex-shrink: 0;
}}
.status-dot-idle {{
    background: var(--text-dim);
}}
.status-dot-ready {{
    background: var(--emerald);
    animation: softPulse 2s ease-in-out infinite;
}}
.status-dot-warn {{
    background: var(--amber);
}}
.status-sub {{
    display: block;
    font-size: 0.75rem;
    color: var(--text-dim);
    margin-top: 0.1rem;
}}

/* Insignia de estado en resultados */
.status-pill {{
    display: inline-flex;
    align-items: center;
    gap: 0.42rem;
    font-size: 0.73rem;
    font-weight: 600;
    padding: 0.22rem 0.68rem;
    border-radius: 999px;
    margin-bottom: 0.58rem;
}}
.status-pill.ok {{
    color: #6EE7B7;
    background: rgba(16, 185, 129, 0.13);
    border: 1px solid rgba(52, 211, 153, 0.34);
}}
.status-pill.warn {{
    color: #FCD34D;
    background: rgba(245, 158, 11, 0.14);
    border: 1px solid rgba(251, 191, 36, 0.36);
}}
.dl-meta {{
    text-align: center;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.68rem;
    color: var(--text-dim);
    margin-top: 0.38rem;
}}

/* Tarjetas KPI y barra de calidad */
.kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(128px, 1fr));
    gap: 0.75rem;
}}
.kpi-card {{
    background: rgba(15, 23, 42, 0.72);
    backdrop-filter: blur(12px);
    border: 1px solid var(--border);
    border-radius: 13px;
    padding: 0.9rem 1rem 0.85rem 1rem;
    box-shadow: 0 10px 24px rgba(2, 6, 23, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.05);
    position: relative;
    overflow: hidden;
}}
.kpi-card::before {{
    content: "";
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 2px;
}}
.kpi-blue::before {{ background: linear-gradient(90deg, #3B82F6, #38BDF8); }}
.kpi-teal::before {{ background: linear-gradient(90deg, #14B8A6, #2DD4BF); }}
.kpi-emerald::before {{ background: linear-gradient(90deg, #10B981, #34D399); }}
.kpi-amber::before {{ background: linear-gradient(90deg, #F59E0B, #FBBF24); }}
.kpi-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 0.45rem;
}}
.kpi-label {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.67rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-muted);
}}
.kpi-value {{
    font-family: 'Plus Jakarta Sans', 'Inter', sans-serif;
    font-size: 2rem;
    font-weight: 800;
    line-height: 1;
    color: var(--text-primary);
    font-variant-numeric: tabular-nums;
}}
.kpi-value.ok {{ color: #34D399; }}
.kpi-value.warn {{ color: #FBBF24; }}

.quality-strip {{
    margin-top: 0.72rem;
    padding: 0.72rem 0.95rem;
    background: rgba(15, 23, 42, 0.6);
    border: 1px solid var(--border);
    border-radius: 12px;
}}
.quality-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 0.76rem;
    color: var(--text-muted);
    margin-bottom: 0.42rem;
}}
.quality-pct {{
    font-family: 'JetBrains Mono', monospace;
    font-weight: 600;
    font-size: 0.78rem;
}}
.quality-pct.ok {{ color: #34D399; }}
.quality-pct.warn {{ color: #FBBF24; }}
.quality-track {{
    width: 100%;
    height: 6px;
    background: rgba(148, 163, 184, 0.14);
    border-radius: 999px;
    overflow: hidden;
}}
.quality-fill {{
    height: 100%;
    border-radius: 999px;
}}
.quality-fill.ok {{
    background: linear-gradient(90deg, #10B981, #2DD4BF);
}}
.quality-fill.warn {{
    background: linear-gradient(90deg, #F59E0B, #FBBF24);
}}

/* Botones principales y secundarios */
.stButton > button {{
    border-radius: 10px !important;
    font-size: 0.88rem !important;
    font-weight: 600 !important;
    padding: 0.56rem 1.05rem !important;
    min-height: 2.65rem !important;
    transition: transform 0.16s ease, box-shadow 0.16s ease, background 0.16s ease, border-color 0.16s ease !important;
}}
.stButton > button[kind="primary"],
.stButton > button[data-testid="stBaseButton-primary"] {{
    background: linear-gradient(135deg, #2563EB 0%, #1D4ED8 100%) !important;
    border: 1px solid rgba(96, 165, 250, 0.4) !important;
    color: #FFFFFF !important;
    box-shadow: 0 6px 18px rgba(37, 99, 235, 0.32), inset 0 1px 0 rgba(255, 255, 255, 0.18) !important;
}}
.stButton > button[kind="primary"]:hover,
.stButton > button[data-testid="stBaseButton-primary"]:hover {{
    background: linear-gradient(135deg, #3B82F6 0%, #2563EB 100%) !important;
    transform: translateY(-1px);
    box-shadow: 0 10px 24px rgba(37, 99, 235, 0.42), inset 0 1px 0 rgba(255, 255, 255, 0.24) !important;
}}
.stButton > button[kind="primary"]:disabled,
.stButton > button[data-testid="stBaseButton-primary"]:disabled {{
    background: rgba(30, 41, 59, 0.72) !important;
    border: 1px solid rgba(148, 163, 184, 0.16) !important;
    color: #64748B !important;
    box-shadow: none !important;
    transform: none !important;
}}
.stButton > button[kind="secondary"],
.stButton > button[data-testid="stBaseButton-secondary"] {{
    background: rgba(30, 41, 59, 0.65) !important;
    border: 1px solid rgba(148, 163, 184, 0.22) !important;
    color: #E2E8F0 !important;
}}
.stButton > button[kind="secondary"]:hover,
.stButton > button[data-testid="stBaseButton-secondary"]:hover {{
    background: rgba(51, 65, 85, 0.72) !important;
    border-color: rgba(148, 163, 184, 0.38) !important;
    color: #FFFFFF !important;
    transform: translateY(-1px);
}}

.stDownloadButton > button {{
    background: linear-gradient(135deg, #10B981 0%, #059669 100%) !important;
    border: 1px solid rgba(110, 231, 183, 0.35) !important;
    border-radius: 10px !important;
    color: #FFFFFF !important;
    font-size: 0.92rem !important;
    font-weight: 700 !important;
    padding: 0.66rem 1.2rem !important;
    min-height: 2.9rem !important;
    box-shadow: 0 8px 24px rgba(16, 185, 129, 0.3), inset 0 1px 0 rgba(255, 255, 255, 0.22) !important;
    transition: transform 0.16s ease, box-shadow 0.16s ease !important;
}}
.stDownloadButton > button:hover {{
    background: linear-gradient(135deg, #34D399 0%, #059669 100%) !important;
    transform: translateY(-1px);
    box-shadow: 0 12px 28px rgba(16, 185, 129, 0.4), inset 0 1px 0 rgba(255, 255, 255, 0.28) !important;
}}

/* Barra de progreso estilizada */
[data-testid="stProgress"] > div > div > div {{
    background: linear-gradient(90deg, #2563EB, #38BDF8) !important;
    border-radius: 999px !important;
}}
[data-testid="stProgress"] > div > div {{
    background: rgba(148, 163, 184, 0.16) !important;
    border-radius: 999px !important;
}}

/* Pestañas tipo píldora (sin acento rojo por defecto) */
[data-testid="stTabs"] [data-baseweb="tab-list"] {{
    gap: 0.35rem !important;
    background: rgba(6, 10, 19, 0.55);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 0.26rem;
    width: fit-content;
    margin-bottom: 0.7rem !important;
}}
[data-testid="stTabs"] button[role="tab"] {{
    border-radius: 7px !important;
    padding: 0.36rem 0.9rem !important;
    border: none !important;
    background: transparent !important;
}}
[data-testid="stTabs"] button[role="tab"],
[data-testid="stTabs"] button[role="tab"] p {{
    font-size: 0.84rem !important;
    font-weight: 500 !important;
    color: var(--text-muted) !important;
}}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {{
    background: rgba(37, 99, 235, 0.2) !important;
    border: 1px solid rgba(59, 130, 246, 0.4) !important;
}}
[data-testid="stTabs"] button[role="tab"][aria-selected="true"],
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] p {{
    color: #DBEAFE !important;
    font-weight: 600 !important;
}}
[data-testid="stTabs"] [data-baseweb="tab-highlight"],
[data-testid="stTabs"] [data-baseweb="tab-border"] {{
    display: none !important;
}}

/* Tabla de vista previa */
[data-testid="stDataFrame"] {{
    border: 1px solid var(--border-bright);
    border-radius: 12px;
    overflow: hidden;
    box-shadow: 0 8px 24px rgba(2, 6, 23, 0.3);
}}
.preview-meta {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.6rem;
    flex-wrap: wrap;
    margin-bottom: 0.5rem;
}}
.meta-chip {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.68rem;
    font-weight: 600;
    color: #93C5FD;
    background: rgba(59, 130, 246, 0.1);
    border: 1px solid rgba(59, 130, 246, 0.24);
    padding: 0.16rem 0.55rem;
    border-radius: 999px;
}}
.meta-hint {{
    font-size: 0.75rem;
    color: var(--text-dim);
}}

/* Alertas refinadas */
[data-testid="stAlert"] {{
    border-radius: 12px !important;
    border: 1px solid rgba(251, 191, 36, 0.3) !important;
    backdrop-filter: blur(8px);
}}

/* Pie discreto */
.app-footer {{
    margin-top: 2rem;
    padding-top: 0.9rem;
    border-top: 1px solid rgba(148, 163, 184, 0.1);
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 0.75rem;
    flex-wrap: wrap;
    font-size: 0.74rem;
    color: var(--text-dim);
}}

.dl-spacer {{ height: 0.85rem; }}

@media (max-width: 760px) {{
    .page-heading {{ font-size: 1.4rem; }}
    .page-heading-sm {{ font-size: 1.28rem; }}
    .kpi-value {{ font-size: 1.6rem; }}
    .dl-spacer {{ height: 0.2rem; }}
    .topbar {{ padding: 0.6rem 0.7rem; }}
    .card-head {{ flex-wrap: wrap; }}
    [data-testid="stRadio"] div[role="radiogroup"] > label {{ flex: 1 1 100% !important; }}
}}
</style>
"""


def _html(markup: str):
    # Quita sangría y líneas vacías para que Markdown nunca convierta el HTML en bloque de código.
    limpio = "".join(line.strip() for line in markup.splitlines() if line.strip())
    st.markdown(limpio, unsafe_allow_html=True)


def obtener_config(clave: str, default: str = "") -> str:
    valor = os.getenv(clave)
    if valor:
        return valor
    try:
        return str(st.secrets.get(clave, default) or default)
    except Exception:
        return default


LIMA_TZ = timezone(timedelta(hours=-5))

def generar_nombre_excel(boletas: list[dict], materiales: list[dict], prefijo: str = "") -> str:
    if boletas and materiales:
        tipo = "boletas_y_materiales"
    elif boletas:
        tipo = "boletas"
    elif materiales:
        tipo = "materiales"
    else:
        tipo = "reporte"
    sello = datetime.now(LIMA_TZ).strftime("%Y-%m-%d_%H-%M")
    return f"{prefijo}_{tipo}_{sello}.xlsx" if prefijo else f"{tipo}_{sello}.xlsx"


def formatear_vista(rows: list[dict], cols: tuple) -> list[dict]:
    return [{titulo: row.get(key, EMPTY_VALUE) for titulo, key, _ in cols} for row in rows]


def reiniciar_extraccion():
    st.session_state.pop("resultado", None)
    st.session_state["finalizado"] = False
    # Incrementar la clave obliga a Streamlit a limpiar los archivos cargados.
    st.session_state["lote"] = st.session_state.get("lote", 0) + 1


def finalizar_extraccion():
    st.session_state["finalizado"] = True


def render_topbar(paso_activo: int):
    if paso_activo == 1:
        step1 = '<span class="step-item active"><span class="step-num">1</span>Cargar</span>'
        step2 = '<span class="step-item"><span class="step-num">2</span>Resultados</span>'
    else:
        step1 = '<span class="step-item done"><span class="step-num"><span class="ico ico-xs ico-check-sm"></span></span>Cargar</span>'
        step2 = '<span class="step-item active"><span class="step-num">2</span>Resultados</span>'
    _html(
        f"""
        <div class="topbar">
            <div class="brand-wrap">
                <div class="brand-mark"><span class="ico ico-logo"></span></div>
                <div class="brand-text">
                    <span class="brand-name">Actas &amp; Materiales</span>
                    <span class="brand-badge">EXCEL</span>
                </div>
            </div>
            <div class="stepper">
                {step1}
                <span class="step-line"></span>
                {step2}
            </div>
        </div>
        """
    )


def mostrar_cargador(
    titulo: str,
    descripcion: str,
    hoja: str,
    tema: str,
    key: str,
    tipos: list[str],
) -> list:
    icon_cls = "ico-doc" if tema == "blue" else "ico-box"
    with st.container(border=True):
        _html(
            f"""
            <span class="accent-hook accent-{tema}"></span>
            <div class="card-head">
                <div class="card-head-left">
                    <div class="icon-badge icon-badge-{tema}"><span class="ico {icon_cls}"></span></div>
                    <div>
                        <p class="card-title">{titulo}</p>
                        <p class="card-desc">{descripcion}</p>
                    </div>
                </div>
                <span class="sheet-tag sheet-tag-{tema}">Hoja: {hoja}</span>
            </div>
            """
        )
        archivos = st.file_uploader(
            titulo,
            type=tipos,
            accept_multiple_files=True,
            key=key,
            label_visibility="collapsed",
        )
        chips = "".join(
            f'<span class="fmt-chip">{ext.lstrip(".").upper()}</span>'
            for ext in (".pdf", ".jpg", ".png", ".webp")
        )
        estado_html = ""
        if archivos:
            etiqueta = "archivo listo" if len(archivos) == 1 else "archivos listos"
            estado_html = f'<span class="file-ready-pill"><span class="ico ico-xs ico-check-sm"></span>{len(archivos)} {etiqueta}</span>'
        _html(
            f"""
            <div class="card-meta-row">
                <div class="fmt-group">{chips}</div>
                {estado_html}
            </div>
            """
        )
        return archivos or []


def render_panel_salida(hoja: str, cols: tuple, tema: str):
    chips = "".join(f'<span class="col-chip">{titulo}</span>' for titulo, _, _ in cols)
    with st.container(border=True):
        _html(
            f"""
            <span class="accent-hook accent-side"></span>
            <div class="card-head">
                <div class="card-head-left">
                    <div class="icon-badge icon-badge-sky"><span class="ico ico-sheet"></span></div>
                    <div>
                        <p class="card-title">Tu Excel incluirá</p>
                        <p class="card-desc">{len(cols)} columnas listas para trabajar</p>
                    </div>
                </div>
                <span class="sheet-tag sheet-tag-{tema}">{hoja}</span>
            </div>
            <div class="col-chips">{chips}</div>
            <div class="guide-divider"></div>
            <div class="guide-row">
                <span class="ico ico-sm ico-layers"></span>
                <span><strong>Sugerido:</strong> 10 a 15 páginas por envío</span>
            </div>
            <div class="guide-row">
                <span class="ico ico-sm ico-minus-box"></span>
                <span><strong>Campos vacíos:</strong> se completan con <span class="guide-code">-</span></span>
            </div>
            """
        )


def resumir_extraccion(n_boletas: int, n_materiales: int, errores: int) -> str:
    partes = []
    if n_boletas:
        partes.append(f"{n_boletas} boleta" if n_boletas == 1 else f"{n_boletas} boletas")
    if n_materiales:
        partes.append(
            f"{n_materiales} registro de materiales"
            if n_materiales == 1
            else f"{n_materiales} registros de materiales"
        )
    base = " y ".join(partes) if partes else "0 registros"
    verbo = "Se procesó" if (n_boletas + n_materiales == 1 and len(partes) == 1) else "Se procesaron"
    if errores:
        detalle = "1 observación de lectura." if errores == 1 else f"{errores} observaciones de lectura."
        return f"{verbo} {base}; {detalle}"
    return f"{verbo} {base} sin errores de lectura."


def render_footer(texto_izq: str):
    _html(f'<div class="app-footer"><span>{texto_izq}</span></div>')


def render_historial():
    lotes = listar_lotes()
    if not lotes:
        st.info("Todavía no hay extracciones guardadas en el historial.")
        return

    todas_boletas = listar_boletas_historial()
    todos_materiales = listar_materiales_historial()

    seccion = st.radio(
        "Sección del historial",
        ["Boletas", "Manual / Materiales", "Lotes"],
        captions=[
            f"{len(todas_boletas)} únicas",
            f"{len(todos_materiales)} registros",
            f"{len(lotes)} guardados",
        ],
        horizontal=True,
        label_visibility="collapsed",
        key="seccion_historial",
    )
    st.markdown('<div style="height: 0.65rem;"></div>', unsafe_allow_html=True)

    if seccion == "Boletas":
        c1, c2 = st.columns([2, 1], gap="medium")
        with c1:
            filtro_b = st.text_input(
                "Buscar boleta ya extraída",
                placeholder="N° Boleta, suministro, N° orden o dirección...",
                key="buscar_historial_boletas",
            )
        with c2:
            st.markdown('<div style="height: 1.7rem;"></div>', unsafe_allow_html=True)
            if todas_boletas:
                st.download_button(
                    "⬇ Descargar todas las boletas (.xlsx)",
                    data=exportar_excel_bytes(todas_boletas, []),
                    file_name=generar_nombre_excel(todas_boletas, [], "historial"),
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    key="dl_todas_boletas",
                )
        filas_b = listar_boletas_historial(filtro_b)
        if filas_b:
            vista_b = [
                {"Extraída": r["fecha_extraccion"], **formatear_vista([r], COLS_BOLETA)[0]}
                for r in filas_b
            ]
            st.dataframe(vista_b, use_container_width=True, hide_index=True)
        else:
            st.info("No hay boletas registradas con ese filtro.")

    elif seccion == "Manual / Materiales":
        c1, c2 = st.columns([2, 1], gap="medium")
        with c1:
            filtro_m = st.text_input(
                "Buscar en materiales",
                placeholder="Sección, código, material o N° Boleta / Ref...",
                key="buscar_historial_materiales",
            )
        with c2:
            st.markdown('<div style="height: 1.7rem;"></div>', unsafe_allow_html=True)
            if todos_materiales:
                st.download_button(
                    "⬇ Descargar todo manual (.xlsx)",
                    data=exportar_excel_bytes([], todos_materiales),
                    file_name=generar_nombre_excel([], todos_materiales, "historial"),
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    key="dl_todos_materiales",
                )
        termino = filtro_m.strip().upper()
        filas_m = (
            [
                m for m in todos_materiales
                if termino in str(m.get("seccion", "")).upper()
                or termino in str(m.get("codigo", "")).upper()
                or termino in str(m.get("material", "")).upper()
                or termino in str(m.get("referencia", "")).upper()
            ]
            if termino
            else todos_materiales
        )
        if filas_m:
            st.dataframe(formatear_vista(filas_m, COLS_MATERIAL), use_container_width=True, hide_index=True)
        else:
            st.info("No hay registros de materiales con ese filtro.")

    else:
        for item in lotes:
            with st.container(border=True):
                col_info, col_ver, col_dl, col_del = st.columns([3.2, 0.9, 1.1, 0.8], gap="small")
                with col_info:
                    st.markdown(
                        f"**Lote #{item['id']}** · {item['fecha']}  \n"
                        f"{item['n_boletas']} boletas · {item['n_materiales']} materiales · {item['archivos']}"
                    )
                with col_ver:
                    if st.button("Ver", key=f"ver_lote_{item['id']}", use_container_width=True):
                        cargado = cargar_lote(item["id"])
                        if cargado:
                            st.session_state["resultado"] = cargado
                            st.session_state["finalizado"] = True
                            st.rerun()
                with col_dl:
                    cargado_dl = cargar_lote(item["id"])
                    if cargado_dl:
                        st.download_button(
                            "Excel",
                            data=cargado_dl[0],
                            file_name=generar_nombre_excel(cargado_dl[1], cargado_dl[2], f"lote_{item['id']}"),
                            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            key=f"dl_lote_{item['id']}",
                            use_container_width=True,
                        )
                with col_del:
                    if st.button("Borrar", key=f"del_lote_{item['id']}", use_container_width=True):
                        eliminar_lote(item["id"])
                        st.rerun()


def main():
    st.set_page_config(
        page_title="Actas y Materiales · Extractor a Excel",
        page_icon="📄",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(ESTILOS_CSS, unsafe_allow_html=True)

    lote = st.session_state.get("lote", 0)

    if "resultado" not in st.session_state:
        render_topbar(1)
        lotes_guardados = listar_lotes()
        tab_nueva, tab_hist = st.tabs(["Nueva extracción", f"Historial ({len(lotes_guardados)})"])

        with tab_hist:
            render_historial()

        with tab_nueva:
            _html(
                """
                <div class="hero-block">
                    <span class="eyebrow-pill"><span class="eyebrow-dot"></span>Nueva extracción</span>
                    <h1 class="page-heading">¿Qué documentos deseas procesar?</h1>
                    <p class="page-sub">Elige el tipo de archivo, carga tus escaneos y obtén un reporte en Excel listo para trabajar.</p>
                </div>
                """
            )

            api_key = obtener_config("GEMINI_API_KEY")
            model = obtener_config("GEMINI_MODEL", DEFAULT_MODEL)
            tipos = [ext.lstrip(".") for ext in SUPPORTED_EXTENSIONS]

            modo = st.radio(
                "Tipo de extracción",
                [MODO_BOLETAS, MODO_MATERIALES, MODO_AMBOS],
                captions=CAPTIONS_MODO,
                index=2,
                horizontal=True,
                key="modo_extraccion",
            )

            st.markdown('<div style="height: 0.75rem;"></div>', unsafe_allow_html=True)
            boletas_files = []
            materiales_files = []

            if modo == MODO_AMBOS:
                col1, col2 = st.columns(2, gap="medium")
                with col1:
                    boletas_files = mostrar_cargador(
                        "Boletas de inspección",
                        "Sube boletas escaneadas (sugerido: 10–15 págs.).",
                        "Boletas",
                        "blue",
                        f"uploader_boletas_{lote}",
                        tipos,
                    )
                with col2:
                    materiales_files = mostrar_cargador(
                        "Material del cliente",
                        "Sube hojas de materiales (sugerido: 10–15 págs.).",
                        "Material del Cliente",
                        "teal",
                        f"uploader_materiales_{lote}",
                        tipos,
                    )
                hojas_destino = "Boletas y Material del Cliente"
            elif modo == MODO_BOLETAS:
                col_main, col_side = st.columns([1.65, 1], gap="medium")
                with col_main:
                    boletas_files = mostrar_cargador(
                        "Boletas de inspección",
                        "Carga las boletas escaneadas que deseas convertir a Excel.",
                        "Boletas",
                        "blue",
                        f"uploader_boletas_{lote}",
                        tipos,
                    )
                with col_side:
                    render_panel_salida("Boletas", COLS_BOLETA, "blue")
                hojas_destino = "Boletas"
            else:
                col_main, col_side = st.columns([1.65, 1], gap="medium")
                with col_main:
                    materiales_files = mostrar_cargador(
                        "Material del cliente",
                        "Carga las hojas de inventario o materiales que deseas registrar.",
                        "Material del Cliente",
                        "teal",
                        f"uploader_materiales_{lote}",
                        tipos,
                    )
                with col_side:
                    render_panel_salida("Material del Cliente", COLS_MATERIAL, "teal")
                hojas_destino = "Material del Cliente"

            total_archivos = len(boletas_files) + len(materiales_files)
            archivos_repetidos = buscar_archivos_duplicados(boletas_files + materiales_files)
            if archivos_repetidos:
                detalle = ", ".join(
                    f"{a['nombre']} (Lote #{a['lote_id']}, {a['fecha']})" for a in archivos_repetidos
                )
                st.warning(
                    f"Estos archivos ya fueron procesados antes: {detalle}. "
                    "Puedes descargarlos desde la pestaña Historial sin volver a extraerlos."
                )
            st.markdown('<div style="height: 0.65rem;"></div>', unsafe_allow_html=True)

            with st.container(border=True):
                _html('<span class="accent-hook accent-action"></span>')
                col_estado, col_btn = st.columns([2.2, 1], gap="medium")
                with col_estado:
                    if total_archivos == 0:
                        _html(
                            f"""
                            <div class="ready-status">
                                <span class="status-dot status-dot-idle"></span>
                                <div>
                                    <strong>Esperando archivos</strong>
                                    <span class="status-sub">Carga al menos un PDF o imagen para habilitar la extracción · Hojas: {hojas_destino}</span>
                                </div>
                            </div>
                            """
                        )
                    else:
                        palabra = "archivo listo" if total_archivos == 1 else "archivos listos"
                        _html(
                            f"""
                            <div class="ready-status">
                                <span class="status-dot status-dot-ready"></span>
                                <div>
                                    <strong>{total_archivos} {palabra} para procesar</strong>
                                    <span class="status-sub">Se exportarán a: {hojas_destino}</span>
                                </div>
                            </div>
                            """
                        )
                with col_btn:
                    ejecutar = st.button(
                        BOTON_TEXTO[modo],
                        type="primary",
                        disabled=total_archivos == 0,
                        use_container_width=True,
                    )

            if ejecutar:
                if not api_key:
                    st.error("El servicio no está disponible por falta de clave de acceso en el servidor.")
                    st.stop()

                from google import genai

                client = genai.Client(api_key=api_key)
                barra = st.progress(0.0, text="Preparando tus documentos...")

                with tempfile.TemporaryDirectory() as tmp:
                    boletas, materiales = procesar_archivos(
                        client=client,
                        model=model,
                        boletas_files=boletas_files,
                        materiales_files=materiales_files,
                        tmp_dir=Path(tmp),
                        on_progress=lambda p, txt: barra.progress(min(max(p, 0.0), 1.0), text=txt),
                    )

                boletas, _ = marcar_boletas_duplicadas(boletas, EMPTY_VALUE)
                errores_lote = sum(1 for b in boletas if "ERROR" in b.get("revision", "")) + sum(
                    1 for m in materiales if "ERROR" in m.get("observacion", "")
                )
                excel_bytes = exportar_excel_bytes(boletas, materiales)
                guardar_lote(
                    boletas=boletas,
                    materiales=materiales,
                    excel_bytes=excel_bytes,
                    archivos=boletas_files + materiales_files,
                    errores=errores_lote,
                    empty_value=EMPTY_VALUE,
                )
                st.session_state["resultado"] = (excel_bytes, boletas, materiales)
                st.session_state["finalizado"] = False
                st.session_state["lote"] = lote + 1
                st.rerun()

        render_footer("Formatos: PDF, JPG, JPEG, PNG y WEBP · Carga sugerida: 10–15 páginas por envío")
        return

    excel_bytes, boletas, materiales = st.session_state["resultado"]
    errores = sum(1 for b in boletas if "ERROR" in b.get("revision", "")) + sum(
        1 for m in materiales if "ERROR" in m.get("observacion", "")
    )
    total_filas = len(boletas) + len(materiales)
    n_hojas = int(bool(boletas)) + int(bool(materiales))
    hojas_txt = "1 hoja" if n_hojas == 1 else f"{n_hojas} hojas"
    exito_pct = int(round(max(0, total_filas - errores) / total_filas * 100)) if total_filas else 100

    render_topbar(2)

    with st.container(border=True):
        hero_accent = "amber" if errores else "emerald"
        if errores:
            pill = '<span class="status-pill warn"><span class="status-dot status-dot-warn"></span>Revisar observaciones</span>'
            titulo_res = "Reporte generado con observaciones"
        else:
            pill = '<span class="status-pill ok"><span class="status-dot status-dot-ready"></span>Lectura completada</span>'
            titulo_res = "Tu reporte Excel está listo"
        sub_res = resumir_extraccion(len(boletas), len(materiales), errores)

        _html(f'<span class="accent-hook accent-{hero_accent}"></span>')
        col_head, col_dl = st.columns([2.15, 1], gap="medium")
        with col_head:
            _html(
                f"""
                {pill}
                <h1 class="page-heading-sm">{titulo_res}</h1>
                <p class="page-sub">{sub_res}</p>
                """
            )
        with col_dl:
            nombre_archivo = generar_nombre_excel(boletas, materiales)
            _html('<div class="dl-spacer"></div>')
            st.download_button(
                "⬇ Descargar Excel (.xlsx)",
                data=excel_bytes,
                file_name=nombre_archivo,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
            _html(f'<div class="dl-meta">{nombre_archivo} · {hojas_txt}</div>')
            duplicadas = sum(1 for b in boletas if "DUPLICADA" in b.get("revision", ""))
            if duplicadas:
                solo_nuevas = [b for b in boletas if "DUPLICADA" not in b.get("revision", "")]
                if solo_nuevas or materiales:
                    st.download_button(
                        "Descargar solo nuevas (.xlsx)",
                        data=exportar_excel_bytes(solo_nuevas, materiales),
                        file_name=generar_nombre_excel(solo_nuevas, materiales, "nuevas"),
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True,
                        key="dl_solo_nuevas",
                    )

    st.markdown('<div style="height: 0.65rem;"></div>', unsafe_allow_html=True)

    col_kpi, col_next = st.columns([1.35, 1], gap="medium")
    with col_kpi:
        tarjetas = []
        if boletas:
            tarjetas.append(
                f"""
                <div class="kpi-card kpi-blue">
                    <div class="kpi-top">
                        <span class="kpi-label">Boletas</span>
                        <span class="ico ico-sm ico-doc"></span>
                    </div>
                    <div class="kpi-value">{len(boletas)}</div>
                </div>
                """
            )
        if materiales:
            tarjetas.append(
                f"""
                <div class="kpi-card kpi-teal">
                    <div class="kpi-top">
                        <span class="kpi-label">Materiales</span>
                        <span class="ico ico-sm ico-box"></span>
                    </div>
                    <div class="kpi-value">{len(materiales)}</div>
                </div>
                """
            )
        err_tema = "amber" if errores else "emerald"
        err_val_cls = "warn" if errores else "ok"
        err_ico = "ico-warn" if errores else "ico-check"
        tarjetas.append(
            f"""
            <div class="kpi-card kpi-{err_tema}">
                <div class="kpi-top">
                    <span class="kpi-label">Con error</span>
                    <span class="ico ico-sm {err_ico}"></span>
                </div>
                <div class="kpi-value {err_val_cls}">{errores}</div>
            </div>
            """
        )
        bar_cls = "warn" if errores else "ok"
        _html(
            f"""
            <p class="eyebrow-plain">Resumen de extracción</p>
            <div class="kpi-grid">{"".join(tarjetas)}</div>
            <div class="quality-strip">
                <div class="quality-top">
                    <span>Registros sin error de lectura</span>
                    <span class="quality-pct {bar_cls}">{exito_pct}% ({max(0, total_filas - errores)}/{total_filas})</span>
                </div>
                <div class="quality-track">
                    <div class="quality-fill {bar_cls}" style="width: {exito_pct}%;"></div>
                </div>
            </div>
            """
        )

    with col_next:
        _html('<p class="eyebrow-plain">Siguiente paso</p>')
        with st.container(border=True):
            if st.session_state.get("finalizado"):
                _html(
                    """
                    <span class="accent-hook accent-emerald"></span>
                    <div class="card-head">
                        <div class="card-head-left">
                            <div class="icon-badge icon-badge-emerald"><span class="ico ico-check"></span></div>
                            <div>
                                <p class="card-title">Sesión finalizada</p>
                                <p class="card-desc">Ya puedes cerrar esta pestaña. Tu Excel sigue disponible arriba.</p>
                            </div>
                        </div>
                    </div>
                    """
                )
                st.button(
                    "Iniciar nueva extracción",
                    key="btn_nueva_post_fin",
                    on_click=reiniciar_extraccion,
                    use_container_width=True,
                )
            else:
                _html(
                    """
                    <span class="accent-hook accent-blue"></span>
                    <div class="card-head">
                        <div class="card-head-left">
                            <div class="icon-badge icon-badge-blue"><span class="ico ico-refresh"></span></div>
                            <div>
                                <p class="card-title">¿Deseas hacer otra extracción?</p>
                                <p class="card-desc">Los archivos anteriores se limpiarán automáticamente al continuar.</p>
                            </div>
                        </div>
                    </div>
                    """
                )
                b_si, b_no = st.columns(2, gap="small")
                with b_si:
                    st.button(
                        "Sí, nueva carga",
                        type="primary",
                        key="btn_si_otra",
                        on_click=reiniciar_extraccion,
                        use_container_width=True,
                    )
                with b_no:
                    st.button(
                        "No, ya terminé",
                        key="btn_no_terminar",
                        on_click=finalizar_extraccion,
                        use_container_width=True,
                    )

    if errores:
        st.markdown('<div style="height: 0.45rem;"></div>', unsafe_allow_html=True)
        st.warning("Revisa la columna Revisión u Observaciones en la vista previa para ver el detalle.")

    tabs = []
    if boletas:
        tabs.append("Boletas")
    if materiales:
        tabs.append("Material del Cliente")

    if tabs:
        st.markdown('<div style="height: 1.05rem;"></div>', unsafe_allow_html=True)
        _html('<p class="eyebrow-plain">Vista previa de datos</p>')
        tab_objs = st.tabs(tabs)
        idx = 0
        if boletas:
            with tab_objs[idx]:
                etiq_f = "1 registro" if len(boletas) == 1 else f"{len(boletas)} registros"
                _html(
                    f"""
                    <div class="preview-meta">
                        <span class="meta-chip">{etiq_f} · {len(COLS_BOLETA)} columnas</span>
                        <span class="meta-hint">Desliza horizontalmente para ver todos los campos</span>
                    </div>
                    """
                )
                st.dataframe(formatear_vista(boletas, COLS_BOLETA), use_container_width=True, hide_index=True)
            idx += 1
        if materiales:
            with tab_objs[idx]:
                etiq_f = "1 registro" if len(materiales) == 1 else f"{len(materiales)} registros"
                _html(
                    f"""
                    <div class="preview-meta">
                        <span class="meta-chip">{etiq_f} · {len(COLS_MATERIAL)} columnas</span>
                        <span class="meta-hint">Desliza horizontalmente para ver todos los campos</span>
                    </div>
                    """
                )
                st.dataframe(formatear_vista(materiales, COLS_MATERIAL), use_container_width=True, hide_index=True)

    render_footer('Los campos sin información se exportan como "-"')


if __name__ == "__main__":
    main()
