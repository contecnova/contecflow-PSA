"""Flujo de la pregunta en lenguaje natural (F2, docs/MOTOR_ANALITICO.md §11).

`flujo.py` es la máquina de estados (entendiendo → aclarar | consultando → verificando →
dibujando → respuesta), síncrona y sin LangGraph; emite eventos que la API sirve por SSE
o consume enteros. `ia.py` llama al proveedor de IA de la empresa por `call_ai` (gobierno,
guardarraíles y gasto). `contexto.py` y `prompts.py` montan lo que ve el modelo (solo lo
que la persona puede consultar). `aclarar.py`, `verificacion.py`, `limites.py` y
`conversaciones.py` completan el flujo.
"""
