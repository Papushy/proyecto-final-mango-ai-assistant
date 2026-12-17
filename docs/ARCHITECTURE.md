# Mapa de capas

Estas rutas son la única referencia válida para ubicar archivos. Este fichero recoge decisiones estables del proyecto y solo cambia la parte afectada cuando una tarea cambia una de ellas. Los detalles de cada tarea van en su plan.

## Mapa de capas: servidor (`src-server/`)

El servidor usa la variante completa, con cuatro capas: tiene reglas de negocio (articulaciones a evitar, guía de peso, cifras que la IA puede proponer, límites de una rutina, un día con una sola rutina).

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `src-server/app/api/` | Rutas de FastAPI; modelos Pydantic en `api/model/`; solo invoca servicios de la Aplicación; no importa `app/domain/`, `app/database/`, `app/llm/`, `ollama` ni `sqlite3` |
| Aplicación | `src-server/app/services/` | Casos de uso; servicios que invoca la presentación y puertos del modelo y de las métricas en `services/model/`; funciones del agente en `services/chat_tools/`; transferencias en `services/data_model/`; no importa FastAPI, `ollama`, `sqlite3`, `posthog`, `app/database/`, `app/llm/` ni `app/telemetry/` |
| Dominio | `src-server/app/domain/` | Tipos de rutinas en `domain/data_model/`; errores de dominio y repositorios (`TrainingReader`, `TrainingWriter`) en `domain/model/`; reglas puras sin entrada ni salida; no importa ninguna otra capa ni librerías |
| Infraestructura | `src-server/app/llm/` | Adaptador de Ollama en `llm/model/`; implementa el puerto del modelo de la Aplicación |
| Infraestructura | `src-server/app/database/` | Dataclasses en `data_model/`, funciones de base en `dao/`, adaptadores en `model/` que implementan los repositorios de lectura y escritura del Dominio: el de lectura abre la base en modo solo lectura, el de escritura en lectura y escritura sin crearla, con una transacción por cambio, SQL en `sqlite/query/<tabla>/`, con los esquemas numerados y aplicados en orden; la versión del esquema se guarda en la base (`user_version`) y una base existente recibe los esquemas pendientes sin perder rutinas; fichero SQLite en `data/`, fuera del repositorio |
| Infraestructura | `src-server/app/telemetry/` | Adaptador de PostHog en `telemetry/model/`; implementa el puerto de métricas de la Aplicación |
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
    errors.py             límites de las peticiones del chat y traducción de errores
    routines.py           REST de rutinas (`/routines`)
    dependencies.py       dependencias compartidas de lectura y escritura
    model/                modelos Pydantic
    tests/
  services/               aplicación: casos de uso
    chat/                 respuesta a un mensaje: instrucciones, llamadas, controles y avisos
    chat_flows.py         detección de intención y flujos
    chat_tools/           funciones del agente: definiciones y ejecución
    routine_changes/      cambios de rutinas con confirmación: argumentos, planes, correcciones y aplicación
    routine_review/       ajuste temporal y cambios preguntados uno a uno
    routine_recommendation/    rutina recomendada a partir del formulario
    exercise_alternatives.py   datos del catálogo para que el modelo recomiende alternativas a un ejercicio
    data_model/           transferencias de la conversación, de las rutinas y de las métricas
    model/                `ChatService` y `RoutineService`, puertos del modelo y de las métricas (`AgentTelemetry`), `RoutineMapping`, `PendingChanges` y excepciones, `InvalidChange` incluida
    tests/
  domain/                 dominio: reglas del negocio
    joint_safety.py       articulaciones a evitar y comprobación de propuestas
    weight_guide.py       guía de peso por nivel, material y grupo muscular
    load_policy.py        series, repeticiones y peso que la IA puede escribir
    routine_rules.py      límites de una rutina
    wording.py            cómo se comparan y se nombran rutinas y ejercicios
    data_model/           tipos de rutinas y catálogo
    tests/
    model/                repositorios `TrainingReader` y `TrainingWriter`, y catálogo de errores
  llm/                    infraestructura del modelo
    model/                adaptador de Ollama
    tests/
  telemetry/              infraestructura de las métricas
    model/                adaptador de PostHog
  database/               infraestructura de la base
    data/                 fichero SQLite, fuera del repositorio
    data_model/           filas de rutinas, ejercicios, catálogo
    dao/                  funciones de base
      tests/
    model/                adaptadores de los puertos de lectura y de escritura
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
- En `services/`, un caso de uso con varias responsabilidades es una subcarpeta con un módulo por responsabilidad; sus dataclasses y clases siguen en `services/data_model/` y `services/model/`.
- `application.py` crea la app, activa CORS para la WebView de Tauri y Vite, y conecta las piezas (`create_app`, `model_from_environment`). `main.py` tiene una línea de código y reexporta `app` para `uvicorn main:app`.

## Docker del servidor

Docker es para ejecutar el servidor (desarrollo y despliegue), no para la app móvil ni para Ollama.

- `src-server/Dockerfile`: etapa `dev` (dependencias y pytest, código montado) y etapa `runtime` (sin pytest, código copiado, usuario sin privilegios).
- `src-server/compose.yaml` es el despliegue; `compose.dev.yaml` se le superpone para desarrollo, con otro nombre de proyecto y por tanto otro volumen.
- Ollama queda en el anfitrión, con su modelo y su GPU; el contenedor llega a él por `host.docker.internal`.
- `uvicorn` escucha en `0.0.0.0` dentro del contenedor y compose publica el puerto solo en `127.0.0.1` del anfitrión.
- La base va en un volumen con nombre montado en `app/database/data/`.

## Mapa de capas: app móvil (`src_mobile/`)

Variante ligera: el frontend muestra pantallas y llama al servidor por HTTP; no hay capa de dominio propia en el dispositivo.

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `src_mobile/src/pages/`, `src_mobile/src/components/` | Conversación, rutinas, avisos legales, navegación y formularios; los hooks con el estado de una pantalla van en `pages/<pantalla>/` |
| Aplicación | `src_mobile/src/lib/` | URL base (`serverConfig`), consentimiento del chat y textos legales |
| Infraestructura | `src_mobile/src/api/` | Clientes HTTP hacia `POST /chat` y el REST de rutinas |
| Infraestructura | `src_mobile/src-tauri/` | Shell Tauri 2 y plugins nativos |
| Shared | `src_mobile/src/shared/` | Tipos de la conversación y de las rutinas; no importa ninguna otra carpeta. `lib/` toma de aquí los tipos y no importa `api/` |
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
    shared/
    styles/         `theme.css` importa un fichero por zona
  src-tauri/
```

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `src-server/main.py` | Fichero que impone uvicorn | Una línea de código: reexporta `app` desde `app.application`. La composición vive en `src-server/app/application.py` |

## Intensidad y organización

- Intensidad: servidor, completa; app móvil, ligera: delega la persistencia y las reglas en el servidor y pasa a completa con su primera regla de negocio.
- Organización: solo por capa, con un solo dominio (rutinas).
- Nombres de archivo: `snake_case` en Python; esquemas SQL como `NNN_descripcion.sql`.
- Unidades por archivo: varias funciones relacionadas por módulo.

## Estilo de los casos de uso

Funciones.

## Vocabulario de operaciones

Los identificadores del código van en inglés. La spec y la documentación nombran las operaciones con los verbos del negocio en español: guardar, editar, eliminar y consultar (R-EST-09). El nombre en inglés de cada operación, también el de lectura, lo fija el plan de la tarea que la crea (R-EST-10). El esquema SQL (tablas, columnas y valores) sigue en español: es el modelo de datos.

- Verbo de lectura: `consultar` en la spec y la documentación; su nombre en el código lo fija el plan de la tarea que cree la lectura.

**REST de rutinas** (`src-server/app/api/routines.py`, prefijo `/routines`): operaciones de presentación que delegan en `RoutineService`, que usa los repositorios `TrainingReader` y `TrainingWriter`, sin `chat_tools` ni confirmación por conversación. En prosa del negocio: consultar el listado (`GET /routines`) o una rutina por día (`GET /routines/{weekday}`); guardar una rutina completa (`PUT /routines/{weekday}`, query `replace`); editar nombre o día (`PATCH /routines/{weekday}`); eliminar la rutina (`DELETE /routines/{weekday}`); guardar un ejercicio (`POST /routines/{weekday}/exercises`); editar o eliminar un ejercicio por posición (`PUT` o `DELETE` … `/exercises/{position}`). `weekday` es un día de la semana en español sin tildes. `RoutineNotFoundError` y `ExerciseNotFoundError` → 404; `RoutineDayTakenError` → 409; validación → 422. Los cuerpos de error no repiten nombres de ejercicios ni texto de chat.

**Flujos del chat** (`src-server/app/services/chat_flows.py`): `POST /chat` sin `flow` hace una llamada corta al modelo, solo con la función `open_flow`, para detectar la intención (recomendar, modificar, eliminar o adaptar). Si es modificar, eliminar o adaptar, responde con `flow` en paso `confirm`, con el día o los días con rutina entre los que elegir; si es recomendar, en paso `form`, y la app muestra un formulario. En ambos pasos la app bloquea la escritura hasta terminar o salir. `POST /chat/recommendation` (`services/routine_recommendation/`) recibe los datos del formulario, filtra el catálogo (material elegido o sin material, nivel elegido o inferior, grupos pedidos, músculos y articulaciones lesionados), pide al modelo que elija entre lo admitido, comprueba la respuesta, la completa si hace falta y devuelve la rutina sin guardarla; las lesiones no llegan al modelo ni se guardan. La app la guarda con `PUT /routines/{weekday}` al pulsar Sí y, ante un 409, pregunta si reemplazar. Eliminar no sigue por escrito: con el día ya conocido, al detectar la intención o al continuar, el servidor responde sin llamar al modelo con `flow` en paso `popup` y la pregunta «¿Quieres eliminar la rutina del día y músculos?», con los músculos de los ejercicios que están en el catálogo (sin ninguno, nombra la rutina); la app la muestra en un popup y con «Sí» elimina por `DELETE /routines/{weekday}`. Con `flow` en la petición no se detecta intención y la conversación sigue por escrito (paso `text`) hasta que se guarda un cambio. La llamada de detección se añade a cada mensaje sin flujo abierto.

**Cambios uno a uno** (`src-server/app/services/routine_review/`): en el flujo de modificar, una llamada corta al modelo, con la rutina guardada y solo las funciones de cambiar, quitar y añadir ejercicio y editar la rutina, extrae lo que pide el usuario. Nada se guarda: la respuesta lleva `flow` en paso `review`, con los cambios pendientes y la pregunta por el primero. La app responde a `POST /chat/changes` (`accept` y la lista), que aplica o descarta el primero sin llamar al modelo y pregunta por el siguiente. El servidor no guarda estado: los pendientes viajan en la petición, así que salir del flujo los descarta. En el flujo de adaptar, la misma llamada extrae el ajuste; la respuesta enseña la rutina ajustada sin guardar, en paso `offer`: con No termina y con Sí empieza la revisión uno a uno. Si el usuario declaró dolor en una articulación, el ajuste quita además los ejercicios del catálogo que la cargan.

**Métricas de uso** (`src-server/app/telemetry/`): la petición lleva `telemetry_consent`; con él, `ChatService` entrega al puerto `AgentTelemetry` el resultado (completada, fallida o cancelada), la acción, el código de error y la duración, y `PosthogTelemetry` lo envía como evento anónimo con una lista cerrada de propiedades. Sin `MANGO_POSTHOG_KEY` no se envía nada, y un fallo al enviar no afecta al chat.

## Errores de dominio

- Cómo se entregan: excepciones de Python.
- Catálogo: `src-server/app/domain/model/errors.py`, cada error con un código estable: `routine_day_taken`, `routine_not_found`, `exercise_not_found` y `routine_full`. La Aplicación los reexporta en `services/model/errors.py` para que la Presentación no importe el Dominio.

## Verificación de fronteras

- Herramienta: ninguna. Un test de pytest comprueba los imports prohibidos de `domain/`, `services/`, `api/`, `database/`, `llm/` y `telemetry/`.
- Comando: desde `src-server/`, `.venv/Scripts/python -m pytest -q app/tests/test_layer_boundaries.py`, que también corre con la suite entera.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-12-11 | R-EST-06 (DEF) | Sin herramienta de verificación de fronteras; un test comprueba los imports de cada capa | El servidor es una carpeta pequeña y la persona responsable prefiere no añadir herramientas |
| 2026-12-16 | R-GEN-05 | Variante completa en el servidor; sustituye a la ligera | Hay reglas de negocio |
| 2026-12-11 | R-EST-09, R-EST-10 | Identificadores del código en inglés; los verbos del negocio en español quedan para la spec y la documentación | Decisión de la persona responsable. El esquema SQL sigue en español por ser el modelo de datos |
| 2026-12-14 | R-EST-07, R-EST-08, R-FLU-08 | En `src-server/app/`, la dataclass va en `data_model/` de su carpeta, la función de base en `database/dao/`, el SQL en `database/sqlite/query/<tabla>/` y la clase que no es dataclass en `model/` de su carpeta. `main.py` reexporta `app` en una línea. La raíz de composición es `app/application.py` | Convención de ubicación para el desarrollo futuro. uvicorn impone `main.py` y la composición queda en la raíz |
| 2026-12-14 | R-ERR-03 (INV) | El adaptador de Ollama traduce un error de respuesta que no es 404 a un error técnico con solo el código de estado, sin encadenar la causa | El texto de Ollama puede llevar salida del modelo con datos de salud y no debe llegar al registro (R-ERR-16) |
| 2026-12-16 | R-APL-05 | La transacción la abre el repositorio: cada método de escritura es una operación atómica | Cada caso de uso hace una sola escritura; no hace falta una unidad de trabajo |
| 2026-12-16 | R-GEN-06 | Los módulos de la conversación en `services/` se llaman entre sí | Son partes de un mismo caso de uso, responder en el chat; separarlos duplicaría la confirmación de cambios |
| 2026-12-16 | R-DOM-03, R-ERR-01 | Los tipos de rutinas son dataclasses inmutables sin validación propia; la forma de los argumentos del modelo, la localización de rutinas y ejercicios y el día ocupado al proponer un cambio se comprueban en `services/routine_changes/`, con `InvalidChange`, fuera del catálogo | Sus mensajes son instrucciones para el modelo, no errores para el cliente |
| 2026-12-16 | R-GEN-05 | La app móvil sigue en variante ligera | Las reglas de negocio viven en el servidor |
