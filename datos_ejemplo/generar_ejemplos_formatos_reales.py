"""
Genera 3 archivos de ejemplo que imitan exactamente las exportaciones reales de:
1. FTMO MetriX (.csv con ';' y coma decimal).
2. MetaTrader 5 en inglés (.xlsx con Positions, balance, Orders y Deals).
3. MetaTrader 5 en español (.html con Posiciones, balance y Órdenes).
"""

from pathlib import Path
import openpyxl


CARPETA_EJEMPLOS = Path(__file__).resolve().parent


def generar_ftmo_metrix_csv() -> Path:
    """Crea ejemplo_ftmo_metrix.csv con separador ';' y coma decimal."""
    ruta = CARPETA_EJEMPLOS / "ejemplo_ftmo_metrix.csv"
    lineas = [
        "Ticket;Open;Type;Volume;Symbol;Price;S/L;T/P;Close;Price;Swap;Commissions;Profit;Pips;Duration",
        "501001;2026-02-02 09:15:00;Buy;1,00;EURUSD;1,08200;1,08050;1,08500;2026-02-02 10:30:00;1,08450;-2,50;-7,00;250,00;25,0;01:15:00",
        "501002;2026-02-02 14:10:00;Sell;1,00;EURUSD;1,08400;1,08550;1,08100;2026-02-02 14:45:00;1,08550;0,00;-7,00;-150,00;-15,0;00:35:00",
        "501003;2026-02-03 10:05:00;Buy;0,50;GBPUSD;1,26100;0,00000;1,26500;2026-02-03 12:00:00;1,26300;-1,20;-3,50;100,00;20,0;01:55:00",
        "501004;2026-02-04 14:20:00;Sell;1,00;USDJPY;148,500;148,700;148,100;2026-02-04 15:10:00;148,200;0,00;-7,00;202,40;30,0;00:50:00",
    ]
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return ruta


def generar_mt5_reporte_en_xlsx() -> Path:
    """Crea ejemplo_mt5_reporte_en.xlsx con Positions, balance, Orders y Deals."""
    ruta = CARPETA_EJEMPLOS / "ejemplo_mt5_reporte_en.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Report"

    filas = [
        ["Trade History Report"],
        ["Account:", "100000 USD"],
        [],
        ["Positions"],
        ["Time", "Position", "Symbol", "Type", "Volume", "Price", "S / L", "T / P", "Time", "Price", "Commission", "Swap", "Profit"],
        ["2026.02.02 09:00:00", "900001", "", "balance", "", "", "", "", "", "", "0.00", "0.00", "100 000.00"],
        ["2026.02.02 09:30:00", "900002", "EURUSD", "buy", "1.00", "1.08100", "1.07950", "1.08400", "2026.02.02 11:00:00", "1.08350", "-7.00", "-1.50", "250.00"],
        ["2026.02.02 14:15:00", "900003", "EURUSD", "sell", "1.00", "1.08300", "1.08450", "1.08000", "2026.02.02 14:50:00", "1.08450", "-7.00", "0.00", "-150.00"],
        ["2026.02.03 10:20:00", "900004", "USDJPY", "buy", "1.00", "148.200", "", "148.600", "2026.02.03 12:10:00", "148.500", "-7.00", "-2.00", "202.00"],
        [],
        ["Orders"],
        ["Open Time", "Order", "Symbol", "Type", "Volume", "Price", "S / L", "T / P", "Time", "State"],
        ["2026.02.02 09:30:00", "800001", "EURUSD", "buy", "1.00", "1.08100", "1.07950", "1.08400", "2026.02.02 09:30:00", "filled"],
        [],
        ["Deals"],
        ["Time", "Deal", "Symbol", "Type", "Direction", "Volume", "Price", "Order", "Commission", "Swap", "Profit"],
        ["2026.02.02 11:00:00", "700001", "EURUSD", "sell", "out", "1.00", "1.08350", "800002", "-7.00", "-1.50", "250.00"],
    ]
    for f in filas:
        ws.append(f)

    wb.save(ruta)
    return ruta


def generar_mt5_reporte_es_html() -> Path:
    """Crea ejemplo_mt5_reporte_es.html con Posiciones, balance y Órdenes."""
    ruta = CARPETA_EJEMPLOS / "ejemplo_mt5_reporte_es.html"
    html = """<!DOCTYPE html>
<html lang="es">
<head><meta charset="utf-8"><title>Informe de Operaciones MT5</title></head>
<body>
<table>
  <tr><th colspan="13">Posiciones</th></tr>
  <tr>
    <th>Hora</th><th>Posición</th><th>Símbolo</th><th>Tipo</th><th>Volumen</th>
    <th>Precio</th><th>S / L</th><th>T / P</th><th>Hora</th><th>Precio</th>
    <th>Comisión</th><th>Swap</th><th>Beneficio</th>
  </tr>
  <tr>
    <td>2026.02.05 08:00:00</td><td>600001</td><td></td><td>balance</td><td></td>
    <td></td><td></td><td></td><td></td><td></td>
    <td>0.00</td><td>0.00</td><td>100 000.00</td>
  </tr>
  <tr>
    <td>2026.02.05 09:10:00</td><td>600002</td><td>EURUSD</td><td>compra</td><td>1.00</td>
    <td>1.08500</td><td>1.08350</td><td>1.08800</td><td>2026.02.05 10:40:00</td><td>1.08700</td>
    <td>-7.00</td><td>0.00</td><td>200.00</td>
  </tr>
  <tr>
    <td>2026.02.05 14:30:00</td><td>600003</td><td>EURUSD</td><td>venta</td><td>1.00</td>
    <td>1.08650</td><td>1.08800</td><td>1.08350</td><td>2026.02.05 15:05:00</td><td>1.08800</td>
    <td>-7.00</td><td>-1.00</td><td>-150.00</td>
  </tr>
  <tr><th colspan="13">Órdenes</th></tr>
  <tr>
    <td>2026.02.05 09:10:00</td><td>500001</td><td>EURUSD</td><td>compra</td><td>1.00</td>
    <td>1.08500</td><td>1.08350</td><td>1.08800</td><td>2026.02.05 09:10:00</td><td>ejecutada</td>
    <td>0.00</td><td>0.00</td><td>0.00</td>
  </tr>
</table>
</body>
</html>
"""
    ruta.write_text(html, encoding="utf-8")
    return ruta


if __name__ == "__main__":
    print("Generado:", generar_ftmo_metrix_csv())
    print("Generado:", generar_mt5_reporte_en_xlsx())
    print("Generado:", generar_mt5_reporte_es_html())
