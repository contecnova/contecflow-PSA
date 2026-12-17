---
titulo: Training and skills
resumen: Record what you can do, keep your certifications and see your company's courses.
---
## Before you start

What you record here helps you get suggested for projects that suit you. Everyone looks after their own. HR and management run the catalogs and can correct anyone's entries.

## Adding a skill to your profile

Luis has worked with React for three years and wants it on record.

1. Open [Skills](app:/skills) and find your card.
2. Press {{skills.gestionar_skills}}.
3. Under {{skills.anadir_nuevo_skill}}, choose the skill from the list.
4. Choose the level: {{skills.nivel_basic}}, {{skills.level_intermediate}}, {{skills.level_advanced}} or {{skills.level_expert}}.
5. Enter the {{skills.anos_exp}}.
6. If you have a qualification that backs it up, tick {{skills.tiene_certificacion}} and type its name.
7. Press the add button.

The skill appears on your card with its level.

![The team's skills](captura:formacion-y-habilidades-perfiles)

When you improve, add it again with the new level: it is not duplicated. The {{skills.tab_historial}} tab shows how you have progressed. To remove one, press its cross and confirm.

> [!consejo] Enter the level you have today, not the one you are aiming for. If you are assigned to a project because of it, you will have to live up to it.

## Saving a certification

1. Open [Training & Certs](app:/training) and the {{training.certifications}} tab.
2. Press {{training.new_cert}}.
3. Enter the name and who issues it.
4. Enter the date you earned it and, if it expires, the {{training.expires_at}} date.
5. If it can be checked online, paste the address in {{training.url_verificacion}}.
6. Press {{training.anadir}}.

It is added to your list. When it has 60 days or fewer left before it expires, a warning appears at the top. When you renew it, edit it with the pencil and change the date.

![Courses and certifications](captura:formacion-y-habilidades-cursos)

## Viewing courses

- {{training.catalogo}} lists the courses, with their provider, their hours and their link.
- {{training.enrollments}} shows the courses you are on, their status and your grade. Management, project managers, team leads and HR see everyone's.

Want to take one? Ask your manager or HR.

### Enrolling someone

**Done by management, project managers, team leads and HR.**

1. In {{training.enrollments}}, press {{training.inscribir}}.
2. Choose the person, the course and, if you know it, the start date.
3. Press {{training.inscribir}}. The person sees it in their list.

Press a course to read all of it and see who is enrolled. To record a person's mark, status or dates, use {{common.edit}}. If they were enrolled by mistake, {{training.eliminar_inscripcion}}.

## Finding the right person

**Done by HR and management.** You need someone who knows React for a project for Acme Industries.

1. Open [Skills](app:/skills) and the {{skills.tab_staffing}} tab.
2. Tick the {{skills.skills_requeridos}}. You can tick several: the person must have all of them.
3. Choose the {{skills.nivel_minimo}} and press the search button.

The people who qualify appear, with their level and years of experience. Before counting on someone, check whether they have room in [Team and capacity](manual:equipo-y-capacidad).

The {{skills.tab_matriz}} tab shows the whole team at a glance: one row per person and one column per skill. It helps you spot skills that only one person has and that it is worth teaching to someone else.

## Maintaining the catalogs

**Done by HR and management.**

- **Skills:** in {{skills.tab_catalogo}}, type the {{skills.nombre_del_skill}}, choose the {{skills.category}} and press {{skills.anadir}}.
- **Courses:** in [Training & Certs](app:/training), press {{training.new_course}}, fill in the details and press {{training.crear_curso}}.
- **Someone else's certifications:** press {{training.new_cert}} and choose whose it is.

> [!ojo] Removing a skill from the catalog also removes it from the matrix.

If the name or category of a skill is wrong, press {{common.edit}}: there is no need to delete it. When you open it you see who has it and at what level.

## If something goes wrong

| What you see | What to do |
|---|---|
| Your skill is not in the list | Ask HR to add it to the catalog |
| It will not let you change a colleague's | Everyone changes their own. Let them or HR know |
| You only see the cards, with no tabs | That is normal: the rest is for HR and management |
| {{skills.sin_recursos_para_estos_criterios}} | Lower the minimum level or remove a skill |
| The verification address is not saved | It has to start with https:// |
