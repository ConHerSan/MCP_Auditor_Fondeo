"""
Generador de historial ficticio realista de trading para pruebas y estudio.

Crea un archivo CSV con 150 operaciones de EURUSD simulando una cuenta de fondeo
(tipo FTMO de 100.000 USD), incluyendo dos defectos reales intencionados:
1. Franja horaria tóxica (14:00 a 15:59): mayoría de operaciones perdedoras.
2. Operaciones que llegaron a +8 / +10 pips a favor (MFE alto) pero acabaron en SL.
"""

from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
import pandas as pd


def generar_historial_demo(ruta_salida: Path, total_ops: int = 150, semilla: int = 42) -> Path:
    """Genera el CSV de ejemplo con 150 operaciones realistas de EURUSD."""
    rng = np.random.default_rng(semilla)

    fecha_inicio = datetime(2026, 1, 5, 8, 0, 0)
    filas = []

    # Horas habituales de operativa (incluyendo la franja tóxica 14 y 15)
    horas_posibles = [8, 9, 10, 11, 12, 13, 14, 15, 16, 17]
    prob_horas = [0.10, 0.12, 0.12, 0.10, 0.08, 0.08, 0.12, 0.12, 0.08, 0.08]

    dia_actual = fecha_inicio
    ops_en_dia = 0
    max_ops_por_dia = int(rng.integers(2, 6))

    for i in range(total_ops):
        if ops_en_dia >= max_ops_por_dia:
            # Avanzar al siguiente día laborable (lunes a viernes)
            dia_actual += timedelta(days=1)
            while dia_actual.weekday() >= 5:
                dia_actual += timedelta(days=1)
            ops_en_dia = 0
            max_ops_por_dia = int(rng.integers(2, 6))

        hora = int(rng.choice(horas_posibles, p=prob_horas))
        minuto = int(rng.integers(0, 60))
        apertura = dia_actual.replace(hour=hora, minute=minuto, second=0)
        duracion_min = int(rng.integers(15, 180))
        cierre = apertura + timedelta(minutes=duracion_min)

        direccion = str(rng.choice(["BUY", "SELL"]))
        lotes = float(rng.choice([0.5, 1.0, 1.5]))
        precio_entrada = round(float(rng.uniform(1.0750, 1.0950)), 5)

        sl_pips = 15.0
        tp_pips = 30.0

        # Problema 1: franja horaria tóxica (14:00 - 15:59) con ~78% de pérdidas
        if hora in (14, 15):
            es_ganadora = rng.random() < 0.22
        else:
            es_ganadora = rng.random() < 0.56

        if es_ganadora:
            # Operación ganadora (llega a TP o cierre parcial positivo)
            pips_brutos = round(float(rng.choice([tp_pips, 22.0, 25.0, tp_pips])), 2)
            mae_pips = round(float(rng.uniform(1.5, 9.5)), 2)
            mfe_pips = round(float(pips_brutos + rng.uniform(0.5, 5.0)), 2)
        else:
            # Operación perdedora: algunas llegan a +8 / +11 pips a favor antes de caer a SL
            pips_brutos = -sl_pips
            mae_pips = round(float(sl_pips + rng.uniform(0.0, 1.5)), 2)
            if rng.random() < 0.42:
                # Problema 2: estuvo muy a favor (+8 a +11.5 pips) y acabó en SL
                mfe_pips = round(float(rng.uniform(8.0, 11.5)), 2)
            else:
                mfe_pips = round(float(rng.uniform(0.5, 5.0)), 2)

        # Calcular precio de salida coherente con EURUSD (1 pip = 0.0001)
        signo = 1.0 if direccion == "BUY" else -1.0
        precio_salida = round(precio_entrada + signo * pips_brutos * 0.0001, 5)

        # En EURUSD, 1 lote estándar equivale a ~10 USD por pip
        valor_pip_usd = lotes * 10.0
        beneficio_bruto_usd = round(pips_brutos * valor_pip_usd, 2)
        comision_usd = round(-7.0 * lotes, 2)  # 7 USD ida y vuelta por lote
        beneficio_neto_usd = round(beneficio_bruto_usd + comision_usd, 2)

        filas.append({
            "ticket": 100001 + i,
            "fecha_apertura": apertura.strftime("%Y-%m-%d"),
            "hora_apertura": apertura.strftime("%H:%M:%S"),
            "fecha_cierre": cierre.strftime("%Y-%m-%d %H:%M:%S"),
            "simbolo": "EURUSD",
            "direccion": direccion,
            "lotes": lotes,
            "precio_entrada": precio_entrada,
            "precio_salida": precio_salida,
            "sl_pips": sl_pips,
            "tp_pips": tp_pips,
            "pips_brutos": pips_brutos,
            "comision_usd": comision_usd,
            "beneficio_bruto_usd": beneficio_bruto_usd,
            "beneficio_neto_usd": beneficio_neto_usd,
            "mae_pips": mae_pips,
            "mfe_pips": mfe_pips,
        })
        ops_en_dia += 1

    df = pd.DataFrame(filas)
    ruta_salida.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(ruta_salida, index=False, encoding="utf-8")
    return ruta_salida


if __name__ == "__main__":
    destino = Path(__file__).resolve().parent / "historial_demo_ftmo_150_ops.csv"
    archivo = generar_historial_demo(destino)
    print(f"Historial ficticio generado correctamente en: {archivo}")
