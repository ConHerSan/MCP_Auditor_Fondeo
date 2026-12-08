"""
Adaptador universal de solo lectura para historiales de trading.

Detecta automáticamente el formato del archivo (CSV interno estándar,
FTMO MetriX CSV/XLSX o reporte oficial de MetaTrader 5 en XLSX/HTML en inglés
o español) y devuelve un DataFrame normalizado junto con metadatos de carga.
"""

from html.parser import HTMLParser
from pathlib import Path
import re
from typing import Any
import numpy as np
import openpyxl
import pandas as pd


COLUMNAS_ESTANDAR = [
    "ticket",
    "fecha_apertura",
    "hora_apertura",
    "fecha_cierre",
    "simbolo",
    "direccion",
    "lotes",
    "precio_entrada",
    "precio_salida",
    "sl_pips",
    "tp_pips",
    "pips_brutos",
    "comision_usd",
    "swap_usd",
    "beneficio_bruto_usd",
    "beneficio_neto_usd",
    "mae_pips",
    "mfe_pips",
]

SECCIONES_POSICIONES = {"positions", "posiciones"}
SECCIONES_FIN_POSICIONES = {
    "orders",
    "deals",
    "órdenes",
    "ordenes",
    "transacciones",
    "working orders",
    "órdenes pendientes",
    "ordenes pendientes",
    "results",
    "resultados",
    "summary",
    "resumen",
}
TIPOS_NO_OPERATIVOS = {"balance", "credit", "deposit", "withdrawal", "crédito", "depósito", "retiro"}
DIRECCIONES_VALIDAS = {"buy", "sell", "compra", "venta"}


class _ParserTablasHTML(HTMLParser):
    """Extrae filas de tablas HTML usando únicamente la librería estándar."""

    def __init__(self) -> None:
        super().__init__()
        self.filas: list[list[str]] = []
        self._en_fila = False
        self._en_celda = False
        self._fila_actual: list[str] = []
        self._texto_celda: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_l = tag.lower()
        if tag_l == "tr":
            self._en_fila = True
            self._fila_actual = []
        elif tag_l in ("td", "th") and self._en_fila:
            self._en_celda = True
            self._texto_celda = []

    def handle_endtag(self, tag: str) -> None:
        tag_l = tag.lower()
        if tag_l in ("td", "th") and self._en_celda:
            texto = "".join(self._texto_celda).replace("\xa0", " ").strip()
            self._fila_actual.append(texto)
            self._en_celda = False
        elif tag_l == "tr" and self._en_fila:
            if any(c != "" for c in self._fila_actual):
                self.filas.append(self._fila_actual)
            self._en_fila = False

    def handle_data(self, data: str) -> None:
        if self._en_celda:
            self._texto_celda.append(data)


def _limpiar_numero(valor: Any) -> float:
    """Convierte textos numéricos con espacios de miles o comas europeas a float."""
    if valor is None or (isinstance(valor, float) and np.isnan(valor)):
        return np.nan
    if isinstance(valor, (int, float, np.number)):
        return float(valor)

    texto = str(valor).replace("\xa0", "").replace(" ", "").strip()
    if texto == "" or texto.lower() in {"nan", "none", "-"}:
        return np.nan

    # Si tiene coma y punto, el último suele ser el decimal
    if "," in texto and "." in texto:
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        texto = texto.replace(",", ".")

    try:
        return float(texto)
    except ValueError:
        return np.nan


def _multiplicador_pips(simbolo: str) -> float:
    """Devuelve el multiplicador aproximado para convertir diferencia de precio a pips."""
    s = str(simbolo).upper()
    if "JPY" in s:
        return 100.0
    if any(k in s for k in ("XAU", "GOLD", "XAG", "US30", "NAS", "SPX", "DAX", "GER")):
        return 10.0
    return 10000.0


def _normalizar_direccion(valor: Any) -> str:
    """Normaliza buy/sell/compra/venta a BUY o SELL."""
    v = str(valor).strip().lower()
    if v in ("buy", "compra"):
        return "BUY"
    if v in ("sell", "venta"):
        return "SELL"
    return str(valor).strip().upper()


def _separar_fecha_hora(serie: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Separa una columna de fecha/hora en fecha_apertura (YYYY-MM-DD) y hora_apertura (HH:MM:SS)."""
    dt = pd.to_datetime(serie, errors="coerce", dayfirst=False)
    # Si fallan muchas, reintentar con dayfirst=True (formato europeo)
    if dt.isna().mean() > 0.5:
        dt = pd.to_datetime(serie, errors="coerce", dayfirst=True)
    fecha = dt.dt.strftime("%Y-%m-%d").fillna("")
    hora = dt.dt.strftime("%H:%M:%S").fillna("00:00:00")
    return fecha, hora


def _calcular_pips_desde_precios(
    simbolo: pd.Series,
    direccion: pd.Series,
    entrada: pd.Series,
    salida: pd.Series,
) -> pd.Series:
    """Estima pips_brutos a partir de precio_entrada y precio_salida."""
    pips = []
    for sim, dir_, ent, sal in zip(simbolo, direccion, entrada, salida):
        if pd.isna(ent) or pd.isna(sal):
            pips.append(np.nan)
            continue
        signo = 1.0 if _normalizar_direccion(dir_) == "BUY" else -1.0
        mult = _multiplicador_pips(str(sim))
        pips.append(round(signo * (float(sal) - float(ent)) * mult, 2))
    return pd.Series(pips, dtype="float64")


def _cargar_interno_estandar(df_raw: pd.DataFrame, tamano_bytes: int) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Normaliza nuestro CSV interno estándar."""
    df = df_raw.copy()
    if "swap_usd" not in df.columns:
        df["swap_usd"] = 0.0
    for col in COLUMNAS_ESTANDAR:
        if col not in df.columns:
            df[col] = np.nan

    df = df[COLUMNAS_ESTANDAR].copy()
    metadatos = {
        "formato_detectado": "INTERNO_ESTANDAR",
        "filas_leidas": int(len(df)),
        "filas_ignoradas": 0,
        "tamano_archivo_bytes": int(tamano_bytes),
        "advertencias": [],
    }
    return df, metadatos


def _cargar_ftmo_metrix(df_raw: pd.DataFrame, tamano_bytes: int) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Normaliza exportaciones de FTMO MetriX (CSV o XLSX)."""
    df = df_raw.copy()
    advertencias: list[str] = []

    # Localizar columnas clave de FTMO MetriX
    cols_lower = {c.lower().strip(): c for c in df.columns}
    col_ticket = cols_lower.get("ticket")
    col_open = cols_lower.get("open")
    col_type = cols_lower.get("type")
    col_volume = cols_lower.get("volume")
    col_symbol = cols_lower.get("symbol")
    col_price_in = cols_lower.get("price")
    col_price_out = cols_lower.get("price.1")
    col_sl = cols_lower.get("s/l") or cols_lower.get("sl")
    col_tp = cols_lower.get("t/p") or cols_lower.get("tp")
    col_close = cols_lower.get("close")
    col_swap = cols_lower.get("swap")
    col_comm = cols_lower.get("commissions") or cols_lower.get("commission")
    col_profit = cols_lower.get("profit")
    col_pips = cols_lower.get("pips")

    # Filtrar filas no operativas si existen
    filas_totales = len(df)
    if col_type:
        mask_valido = df[col_type].astype(str).str.strip().str.lower().isin(DIRECCIONES_VALIDAS)
        df = df[mask_valido].copy()
    filas_ignoradas = int(filas_totales - len(df))

    fecha_ap, hora_ap = _separar_fecha_hora(df[col_open]) if col_open else (pd.Series("", index=df.index), pd.Series("00:00:00", index=df.index))
    fecha_ci = df[col_close].astype(str) if col_close else pd.Series("", index=df.index)

    lotes = df[col_volume].map(_limpiar_numero) if col_volume else pd.Series(np.nan, index=df.index)
    precio_in = df[col_price_in].map(_limpiar_numero) if col_price_in else pd.Series(np.nan, index=df.index)
    precio_out = df[col_price_out].map(_limpiar_numero) if col_price_out else pd.Series(np.nan, index=df.index)

    profit = df[col_profit].map(_limpiar_numero).fillna(0.0) if col_profit else pd.Series(0.0, index=df.index)
    comm = df[col_comm].map(_limpiar_numero).fillna(0.0) if col_comm else pd.Series(0.0, index=df.index)
    swap = df[col_swap].map(_limpiar_numero).fillna(0.0) if col_swap else pd.Series(0.0, index=df.index)
    neto = (profit + comm + swap).round(2)

    direccion = df[col_type].map(_normalizar_direccion) if col_type else pd.Series("", index=df.index)
    simbolo = df[col_symbol].astype(str).str.strip() if col_symbol else pd.Series("", index=df.index)

    if col_pips:
        pips_brutos = df[col_pips].map(_limpiar_numero)
    else:
        pips_brutos = _calcular_pips_desde_precios(simbolo, direccion, precio_in, precio_out)
        advertencias.append("Pips brutos estimados a partir de precios de entrada y salida.")

    # SL/TP en FTMO MetriX suelen venir como precio; si vienen, se dejan NaN en pips si no hay conversión directa
    sl_pips = pd.Series(np.nan, index=df.index)
    tp_pips = pd.Series(np.nan, index=df.index)
    if col_sl:
        sl_precio = df[col_sl].map(_limpiar_numero)
        sl_pips = [
            round(abs(float(ent) - float(sl)) * _multiplicador_pips(str(sim)), 2)
            if pd.notna(sl) and float(sl) > 0 and pd.notna(ent)
            else np.nan
            for sim, ent, sl in zip(simbolo, precio_in, sl_precio)
        ]
    if col_tp:
        tp_precio = df[col_tp].map(_limpiar_numero)
        tp_pips = [
            round(abs(float(tp) - float(ent)) * _multiplicador_pips(str(sim)), 2)
            if pd.notna(tp) and float(tp) > 0 and pd.notna(ent)
            else np.nan
            for sim, ent, tp in zip(simbolo, precio_in, tp_precio)
        ]

    out = pd.DataFrame({
        "ticket": df[col_ticket] if col_ticket else range(1, len(df) + 1),
        "fecha_apertura": fecha_ap.values,
        "hora_apertura": hora_ap.values,
        "fecha_cierre": fecha_ci.values,
        "simbolo": simbolo.values,
        "direccion": direccion.values,
        "lotes": lotes.values,
        "precio_entrada": precio_in.values,
        "precio_salida": precio_out.values,
        "sl_pips": sl_pips,
        "tp_pips": tp_pips,
        "pips_brutos": pips_brutos.values,
        "comision_usd": comm.values,
        "swap_usd": swap.values,
        "beneficio_bruto_usd": profit.values,
        "beneficio_neto_usd": neto.values,
        "mae_pips": np.nan,
        "mfe_pips": np.nan,
    })

    advertencias.append("El formato FTMO MetriX no incluye columnas MAE/MFE.")
    metadatos = {
        "formato_detectado": "FTMO_METRIX_CSV",
        "filas_leidas": int(len(out)),
        "filas_ignoradas": filas_ignoradas,
        "tamano_archivo_bytes": int(tamano_bytes),
        "advertencias": advertencias,
    }
    return out, metadatos


def _extraer_filas_mt5_xlsx(ruta: Path) -> list[list[str]]:
    """Lee las filas de la primera hoja de un XLSX de MT5 como listas de texto."""
    wb = openpyxl.load_workbook(ruta, data_only=True, read_only=True)
    ws = wb.active
    filas = []
    for row in ws.iter_rows(values_only=True):
        lista = [("" if v is None else str(v).strip()) for v in row]
        if any(c != "" for c in lista):
            filas.append(lista)
    wb.close()
    return filas


def _extraer_filas_mt5_html(ruta: Path) -> list[list[str]]:
    """Lee las filas de tablas de un reporte HTML de MT5."""
    contenido = None
    for enc in ("utf-8", "utf-16", "cp1252", "latin-1"):
        try:
            contenido = ruta.read_text(encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    if contenido is None:
        raise ValueError(f"No se pudo decodificar el archivo HTML: {ruta}")

    parser = _ParserTablasHTML()
    parser.feed(contenido)
    return parser.filas


def _cargar_mt5_reporte(filas: list[list[str]], tamano_bytes: int, formato_etiqueta: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Extrae únicamente la sección Positions/Posiciones de un reporte oficial MT5."""
    advertencias: list[str] = []
    en_posiciones = False
    encabezados: list[str] | None = None
    filas_datos: list[list[str]] = []
    filas_ignoradas = 0

    for fila in filas:
        primera = fila[0].strip().lower() if fila else ""

        if not en_posiciones:
            if primera in SECCIONES_POSICIONES:
                en_posiciones = True
            continue

        # Detener lectura al encontrar otra sección (Orders, Deals, Órdenes, Transacciones...)
        if primera in SECCIONES_FIN_POSICIONES:
            break

        # Detectar fila de encabezados de la tabla Positions / Posiciones
        fila_lower = [c.strip().lower() for c in fila]
        if encabezados is None and ("position" in fila_lower or "posición" in fila_lower or "ticket" in fila_lower) and ("symbol" in fila_lower or "símbolo" in fila_lower):
            encabezados = fila
            continue

        if encabezados is not None:
            # Ajustar longitud si la fila tiene más o menos columnas
            if len(fila) < len(encabezados):
                fila = fila + [""] * (len(encabezados) - len(fila))
            elif len(fila) > len(encabezados):
                fila = fila[: len(encabezados)]
            filas_datos.append(fila)

    if encabezados is None:
        raise ValueError("No se encontró la sección 'Positions' / 'Posiciones' en el reporte MT5.")

    # Mapear posiciones de columnas (resolviendo duplicados Time/Hora y Price/Precio)
    enc_lower = [c.strip().lower() for c in encabezados]
    indices_time = [i for i, c in enumerate(enc_lower) if c in ("time", "hora")]
    indices_price = [i for i, c in enumerate(enc_lower) if c in ("price", "precio")]

    idx_open_time = indices_time[0] if len(indices_time) >= 1 else None
    idx_close_time = indices_time[1] if len(indices_time) >= 2 else None
    idx_open_price = indices_price[0] if len(indices_price) >= 1 else None
    idx_close_price = indices_price[1] if len(indices_price) >= 2 else None

    def _buscar_idx(nombres: tuple[str, ...]) -> int | None:
        for i, c in enumerate(enc_lower):
            if c in nombres:
                return i
        return None

    idx_ticket = _buscar_idx(("position", "posición", "ticket"))
    idx_symbol = _buscar_idx(("symbol", "símbolo"))
    idx_type = _buscar_idx(("type", "tipo"))
    idx_volume = _buscar_idx(("volume", "volumen"))
    idx_sl = _buscar_idx(("s / l", "s/l", "sl"))
    idx_tp = _buscar_idx(("t / p", "t/p", "tp"))
    idx_comm = _buscar_idx(("commission", "comisión", "comision"))
    idx_swap = _buscar_idx(("swap",))
    idx_profit = _buscar_idx(("profit", "beneficio"))

    registros = []
    for fila in filas_datos:
        tipo_val = fila[idx_type].strip().lower() if idx_type is not None else ""
        if tipo_val in TIPOS_NO_OPERATIVOS or tipo_val not in DIRECCIONES_VALIDAS:
            filas_ignoradas += 1
            continue

        simbolo = fila[idx_symbol].strip() if idx_symbol is not None else ""
        if not simbolo:
            filas_ignoradas += 1
            continue

        ent = _limpiar_numero(fila[idx_open_price]) if idx_open_price is not None else np.nan
        sal = _limpiar_numero(fila[idx_close_price]) if idx_close_price is not None else np.nan
        sl_p = _limpiar_numero(fila[idx_sl]) if idx_sl is not None else np.nan
        tp_p = _limpiar_numero(fila[idx_tp]) if idx_tp is not None else np.nan

        sl_pips = round(abs(ent - sl_p) * _multiplicador_pips(simbolo), 2) if pd.notna(sl_p) and sl_p > 0 and pd.notna(ent) else np.nan
        tp_pips = round(abs(tp_p - ent) * _multiplicador_pips(simbolo), 2) if pd.notna(tp_p) and tp_p > 0 and pd.notna(ent) else np.nan

        comm = _limpiar_numero(fila[idx_comm]) if idx_comm is not None else 0.0
        swap = _limpiar_numero(fila[idx_swap]) if idx_swap is not None else 0.0
        profit = _limpiar_numero(fila[idx_profit]) if idx_profit is not None else 0.0
        comm = 0.0 if pd.isna(comm) else comm
        swap = 0.0 if pd.isna(swap) else swap
        profit = 0.0 if pd.isna(profit) else profit

        registros.append({
            "ticket": fila[idx_ticket] if idx_ticket is not None else "",
            "raw_open": fila[idx_open_time] if idx_open_time is not None else "",
            "fecha_cierre": fila[idx_close_time] if idx_close_time is not None else "",
            "simbolo": simbolo,
            "direccion": _normalizar_direccion(tipo_val),
            "lotes": _limpiar_numero(fila[idx_volume]) if idx_volume is not None else np.nan,
            "precio_entrada": ent,
            "precio_salida": sal,
            "sl_pips": sl_pips,
            "tp_pips": tp_pips,
            "comision_usd": comm,
            "swap_usd": swap,
            "beneficio_bruto_usd": profit,
            "beneficio_neto_usd": round(profit + comm + swap, 2),
        })

    df = pd.DataFrame(registros)
    if df.empty:
        raise ValueError("La sección Positions/Posiciones no contiene operaciones válidas.")

    fecha_ap, hora_ap = _separar_fecha_hora(df["raw_open"])
    df["fecha_apertura"] = fecha_ap
    df["hora_apertura"] = hora_ap
    df["pips_brutos"] = _calcular_pips_desde_precios(df["simbolo"], df["direccion"], df["precio_entrada"], df["precio_salida"])
    df["mae_pips"] = np.nan
    df["mfe_pips"] = np.nan
    df = df[COLUMNAS_ESTANDAR].copy()

    advertencias.append("Pips brutos estimados a partir de precios de entrada y salida.")
    advertencias.append("El reporte oficial de MT5 no incluye columnas MAE/MFE.")
    metadatos = {
        "formato_detectado": formato_etiqueta,
        "filas_leidas": int(len(df)),
        "filas_ignoradas": int(filas_ignoradas),
        "tamano_archivo_bytes": int(tamano_bytes),
        "advertencias": advertencias,
    }
    return df, metadatos


def cargar_historial_normalizado(ruta_archivo: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Detecta automáticamente el formato del historial (CSV interno, FTMO MetriX,
    MT5 XLSX o MT5 HTML) y devuelve (DataFrame_normalizado, metadatos_carga).
    """
    ruta = Path(ruta_archivo)
    if not ruta.exists():
        raise FileNotFoundError(f"No se encontró el archivo de historial: {ruta_archivo}")

    tamano_bytes = ruta.stat().st_size
    ext = ruta.suffix.lower()

    if ext in (".html", ".htm"):
        filas = _extraer_filas_mt5_html(ruta)
        return _cargar_mt5_reporte(filas, tamano_bytes, "MT5_REPORTE_HTML")

    if ext == ".xlsx":
        # Comprobar si es un reporte MT5 (tiene sección Positions/Posiciones) o un Excel de FTMO MetriX
        filas_xlsx = _extraer_filas_mt5_xlsx(ruta)
        es_mt5 = any(f and f[0].strip().lower() in SECCIONES_POSICIONES for f in filas_xlsx[:30])
        if es_mt5:
            return _cargar_mt5_reporte(filas_xlsx, tamano_bytes, "MT5_REPORTE_XLSX")
        df_xlsx = pd.read_excel(ruta)
        if {"Open", "Symbol", "Profit"}.issubset(set(df_xlsx.columns)):
            return _cargar_ftmo_metrix(df_xlsx, tamano_bytes)
        raise ValueError("Archivo .xlsx no reconocido como reporte MT5 ni como FTMO MetriX.")

    if ext == ".csv":
        # Detectar separador automáticamente (';' o ',')
        muestra = ruta.read_text(encoding="utf-8-sig", errors="replace")[:4096]
        sep = ";" if muestra.count(";") > muestra.count(",") else ","
        df_csv = pd.read_csv(ruta, sep=sep, encoding="utf-8-sig")

        if {"fecha_apertura", "hora_apertura", "beneficio_neto_usd"}.issubset(set(df_csv.columns)):
            return _cargar_interno_estandar(df_csv, tamano_bytes)

        if {"Open", "Symbol", "Profit"}.issubset(set(df_csv.columns)):
            return _cargar_ftmo_metrix(df_csv, tamano_bytes)

        raise ValueError("El CSV no coincide con el formato interno estándar ni con FTMO MetriX.")

    raise ValueError(f"Extensión de archivo no soportada: {ext}. Usa .csv, .xlsx, .html o .htm.")
