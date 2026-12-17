---
titulo: Pruebas y versiones
resumen: Prueba el trabajo antes de entregarlo, cuenta qué cambia en cada versión y mira qué se ha publicado.
---
## Antes de empezar

Todo el equipo puede consultar las pruebas y el registro de cambios. Los casos de prueba los crean y los marcan quienes dirigen. [Git](app:/git) es solo para dirección y jefes de proyecto.

## Preparar las pruebas

Antes de entregar la tienda en línea, Ana escribe qué tiene que funcionar para que Acme Industries la acepte.

1. Abre [UAT](app:/uat) y elige el proyecto.
2. Pulsa {{uat.nuevo_caso}}.
3. Escribe un título que diga qué se prueba: «Pagar con tarjeta».
4. En {{uat.tarea_vinculada}}, elige la tarea que lo hizo posible.
5. En {{uat.pasos_para_ejecutar_el_test}}, escribe los pasos, uno por línea.
6. En {{uat.resultado_esperado_req}}, escribe qué debe pasar: «Sale el pedido confirmado y llega el correo».
7. Pulsa {{uat.crear_caso}}.

El caso aparece en la lista como {{uat.estado_pending}}.

![Los casos de prueba del proyecto](captura:pruebas-y-versiones-casos)

> [!consejo] Escribe los pasos para alguien que no conoce el producto. Si los entiende cualquiera, el cliente también.

## Hacer las pruebas

1. Sigue los pasos del caso, tal como están escritos.
2. Si ha ido bien, pulsa {{uat.pasar}}.
3. Si no, pulsa {{uat.fallar}}. Después edita el caso y cuenta qué ha pasado en {{uat.resultado_obtenido_rellenar_al_ejecutar}}.
4. Si no se puede probar todavía, edita el caso y ponlo en {{uat.estado_blocked}}.

Arriba ves cuántos van en cada estado. Cuando algo falla, crea una [tarea](app:/tasks) para arreglarlo y repite la prueba al acabar.

## Enseñárselo al cliente

1. Con el proyecto elegido, pulsa {{uat.exportar_para_cliente}}.
2. Lee el texto y pulsa {{uat.copiar_texto}}.
3. Pégalo en un correo o en un documento.

## Contar qué cambia en cada versión

El [Registro de cambios](app:/changelog) explica qué trae cada versión, con palabras que entienda el cliente. **Lo hacen dirección, jefes de proyecto, jefes de equipo y RRHH.**

**Para que lo prepare solo:**

1. Elige el proyecto y pulsa {{changelog.generate}}.
2. En {{changelog.period_weeks}}, pon las semanas que quieres resumir.
3. Escribe la versión, por ejemplo «2.1», y pulsa {{changelog.generate}} otra vez.

Salen las tareas terminadas en ese tiempo, cada una con su tipo. Se guardan al momento, así que repásalas.

**Para añadir algo a mano:** pulsa {{changelog.add_entry}}, elige el tipo, escribe el título y guarda.

**Para leer una nota entera,** pulsa su título. **Para corregirla,** pulsa el lápiz.

| Tipo | Cuándo se usa |
|---|---|
| {{changelog.type_feature}} | Algo que antes no existía |
| {{changelog.type_improvement}} | Algo que ya estaba y ahora va mejor |
| {{changelog.type_bugfix}} | Un error arreglado |
| {{changelog.type_breaking}} | El cliente tiene que hacer algo antes de actualizar |

## Ver qué se ha publicado

[Git](app:/git) junta el trabajo de los repositorios de código:

- En la primera pestaña están las propuestas de cambio del código, quién las hizo y si ya se han incorporado.
- En la segunda están los despliegues: qué se ha publicado, dónde y si ha ido bien.

Si {{git_integration.kpi_deploys_ko}} no está a cero, pulsa la tarjeta para ver cuáles son y pregunta al equipo antes de anunciar la versión.

Pulsa cualquier fila para ver todos los datos y abrir el cambio en el repositorio.

> [!importante] Para que un cambio salga junto a su tarea, el desarrollador tiene que poner el código de la tarea en el nombre de la rama o en el título. Si se le olvidó, abre la fila, escribe el código en {{git_integration.codigo_de_la_tarea}} y pulsa {{git_integration.enlazar}}.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{uat.selecciona_un_proyecto_2}} | Elige el proyecto en la lista de arriba |
| Un error al marcar una prueba | Solo lo hacen quienes dirigen. Díselo a tu jefe de proyecto |
| {{uat.sin_casos_filtro}} | Vuelve a mostrar todos los estados |
| Al generar no sale ninguna entrada | No hay tareas terminadas en esas semanas. Amplía el periodo |
| {{git_integration.empty_prs_title}} | No hay repositorios conectados. Pulsa {{git_integration.conectar_repositorios}} y sigue los pasos |
