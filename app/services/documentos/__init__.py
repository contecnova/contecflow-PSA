"""Gestor documental (F1, 30-11-2026; docs/DOCUMENTOS.md, propuesta docs/propuestas/GESTOR_DOCUMENTAL.md).

Sobre el módulo Documentos de siempre (`documents`, `document_versions`, `document_permissions`):

- `carpetas`: árbol con ruta materializada, raíz por empresa y carpetas de ficha.
- `permisos`: herencia por carpeta con excepciones (denegar, cortar la herencia) y el predicado
  SQL único `legibles` (contrato de F2).
- `concesiones`: dar y quitar permisos de carpeta.
- `tipos`: tipos documentales por empresa con metadatos (es/en/zh) y políticas.
- `versiones`: estados (borrador, en aprobación, vigente, obsoleto) con el motor de aprobaciones.
- `papelera`: tirar, restaurar y purgar, con el bloqueo legal por delante.
- `enlaces`: documento ↔ ficha (D13).
- `servicio`: mover, clasificar (D6), tipo y metadatos, mi acceso.
- `eventos`: enganches para el índice de conocimiento (F2).
- `trabajos`: disposición al fin de la retención, purga de la papelera y revisión periódica.
- `rgpd`: copia y supresión de concesiones.
- `adjuntos` (D-27, 01-12-2026, migración 257; docs/DOCUMENTOS.md §28): documentos propiedad de un módulo
  (`documents.modulo`): los adjuntos de gastos, cuaderno, chats, portal del cliente y proveedores, con su almacén
  (`document_versions.almacen`), su tipo de sistema, su vista por módulo y el barrido de huérfanos.

La reserva (check-out) sigue en `app/services/reserva_de_documentos.py` y el CRUD de siempre en
`app/services/documents_service.py` (se integran; no se han movido para no romper sus llamadores).
"""
