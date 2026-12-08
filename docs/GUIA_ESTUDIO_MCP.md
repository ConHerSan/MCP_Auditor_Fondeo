# Guía de Estudio: MCP_Auditor_Fondeo

Esta guía explica de forma sencilla cómo funciona tu servidor MCP local de **solo lectura** para auditar cuentas de fondeo.

## 1. ¿Qué hace cada archivo del proyecto?

- **`AGENTS.md`**: Son las reglas del proyecto. Obliga a que todo esté en español, prohíbe cualquier conexión de escritura con brókers y exige devolver resúmenes compactos para ahorrar tokens.
- **`servidor_mcp.py`**: Es la puerta de entrada. Usa `FastMCP` para exponer 5 herramientas que la IA puede llamar por consola (`stdio`). No hace cálculos pesados; solo recibe la petición y llama al motor.
- **`motor/auditor_fondeo.py`**: Es el cerebro matemático. Lee el archivo CSV con `pandas` y `numpy`, calcula métricas de fondeo, horas tóxicas, MAE/MFE, Montecarlo y filtros, y devuelve un diccionario JSON pequeño.
- **`datos_ejemplo/generar_ejemplo_fondeo.py`**: Script que fabrica un historial ficticio realista de 150 operaciones de EURUSD con dos fallos intencionados para probar el auditor.
- **`datos_ejemplo/historial_demo_ftmo_150_ops.csv`**: El archivo de ejemplo generado con 150 operaciones.
- **`pruebas/test_auditor.py`**: Pruebas automáticas con `pytest` que verifican que las 5 herramientas calculan bien y que el servidor MCP arranca sin errores.
- **`requirements.txt`**: Lista exacta de librerías instaladas en `.venv`.

## 2. ¿Cómo viaja una pregunta desde la IA hasta tu Python?

1. **Tú preguntas a la IA**: *"Audita mi historial y dime si tengo horas tóxicas"*.
2. **La IA elige la herramienta**: Envía una petición ligera en JSON por `stdio` hacia `servidor_mcp.py` (por ejemplo, llamando a `detectar_horas_y_dias_toxicos`).
3. **El servidor pasa el testigo al motor**: `servidor_mcp.py` llama a la función equivalente en `motor/auditor_fondeo.py`.
4. **Python local hace el trabajo pesado**: Lee las 150 filas (o miles) en tu PC, agrupa por horas y calcula el resultado neto. **La IA nunca ve la tabla cruda.**
5. **Respuesta compacta**: El motor devuelve solo unas pocas líneas en JSON con los resultados redondeados a 2 decimales y el bloque `ahorro_tokens`.

## 3. Configuración JSON para Antigravity o Claude Desktop

Copia y pega este bloque en tu archivo de configuración MCP (por ejemplo `claude_desktop_config.json` o la configuración de servidores MCP en Antigravity):

```json
{
  "mcpServers": {
    "auditor-fondeo": {
      "command": "c:\\Conrado\\Antigravity\\MCP_Auditor_Fondeo\\.venv\\Scripts\\python.exe",
      "args": [
        "c:\\Conrado\\Antigravity\\MCP_Auditor_Fondeo\\servidor_mcp.py"
      ]
    }
  }
}
```

## 4. Cómo exportar tu historial real (FTMO MetriX y MetaTrader 5)

- **Desde FTMO MetriX:** Entra en tu cuenta dentro del panel de FTMO, ve a la tabla de historial de operaciones (*Trading Journal / History*) y pulsa en **Exportar CSV** (o Excel). El adaptador detecta automáticamente si usa punto y coma `;` y coma decimal.
- **Desde MetaTrader 5:** Abre la pestaña **Historial** en la parte inferior, haz clic derecho sobre las operaciones, asegúrate de estar en la vista **Posiciones** (o elige **Informe -> Open XML (MS Office Excel)** o **HTML**). El adaptador leerá únicamente la sección *Positions / Posiciones* e ignorará *Orders*, *Deals* y filas de *balance*.
