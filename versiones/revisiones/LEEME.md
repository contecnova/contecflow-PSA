# Revisiones independientes de versión

Un fichero `<versión>.json` por versión, escrito por `setup.bat release revisar <versión>` (o
`./setup.sh release revisar`, `make release-revisar`) y confirmado por **quien revisa**, que no puede
haber escrito, coescrito ni confirmado ningún commit de la versión. Contenido: revisor, fecha, rango de
commits (desde la última etiqueta), autores, resultado (`aprobada` | `rechazada`) y notas.

`scripts/release.py publicar` no publica sin una revisión aprobada del mismo rango y sin cambios
posteriores. No se editan a mano. Ver docs/seguridad/ciclo_de_desarrollo_seguro.md.
