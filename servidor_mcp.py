"""
Servidor MCP oficial de SOLO LECTURA para auditar cuentas de fondeo.

Conecta las 5 herramientas cuantitativas de `motor/auditor_fondeo.py`
mediante MCPServer por transporte estándar (stdio). Acepta archivos .csv, .xlsx
y .html/.htm de FTMO MetriX, MetaTrader 5 (inglés/español) y formato interno.
"""

from typing import Optional
from mcp.server.mcpserver import MCPServer

from motor.auditor_fondeo import (
    auditar_resumen_fondeo as _auditar_resumen_fondeo,
    detectar_horas_y_dias_toxicos as _detectar_horas_y_dias_toxicos,
    auditar_frenos_y_ganancias as _auditar_frenos_y_ganancias,
    simular_montecarlo_fondeo as _simular_montecarlo_fondeo,
    simular_filtro_que_pasaria_si as _simular_filtro_que_pasaria_si,
)

mcp = MCPServer("Auditor_Fondeo_Solo_Lectura")


@mcp.tool()
def auditar_resumen_fondeo(
    ruta_archivo: str,
    capital_inicial: float = 100000.0,
    limite_diario_pct: float = 5.0,
    limite_total_pct: float = 10.0,
    reparto_trader_pct: float = 80.0,
) -> dict:
    """Calcula el resumen general de la cuenta de fondeo (solo lectura). Acepta .csv, .xlsx y .html/.htm de FTMO MetriX, MetaTrader 5 (inglés/español) y formato interno."""
    return _auditar_resumen_fondeo(
        ruta_archivo=ruta_archivo,
        capital_inicial=capital_inicial,
        limite_diario_pct=limite_diario_pct,
        limite_total_pct=limite_total_pct,
        reparto_trader_pct=reparto_trader_pct,
    )


@mcp.tool()
def detectar_horas_y_dias_toxicos(ruta_archivo: str) -> dict:
    """Detecta las horas y días de la semana con peor rendimiento neto. Acepta .csv, .xlsx y .html/.htm de FTMO MetriX, MetaTrader 5 (inglés/español) y formato interno."""
    return _detectar_horas_y_dias_toxicos(ruta_archivo=ruta_archivo)


@mcp.tool()
def auditar_frenos_y_ganancias(
    ruta_archivo: str,
    umbral_proteccion_pips: float = 6.0,
) -> dict:
    """Analiza MAE/MFE (o SL, medias y ratio R:R en historiales reales sin MAE/MFE). Acepta .csv, .xlsx y .html/.htm de FTMO MetriX, MetaTrader 5 (inglés/español) y formato interno."""
    return _auditar_frenos_y_ganancias(
        ruta_archivo=ruta_archivo,
        umbral_proteccion_pips=umbral_proteccion_pips,
    )


@mcp.tool()
def simular_montecarlo_fondeo(
    ruta_archivo: str,
    capital_inicial: float = 100000.0,
    limite_diario_pct: float = 5.0,
    limite_total_pct: float = 10.0,
    simulaciones: int = 10000,
    semilla: int = 42,
) -> dict:
    """Simula miles de escenarios Montecarlo para estimar el riesgo de quiebra. Acepta .csv, .xlsx y .html/.htm de FTMO MetriX, MetaTrader 5 (inglés/español) y formato interno."""
    return _simular_montecarlo_fondeo(
        ruta_archivo=ruta_archivo,
        capital_inicial=capital_inicial,
        limite_diario_pct=limite_diario_pct,
        limite_total_pct=limite_total_pct,
        simulaciones=simulaciones,
        semilla=semilla,
    )


@mcp.tool()
def simular_filtro_que_pasaria_si(
    ruta_archivo: str,
    horas_excluidas: Optional[list[int]] = None,
    max_ops_dia: Optional[int] = None,
) -> dict:
    """Simula el resultado neto excluyendo horas tóxicas o limitando operaciones por día. Acepta .csv, .xlsx y .html/.htm de FTMO MetriX, MetaTrader 5 (inglés/español) y formato interno."""
    return _simular_filtro_que_pasaria_si(
        ruta_archivo=ruta_archivo,
        horas_excluidas=horas_excluidas,
        max_ops_dia=max_ops_dia,
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
