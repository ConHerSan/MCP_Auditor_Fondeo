# Reglas del Proyecto: MCP_Auditor_Fondeo

Este archivo define las reglas obligatorias que cualquier asistente de IA o desarrollador debe respetar al trabajar en este repositorio.

## 1. Idioma obligatorio
- Todo el código (nombres de variables, funciones, parámetros, comentarios y docstrings), la documentación, los mensajes de error y las respuestas deben redactarse **exclusivamente en español**, con lenguaje sencillo y directo.

## 2. Seguridad estricta: 100% SOLO LECTURA
- Este servidor MCP es **estrictamente de solo lectura**.
- Está **terminantemente prohibido** añadir funciones de ejecución de órdenes, modificación de posiciones, gestión de cuentas en vivo o cualquier conexión de escritura hacia brókers (incluyendo MetaTrader 5 u otros).
- Las herramientas solo leen archivos locales (CSV/Excel) y devuelven cálculos estadísticos.

## 3. Ahorro de tokens (principio fundamental)
- **Ninguna herramienta MCP puede devolver tablas crudas** de cientos de filas ni el contenido completo de un CSV.
- Todo el procesamiento pesado (lectura, limpieza, agrupaciones, simulaciones Montecarlo y filtros) se ejecuta en **Python local** dentro de `motor/`.
- Cada herramienta MCP debe devolver únicamente un **resumen compacto en formato JSON limpio**, redondeado a 2 decimales, e incluir siempre el bloque `"ahorro_tokens"` indicando cuántas filas se procesaron localmente y la comparación de tamaño frente al archivo original.

## 4. Estructura del proyecto
- `motor/`: lógica matemática y cuantitativa pura (independiente de MCP, fácil de entender y probar).
- `datos_ejemplo/`: scripts generadores e historiales ficticios para pruebas y demostraciones.
- `pruebas/`: tests automáticos con `pytest`.
- `docs/`: material de estudio y guías en lenguaje sencillo.
- `servidor_mcp.py`: conector oficial usando `FastMCP` del SDK `mcp` por transporte `stdio`.
