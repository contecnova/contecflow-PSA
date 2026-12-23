# UAT · Analítica y BI (área BI)

**Alcance.** Grupo «Analítica y BI» del menú lateral: panel ejecutivo y detalle analítico de proyecto, «Preguntar a los datos», métricas y su catálogo, capa semántica (entidades, relaciones, glosario, frescura del almacén, ejemplos validados), informes (galería, explorador, plantillas, guardados y programados), constructor de informes sobre métricas certificadas, predicciones, alertas (operativas e inteligentes), EVM, carteras de proyectos y propuestas de cartera, burnup y velocidad, flujo acumulado, riesgo del proyecto, exportación de datos, plataforma de datos y gobierno del dato.

**Roles y accesos.** Panel ejecutivo, Predicciones, EVM, Cartera, Burnup y velocidad, Flujo acumulado y Riesgo del proyecto: admin y pm. «Preguntar a los datos», «Métricas», «Informes» (constructor) y «Propuestas de cartera»: personal interno (admin, pm, team_lead, hr, employee). Catálogo de métricas y capa semántica: admin y pm (certificar métricas, retirar columnas y operaciones del catálogo: solo admin; la certificación la hace otra persona distinta de quien creó la métrica). Alertas y Exportación de datos: admin, pm y hr. «Informes programados»: quien tiene permiso de programar informes. Plataforma de datos y Gobierno del dato: solo admin. Un externo (subcontractor) no ve ninguna de estas pantallas. Usuarios de la demo: admin (superadmin), ana.torres y carlos.ruiz (pm), luis.vega, marta.gil, sara.lope, diego.mora, elena.pardo (employee), rrhh@example.com (hr).

**Convenciones comunes.** «Auditoría» = Ajustes › Auditoría: debe existir la entrada con la acción, el recurso por su nombre y el usuario, sin identificadores técnicos. Ninguna pantalla muestra UUID ni ids; las claves de métrica y entidad que se enseñan son códigos legibles que el propio catálogo define. Los datos que salen de las respuestas analíticas respetan el alcance de datos de quien pregunta. Quien no tiene permiso ve «Acceso denegado — No tienes permiso para acceder a esta ruta.» y el menú no ofrece la entrada.

## Resumen

| Pantalla | Casos |
|---|---|
| Panel ejecutivo (/executive) | UAT-BI-001 a UAT-BI-004, UAT-BI-082 |
| Preguntar a los datos (/preguntar) | UAT-BI-005 a UAT-BI-012 |
| Métricas (/metricas) | UAT-BI-013 a UAT-BI-019, UAT-BI-191 |
| Capa semántica (/metricas/catalogo) | UAT-BI-020 a UAT-BI-025 |
| Informes (/reports) | UAT-BI-026 a UAT-BI-031 |
| Constructor de informes (/informes) | UAT-BI-032 a UAT-BI-036 |
| Predicciones (/predictions) | UAT-BI-037 a UAT-BI-039 |
| Alertas (/alerts) | UAT-BI-040 a UAT-BI-046 |
| EVM — Valor ganado (/evm) | UAT-BI-047 a UAT-BI-049, UAT-BI-081 |
| Cartera de proyectos (/portfolio) | UAT-BI-050 a UAT-BI-053 |
| Propuestas de cartera (/portfolio/intake) | UAT-BI-054 a UAT-BI-057 |
| Burnup y velocidad (/sprint-charts) | UAT-BI-058 a UAT-BI-059 |
| Flujo acumulado (/cumulative-flow) | UAT-BI-060 a UAT-BI-062 |
| Riesgo del proyecto (/risk-scores) | UAT-BI-063 a UAT-BI-065 |
| Exportación de datos (/exports) | UAT-BI-066 a UAT-BI-069 |
| Plataforma de datos (/data-platform) | UAT-BI-070 a UAT-BI-073 |
| Gobierno del dato (/data-governance) | UAT-BI-074 a UAT-BI-078 |
| Idioma y rendimiento del grupo | UAT-BI-079 a UAT-BI-080 |
| Todo se abre, se edita y se enlaza | UAT-BI-083 a UAT-BI-086 |

Total de casos: 86.

## Panel ejecutivo (/executive)

### UAT-BI-001 · Ver los indicadores del panel ejecutivo
- **Ruta:** `/executive` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** demo con proyectos activos y oportunidades.
- **Pasos:**
  1. Abrir «Panel ejecutivo» (subtítulo «Indicadores clave de la empresa»).
  2. Leer las tarjetas «Coste · Mes en curso», «Horas · Mes en curso», «Margen medio», «Pipeline ponderado» y «Proyectos activos».
  3. Revisar la tabla de proyectos con «Proyecto», «Estado», «Riesgo», «Presupuesto consumido» y «Avance».
- **Esperado:**
  - Las cifras tienen formato de moneda, horas y porcentaje, sin «NaN». Proyectos activos coincide con el número de proyectos activos de «Proyectos».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-002 · Abrir el detalle analítico de un proyecto y exportarlo
- **Ruta:** `/executive` y `/projects/:id/analytics` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** panel ejecutivo con proyectos.
- **Pasos:**
  1. En «Estado de proyectos», pulsar el nombre de un proyecto (es un enlace a su análisis).
  2. Ver «Detalle del proyecto» con «Margen actual», «Ingresos» y «Coste», y la tabla de imputaciones por «Persona» y «Horas».
  3. Seleccionar una persona y revisar su tendencia.
  4. Pulsar «Exportar miembros (CSV)», «Exportar tendencia (CSV)» y «PDF».
  5. Pulsar «Volver al panel ejecutivo».
- **Esperado:**
  - Se descargan los dos CSV y el PDF con el nombre del proyecto (sin identificadores). Sin selección: «Selecciona una persona para ver su tendencia.»; sin datos: «Sin datos de imputaciones por persona.». Vuelve al panel.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-003 · Panel ejecutivo sin datos
- **Ruta:** `/executive` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** empresa nueva sin proyectos ni oportunidades.
- **Pasos:**
  1. Abrir «Panel ejecutivo».
- **Esperado:**
  - «No hay datos para el período seleccionado.» con estado vacío y sin errores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-082 · Resumen ejecutivo con métricas sin certificar
- **Ruta:** `/executive` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** sin proveedor de IA y con «Proyectos activos» en borrador (editada por la empresa: desde el PENDIENTE 102 las de serie vienen certificadas).
- **Pasos:**
  1. Abrir «Panel ejecutivo» y leer «Resumen ejecutivo IA».
  2. Certificar «Proyectos activos» y pulsar el botón de regenerar.
- **Esperado:**
  - Primero dice que no hay cifras que resumir; nunca «0 proyectos».
  - Después cuenta los proyectos en curso y nada más.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-004 · Acceso denegado al panel ejecutivo
- **Ruta:** `/executive` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión de luis.vega.
- **Pasos:**
  1. Comprobar que el menú no ofrece «Panel ejecutivo».
  2. Escribir `/executive` y también la dirección del detalle analítico de un proyecto.
- **Esperado:**
  - «Acceso denegado» en ambas; los datos no se cargan.
- **Resultado:** ☐ OK ☐ KO — notas:

## Preguntar a los datos (/preguntar)

### UAT-BI-005 · Hacer una pregunta y ver una respuesta gobernada
- **Ruta:** `/preguntar` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** métricas certificadas en la demo.
- **Pasos:**
  1. Abrir «Preguntar a los datos» (subtítulo «Pregunta en lenguaje natural y obtén cifras gobernadas…») y leer «Pregunta a los datos de tu empresa».
  2. Pulsar uno de los «Ejemplos» o escribir en «Tu pregunta» una pregunta como «horas por mes» y pulsar «Preguntar».
  3. Leer la respuesta: texto, gráfico, tabla «Resultado de la consulta» y «De dónde sale el dato».
  4. Comprobar la marca «Métrica certificada» si la métrica lo está.
- **Esperado:**
  - La respuesta muestra cifras con su origen; la tabla corresponde al gráfico; la conversación aparece en la lista de la izquierda con su título. «Intro» envía y «Mayús+Intro» hace nueva línea. Queda registrada en la auditoría de «Métricas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-006 · Recibo verificable de una respuesta
- **Ruta:** `/preguntar` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** una respuesta obtenida.
- **Pasos:**
  1. Abrir el recibo de la respuesta (ventana «Recibo verificable»).
  2. Leer origen, motor, frescura, alcance y huella de los datos.
  3. Pulsar «Cerrar».
- **Esperado:**
  - La ventana acredita cómo se obtuvo el número («Acredita cómo se obtuvo el número: origen, motor y frescura, alcance y huella de los datos») y no muestra consultas internas ni identificadores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-007 · Pregunta ambigua: aclaraciones
- **Ruta:** `/preguntar` · **Rol:** employee (sara.lope) · **Tipo:** funcional
- **Precondición:** pregunta poco precisa.
- **Pasos:**
  1. Preguntar algo ambiguo («ventas»).
  2. Escribir la aclaración en «Escríbelo aquí» y pulsar «Preguntar con esto».
  3. Repetir y pulsar «Contesta igual».
- **Esperado:**
  - Con aclaración la respuesta usa lo indicado; con «Contesta igual» responde con la interpretación más probable y la dice en el texto, sin volver a preguntar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-008 · Valorar una respuesta y guardarla como ejemplo validado
- **Ruta:** `/preguntar` · **Rol:** pm y admin · **Tipo:** funcional
- **Precondición:** una respuesta obtenida.
- **Pasos:**
  1. Pulsar «Respuesta útil» y ver «Gracias por tu valoración»; comprobar que los dos botones de valoración quedan bloqueados.
  2. En otra respuesta pulsar «Respuesta mejorable», escribir «¿Qué ha fallado? (opcional)» y enviar.
  3. Como admin pulsar guardar como ejemplo, leer «Guardar como ejemplo validado» y confirmar.
- **Esperado:**
  - Avisos «Gracias por tu valoración» y «Ejemplo guardado»; el ejemplo aparece en Capa semántica › «Ejemplos validados». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-009 · Preguntas de seguimiento y «¿Por qué ha cambiado?»
- **Ruta:** `/preguntar` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** respuesta con una métrica aditiva (por ejemplo horas).
- **Pasos:**
  1. Pulsar una de las «Preguntas de seguimiento».
  2. Pulsar «¿Por qué ha cambiado?», elegir «Desglosar por» una dimensión y pulsar «Explicar el cambio».
  3. Ordenar la tabla «Contribución por valor».
- **Esperado:**
  - Se ven «Total del periodo anterior», «Total del periodo reciente», «Diferencia» y por valor «Periodo anterior», «Periodo reciente», «Diferencia» y «Aporte al cambio». Para una media o un ratio se avisa de que el aporte no se puede repartir.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-010 · Elegir motor de consulta y detener una pregunta
- **Ruta:** `/preguntar` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Cambiar «Motor de consulta» entre sus opciones y repetir la misma pregunta.
  2. Lanzar una pregunta y pulsar «Detener».
- **Esperado:**
  - Las cifras son iguales con cualquier motor; la respuesta indica el motor usado. «Detener» cancela y permite preguntar de nuevo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-011 · Conversaciones: buscar, abrir, nueva y borrar
- **Ruta:** `/preguntar` · **Rol:** employee (diego.mora) · **Tipo:** funcional
- **Precondición:** varias conversaciones.
- **Pasos:**
  1. Escribir en «Buscar conversación» parte de un título.
  2. Abrir una conversación y pulsar «Nueva conversación».
  3. Pulsar «Borrar la conversación» y confirmar «Borrar la conversación — Se borrarán la conversación y sus preguntas (salvo lo que esté bajo bloqueo legal). ¿Continuar?».
- **Esperado:**
  - La lista se filtra; la borrada desaparece con «Conversación borrada» (salvo preguntas bajo bloqueo legal). Cada persona solo ve sus conversaciones. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-012 · Pregunta con datos fuera de alcance o sin resultados
- **Ruta:** `/preguntar` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** luis.vega no tiene permiso para datos financieros.
- **Pasos:**
  1. Preguntar «margen por proyecto».
  2. Preguntar algo que no devuelva filas.
- **Esperado:**
  - No se revelan columnas ni cifras que exijan una capacidad que no tiene; se indica la restricción. Sin filas: «La consulta no ha devuelto filas con tu alcance de datos».
- **Resultado:** ☐ OK ☐ KO — notas:

## Métricas (/metricas)

### UAT-BI-013 · Catálogo de métricas: filtros y orden
- **Ruta:** `/metricas` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** catálogo con métricas en varios estados.
- **Pasos:**
  1. Abrir «Métricas» (subtítulo «Catálogo de métricas de la empresa: definición, versión, certificación y consulta gobernada») en la pestaña «Catálogo».
  2. Filtrar por «Estado» (borrador, certificada, retirada) y «Categoría»; volver a «Todos los estados» y «Todas las categorías».
  3. Ordenar por «Métrica», «Categoría», «Tipo», «Entidad base», «Estado» y «Versión (huella)».
  4. Usar los botones «Preguntar a los datos» y «Capa semántica».
- **Esperado:**
  - La tabla se acota y ordena; los botones llevan a sus pantallas. Sin coincidencias, estado vacío.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-014 · Crear una métrica en borrador
- **Ruta:** `/metricas` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** entidades en la capa semántica.
- **Pasos:**
  1. Pulsar «Nueva métrica».
  2. Rellenar «Clave», «Categoría», «Tipo», «Entidad base», el cálculo, «Grano» y «Gráfico por defecto».
  3. Pulsar «Guardar».
- **Esperado:**
  - Aparece con estado Borrador y huella de versión; la ventana indica «Se guarda en borrador. Ensáyala y pide a otro administrador que la certifique». Queda auditoría. Cerrar con cambios sin guardar pide confirmación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-015 · Validación al crear una métrica
- **Ruta:** `/metricas` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** ventana «Nueva métrica» abierta.
- **Pasos:**
  1. Dejar «Clave» o «Entidad base» vacías.
  2. Repetir una clave ya usada.
- **Esperado:**
  - «Guardar» no se habilita o el servidor rechaza la clave repetida con mensaje; no se crea la métrica.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-016 · Ensayar y certificar una métrica con separación de funciones
- **Ruta:** `/metricas` · **Rol:** pm (creadora) y admin · **Tipo:** seguridad
- **Precondición:** métrica en borrador creada por ana.torres.
- **Pasos:**
  1. Abrir la ficha como ana.torres y comprobar que no ve «Certificar».
  2. Pulsar «Ensayar» y ver el resultado.
  3. Como admin (otra persona) abrir la ficha, leer los avisos «Ensaya la métrica antes de certificarla…» si procede y pulsar «Certificar» confirmando «Certificar <clave> la convierte en la cifra oficial de la empresa. ¿Continuar?».
  4. Si el admin fuera quien creó la métrica, comprobar el aviso «No puedes certificar una métrica que has creado tú: la certifica otro administrador».
- **Esperado:**
  - La métrica pasa a Certificada y se usa como cifra oficial en «Preguntar a los datos». Queda auditoría con quién ensayó y quién certificó.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-017 · Editar, consultar y retirar una métrica
- **Ruta:** `/metricas` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** métrica certificada.
- **Pasos:**
  1. Abrir la ficha, ver «Creada por», versión y expresión.
  2. Pulsar «Editar», cambiar el cálculo y guardar: la versión cambia y vuelve a borrador.
  3. Abrir la pestaña «Consultar», añadir filtros (columna, condición, valor, «Quitar el filtro»), activar «Acotar por periodo» y «Serie temporal», elegir «Motor de consulta» y pulsar «Consultar».
  4. Pulsar «Retirar» y confirmar.
- **Esperado:**
  - La consulta devuelve la cifra con el motor usado. Retirada: «Métrica retirada: ya no se puede consultar ni usar en respuestas» y la pestaña «Consultar» queda deshabilitada. Queda auditoría de cada paso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-018 · Auditoría de preguntas de las métricas
- **Ruta:** `/metricas` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** preguntas ya hechas.
- **Pasos:**
  1. Abrir la pestaña «Auditoría» y filtrar por «Estado».
  2. Revisar «Fecha», «Pregunta», «Canal», «Métrica», «Motor», «Estado», «Filas» y «Tiempo».
  3. Pasar de página.
- **Esperado:**
  - Cada pregunta hecha en «Preguntar a los datos» aparece con su persona, canal y tiempo (en milisegundos); la paginación funciona.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-019 · Acceso a las métricas por rol
- **Ruta:** `/metricas` y `/metricas/catalogo` · **Rol:** employee (elena.pardo) · **Tipo:** seguridad
- **Precondición:** sesión de elena.pardo.
- **Pasos:**
  1. Abrir «Métricas».
  2. Comprobar que no aparecen «Nueva métrica» ni «Capa semántica».
  3. Escribir `/metricas/catalogo`.
- **Esperado:**
  - Ve el catálogo en lectura; no puede crear ni editar; `/metricas/catalogo` da «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Capa semántica (/metricas/catalogo)

### UAT-BI-020 · Entidades y columnas
- **Ruta:** `/metricas/catalogo` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** entidades de la capa semántica.
- **Pasos:**
  1. Abrir «Capa semántica» (subtítulo «Lo que el motor sabe de tus datos…»), pestaña «Entidades».
  2. Ordenar por «Entidad», «Descripción», «Columna de fecha», «Columnas» y «Origen».
  3. Pulsar «Editar <entidad>», cambiar la «Etiqueta» por idioma y guardar («Cambios guardados»).
  4. Activar y desactivar el interruptor «Activa».
  5. Abrir las columnas de una entidad y pulsar «Editar la columna <columna>»: cambiar «Etiqueta», «Sensibilidad», «Permiso necesario» (una lista con el nombre de cada permiso; ayuda «Opcional: solo la ve quien tenga este permiso»), «Unidad», «Sinónimos» y «Visibilidad»; guardar.
- **Esperado:**
  - Los cambios se reflejan y quedan en auditoría. Marcar una columna como oculta o de baja exige permiso de certificación (el botón «Guardar» se deshabilita sin él).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-021 · Relaciones entre entidades
- **Ruta:** `/metricas/catalogo` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** pestaña «Relaciones».
- **Pasos:**
  1. Pulsar «Nueva relación» (aviso «Solo relaciones n:1: de muchas filas del origen a una del destino»).
  2. Elegir «Origen (n)», «Columna», «Destino (1)», «Columna» y «Admite nulos»; pulsar «Crear» (deshabilitado hasta completar).
  3. Activar y desactivar la relación.
- **Esperado:**
  - «Relación declarada»; la tabla muestra «Origen (n)», «Destino (1)», «Cardinalidad», «Origen», «Admite nulos» y «Activa». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-022 · Glosario de la empresa
- **Ruta:** `/metricas/catalogo` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** pestaña «Glosario».
- **Pasos:**
  1. Pulsar «Nuevo término», rellenar «Término», «Definición», «Alias» (separados por comas), «Entidad» y «Métrica»; guardar.
  2. Dejar «Término» vacío y comprobar que «Guardar» está deshabilitado.
  3. Editar el término y luego «Borrar <término>» confirmando «El término dejará de usarse para entender las preguntas. ¿Continuar?».
  4. Preguntar en «Preguntar a los datos» usando el alias.
- **Esperado:**
  - «Cambios guardados» y «Término borrado»; el motor entiende el alias y apunta a la métrica elegida. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-023 · Frescura del almacén analítico
- **Ruta:** `/metricas/catalogo` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** pestaña «Frescura del almacén».
- **Pasos:**
  1. Leer «Almacén analítico» (activado o desactivado) y «Tamaño del almacén».
  2. Revisar la tabla por entidad con «Estado», «Filas», «Última carga», «Última carga completa», «Antigüedad» y «Error de carga».
  3. Pulsar «Cargar cambios».
  4. Pulsar «Carga completa» y confirmar «La carga completa vuelve a leer todas las entidades en segundo plano. ¿Continuar?».
- **Esperado:**
  - «Carga del almacén pedida: se hace en segundo plano»; tras terminar suben «Última carga» y la antigüedad baja. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-024 · Ejemplos validados
- **Ruta:** `/metricas/catalogo` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ejemplos guardados desde «Preguntar a los datos».
- **Pasos:**
  1. Abrir «Ejemplos validados» y buscar en «Buscar en las preguntas».
  2. Filtrar por «Estado» (Activos, Retirados), «Tipo» y «Origen».
  3. Ordenar por «Pregunta», «Tipo», «Origen», «Estado», «Usos», «Validado por» y «Fecha».
  4. Abrir un ejemplo (ventana «Ejemplo validado») y cerrar.
  5. Retirar un ejemplo.
- **Esperado:**
  - El ejemplo retirado deja de aplicarse en preguntas parecidas; las cifras de «Usos» cuadran. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-025 · Acceso a la capa semántica
- **Ruta:** `/metricas/catalogo` · **Rol:** team_lead · **Tipo:** seguridad
- **Precondición:** sesión de un team_lead.
- **Pasos:**
  1. Escribir `/metricas/catalogo`.
- **Esperado:**
  - «Acceso denegado» (el catálogo es de admin y pm).
- **Resultado:** ☐ OK ☐ KO — notas:

## Informes (/reports)

### UAT-BI-026 · Explorador y métricas de informes
- **Ruta:** `/reports` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** demo con datos.
- **Pasos:**
  1. Abrir «Informes» (subtítulo «Informes personalizados y paneles de inteligencia de negocio») y recorrer los modos «Métricas», «Explorador», «Plantillas», «Guardados» y «Programados».
  2. En «Explorador» elegir «Métrica» (por ejemplo «Horas por mes»), «Proyecto», «Persona», «Departamento» y «Nº de elementos» (5 a 100).
  3. Cambiar el tipo de gráfico entre barras, agrupadas, apiladas, línea, área, tarta, donut, mapa de calor y tabla.
  4. Cambiar el color con los botones de color y el selector de «Color personalizado».
- **Esperado:**
  - El gráfico se actualiza con cada opción. Sin elegir métrica: «Selecciona una métrica para empezar».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-027 · Guardar, abrir, exportar y eliminar un informe
- **Ruta:** `/reports` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** gráfico generado.
- **Pasos:**
  1. Elegir métrica, gráfico, periodo, proyecto, departamento y color; escribir «Nombre del informe» y guardarlo; ver «Guardados (1)».
  2. Pulsar la exportación de imagen; probarla también sin tipo de gráfico visual.
  3. En «Guardados» pulsar «Editar» sobre el informe, cambiarle el nombre y el gráfico y volver a guardar.
  4. Pulsar «Eliminar informe» y confirmar.
- **Esperado:**
  - «Editar» recupera todo lo guardado (métrica, gráfico, periodo, filtros, color y nombre) y guardar actualiza ese informe, sin crear otro; la tarjeta de «Guardados» respeta el departamento; sin gráfico visual: «Selecciona un tipo de gráfico visual primero»; tras eliminar: «Sin informes guardados — Genera un informe y guárdalo para verlo aquí». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-028 · Plantillas de informe
- **Ruta:** `/reports` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** modo «Plantillas».
- **Pasos:**
  1. Buscar en «Buscar plantilla…» y filtrar por categoría (Todas, Horas, Rentabilidad, Service Desk, Agilidad, RRHH, Negocio).
  2. Leer el contador de resultados.
  3. Abrir una plantilla.
- **Esperado:**
  - Salen «1 plantilla encontrada» o «N plantillas encontradas»; sin coincidencias «Sin resultados». La plantilla abre el explorador con sus parámetros; si ya no existe: «Plantilla no disponible».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-029 · Informes programados: crear, ejecutar y eliminar
- **Ruta:** `/reports` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** permiso de programar informes; envío de correo disponible.
- **Pasos:**
  1. Abrir «Programados» y pulsar «Nuevo informe».
  2. Rellenar «Nombre *», «Métrica», «Frecuencia», «Destinatarios (emails separados por coma) *» y marcar «Adjuntar PDF del informe al email».
  3. Guardar («Informe programado creado correctamente»).
  4. Pulsar ejecutar ahora sobre él.
  5. Eliminar confirmando «¿Eliminar "<nombre>"?».
- **Esperado:**
  - Al ejecutar: «Informe enviado a: <correos>» (o «Envío en curso a: <correos>»); el correo llega con el PDF. Tras eliminar: «Informe eliminado». Sin programados: «Sin informes programados». Queda auditoría y se cuenta en «Informes programados activos» del gobierno del dato.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-030 · Informe programado con datos no válidos
- **Ruta:** `/reports` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** formulario «Nuevo informe» abierto.
- **Pasos:**
  1. Dejar vacío el nombre o los destinatarios.
  2. Escribir `ana@empresa.com, esto no es un correo` y pulsar «Programar».
- **Esperado:**
  - Sin nombre o sin destinatarios, «Programar» está deshabilitado.
  - Se rechaza diciendo qué destinatario no es un correo válido; no se crea y lo escrito no se pierde.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-031 · Acceso a informes programados por permiso
- **Ruta:** `/reports` · **Rol:** employee (diego.mora) · **Tipo:** seguridad
- **Precondición:** sesión de diego.mora sin permiso de programar.
- **Pasos:**
  1. Abrir «Informes».
- **Esperado:**
  - El modo «Programados» no aparece.
- **Resultado:** ☐ OK ☐ KO — notas:

## Constructor de informes (/informes)

### UAT-BI-032 · Lista de informes: buscar, filtrar y ordenar
- **Ruta:** `/informes` · **Rol:** employee (sara.lope) · **Tipo:** funcional
- **Precondición:** informes de serie y propios.
- **Pasos:**
  1. Abrir «Constructor de informes» (subtítulo «Informes sobre las métricas certificadas: cada bloque es una métrica con su consulta»).
  2. Buscar en «Buscar informe», filtrar «Categoría» y «Origen».
  3. Ordenar por «Nombre», «Categoría», «Origen» y «Bloques».
- **Esperado:**
  - La tabla se acota y ordena; los informes de serie tienen origen de serie y los propios origen empresa. Sin coincidencias, estado vacío.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-033 · Crear un informe con bloques
- **Ruta:** `/informes` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** métricas certificadas.
- **Pasos:**
  1. Pulsar «Nuevo informe».
  2. Escribir «Nombre», elegir «Categoría» y «Gráfico», marcar «Visible para toda la empresa» (ayuda «Si no, solo lo ves tú.») y escribir «Descripción».
  3. Pulsar «Añadir bloque» y elegir «Métrica» (de entre las certificadas), «Periodo», «Agrupar por tiempo» y «Límite de filas».
  4. Mover bloques con «Subir bloque» y «Bajar bloque» y quitar uno con «Quitar bloque».
  5. Pulsar «Guardar».
- **Esperado:**
  - «Informe guardado»; con un solo bloque «Quitar bloque» está deshabilitado; al llegar al máximo el botón «Añadir bloque» indica «Como mucho N bloques por informe». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-034 · Validación de un informe sin métrica
- **Ruta:** `/informes` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** editor abierto.
- **Pasos:**
  1. Guardar con «Nombre» vacío.
  2. Dejar un bloque en «Elige una métrica…».
- **Esperado:**
  - No se guarda; el bloque sin métrica marca error. Una métrica retirada se muestra como «Métrica no disponible: <clave>».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-035 · Ejecutar un informe y ver el origen del dato
- **Ruta:** `/informes` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** informe guardado.
- **Pasos:**
  1. Abrir el informe y leer «Sin ejecutar».
  2. Pulsar «Ejecutar».
  3. Mirar el «Origen del dato» de cada bloque.
- **Esperado:**
  - Cada bloque calcula con su métrica certificada y muestra su origen; cada ejecución queda registrada. Pulsar «Volver a los informes» regresa a la lista.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-036 · Personalizar un informe de serie, volver al de serie y borrar
- **Ruta:** `/informes` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** informe de serie.
- **Pasos:**
  1. Pulsar «Personalizar», cambiar un bloque y guardar.
  2. Pulsar «Volver al de serie».
  3. En un informe propio pulsar «Editar» y luego «Borrar» confirmando.
- **Esperado:**
  - La copia propia sustituye al de serie y «Volver al de serie» la retira; los informes de serie no se editan directamente; «Informe borrado». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

## Predicciones (/predictions)

### UAT-BI-037 · Previsión de métricas
- **Ruta:** `/predictions` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** series con histórico.
- **Pasos:**
  1. Abrir «Predicciones» (subtítulo «Previsión de métricas, detección de anomalías y envío condicional de informes»).
  2. En «Previsión de métricas» elegir «Métrica», «Método» y «Periodos» y calcular.
- **Esperado:**
  - Se dibuja la serie histórica y la prevista; con menos datos de los necesarios se avisa en lugar de inventar la previsión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-038 · Detección de anomalías y riesgo de abandono
- **Ruta:** `/predictions` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** serie con un valor atípico; clientes con actividad.
- **Pasos:**
  1. En «Detección de anomalías» elegir «Métrica» y buscar.
  2. En «Riesgo de abandono de clientes» elegir un «Cliente» y calcular.
  3. Usar el enlace hacia alertas si lo hay.
- **Esperado:**
  - Salen los valores fuera de lo habitual o «No se han encontrado valores fuera de lo habitual.»; el riesgo de abandono muestra probabilidad y factores del cliente por su nombre.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-039 · Acceso a predicciones
- **Ruta:** `/predictions` · **Rol:** hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** sesión de RR. HH.
- **Pasos:**
  1. Escribir `/predictions`.
- **Esperado:**
  - «Acceso denegado» (Predicciones es de admin y pm).
- **Resultado:** ☐ OK ☐ KO — notas:

## Alertas (/alerts)

### UAT-BI-040 · Alertas operativas: ver, filtrar y marcar como leída
- **Ruta:** `/alerts` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** alertas generadas.
- **Pasos:**
  1. Abrir «Alertas» y leer el subtítulo «N activas · N no leídas».
  2. En la pestaña «Operativas» leer las tarjetas «Crítica», «Advertencia» e «Información».
  3. Pulsar «Marcar como leída» en una alerta.
  4. Pulsar «Ver origen» en una alerta con origen.
- **Esperado:**
  - La alerta deja de contar como no leída; «Ver origen» abre el proyecto, tarea o pantalla de origen; cada alerta enseña tipo, antigüedad, proyecto o persona y el valor frente al «Umbral». Sin alertas: «Sin alertas — No hay alertas activas en este momento.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-041 · Resolver una alerta
- **Ruta:** `/alerts` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** alerta activa.
- **Pasos:**
  1. Pulsar «Resolver» en una alerta.
- **Esperado:**
  - La alerta sale de las activas y el contador baja. Queda auditoría con quién la resolvió.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-042 · Ejecutar el motor de alertas
- **Ruta:** `/alerts` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** reglas con datos que las cumplan (por ejemplo, un recurso sobrecargado).
- **Pasos:**
  1. Pulsar «Ejecutar motor de alertas» y esperar («Ejecutando...»).
  2. Con un pm comprobar que el botón no aparece.
- **Esperado:**
  - Aparecen alertas nuevas sin duplicar las que ya existían; solo admin ve el botón. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-043 · Exportar la lista de alertas
- **Ruta:** `/alerts` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** alertas activas.
- **Pasos:**
  1. Pulsar el botón de exportación de la lista en la cabecera.
- **Esperado:**
  - Se descarga el listado con el prefijo «alerts». Sin alertas el botón no aparece.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-044 · Alertas inteligentes: reglas
- **Ruta:** `/alerts` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** pestaña «Inteligentes».
- **Pasos:**
  1. Si no hay reglas leer «Sin reglas de alerta» y pulsar «Cargar reglas por defecto».
  2. Escribir «Nombre de la regla», elegir «Métrica», «Condición» y «Severidad» y pulsar «Crear» (deshabilitado sin nombre).
     Con «Supera umbral» o «Por debajo del umbral» aparece «Umbral» y es obligatorio.
  3. Pulsar «Eliminar la regla <nombre>» y confirmar «¿Eliminar esta regla de alerta? Dejará de vigilar su métrica.».
- **Esperado:**
  - La regla aparece (con su umbral, si lo tiene) y desaparece; sin disparos: «Sin alertas disparadas — Cuando una regla se cumpla, la alerta aparecerá aquí.». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-045 · Alertas inteligentes: marcar como vista
- **Ruta:** `/alerts` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** alerta inteligente disparada, correlada con otras.
- **Pasos:**
  1. Leer «Correlada con:» y pulsar «Marcar como vista».
- **Esperado:**
  - La entrada pasa a vista y deja de destacar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-046 · Acceso a alertas
- **Ruta:** `/alerts` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión de luis.vega.
- **Pasos:**
  1. Escribir `/alerts`.
- **Esperado:**
  - «Acceso denegado» (Alertas es de admin, pm y hr; hr no ve «Ejecutar motor de alertas»).
- **Resultado:** ☐ OK ☐ KO — notas:

## EVM — Valor ganado (/evm)

### UAT-BI-047 · Indicadores EVM de la cartera
- **Ruta:** `/evm` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyectos activos con presupuesto e imputaciones.
- **Pasos:**
  1. Abrir «EVM — Valor ganado» (subtítulo «Métricas PMI/PMBOK de rendimiento de costes y plazo para toda la cartera»).
  2. Leer «Proyectos activos», «CPI de la cartera», «SPI de la cartera» y «Presupuesto total».
  3. Ordenar o recorrer la lista de proyectos con su CPI y SPI en color según su salud.
- **Esperado:**
  - Los índices tienen dos decimales; los proyectos con CPI o SPI en rojo se cuentan en la tarjeta; mientras carga: «Calculando métricas EVM…». Sin proyectos con datos: «Sin proyectos activos con datos suficientes».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-048 · Detalle EVM de un proyecto
- **Ruta:** `/evm` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto con EVM.
- **Pasos:**
  1. Pulsar un proyecto.
  2. Leer «Avance real» y «Tiempo transcurrido» y los valores PV, EV, AC, CPI, SPI, EAC y ETC.
  3. Pulsar «Cerrar».
- **Esperado:**
  - Las cifras son coherentes (CPI = EV/AC; SPI = EV/PV) y la barra de avance usa el color de la salud del proyecto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-049 · Acceso a EVM
- **Ruta:** `/evm` · **Rol:** team_lead · **Tipo:** seguridad
- **Precondición:** sesión de un team_lead.
- **Pasos:**
  1. Escribir `/evm`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-081 · El coste de un proyecto es el mismo en todas las pantallas
- **Ruta:** `/evm`, `/profitability` y la ficha del proyecto · **Rol:** pm · **Tipo:** funcional
- **Precondición:** demo con historia; un proyecto activo que lleve varios años con horas (por ejemplo, el proyecto interno).
- **Pasos:**
  1. En «EVM — Valor ganado» apuntar el coste real del proyecto en la lista de la cartera.
  2. Abrir la ficha de valor ganado del mismo proyecto.
  3. En «Rentabilidad», sin periodo, buscar el mismo proyecto.
- **Esperado:**
  - El coste es el mismo en los tres sitios, también en proyectos de hace años. La lista de la cartera abre en pocos segundos con más de cien proyectos.
- **Resultado:** ☐ OK ☐ KO — notas:

## Cartera de proyectos (/portfolio)

### UAT-BI-050 · Crear, editar y eliminar una cartera
- **Ruta:** `/portfolio` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir «Cartera de proyectos» (subtítulo «Agrupa proyectos y haz seguimiento consolidado»); sin carteras leer «Sin carteras».
  2. Pulsar «Nueva cartera», rellenar «Nombre *», «Descripción», «Estado» (Planificación, Activo, Archivado), «Presupuesto total», «Fecha inicio» y «Fecha fin»; guardar.
  3. Editar la cartera con «Editar cartera».
  4. Eliminarla confirmando «¿Eliminar cartera "<nombre>"?».
- **Esperado:**
  - La cartera aparece en la lista y se modifica; tras eliminar desaparece. Con nombre vacío no se guarda («No se pudo crear la cartera» si falla). Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-051 · Añadir y quitar proyectos de una cartera
- **Ruta:** `/portfolio` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** cartera creada y proyectos activos.
- **Pasos:**
  1. Abrir la cartera (sin proyectos: «No hay proyectos en la cartera»).
  2. Pulsar añadir, buscar en «Buscar proyectos…» y elegir un proyecto («Sin resultados» si no hay).
  3. Pulsar «Quitar de la cartera» y confirmar.
- **Esperado:**
  - El proyecto se añade y se quita sin afectar al proyecto en sí; errores: «No se pudo añadir el proyecto» o «No se pudo quitar el proyecto». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-052 · Panel consolidado de la cartera
- **Ruta:** `/portfolio` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** cartera con proyectos.
- **Pasos:**
  1. Abrir la cartera y leer «N proyectos», el estado, «Presupuesto total», «% gastado», «En riesgo» y «En control».
  2. Leer la lista de proyectos con su salud.
- **Esperado:**
  - El presupuesto gastado coincide con la suma de los proyectos; «% gastado» indica «Dentro de presupuesto» o «Cerca del límite». Mientras carga: «Cargando panel…».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-053 · Acceso a la cartera
- **Ruta:** `/portfolio` · **Rol:** employee (marta.gil) · **Tipo:** seguridad
- **Precondición:** sesión de marta.gil.
- **Pasos:**
  1. Escribir `/portfolio`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Propuestas de cartera (/portfolio/intake)

### UAT-BI-054 · Proponer y puntuar un proyecto
- **Ruta:** `/portfolio/intake` · **Rol:** employee (sara.lope) · **Tipo:** funcional
- **Precondición:** criterios de puntuación configurados en Ajustes.
- **Pasos:**
  1. Abrir «Propuestas de cartera» (subtítulo «Propuestas → puntuación → fases → proyecto»); sin propuestas: «No hay propuestas — Registra una idea de proyecto para puntuarla y pasarla por las fases.».
  2. Pulsar «Nueva propuesta», escribir título, «Descripción», cliente, presupuesto y ventana deseada, y añadir roles con «Añadir rol» (rol y «Horas pedidas»); guardar («Propuesta guardada»).
  3. Comprobar que el guardado está deshabilitado sin título.
- **Esperado:**
  - La propuesta aparece en estado borrador con número correlativo, «Puntuación», «Estado», «Fase», «Presupuesto» y «Ventana deseada». Se puede quitar un rol con «Quitar». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-055 · Capacidad frente a los roles pedidos
- **Ruta:** `/portfolio/intake` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** propuesta con roles.
- **Pasos:**
  1. Abrir la propuesta y leer la tabla «Rol», «Horas pedidas», «Personas», «Horas libres» y «Faltan».
  2. Probar con una propuesta sin roles.
- **Esperado:**
  - Se compara lo pedido con las horas libres reales del equipo; sin roles: «La propuesta no pide roles.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-056 · Flujo de fases: enviar, aprobar, rechazar y convertir
- **Ruta:** `/portfolio/intake` · **Rol:** employee, pm y admin · **Tipo:** funcional
- **Precondición:** propuesta en borrador.
- **Pasos:**
  1. Como autora pulsar «Enviar a la fase» (aviso «Propuesta enviada a la fase»); leer «Pendiente en la bandeja de aprobaciones».
  2. Como quien decide pulsar «Aprobar fase» en una y «Rechazar» (escribiendo «Motivo del rechazo») en otra.
  3. Editar la rechazada con «Editar» y reenviarla.
  4. Como pm pulsar «Convertir en proyecto» en una aprobada.
- **Esperado:**
  - Cada decisión queda en la bandeja de aprobaciones y en auditoría; la rechazada guarda el motivo y se puede editar; «Proyecto creado» con el nuevo proyecto visible en «Proyectos». Solo quien gestiona ve «Convertir en proyecto». Filtrar con «Filtrar por estado» acota la lista.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-057 · Propuesta con el mismo aprobador que la creó
- **Ruta:** `/portfolio/intake` · **Rol:** pm · **Tipo:** seguridad
- **Precondición:** propuesta creada por ana.torres, pendiente de fase.
- **Pasos:**
  1. Con ana.torres intentar aprobar su propia propuesta.
- **Esperado:**
  - No puede aprobarla: se exige otra persona (segregación de funciones) y se muestra el motivo.
- **Resultado:** ☐ OK ☐ KO — notas:

## Burnup y velocidad (/sprint-charts)

### UAT-BI-058 · Velocidad y burnup de un sprint
- **Ruta:** `/sprint-charts` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto con sprints completados y uno en marcha.
- **Pasos:**
  1. Abrir «Burnup y velocidad» (subtítulo «Velocidad de los sprints y evolución del progreso»); leer «Selecciona un proyecto».
  2. Elegir «Proyecto» y «Sprint (para el burnup)».
  3. Leer «Velocidad — últimos sprints» con la línea «Media N» y «Burnup — <sprint>» con «Objetivo».
  4. Leer «Completado», «Alcance total» y «Progreso».
- **Esperado:**
  - Las barras de velocidad coinciden con los puntos completados por sprint; «Progreso» = completado / alcance total. Sin sprints completados: «Sin datos de velocidad»; sin sprint iniciado: «Sin datos de burnup».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-059 · Acceso a burnup y velocidad
- **Ruta:** `/sprint-charts` · **Rol:** employee (diego.mora) · **Tipo:** seguridad
- **Precondición:** sesión de diego.mora.
- **Pasos:**
  1. Escribir `/sprint-charts`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Flujo acumulado (/cumulative-flow)

### UAT-BI-060 · Ver el flujo acumulado de un proyecto
- **Ruta:** `/cumulative-flow` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto con tareas y capturas diarias.
- **Pasos:**
  1. Abrir «Flujo acumulado» (subtítulo «Evolución de tareas por estado para detectar cuellos de botella»); leer «Selecciona un proyecto».
  2. Elegir «Proyecto» y cambiar «Período».
  3. Leer «Completadas hoy», «Total tareas», «Días con datos» y «% completado» y la tabla con «Fecha», estados y «Total».
- **Esperado:**
  - El gráfico de áreas apiladas y la tabla coinciden; «% completado» = completadas / total.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-061 · Capturar el estado de hoy
- **Ruta:** `/cumulative-flow` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto sin histórico.
- **Pasos:**
  1. Leer «Sin datos históricos — Captura el estado de hoy…».
  2. Pulsar el botón de captura.
- **Esperado:**
  - «Estado de hoy guardado» y aparece un día de datos; repetirlo el mismo día no duplica la fila. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-062 · Acceso al flujo acumulado
- **Ruta:** `/cumulative-flow` · **Rol:** employee (sara.lope) · **Tipo:** seguridad
- **Precondición:** sesión de sara.lope.
- **Pasos:**
  1. Escribir `/cumulative-flow`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Riesgo del proyecto (/risk-scores)

### UAT-BI-063 · Riesgo basado en señales
- **Ruta:** `/risk-scores` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyectos con cálculo de riesgo.
- **Pasos:**
  1. Abrir «Riesgo del proyecto» (subtítulo «Motor de alertas proactivas y señales tempranas de desviación») en «Riesgo basado en señales».
  2. Leer «Proyectos analizados», «Alto / Crítico», «Riesgo moderado» y «Bajo riesgo».
  3. Filtrar con «Filtrar por nivel de riesgo».
  4. Abrir un proyecto: «Riesgo de cronograma», «Riesgo de presupuesto», «Riesgo de alcance» y «Riesgo de recursos»; «Cerrar detalle».
- **Esperado:**
  - Los contadores suman el total analizado; el filtro acota la lista; el detalle muestra las barras por dimensión y una recomendación. Sin datos: «Sin datos de riesgo — Los proyectos con cálculos de riesgo aparecerán aquí».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-064 · Predicciones de IA: entrenar el modelo
- **Ruta:** `/risk-scores` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** pestaña «Predicciones de IA».
- **Pasos:**
  1. Si no hay modelo leer «Sin predicciones ML — Entrena el modelo primero…» y «Sin modelos entrenados».
  2. Pulsar entrenar.
  3. Leer la lista de predicciones con «Prob. retraso» y «Retraso previsto» y el historial de predicciones.
- **Esperado:**
  - Con pocos datos: aviso con el motivo («No se pudo entrenar el modelo») y no se inventa un modelo; con datos suficientes aparece el modelo y las predicciones. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-065 · Acceso a riesgo del proyecto
- **Ruta:** `/risk-scores` · **Rol:** employee (elena.pardo) · **Tipo:** seguridad
- **Precondición:** sesión de elena.pardo.
- **Pasos:**
  1. Escribir `/risk-scores`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Exportación de datos (/exports)

### UAT-BI-066 · Exportar imputaciones a Excel y CSV
- **Ruta:** `/exports` · **Rol:** hr (rrhh@example.com) · **Tipo:** funcional
- **Precondición:** imputaciones en el periodo.
- **Pasos:**
  1. Abrir «Exportación de datos» (subtítulo «Descarga datos y sincroniza con herramientas externas»).
  2. En «Exportar imputaciones» elegir el rango de fechas y el «Formato» (Excel o CSV).
  3. Pulsar descargar.
- **Esperado:**
  - «Archivo descargado correctamente»; el fichero contiene solo imputaciones del rango y las columnas del informe, con nombres de persona y proyecto (sin identificadores). Fallo: «Error al exportar».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-067 · Exportar proyectos
- **Ruta:** `/exports` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyectos.
- **Pasos:**
  1. En «Exportar proyectos» elegir «Formato» y pulsar descargar.
- **Esperado:**
  - Informe con todos los proyectos y sus métricas de avance y presupuesto; «Archivo descargado correctamente».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-068 · Sincronizar con Jira
- **Ruta:** `/exports` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** integración de Jira configurada (emulador en local).
- **Pasos:**
  1. En «Sincronizar con Jira» elegir el «Proyecto» y pulsar sincronizar.
  2. Repetir sin integración configurada.
- **Esperado:**
  - «Sincronización con Jira iniciada en segundo plano»; sin integración: «Error al sincronizar con Jira» sin bloquear la pantalla. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-069 · Exportación sin permiso
- **Ruta:** `/exports` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión de luis.vega.
- **Pasos:**
  1. Escribir `/exports`.
- **Esperado:**
  - «Acceso denegado» (solo admin, pm y hr). La exportación de datos personales queda en auditoría cuando la hace quien tiene permiso.
- **Resultado:** ☐ OK ☐ KO — notas:

## Plataforma de datos (/data-platform)

### UAT-BI-070 · Conectores de datos
- **Ruta:** `/data-platform` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir «Plataforma de datos» (subtítulo «Conectores, Microsoft 365, tiempo real y versiones de datos») y revisar la lista de conectores («No hay conectores» si no hay).
  2. En un conector pulsar «Configurar», rellenar «Qué traer» y los campos (los secretos no se enseñan; vacíos conservan el valor) y «Guardar» («Configuración guardada»).
  3. Pulsar «Probar» y «Sincronizar» (deshabilitado si no está activo).
  4. Si el origen lo permite pulsar «Nueva fuente REST», escribir «Nombre» y la dirección de la API y «Crear» («Fuente creada; actívala para sincronizarla»), y quitarla con «Quitar» confirmando «¿Quitar <nombre>?».
- **Esperado:**
  - La prueba responde correcta o «Falló: <error>»; la sincronización deja registro («Aún no se ha sincronizado.» si no hay). Los secretos se guardan cifrados. Queda auditoría sin el valor del secreto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-071 · Versiones de datos y comparación
- **Ruta:** `/data-platform` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** conector ETL con datos.
- **Pasos:**
  1. Elegir el «Conjunto de datos» (con ninguno: «Sin conectores ETL: da de alta uno arriba para versionar sus datos»).
  2. Pulsar «Guardar versión» («Versión creada»).
  3. Guardar otra y pulsar «Comparar las 2 últimas» (deshabilitado con menos de dos).
  4. Pulsar «Refrescar» en el linaje.
- **Esperado:**
  - La comparación indica filas añadidas, quitadas y cambiadas entre las dos versiones. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-072 · Informes de Microsoft 365 y tiempo real
- **Ruta:** `/data-platform` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Microsoft 365 configurado (o emulador) y al menos un informe.
- **Pasos:**
  1. Elegir un informe en «Informes» y consultarlo.
  2. Abrir el flujo en tiempo real y comprobar su estado.
- **Esperado:**
  - Si el flujo no se puede abrir: «No se pudo abrir el flujo en tiempo real»; sin informes la lista está deshabilitada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-073 · Acceso a la plataforma de datos
- **Ruta:** `/data-platform` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesión de ana.torres.
- **Pasos:**
  1. Escribir `/data-platform`.
- **Esperado:**
  - «Acceso denegado» (solo admin).
- **Resultado:** ☐ OK ☐ KO — notas:

## Gobierno del dato (/data-governance)

### UAT-BI-074 · Auditoría y linaje
- **Ruta:** `/data-governance` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** actividad registrada.
- **Pasos:**
  1. Abrir «Gobierno del dato» (subtítulo «RGPD, auditoría, linaje, clasificación de campos y colaboración en los paneles»).
  2. En «Auditoría y linaje» elegir a una persona por su nombre en «Filtrar por persona» y pulsar «Filtrar».
  3. Escribir «Tabla origen» y «Tabla destino» y pulsar «Añadir»; pulsar «Refrescar».
- **Esperado:**
  - Salen los eventos del usuario (o «Sin eventos de auditoría»); la relación de linaje aparece con una flecha «hacia» (o «Sin relaciones de linaje»). Queda auditoría del alta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-075 · Clasificar la sensibilidad de un campo
- **Ruta:** `/data-governance` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Escribir «Conjunto de datos» y «Campo (ej. email)», elegir «Nivel de sensibilidad» y pulsar «Clasificar».
  2. Pulsar «Refrescar».
- **Esperado:**
  - El campo aparece clasificado (o «Sin campos clasificados» antes); un campo sensible se oculta a quien no tenga la capacidad en «Preguntar a los datos». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-076 · Vistas compartidas, comentarios y marcadores
- **Ruta:** `/data-governance` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sección «Compartir y colaborar».
- **Pasos:**
  1. Escribir «Nombre de la vista...» y pulsar «Guardar vista»; buscar con «Buscar vista...», ordenar con «Ordenar vistas» y marcar «Mostrar inactivas».
  2. Elegir «Bloque del panel» (por ejemplo «Cuadrícula de KPIs»), escribir el comentario y pulsar «Guardar comentario»; resolverlo.
  3. Escribir «Nombre del marcador», pulsar «Guardar vista actual» y luego «Eliminar el marcador <nombre>» confirmando.
- **Esperado:**
  - Sin elementos: «Sin vistas compartidas. Guarda una para empezar.», «Sin coincidencias.», «Sin comentarios para este bloque» y «Sin marcadores guardados». Los marcadores recuerdan periodo y pestaña. Errores: «No se pudo guardar».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-077 · Comprobaciones de gobierno
- **Ruta:** `/data-governance` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** informes programados activos.
- **Pasos:**
  1. Pulsar «Ejecutar comprobaciones».
  2. Leer «Informes programados activos», «Hallazgos de la última comprobación» y «Última comprobación».
- **Esperado:**
  - La fecha de la última comprobación se actualiza y el número de hallazgos coincide con lo listado. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-078 · Acceso al gobierno del dato
- **Ruta:** `/data-governance` · **Rol:** hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** sesión de RR. HH.
- **Pasos:**
  1. Escribir `/data-governance`.
- **Esperado:**
  - «Acceso denegado» (solo admin).
- **Resultado:** ☐ OK ☐ KO — notas:

## Idioma y rendimiento del grupo

### UAT-BI-079 · Idioma de las pantallas de analítica
- **Ruta:** `/executive`, `/preguntar`, `/metricas`, `/informes` · **Rol:** pm · **Tipo:** i18n
- **Precondición:** idioma cambiable.
- **Pasos:**
  1. Cambiar el idioma a inglés y a chino y recorrer esas cuatro pantallas y «Capa semántica».
- **Esperado:**
  - Títulos, botones, estados y avisos cambian sin claves ni huecos; los textos de la respuesta analítica salen en el idioma elegido; las claves de métrica se muestran con su etiqueta traducida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-080 · Rendimiento de las pantallas de analítica
- **Ruta:** `/executive`, `/preguntar`, `/reports` · **Rol:** admin · **Tipo:** rendimiento
- **Precondición:** demo con diez años de datos y la herramienta de red del navegador abierta.
- **Pasos:**
  1. Abrir el panel ejecutivo, hacer una pregunta con una métrica certificada y abrir «Informes».
- **Esperado:**
  - Cada pantalla carga con menos de 30 consultas y la API principal en menos de 300 ms; la pregunta indica el tiempo en milisegundos y la segunda vez sale más rápida.
- **Resultado:** ☐ OK ☐ KO — notas:

## Todo se abre, se edita y se enlaza

### UAT-BI-083 · Informes: editar el programado y filtrar cada bloque
- **Ruta:** `/reports` y `/informes` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un informe programado cuyo último envío falló y un informe propio con dos métricas.
- **Pasos:**
  1. En «Programados» abrir el informe y leer el último error.
  2. Cambiar la frecuencia a semanal, «Día de la semana» y «Hora de envío (0 a 23)»; guardar.
  3. En el constructor, editar el informe y añadir un filtro a un bloque.
  4. Ejecutarlo.
- **Esperado:**
  - Se lee «El último envío falló» con su motivo.
  - Aparece «Informe programado guardado» sin tener que borrarlo y crearlo.
  - El filtro se elige por nombre y solo afecta a su bloque.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-084 · Alertas: resueltas, enlaces y edición de la regla
- **Ruta:** `/alerts` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Alertas abiertas y resueltas, una de una tarea bloqueada, y una regla inteligente.
- **Pasos:**
  1. Pasar de «Abiertas» a «Resueltas» y pulsar una tarjeta de cifras.
  2. Abrir el origen de la alerta de la tarea.
  3. En «Inteligentes» pulsar «Editar regla de alerta» y cambiar nombre, umbral y gravedad.
- **Esperado:**
  - La tarjeta filtra y «Quitar filtro» lo deshace.
  - El enlace abre la tarea.
  - La métrica y la condición salen fijas: «La métrica y la condición no se cambian, para que el historial siga cuadrando. Si necesitas otras, crea una regla nueva».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-085 · De una cifra a la ficha del proyecto
- **Ruta:** `/evm`, `/portfolio`, `/risk-scores`, `/portfolio/intake` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Cartera con proyectos en riesgo y una propuesta en borrador.
- **Pasos:**
  1. En EVM pulsar la tarjeta de proyectos en riesgo y abrir uno.
  2. Repetir en cartera y en riesgo del proyecto.
  3. Abrir una propuesta, editarla y guardar.
  4. Con una propuesta aprobada, convertirla eligiendo «Nombre del proyecto» y «Jefe de proyecto».
  5. Abrir la ya convertida.
- **Esperado:**
  - Cada proyecto abre su ficha; las tarjetas filtran y se ve el filtro puesto.
  - La propuesta enseña todos sus datos, con la puntuación y «Motivo de la decisión».
  - El proyecto nace con el nombre y el responsable elegidos.
  - La convertida dice «Esta propuesta ya no se puede editar: está en revisión, aprobada o convertida en proyecto».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-086 · Datos: versiones, vistas, marcadores y sensibilidad
- **Ruta:** `/data-platform` y `/data-governance` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Un conjunto de datos con dos versiones, una vista, un marcador, un campo clasificado a mano y otro del catálogo.
- **Pasos:**
  1. Abrir una versión y comparar dos.
  2. En la vista y el marcador pulsar «Cambiar el nombre»; marcar «Compartir con toda la empresa»; borrarlos.
  3. Cambiar el nivel de un campo y quitar la clasificación.
  4. Resolver una solicitud de protección de datos escribiendo «Cómo se resolvió».
- **Esperado:**
  - La comparación enseña «Filas añadidas» y «Filas quitadas».
  - Los cambios se ven al momento.
  - La clasificación que viene «del catálogo de métricas» no se quita.
  - La nota queda guardada en la solicitud.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-190 · Entrega programada de BI: canales, formato y webhooks (PENDIENTE 90)
- **Ruta:** `/reports?modo=scheduled` · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** Un programa de entrega de BI con Slack configurado.
- **Pasos:**
  1. Pulsar el lápiz del programa.
  2. En «Entrega del informe» marcar Microsoft Teams, poner su dirección y elegir «PDF»; guardar.
  3. Volver a abrirlo.
- **Esperado:**
  - Las direcciones de Slack y Teams no se enseñan («Configurada (no se muestra)»); vacías se conservan.
  - El siguiente envío sale por correo, Slack y Teams con el PDF adjunto.
  - Un informe programado que no es de BI no enseña «Entrega del informe».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-BI-191 · Las métricas de serie vienen certificadas por el producto; las de la empresa, con separación de funciones (PENDIENTE 102)
- **Ruta:** `/metricas` y el registro de auditoría · **Rol:** admin y pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** instalación recién hecha con `setup`, o una ya sembrada antes del 22-12-2026 con las métricas en borrador, tras reiniciar.
- **Pasos:**
  1. Como admin abrir «Métricas», filtrar «Estado: Certificada» y abrir la ficha de «Horas imputadas».
  2. En el registro de auditoría buscar el evento de aprobación de las métricas del arranque.
  3. Como ana.torres crear una métrica nueva; como admin editar la definición de «Horas imputadas».
  4. Reiniciar la aplicación y volver a mirar las dos.
  5. Como admin retirar «Tickets abiertos», reiniciar y mirarla.
- **Esperado:**
  - Paso 1: todas las de serie salen «Certificada»; la ficha dice «Certificada: El producto (definición de fábrica), el <fecha>» (en inglés «The product (factory definition)», en chino «产品（出厂定义）»).
  - Paso 2: un solo «APPROVE» por empresa y arranque con el motivo «definición de fábrica sin cambios de la empresa y comprobada: la certifica el producto», sin persona; la lista completa de métricas y huellas va en el detalle.
  - Pasos 3 y 4: la nueva y la editada están en «Borrador» y siguen así tras reiniciar; solo las certifica un administrador distinto de quien las creó (UAT-BI-016). El informe de cumplimiento cuenta aparte «certificadas por el producto».
  - Paso 5: sigue «Retirada» (el arranque no la vuelve a certificar).
- **Resultado:** ☐ OK ☐ KO — notas:
