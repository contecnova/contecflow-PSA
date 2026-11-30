"""Índice de conocimiento común y preguntas con cita (F2 del gestor documental, 30-11-2026).

Manual técnico: docs/DOCUMENTOS.md §15-§24. Propuesta: docs/propuestas/GESTOR_DOCUMENTAL.md (D3, D5,
D6, D8, D9). El nombre «conocimiento» es solo de código; en pantalla es «Documentos» (D15).

- `vectores`: el ÚNICO servicio de vectores de contecflow (local por defecto o por proveedor de IA).
- `vectores_pg`: texto completo (tsvector) y pgvector en PostgreSQL, con degradación sin ellos.
- `extraer` / `trocear`: texto con página, párrafo y hoja; fragmentos que no cruzan página.
- `fuentes/`: un adaptador por fuente (hoy `documento`; KB, wiki, lecciones y cuaderno en F4), cada
  uno con su predicado de permisos, el mismo que su pantalla.
- `indice`: indexado incremental y atómico, reintento y reindexado por empresa (en cola).
- `eventos`: suscriptor de los eventos de F1 (`documentos/eventos.py`).
- `buscar`: búsqueda híbrida con el filtro de permisos ANTES de ordenar.
- `preguntar`: respuesta con cita, abstención, D6 (IA local o solo extractos), límites y gasto.
- `salud`, `rgpd`, `ajustes`, `proveedores`.

No se fusiona con el motor analítico (D9): uno cita texto, el otro calcula cifras con recibo;
Nexus elige herramienta y puede usar las dos en el mismo mensaje.
"""
