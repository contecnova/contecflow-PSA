---
titulo: Tests and releases
resumen: Test the work before handing it over, say what changes in each release and see what has been published.
---
## Before you start

The whole team can view the tests and the changelog. Test cases are created and marked by those who lead. [Git Integration](app:/git) is only for management and project managers.

## Preparing the tests

Before handing over the online shop, Ana writes down what has to work for Acme Industries to accept it.

1. Open [UAT](app:/uat) and choose the project.
2. Press {{uat.nuevo_caso}}.
3. Enter a title that says what is being tested: “Pay by card”.
4. In {{uat.tarea_vinculada}}, choose the task that made it possible.
5. In {{uat.pasos_para_ejecutar_el_test}}, write the steps, one per line.
6. In {{uat.resultado_esperado_req}}, write what should happen: “The confirmed order appears and the email arrives”.
7. Press {{uat.crear_caso}}.

The case appears in the list as {{uat.estado_pending}}.

![The project's test cases](captura:pruebas-y-versiones-casos)

> [!consejo] Write the steps for someone who does not know the product. If anyone can follow them, the client can too.

## Running the tests

1. Follow the case's steps, exactly as written.
2. If it went well, press {{uat.pasar}}.
3. If not, press {{uat.fallar}}. Then edit the case and say what happened in {{uat.resultado_obtenido_rellenar_al_ejecutar}}.
4. If it cannot be tested yet, edit the case and set it to {{uat.estado_blocked}}.

At the top you see how many are in each status. When something fails, create a [task](app:/tasks) to fix it and repeat the test when it is done.

## Showing it to the client

1. With the project chosen, press {{uat.exportar_para_cliente}}.
2. Read the text and press {{uat.copiar_texto}}.
3. Paste it into an email or a document.

## Saying what changes in each release

The [Changelog](app:/changelog) explains what each release brings, in words the client understands. **Done by management, project managers, team leads and HR.**

**To have it prepared automatically:**

1. Choose the project and press {{changelog.generate}}.
2. In {{changelog.period_weeks}}, enter the weeks you want to summarise.
3. Enter the version, for example “2.1”, and press {{changelog.generate}} again.

The tasks finished in that time appear, each with its type. They are saved straight away, so review them.

**To add something by hand:** press {{changelog.add_entry}}, choose the type, enter the title and save.

**To read a whole note,** press its title. **To correct it,** press the pencil.

| Type | When it is used |
|---|---|
| {{changelog.type_feature}} | Something that did not exist before |
| {{changelog.type_improvement}} | Something that was already there and now works better |
| {{changelog.type_bugfix}} | A bug that has been fixed |
| {{changelog.type_breaking}} | The client has to do something before updating |

## Seeing what has been published

[Git Integration](app:/git) brings together the work of the code repositories:

- The first tab has the code's change proposals, who made them and whether they have already been merged.
- The second has the deployments: what has been published, where and whether it went well.

If {{git_integration.kpi_deploys_ko}} is not at zero, press the card to see which ones they are and ask the team before announcing the release.

Press any row to see all its details and open the change in the repository.

> [!importante] For a change to come out together with its task, the developer has to put the task code in the branch name or in the title. If they forgot, open the row, enter the code in {{git_integration.codigo_de_la_tarea}} and press {{git_integration.enlazar}}.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{uat.selecciona_un_proyecto_2}} | Choose the project in the list at the top |
| An error when marking a test | Only those who lead can do it. Tell your project manager |
| {{uat.sin_casos_filtro}} | Show all the statuses again |
| No entry appears when generating | There are no finished tasks in those weeks. Extend the period |
| {{git_integration.empty_prs_title}} | No repositories are connected. Press {{git_integration.conectar_repositorios}} and follow the steps |
