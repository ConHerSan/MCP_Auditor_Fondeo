"""
Motor cuantitativo puro de auditoría para cuentas de fondeo (100% solo lectura).

Todas las funciones cargan el historial mediante `cargar_historial_normalizado`,
realizan los cálculos matemáticos con pandas y numpy, y devuelven un diccionario
compacto en español con redondeo a 2 decimales y métricas de ahorro de tokens.
"""

import json
from typing import Any, Optional
import numpy as np
import pandas as pd

from motor.adaptador_historiales import cargar_historial_normalizado


def _cargar_y_preparar(ruta_archivo: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Carga el historial normalizado y añade columnas auxiliares de fecha/hora."""
    df, metadatos = cargar_historial_normalizado(ruta_archivo)
    df = df.copy()
    df["hora_num"] = pd.to_datetime(df["hora_apertura"], format="%H:%M:%S", errors="coerce").dt.hour.fillna(0).astype(int)
    df["dia_semana"] = pd.to_datetime(df["fecha_apertura"], errors="coerce").dt.day_name().fillna("Desconocido")
    return df, metadatos


def _agregar_metadatos_y_ahorro(
    resultado: dict[str, Any],
    metadatos: dict[str, Any],
) -> dict[str, Any]:
    """Añade formato_detectado, advertencias (si existen) y el bloque ahorro_tokens."""
    resultado["formato_detectado"] = metadatos["formato_detectado"]
    if metadatos.get("advertencias"):
        resultado["advertencias"] = metadatos["advertencias"]

    total_filas = metadatos["filas_leidas"]
    tamano_archivo_bytes = metadatos["tamano_archivo_bytes"]

    json_previo = json.dumps(resultado, ensure_ascii=False)
    tamano_respuesta_bytes = len(json_previo.encode("utf-8"))
    reduccion_pct = round(
        (1.0 - (tamano_respuesta_bytes / tamano_archivo_bytes)) * 100.0, 2
    ) if tamano_archivo_bytes > 0 else 0.0

    resultado["ahorro_tokens"] = {
        "filas_procesadas_localmente": int(total_filas),
        "filas_ignoradas": int(metadatos.get("filas_ignoradas", 0)),
        "tamano_archivo_bytes": int(tamano_archivo_bytes),
        "tamano_respuesta_bytes": int(tamano_respuesta_bytes),
        "reduccion_aproximada_pct": reduccion_pct,
        "nota": f"Se comprimieron {total_filas} operaciones en Python local sin enviar tablas crudas a la IA.",
    }
    return resultado


def auditar_resumen_fondeo(
    ruta_archivo: str,
    capital_inicial: float = 100000.0,
    limite_diario_pct: float = 5.0,
    limite_total_pct: float = 10.0,
    reparto_trader_pct: float = 80.0,
) -> dict[str, Any]:
    """Calcula el resumen general de rendimiento y reglas de fondeo (FTMO)."""
    df, metadatos = _cargar_y_preparar(ruta_archivo)
    total_ops = len(df)

    beneficio_bruto = float(df["beneficio_bruto_usd"].sum())
    comisiones = float(df["comision_usd"].sum())
    swap_total = float(df["swap_usd"].sum()) if "swap_usd" in df.columns else 0.0
    beneficio_neto = float(df["beneficio_neto_usd"].sum())

    ganadoras = df[df["beneficio_neto_usd"] > 0]
    perdedoras = df[df["beneficio_neto_usd"] <= 0]

    tasa_acierto_pct = (len(ganadoras) / total_ops * 100.0) if total_ops > 0 else 0.0
    ganancia_bruta_pos = float(ganadoras["beneficio_neto_usd"].sum())
    perdida_bruta_neg = abs(float(perdedoras["beneficio_neto_usd"].sum()))
    factor_beneficio = (ganancia_bruta_pos / perdida_bruta_neg) if perdida_bruta_neg > 0 else 0.0

    equidad = capital_inicial + df["beneficio_neto_usd"].cumsum()
    pico_maximo = np.maximum.accumulate(np.insert(equidad.to_numpy(), 0, capital_inicial))[1:]
    drawdown_usd = pico_maximo - equidad.to_numpy()
    max_dd_usd = float(np.max(drawdown_usd)) if len(drawdown_usd) > 0 else 0.0
    max_dd_pct = (max_dd_usd / capital_inicial * 100.0) if capital_inicial > 0 else 0.0

    por_dia = df.groupby("fecha_apertura")["beneficio_neto_usd"].sum()
    peor_dia_usd = float(por_dia.min()) if len(por_dia) > 0 else 0.0
    peor_dia_pct = (abs(min(0.0, peor_dia_usd)) / capital_inicial * 100.0) if capital_inicial > 0 else 0.0

    pago_trader_usd = max(0.0, beneficio_neto) * (reparto_trader_pct / 100.0)

    resultado: dict[str, Any] = {
        "resumen_general": {
            "total_operaciones": int(total_ops),
            "operaciones_ganadoras": int(len(ganadoras)),
            "operaciones_perdedoras": int(len(perdedoras)),
            "tasa_acierto_pct": round(tasa_acierto_pct, 2),
            "factor_beneficio": round(factor_beneficio, 2),
        },
        "resultados_economicos_usd": {
            "capital_inicial": round(capital_inicial, 2),
            "beneficio_bruto": round(beneficio_bruto, 2),
            "comisiones_totales": round(comisiones, 2),
            "swap_total": round(swap_total, 2),
            "beneficio_neto": round(beneficio_neto, 2),
            "retorno_neto_pct": round((beneficio_neto / capital_inicial) * 100.0, 2),
            "reparto_trader_usd": round(pago_trader_usd, 2),
        },
        "reglas_fondeo": {
            "peor_dia_usd": round(peor_dia_usd, 2),
            "peor_dia_pct": round(peor_dia_pct, 2),
            "limite_diario_pct": round(limite_diario_pct, 2),
            "incumple_limite_diario": bool(peor_dia_pct >= limite_diario_pct),
            "max_drawdown_total_usd": round(max_dd_usd, 2),
            "max_drawdown_total_pct": round(max_dd_pct, 2),
            "limite_total_pct": round(limite_total_pct, 2),
            "incumple_limite_total": bool(max_dd_pct >= limite_total_pct),
        },
    }
    return _agregar_metadatos_y_ahorro(resultado, metadatos)


def detectar_horas_y_dias_toxicos(ruta_archivo: str) -> dict[str, Any]:
    """Identifica las horas y días de la semana con peor rendimiento neto."""
    df, metadatos = _cargar_y_preparar(ruta_archivo)

    por_hora = (
        df.groupby("hora_num")
        .agg(
            operaciones=("beneficio_neto_usd", "count"),
            beneficio_neto_usd=("beneficio_neto_usd", "sum"),
            tasa_acierto_pct=("beneficio_neto_usd", lambda s: (s > 0).mean() * 100.0),
        )
        .reset_index()
        .sort_values("beneficio_neto_usd", ascending=True)
    )

    horas_toxicas = [
        {
            "hora": int(fila["hora_num"]),
            "operaciones": int(fila["operaciones"]),
            "beneficio_neto_usd": round(float(fila["beneficio_neto_usd"]), 2),
            "tasa_acierto_pct": round(float(fila["tasa_acierto_pct"]), 2),
        }
        for _, fila in por_hora[por_hora["beneficio_neto_usd"] < 0].iterrows()
    ]

    traductor_dias = {
        "Monday": "Lunes",
        "Tuesday": "Martes",
        "Wednesday": "Miércoles",
        "Thursday": "Jueves",
        "Friday": "Viernes",
        "Saturday": "Sábado",
        "Sunday": "Domingo",
    }
    por_dia = (
        df.groupby("dia_semana")
        .agg(
            operaciones=("beneficio_neto_usd", "count"),
            beneficio_neto_usd=("beneficio_neto_usd", "sum"),
            tasa_acierto_pct=("beneficio_neto_usd", lambda s: (s > 0).mean() * 100.0),
        )
        .reset_index()
        .sort_values("beneficio_neto_usd", ascending=True)
    )

    dias_toxicos = [
        {
            "dia": traductor_dias.get(str(fila["dia_semana"]), str(fila["dia_semana"])),
            "operaciones": int(fila["operaciones"]),
            "beneficio_neto_usd": round(float(fila["beneficio_neto_usd"]), 2),
            "tasa_acierto_pct": round(float(fila["tasa_acierto_pct"]), 2),
        }
        for _, fila in por_dia[por_dia["beneficio_neto_usd"] < 0].iterrows()
    ]

    resultado: dict[str, Any] = {
        "horas_toxicas": horas_toxicas,
        "dias_toxicos": dias_toxicos,
        "peor_hora": horas_toxicas[0] if horas_toxicas else None,
        "peor_dia": dias_toxicos[0] if dias_toxicos else None,
    }
    return _agregar_metadatos_y_ahorro(resultado, metadatos)


def auditar_frenos_y_ganancias(
    ruta_archivo: str,
    umbral_proteccion_pips: float = 6.0,
) -> dict[str, Any]:
    """
    Analiza MAE/MFE si están disponibles. Si el archivo real (FTMO/MT5) no
    incluye MAE/MFE, audita operaciones sin SL, medias ganancia/pérdida y ratio R:R.
    """
    df, metadatos = _cargar_y_preparar(ruta_archivo)

    perdedoras = df[df["beneficio_neto_usd"] < 0]
    ganadoras = df[df["beneficio_neto_usd"] > 0]

    tiene_mae_mfe = bool(df["mae_pips"].notna().any() and df["mfe_pips"].notna().any())

    if tiene_mae_mfe:
        desperdiciadas = perdedoras[perdedoras["mfe_pips"] >= umbral_proteccion_pips]
        dinero_perdido_desperdiciadas = float(desperdiciadas["beneficio_neto_usd"].sum())

        resultado: dict[str, Any] = {
            "mae_mfe_disponible": True,
            "umbral_proteccion_pips": round(umbral_proteccion_pips, 2),
            "promedio_mae_ganadoras_pips": round(float(ganadoras["mae_pips"].mean()), 2) if len(ganadoras) > 0 else 0.0,
            "promedio_mfe_perdedoras_pips": round(float(perdedoras["mfe_pips"].mean()), 2) if len(perdedoras) > 0 else 0.0,
            "operaciones_a_favor_que_acabaron_en_sl": int(len(desperdiciadas)),
            "porcentaje_sobre_perdedoras_pct": round(
                (len(desperdiciadas) / len(perdedoras) * 100.0) if len(perdedoras) > 0 else 0.0, 2
            ),
            "impacto_usd_operaciones_desperdiciadas": round(dinero_perdido_desperdiciadas, 2),
            "recomendacion": (
                f"Mover el Stop Loss a Break-Even al alcanzar +{round(umbral_proteccion_pips, 2)} pips "
                f"habría protegido {len(desperdiciadas)} operaciones."
            ),
        }
        return _agregar_metadatos_y_ahorro(resultado, metadatos)

    # Modo alternativo cuando no hay columnas MAE/MFE (exportaciones reales FTMO/MT5)
    ops_sin_sl = int(df["sl_pips"].isna().sum())
    media_gan_usd = float(ganadoras["beneficio_neto_usd"].mean()) if len(ganadoras) > 0 else 0.0
    media_per_usd = float(perdedoras["beneficio_neto_usd"].mean()) if len(perdedoras) > 0 else 0.0
    media_gan_pips = float(ganadoras["pips_brutos"].mean()) if len(ganadoras) > 0 and ganadoras["pips_brutos"].notna().any() else 0.0
    media_per_pips = float(perdedoras["pips_brutos"].mean()) if len(perdedoras) > 0 and perdedoras["pips_brutos"].notna().any() else 0.0
    ratio_rr = abs(media_gan_usd / media_per_usd) if media_per_usd != 0 else 0.0

    resultado = {
        "mae_mfe_disponible": False,
        "nota_mae_mfe": "Este historial real no incluye columnas MAE/MFE; se auditan SL, medias y ratio beneficio/riesgo.",
        "operaciones_sin_sl": ops_sin_sl,
        "media_ganancia_usd": round(media_gan_usd, 2),
        "media_perdida_usd": round(media_per_usd, 2),
        "media_ganancia_pips": round(media_gan_pips, 2),
        "media_perdida_pips": round(media_per_pips, 2),
        "ratio_beneficio_riesgo_real": round(ratio_rr, 2),
    }
    return _agregar_metadatos_y_ahorro(resultado, metadatos)


def simular_montecarlo_fondeo(
    ruta_archivo: str,
    capital_inicial: float = 100000.0,
    limite_diario_pct: float = 5.0,
    limite_total_pct: float = 10.0,
    simulaciones: int = 10000,
    semilla: int = 42,
) -> dict[str, Any]:
    """Ejecuta una simulación Montecarlo remuestreando operaciones reales para medir riesgo de quiebra."""
    df, metadatos = _cargar_y_preparar(ruta_archivo)
    total_ops = len(df)
    retornos = df["beneficio_neto_usd"].to_numpy()

    rng = np.random.default_rng(semilla)
    muestras = rng.choice(retornos, size=(simulaciones, total_ops), replace=True)
    curvas = capital_inicial + np.cumsum(muestras, axis=1)

    picos = np.maximum.accumulate(
        np.hstack([np.full((simulaciones, 1), capital_inicial), curvas]),
        axis=1,
    )[:, 1:]
    drawdowns_pct = np.max((picos - curvas) / capital_inicial * 100.0, axis=1)
    beneficios_finales = curvas[:, -1] - capital_inicial

    prob_romper_total = float(np.mean(drawdowns_pct >= limite_total_pct) * 100.0)
    prob_rentable = float(np.mean(beneficios_finales > 0) * 100.0)

    resultado: dict[str, Any] = {
        "parametros_simulacion": {
            "simulaciones": int(simulaciones),
            "operaciones_por_ruta": int(total_ops),
            "semilla": int(semilla),
        },
        "resultados_montecarlo": {
            "probabilidad_rentable_pct": round(prob_rentable, 2),
            "probabilidad_romper_limite_total_pct": round(prob_romper_total, 2),
            "beneficio_esperado_mediano_usd": round(float(np.median(beneficios_finales)), 2),
            "peor_escenario_p5_usd": round(float(np.percentile(beneficios_finales, 5)), 2),
            "mejor_escenario_p95_usd": round(float(np.percentile(beneficios_finales, 95)), 2),
            "drawdown_maximo_mediano_pct": round(float(np.median(drawdowns_pct)), 2),
        },
    }
    return _agregar_metadatos_y_ahorro(resultado, metadatos)


def simular_filtro_que_pasaria_si(
    ruta_archivo: str,
    horas_excluidas: Optional[list[int]] = None,
    max_ops_dia: Optional[int] = None,
) -> dict[str, Any]:
    """Simula qué habría ocurrido aplicando filtros de horas excluidas y/o límite diario de operaciones."""
    df, metadatos = _cargar_y_preparar(ruta_archivo)
    total_ops_original = len(df)
    neto_original = float(df["beneficio_neto_usd"].sum())

    df_filtrado = df.copy()
    if horas_excluidas:
        df_filtrado = df_filtrado[~df_filtrado["hora_num"].isin(horas_excluidas)]

    if max_ops_dia is not None and max_ops_dia > 0:
        df_filtrado = df_filtrado.groupby("fecha_apertura", sort=False).head(max_ops_dia)

    ops_filtradas = len(df_filtrado)
    neto_filtrado = float(df_filtrado["beneficio_neto_usd"].sum())
    mejora_usd = neto_filtrado - neto_original

    resultado: dict[str, Any] = {
        "filtros_aplicados": {
            "horas_excluidas": horas_excluidas if horas_excluidas else [],
            "max_ops_dia": max_ops_dia,
        },
        "comparativa": {
            "operaciones_originales": int(total_ops_original),
            "operaciones_tras_filtro": int(ops_filtradas),
            "beneficio_neto_original_usd": round(neto_original, 2),
            "beneficio_neto_filtrado_usd": round(neto_filtrado, 2),
            "diferencia_neta_usd": round(mejora_usd, 2),
        },
    }
    return _agregar_metadatos_y_ahorro(resultado, metadatos)
