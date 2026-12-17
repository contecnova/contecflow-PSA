# Zonas y conductos de la CMDB (IEC 62443-3-2)

PENDIENTE 54 (09-12-2026), migración 289. Carencia «zonas y conductos en la CMDB» del programa «contecflow como
proveedor» (controles `segmentacion-redes` y `seguridad-redes`; IEC 62443-3-2 ZCR 3, 62443-3-3; decisión del usuario:
SL objetivo configurable por zona).

## 1. Modelo

- **Zona** (`cmdb_zonas`): código, nombre, descripción, responsable y, por cada requisito fundamental de la 62443-3-3
  — FR1 IAC, FR2 UC, FR3 SI, FR4 DC, FR5 RDF, FR6 TRE, FR7 RA — el nivel de seguridad **objetivo** (SL-T) y el
  **alcanzado** (SL-A), de 0 a 4. El objetivo de una zona nueva es `CMDB_ZONA_SL_OBJETIVO_POR_DEFECTO` (2).
- **Conducto** (`cmdb_conductos`): une dos zonas distintas (422 `cmdb_conducto_misma_zona`), con protocolos y puertos,
  si va cifrado y sus SL (objetivo por defecto: el mayor del origen).
- **CI en su zona**: `sd_configuration_items.zona_id`; cada elemento en una sola zona.
- **Brecha** = objetivo − alcanzado por requisito (nunca negativa); «alcanza el objetivo» si no hay brecha.
- Baja lógica: una zona dada de baja deja sus CI sin zona y da de baja sus conductos (con rastro).

## 2. API y pantalla

`/api/v1/cmdb/zonas` con `cmdb.zonas` (dirección y PM): `GET` (zonas con CI, brecha y conductos; CI sin zona),
`PUT/DELETE /{codigo}` (zona), `PUT/DELETE /conductos/{codigo}`, `PUT /cis/{codigo}` (zona de un CI o ninguna). Todo
por código. Pantalla: CMDB › pestaña **Zonas y conductos** (`components/cmdb/ZonasYConductos.tsx`, kit), con los
requisitos fundamentales traducidos (es/en/zh).

## 3. GRC

- **Auditoría:** `CREATE`/`UPDATE`/`DELETE` en `cmdb_zonas` y `cmdb_conductos`; `ZONE_ASSIGN` en
  `sd_configuration_items`.
- **RGPD:** solo el responsable de la zona (dato laboral).
- **Privilegios:** `cmdb.zonas`. Zonas y conductos son fichas enlazables a documentos (`cmdb_zona`, `cmdb_conducto`),
  para colgar diagramas y evidencias.
- **BPM:** proceso `cmdb_zones_conduits` (docs/BPM.md §17).

`GET /cmdb/zonas/{codigo}/cis` (`cmdb.zonas`, tope 500) da los CI de una zona: en la pantalla se abren pulsando su número. El
elemento que se asigna a una zona se busca por nombre (PENDIENTE 88).

## 4. Límites

- El SL alcanzado lo declara quien evalúa (no se mide solo); la evidencia es el documento enlazado y la auditoría.
- Las zonas de la CMDB no se enlazan aún con las «zonas del alcance» de un programa de Certificaciones.
