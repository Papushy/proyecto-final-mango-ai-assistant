# Mapa de capas

Estas rutas son la única referencia válida para ubicar archivos. Este fichero recoge decisiones estables del proyecto y solo cambia la parte afectada cuando una tarea cambia una de ellas. Los detalles de cada tarea van en su plan.

## Mapa de capas: servidor (`src-server/`)

El servidor es una sola carpeta pequeña, en variante ligera: sin capa de dominio propia.

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `src-server/app/api/` | Rutas de FastAPI; modelos Pydantic en `api/model/` |
| Aplicación | `src-server/app/services/` | Casos de uso; funciones del agente en `services/chat_tools.py`; dataclasses en `services/data_model/`; puertos del modelo, de lectura de rutinas y catálogo, de escritura de rutinas y del consumo de tokens en `services/model/`; no importa FastAPI, `ollama`, `sqlite3` ni `app/database/` |
| Dominio | No aplica | Variante ligera: sin capa de dominio propia |
| Infraestructura | `src-server/app/llm/` | Adaptador de Ollama en `llm/model/`; implementa el puerto del modelo de la Aplicación |
| Infraestructura | `src-server/app/database/` | Dataclasses en `data_model/`, funciones de base en `dao/`, adaptadores en `model/` que implementan los puertos de lectura, de escritura y del consumo de la Aplicación: el de lectura abre la base en modo solo lectura, el de escritura en lectura y escritura sin crearla, con una transacción por cambio, y el del consumo en lectura y escritura para guardar y en solo lectura para consultar, SQL en `sqlite/query/<tabla>/`, con los esquemas numerados y aplicados en orden; la versión del esquema se guarda en la base (`user_version`) y una base existente recibe los esquemas pendientes sin perder rutinas; fichero SQLite en `data/`, fuera del repositorio |
| Shared | No aplica | |
| Platform | No aplica | |
| Raíz de composición | `src-server/app/application.py` | Crea la app de FastAPI, activa CORS para la WebView de Tauri y Vite, y conecta las piezas. `uvicorn main:app` resuelve `app` por `src-server/main.py`, que solo la reexporta |
| Pruebas | `src-server/<carpeta>/tests/`, `src-server/app/tests/`, `src-server/tests/` | Junto a lo que prueban. `app/tests/` prueba la composición; `src-server/tests/` prueba que `main` reexporta `app` |

## Árbol y criterios de `src-server/app/`

Cada archivo nuevo del servidor sigue este árbol y estos criterios.

```text
src-server/app/
  application.py          raíz de composición
  api/                    presentación: rutas
    chat.py               conversación (`POST /chat`)
    routines.py           REST de rutinas (`/routines`)
    usage.py              consumo de tokens (`GET /usage`, `GET /usage/{chat_id}`)
    dependencies.py       dependencias compartidas de lectura y escritura
    model/                modelos Pydantic
    tests/
  services/               aplicación: casos de uso
    chat_tools.py         funciones del agente
    routine_changes.py    cambios de rutinas con confirmación
    routine_review.py     ajuste temporal y cambios preguntados uno a uno
    joint_safety.py       articulaciones a evitar y comprobación de propuestas
    weight_guide.py       guía de peso por nivel, material y grupo muscular
    routine_recommendation.py  rutina recomendada a partir del formulario
    data_model/           dataclasses de la conversación, de las lecturas y del consumo
    model/                puertos del modelo, de lectura, de escritura y del consumo (`UsageStore`), `MeteredChatModel`, que suma los tokens de cada llamada al modelo, `PendingChanges`, que recuerda en memoria los cambios propuestos sin confirmar, y excepciones
    tests/
  llm/                    infraestructura del modelo
    model/                adaptador de Ollama
    tests/
  database/               infraestructura de la base
    data/                 fichero SQLite, fuera del repositorio
    data_model/           dataclasses de rutinas y ejercicios
    dao/                  funciones de base
      tests/
    model/                adaptadores de los puertos de lectura, de escritura y del consumo (`SqliteUsageStore`)
      tests/
    sqlite/
      initialize.py       arranque de la base y migraciones
      query/
        <tabla>/          SQL de esa tabla
        pragma/
        sqlite_master/
      tests/
  tests/                  pruebas de la composición
```

`src-server/main.py` queda fuera de este árbol. `src-server/tests/` prueba que `main` reexporta `app`.

- Una dataclass y sus funciones de mapeo van en `data_model/` de su carpeta.
- Una función que usa la base va en `database/dao/`. Recibe la conexión SQLite abierta y deja la confirmación de la transacción a quien la llama.
- El SQL de producción va en `database/sqlite/query/<tabla>/`, un fichero `.sql` por sentencia, en `snake_case`. El esquema de una tabla lleva el prefijo `NNN_descripcion.sql` en la carpeta de esa tabla. `pragma/` y `sqlite_master/` agrupan esas sentencias. `sqlite/initialize.py` aplica los esquemas en orden. Los esquemas 003 y 004 del catálogo abarcan sus tres tablas y van en `catalogo_ejercicios/`.
- Una clase que no es dataclass va en `model/` de su carpeta.
- `application.py` crea la app, activa CORS para la WebView de Tauri y Vite, y conecta las piezas (`create_app`, `model_from_environment`). `main.py` tiene una línea de código y reexporta `app` para `uvicorn main:app`.

## Mapa de capas: app móvil (`src_mobile/`)

Variante ligera: el frontend muestra pantallas y llama al servidor por HTTP; no hay capa de dominio propia en el dispositivo.

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `src_mobile/src/pages/`, `src_mobile/src/components/` | Conversación, rutinas, avisos legales, navegación y formularios |
| Aplicación | `src_mobile/src/lib/` | URL base (`serverConfig`), consentimiento del chat y textos legales |
| Infraestructura | `src_mobile/src/api/` | Clientes HTTP hacia `POST /chat` y el REST de rutinas |
| Infraestructura | `src_mobile/src-tauri/` | Shell Tauri 2 y plugins nativos |
| Raíz de composición | `src_mobile/src/main.tsx`, `src_mobile/src/App.tsx` | Entrada del frontend y cambio entre pantallas; conversación y rutinas quedan montadas para no perder el hilo del chat |
| Pruebas | `src_mobile/src/**/*.test.ts` | Vitest, junto al módulo que prueban |

Árbol orientativo del frontend:

```text
src_mobile/
  src/
    pages/
    components/
    api/
    lib/
    styles/
  src-tauri/
```

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `src-server/main.py` | Fichero que impone uvicorn | Una línea de código: reexporta `app` desde `app.application`. La composición vive en `src-server/app/application.py` |

## Intensidad y organización

- Intensidad: servidor y app móvil, ligera. El servidor guarda y lee rutinas sin reglas de negocio; la app delega la persistencia en el servidor; cualquiera de las dos pasa a completa con la primera regla de negocio.
- Organización: solo por capa, con un solo dominio (rutinas).
- Nombres de archivo: `snake_case` en Python; esquemas SQL como `NNN_descripcion.sql`.
- Unidades por archivo: varias funciones relacionadas por módulo.

## Estilo de los casos de uso

Funciones.

## Vocabulario de operaciones

Los identificadores del código van en inglés. La spec y la documentación nombran las operaciones con los verbos del negocio en español: guardar, editar, eliminar y consultar (R-EST-09). El nombre en inglés de cada operación, también el de lectura, lo fija el plan de la tarea que la crea (R-EST-10). El esquema SQL (tablas, columnas y valores) sigue en español: es el modelo de datos.

- Verbo de lectura: `consultar` en la spec y la documentación; su nombre en el código lo fija el plan de la tarea que cree la lectura.

**REST de rutinas** (`src-server/app/api/routines.py`, prefijo `/routines`): operaciones de presentación que delegan en los puertos `TrainingReader` y `TrainingWriter`, sin `chat_tools` ni confirmación por conversación. En prosa del negocio: consultar el listado (`GET /routines`) o una rutina por día (`GET /routines/{weekday}`); guardar una rutina completa (`PUT /routines/{weekday}`, query `replace`); editar nombre o día (`PATCH /routines/{weekday}`); eliminar la rutina (`DELETE /routines/{weekday}`); guardar un ejercicio (`POST /routines/{weekday}/exercises`); editar o eliminar un ejercicio por posición (`PUT` o `DELETE` … `/exercises/{position}`). `weekday` es un día de la semana en español sin tildes. `RoutineNotFoundError` y `ExerciseNotFoundError` → 404; `RoutineDayTakenError` → 409; validación → 422. Los cuerpos de error no repiten nombres de ejercicios ni texto de chat.

**Flujos del chat** (`src-server/app/services/chat_flows.py`): `POST /chat` sin `flow` hace una llamada corta al modelo, solo con la función `open_flow`, para detectar la intención (recomendar, modificar, eliminar o adaptar). Si es modificar, eliminar o adaptar, responde con `flow` en paso `confirm`, con el día o los días con rutina entre los que elegir; si es recomendar, en paso `form`, y la app muestra un formulario. En ambos pasos la app bloquea la escritura hasta terminar o salir. `POST /chat/recommendation` (`services/routine_recommendation.py`) recibe los datos del formulario, filtra el catálogo (material elegido o sin material, nivel elegido o inferior, grupos pedidos, músculos y articulaciones lesionados), pide al modelo que elija entre lo admitido, comprueba la respuesta, la completa si hace falta y devuelve la rutina sin guardarla; las lesiones no llegan al modelo ni se guardan. La app la guarda con `PUT /routines/{weekday}` al pulsar Sí y, ante un 409, pregunta si reemplazar. Eliminar no sigue por escrito: con el día ya conocido, al detectar la intención o al continuar, el servidor responde sin llamar al modelo con `flow` en paso `popup` y la pregunta «¿Quieres eliminar la rutina del día y músculos?», con los músculos de los ejercicios que están en el catálogo (sin ninguno, nombra la rutina); la app la muestra en un popup y con «Sí» elimina por `DELETE /routines/{weekday}`. Con `flow` en la petición no se detecta intención y la conversación sigue por escrito (paso `text`) hasta que se guarda un cambio. La llamada de detección se añade a cada mensaje sin flujo abierto.

**Cambios uno a uno** (`src-server/app/services/routine_review.py`): en el flujo de modificar, una llamada corta al modelo, con la rutina guardada y solo las funciones de cambiar, quitar y añadir ejercicio y editar la rutina, extrae lo que pide el usuario. Nada se guarda: la respuesta lleva `flow` en paso `review`, con los cambios pendientes y la pregunta por el primero. La app responde a `POST /chat/changes` (`accept` y la lista), que aplica o descarta el primero sin llamar al modelo y pregunta por el siguiente. El servidor no guarda estado: los pendientes viajan en la petición, así que salir del flujo los descarta. En el flujo de adaptar, la misma llamada extrae el ajuste; la respuesta enseña la rutina ajustada sin guardar, en paso `offer`: con No termina y con Sí empieza la revisión uno a uno. Si el usuario declaró dolor en una articulación, el ajuste quita además los ejercicios del catálogo que la cargan.

**Consumo de tokens** (`src-server/app/api/usage.py`, prefijo `/usage`): `POST /chat` acepta un `chat_id` (UUID) opcional; sin él abre un chat nuevo y lo devuelve en la respuesta. El adaptador de Ollama lee `prompt_eval_count` y `eval_count` de cada llamada, `MeteredChatModel` las suma por petición y `UsageStore` las acumula por chat en la tabla `consumo_chats` (esquema 005). `GET /usage` devuelve el total de todos los chats y el de cada uno; `GET /usage/{chat_id}`, el de un chat (404 si no tiene). Solo se guardan números, el identificador y la fecha UTC de la última actualización, nunca texto de la conversación; si guardar falla, el chat responde igual y se registra solo el tipo de error. La app móvil (`src_mobile/src/api/chatClient.ts`) aún no reenvía `chat_id`: hasta que lo haga, cada mensaje cuenta como un chat nuevo y solo el total es fiable, no el desglose por chat.

## Errores de dominio

- Cómo se entregan: excepciones de Python.
- Catálogo: no hay; se crea con la primera regla de negocio.

## Verificación de fronteras

- Herramienta: ninguna. Un test de pytest comprueba que `app/services/` no importa `app.database`, `app.llm`, `ollama`, `fastapi` ni `sqlite3`; el resto de fronteras no se comprueba.
- Comando: desde `src-server/`, `.venv/Scripts/python -m pytest -q app/services/tests/test_chat_tools.py::test_services_do_not_import_infrastructure`, que también corre con la suite entera.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-12-11 | R-EST-06 (DEF) | Sin herramienta de verificación de fronteras; solo un test comprueba los imports de `app/services/` | El servidor es una carpeta pequeña y la persona responsable prefiere no añadir herramientas |
| 2026-12-11 | R-GEN-05 | Variante ligera en el servidor | No hay reglas de negocio |
| 2026-12-11 | R-EST-09, R-EST-10 | Identificadores del código en inglés; los verbos del negocio en español quedan para la spec y la documentación | Decisión de la persona responsable. El esquema SQL sigue en español por ser el modelo de datos |
| 2026-12-14 | R-EST-07, R-EST-08, R-FLU-08 | En `src-server/app/`, la dataclass va en `data_model/` de su carpeta, la función de base en `database/dao/`, el SQL en `database/sqlite/query/<tabla>/` y la clase que no es dataclass en `model/` de su carpeta. `main.py` reexporta `app` en una línea. La raíz de composición es `app/application.py` | Convención de ubicación para el desarrollo futuro. uvicorn impone `main.py` y la composición queda en la raíz |
| 2026-12-14 | R-ERR-03 (INV) | El adaptador de Ollama traduce un error de respuesta que no es 404 a un error técnico con solo el código de estado, sin encadenar la causa | El texto de Ollama puede llevar salida del modelo con datos de salud y no debe llegar al registro (R-ERR-16) |
| 2026-12-15 | R-EST-07, R-EST-08 | Pendiente de decidir, sin excepción aprobada: `database/dao/chat_usage.py` define su mapeo en `dao/` y devuelve tipos de `services`, en vez de usar una dataclass de fila en `database/data_model/` como los demás DAO. Hay que moverlo o registrarlo aquí como excepción | Lo señaló la revisión de la pull request del consumo de tokens como opcional y no cambia ningún resultado |
