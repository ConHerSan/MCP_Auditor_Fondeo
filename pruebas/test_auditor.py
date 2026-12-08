"""
Pruebas automáticas con pytest para validar el motor cuantitativo,
el adaptador universal de historiales y el servidor MCP.
"""

from pathlib import Path
import pandas as pd

from motor.adaptador_historiales import cargar_historial_normalizado
from motor.auditor_fondeo import (
    auditar_resumen_fondeo,
    detectar_horas_y_dias_toxicos,
    auditar_frenos_y_ganancias,
    simular_montecarlo_fondeo,
    simular_filtro_que_pasaria_si,
)
import servidor_mcp


CARPETA_DEMO = Path(__file__).resolve().parent.parent / "datos_ejemplo"
RUTA_DEMO = str(CARPETA_DEMO / "historial_demo_ftmo_150_ops.csv")
RUTA_FTMO_METRIX = str(CARPETA_DEMO / "ejemplo_ftmo_metrix.csv")
RUTA_MT5_XLSX = str(CARPETA_DEMO / "ejemplo_mt5_reporte_en.xlsx")
RUTA_MT5_HTML = str(CARPETA_DEMO / "ejemplo_mt5_reporte_es.html")


def test_importar_servidor_mcp():
    """Verifica que el servidor MCPServer se importa sin errores y expone la instancia."""
    assert servidor_mcp.mcp is not None
    assert servidor_mcp.mcp.name == "Auditor_Fondeo_Solo_Lectura"


def test_auditar_resumen_fondeo_cuadra_cuentas():
    """Verifica que las cuentas netas cuadran exactamente con el CSV interno de 150 ops."""
    df = pd.read_csv(RUTA_DEMO)
    res = auditar_resumen_fondeo(RUTA_DEMO)

    assert res["formato_detectado"] == "INTERNO_ESTANDAR"
    assert res["resumen_general"]["total_operaciones"] == 150
    assert res["ahorro_tokens"]["filas_procesadas_localmente"] == 150

    bruto_esperado = round(float(df["beneficio_bruto_usd"].sum()), 2)
    comisiones_esperadas = round(float(df["comision_usd"].sum()), 2)
    neto_esperado = round(float(df["beneficio_neto_usd"].sum()), 2)

    eco = res["resultados_economicos_usd"]
    assert eco["beneficio_bruto"] == bruto_esperado
    assert eco["comisiones_totales"] == comisiones_esperadas
    assert eco["beneficio_neto"] == neto_esperado
    assert round(eco["beneficio_bruto"] + eco["comisiones_totales"], 2) == eco["beneficio_neto"]


def test_detectar_horas_y_dias_toxicos():
    """Verifica que detecta la franja horaria tóxica (14)."""
    res = detectar_horas_y_dias_toxicos(RUTA_DEMO)
    horas_malas = [h["hora"] for h in res["horas_toxicas"]]
    assert len(horas_malas) > 0
    assert 14 in horas_malas
    assert res["ahorro_tokens"]["filas_procesadas_localmente"] == 150


def test_auditar_frenos_y_ganancias():
    """Verifica que detecta operaciones que estuvieron a favor (+6 pips) y acabaron en SL."""
    res = auditar_frenos_y_ganancias(RUTA_DEMO, umbral_proteccion_pips=6.0)
    assert res["mae_mfe_disponible"] is True
    assert res["operaciones_a_favor_que_acabaron_en_sl"] > 0
    assert res["impacto_usd_operaciones_desperdiciadas"] < 0
    assert res["ahorro_tokens"]["filas_procesadas_localmente"] == 150


def test_simular_montecarlo_fondeo():
    """Verifica la simulación Montecarlo determinista con semilla=42."""
    res = simular_montecarlo_fondeo(RUTA_DEMO, simulaciones=1000, semilla=42)
    mc = res["resultados_montecarlo"]
    assert 0.0 <= mc["probabilidad_rentable_pct"] <= 100.0
    assert 0.0 <= mc["probabilidad_romper_limite_total_pct"] <= 100.0
    assert res["ahorro_tokens"]["filas_procesadas_localmente"] == 150


def test_simular_filtro_que_pasaria_si():
    """Verifica que excluir la hora tóxica 14 mejora el beneficio neto."""
    res = simular_filtro_que_pasaria_si(RUTA_DEMO, horas_excluidas=[14], max_ops_dia=None)
    comp = res["comparativa"]
    assert comp["operaciones_originales"] == 150
    assert comp["operaciones_tras_filtro"] < 150
    assert comp["diferencia_neta_usd"] > 0
    assert res["ahorro_tokens"]["filas_procesadas_localmente"] == 150


def test_adaptador_ftmo_metrix_csv():
    """Verifica lectura de FTMO MetriX con ';' y coma decimal, y cuadre de cuentas."""
    df, meta = cargar_historial_normalizado(RUTA_FTMO_METRIX)
    assert meta["formato_detectado"] == "FTMO_METRIX_CSV"
    assert len(df) == 4

    res = auditar_resumen_fondeo(RUTA_FTMO_METRIX)
    eco = res["resultados_economicos_usd"]
    # Bruto: 250 - 150 + 100 + 202.40 = 402.40
    # Comisiones: -7 - 7 - 3.5 - 7 = -24.50
    # Swap: -2.50 + 0 - 1.20 + 0 = -3.70
    # Neto: 402.40 - 24.50 - 3.70 = 374.20
    assert eco["beneficio_bruto"] == 402.4
    assert eco["comisiones_totales"] == -24.5
    assert eco["swap_total"] == -3.7
    assert eco["beneficio_neto"] == 374.2


def test_adaptador_mt5_xlsx_ignora_balance_orders_deals():
    """Verifica que MT5 XLSX inglés lee solo Positions e ignora balance, Orders y Deals."""
    df, meta = cargar_historial_normalizado(RUTA_MT5_XLSX)
    assert meta["formato_detectado"] == "MT5_REPORTE_XLSX"
    assert meta["filas_leidas"] == 3
    assert meta["filas_ignoradas"] == 1  # la fila 'balance'

    res = auditar_resumen_fondeo(RUTA_MT5_XLSX)
    eco = res["resultados_economicos_usd"]
    # Bruto: 250 - 150 + 202 = 302.00; Comisiones: -21.00; Swap: -3.50; Neto: 277.50
    assert eco["beneficio_bruto"] == 302.0
    assert eco["comisiones_totales"] == -21.0
    assert eco["swap_total"] == -3.5
    assert eco["beneficio_neto"] == 277.5


def test_adaptador_mt5_html_es_ignora_balance_y_ordenes():
    """Verifica que MT5 HTML español lee solo Posiciones e ignora balance y Órdenes."""
    df, meta = cargar_historial_normalizado(RUTA_MT5_HTML)
    assert meta["formato_detectado"] == "MT5_REPORTE_HTML"
    assert meta["filas_leidas"] == 2
    assert meta["filas_ignoradas"] == 1  # la fila 'balance'

    res = auditar_resumen_fondeo(RUTA_MT5_HTML)
    eco = res["resultados_economicos_usd"]
    # Bruto: 200 - 150 = 50.00; Comisiones: -14.00; Swap: -1.00; Neto: 35.00
    assert eco["beneficio_bruto"] == 50.0
    assert eco["comisiones_totales"] == -14.0
    assert eco["swap_total"] == -1.0
    assert eco["beneficio_neto"] == 35.0


def test_auditar_frenos_sin_mae_mfe_no_falla():
    """Verifica que auditar_frenos_y_ganancias responde limpio sin MAE/MFE en FTMO y MT5."""
    for ruta in (RUTA_FTMO_METRIX, RUTA_MT5_XLSX, RUTA_MT5_HTML):
        res = auditar_frenos_y_ganancias(ruta)
        assert res["mae_mfe_disponible"] is False
        assert "operaciones_sin_sl" in res
        assert "ratio_beneficio_riesgo_real" in res
        assert res["operaciones_sin_sl"] >= 0

    assert auditar_frenos_y_ganancias(RUTA_FTMO_METRIX)["operaciones_sin_sl"] == 1
    assert auditar_frenos_y_ganancias(RUTA_MT5_XLSX)["operaciones_sin_sl"] == 1
