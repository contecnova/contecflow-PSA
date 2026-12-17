---
titulo: Formación y habilidades
resumen: Apunta lo que sabes hacer, guarda tus certificaciones y mira los cursos de tu empresa.
---
## Antes de empezar

Lo que apuntes aquí sirve para que te propongan proyectos que encajen contigo. Cada persona mantiene lo suyo. RRHH y dirección llevan el catálogo y pueden corregir lo de todos.

## Añadir una habilidad a tu perfil

Luis ha trabajado tres años con React y quiere que conste.

1. Abre [Habilidades](app:/skills) y busca tu tarjeta.
2. Pulsa {{skills.gestionar_skills}}.
3. En {{skills.anadir_nuevo_skill}}, elige la habilidad de la lista.
4. Elige el nivel: {{skills.nivel_basic}}, {{skills.level_intermediate}}, {{skills.level_advanced}} o {{skills.level_expert}}.
5. Escribe los {{skills.anos_exp}}.
6. Si tienes un título que lo acredita, marca {{skills.tiene_certificacion}} y escribe su nombre.
7. Pulsa el botón de añadir.

La habilidad sale en tu tarjeta con su nivel.

![Las habilidades del equipo](captura:formacion-y-habilidades-perfiles)

Cuando mejores, añádela otra vez con el nivel nuevo: no se duplica. En {{skills.tab_historial}} se ve cómo has avanzado. Para quitar una, pulsa su aspa y confirma.

> [!consejo] Pon el nivel que tienes hoy, no al que aspiras. Si te asignan a un proyecto por él, tendrás que demostrarlo.

## Guardar una certificación

1. Abre [Formación](app:/training) y la pestaña {{training.certifications}}.
2. Pulsa {{training.new_cert}}.
3. Escribe el nombre y quién la emite.
4. Pon la fecha en que la conseguiste y, si caduca, la fecha de {{training.expires_at}}.
5. Si se puede comprobar en internet, pega la dirección en {{training.url_verificacion}}.
6. Pulsa {{training.anadir}}.

Queda en tu lista. Cuando le falten 60 días o menos para caducar, saldrá un aviso arriba. Al renovarla, edítala con el lápiz y cambia la fecha.

![Los cursos y las certificaciones](captura:formacion-y-habilidades-cursos)

## Ver los cursos

- En {{training.catalogo}} están los cursos, con su proveedor, sus horas y su enlace.
- En {{training.enrollments}} ves los cursos en los que estás, en qué estado y con qué nota. Dirección, jefes de proyecto, jefes de equipo y RRHH ven los de todos.

¿Quieres hacer uno? Pídeselo a tu responsable o a RRHH.

### Inscribir a alguien

**Lo hacen dirección, jefes de proyecto, jefes de equipo y RRHH.**

1. En {{training.enrollments}}, pulsa {{training.inscribir}}.
2. Elige la persona, el curso y, si la sabes, la fecha de inicio.
3. Pulsa {{training.inscribir}}. La persona lo ve en su lista.

Pulsa un curso para leerlo entero y ver quién está inscrito. Para apuntar la nota, el estado o las fechas de una persona, usa {{common.edit}}. Si se apuntó por error, {{training.eliminar_inscripcion}}.

## Encontrar a la persona adecuada

**Lo hacen RRHH y dirección.** Hace falta alguien que sepa React para un proyecto de Acme Industries.

1. Abre [Habilidades](app:/skills) y la pestaña {{skills.tab_staffing}}.
2. Marca las {{skills.skills_requeridos}}. Puedes marcar varias: la persona tiene que tenerlas todas.
3. Elige el {{skills.nivel_minimo}} y pulsa el botón de buscar.

Salen las personas que cumplen, con su nivel y sus años. Antes de contar con una, mira si tiene hueco en [Equipo y capacidad](manual:equipo-y-capacidad).

La pestaña {{skills.tab_matriz}} enseña a todo el equipo de un vistazo: una fila por persona y una columna por habilidad. Sirve para ver qué sabe hacer una sola persona y conviene enseñar a otra.

## Mantener los catálogos

**Lo hacen RRHH y dirección.**

- **Habilidades:** en {{skills.tab_catalogo}}, escribe el {{skills.nombre_del_skill}}, elige la {{skills.category}} y pulsa {{skills.anadir}}.
- **Cursos:** en [Formación](app:/training), pulsa {{training.new_course}}, rellena los datos y pulsa {{training.crear_curso}}.
- **Certificaciones de otra persona:** pulsa {{training.new_cert}} y elige de quién es.

> [!ojo] Quitar una habilidad del catálogo la quita también de la matriz.

Si el nombre o la categoría de una habilidad están mal, pulsa {{common.edit}}: no hace falta borrarla. Al abrirla ves quién la tiene y con qué nivel.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| Tu habilidad no está en la lista | Pide a RRHH que la añada al catálogo |
| No te deja cambiar la de un compañero | Cada uno cambia las suyas. Avísale a él o a RRHH |
| Solo ves las tarjetas, sin pestañas | Es lo normal: el resto es para RRHH y dirección |
| {{skills.sin_recursos_para_estos_criterios}} | Baja el nivel mínimo o quita alguna habilidad |
| No se guarda la dirección de verificación | Tiene que empezar por https:// |
