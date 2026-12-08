# MCP_Auditor_Fondeo

> **English summary:** Local, 100% read-only MCP (Model Context Protocol) server for auditing trading and prop-firm accounts (FTMO MetriX, MetaTrader 5 `.xlsx`/`.html`). All heavy math runs locally in Python (`pandas`, `numpy`), returning compact JSON summaries that reduce token usage by **96%–98%**.

Servidor **MCP local, 100% de solo lectura**, diseñado para auditar historiales de trading y cuentas de fondeo (como **FTMO** y **MetaTrader 5**) reduciendo entre un **96 % y un 98 %** el consumo de tokens frente a enviar el archivo completo a la IA.

---

## Ahorro real de tokens medido

Sobre el historial de demostración de **150 operaciones** (`datos_ejemplo/historial_demo_ftmo_150_ops.csv`, **18 735 bytes**):

| Herramienta MCP | Tamaño CSV original | Respuesta JSON compacta | Ahorro de tokens |
| :--- | :---: | :---: | :---: |
| `auditar_resumen_fondeo` | 18 735 bytes | 606 bytes | **96,77 %** |
| `detectar_horas_y_dias_toxicos` | 18 735 bytes | 519 bytes | **97,23 %** |
| `auditar_frenos_y_ganancias` | 18 735 bytes | 353 bytes | **98,12 %** |
| `simular_montecarlo_fondeo` | 18 735 bytes | 352 bytes | **98,12 %** |
| `simular_filtro_que_pasaria_si` | 18 735 bytes | 262 bytes | **98,60 %** |

---

## Las 5 herramientas MCP incluidas

1. **`auditar_resumen_fondeo`**: calcula beneficio bruto, comisiones, swap, beneficio neto, tasa de acierto, factor de beneficio, peor día y máximo drawdown frente a los límites de fondeo.
2. **`detectar_horas_y_dias_toxicos`**: agrupa por hora y día de la semana para localizar exactamente cuándo pierde dinero la cuenta.
3. **`auditar_frenos_y_ganancias`**: analiza MAE/MFE (operaciones que estuvieron a favor y acabaron en Stop Loss). Si el historial real no incluye MAE/MFE, audita operaciones sin SL, medias ganancia/pérdida y ratio beneficio/riesgo real.
4. **`simular_montecarlo_fondeo`**: ejecuta 10 000 simulaciones aleatorias sobre tus operaciones reales para estimar la probabilidad de ser rentable y el riesgo de romper el límite de pérdida total.
5. **`simular_filtro_que_pasaria_si`**: simula qué habría ocurrido excluyendo horas tóxicas o limitando el número máximo de operaciones por día.

### Formatos reales soportados automáticamente
- **FTMO MetriX**: `.csv` / `.xlsx` (detecta separador `;` o `,` y decimales con coma o punto).
- **MetaTrader 5**: informes oficiales en `.xlsx` (Open XML) y `.html`/`.htm` tanto en **inglés** como en **español** (lee solo la sección `Positions`/`Posiciones` e ignora `balance`, `Orders`/`Órdenes` y `Deals`).
- **Formato interno estándar**: `.csv` de ejemplo incluido en `datos_ejemplo/`.

---

## Instalación rápida en 4 pasos

1. **Clona o descarga el repositorio:**
   ```bash
   git clone https://github.com/ConHerSan/MCP_Auditor_Fondeo.git
   cd MCP_Auditor_Fondeo
   ```

2. **Crea el entorno virtual `.venv`:**
   ```bash
   python -m venv .venv
   ```

3. **Instala las dependencias:**
   ```bash
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

4. **Conecta el servidor MCP en Antigravity o Claude Desktop** añadiendo este bloque a tu configuración MCP (sustituye `<RUTA_A_TU_CARPETA>` por la ruta real en tu equipo):
   ```json
   {
     "mcpServers": {
       "auditor-fondeo": {
         "command": "<RUTA_A_TU_CARPETA>\\.venv\\Scripts\\python.exe",
         "args": [
           "<RUTA_A_TU_CARPETA>\\servidor_mcp.py"
         ]
       }
     }
   }
   ```

---

## Pruébalo en 1 minuto

Copia y pega este prompt en tu asistente MCP usando el archivo de ejemplo incluido:

> *"Usa únicamente las herramientas del servidor MCP auditor-fondeo para auditar `datos_ejemplo/historial_demo_ftmo_150_ops.csv`. Dime si la cuenta pasa FTMO, cuál es su riesgo real en Montecarlo, qué horas son tóxicas y cuánto ahorraría en tokens."*

---

## Aviso legal y de seguridad

- **100 % Solo Lectura:** este servidor no ejecuta órdenes, no modifica posiciones y no se conecta a ningún bróker ni cuenta en vivo.
- **Uso educativo y analítico:** los resultados estadísticos y simulaciones Montecarlo no constituyen asesoramiento financiero ni garantía de resultados futuros.

Licencia: [MIT](LICENSE) — © 2026 ConHerSan.
