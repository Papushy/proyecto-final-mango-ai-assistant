<!-- setup-compliance sha256=a295ae77e8fc19f13ec6f785ecb2aee7e292509b0772bc2fe6aae302c9563797 -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-11.

## Datos del proyecto

- **Rol en el tratamiento:** responsable.
- **Interesados:** el propio usuario, mayor de 14 años.
- **Categorías especiales:** sí, datos de salud (lesiones, dolor y estado físico). Solo se tratan durante la conversación con el modelo local, que puede conservar el contexto en la memoria del ordenador hasta 30 minutos después de la última respuesta, y no se guardan en la base de datos.
- **Estado de la DPIA:** pendiente. Este documento es su base.

Fuente: docs/CONSTITUTION.md, sección «Datos personales»; el plazo de 30 minutos en memoria, src-server/app/llm/model/ollama_chat.py

## 1. Descripción del tratamiento y sus fines

- **Datos que se guardan:** rutinas de entrenamiento (día y nombre de cada rutina; nombre, series, repeticiones, peso y orden de cada ejercicio) y un catálogo propio de ejercicios comunes para recomendar. El catálogo no son datos personales: describe ejercicios con nombre, grupos musculares, material, nivel, instrucciones y articulaciones que carga. Las articulaciones que el usuario pide evitar al consultar el catálogo no se guardan en la base, en ficheros ni en registros. Todo está en un fichero SQLite en el ordenador del usuario (`src-server/app/database/data/mango.db`), fuera del repositorio.
- **Datos que no se guardan:** lo que el usuario cuenta de su cuerpo o su estado (lesiones, dolor, cansancio). El modelo local lo recibe durante la conversación y el asistente no lo recuerda entre conversaciones. Las lesiones marcadas en el formulario de recomendación llegan solo al servidor local, que las usa para filtrar el catálogo en esa petición: no se envían al modelo ni se guardan.
- **Mensajes de la conversación:** en el servidor solo viven durante la petición a `/chat`. El servidor no los guarda en la base de datos, en ficheros ni en los registros, y el único destino al que los envía es Ollama en el propio ordenador (`http://127.0.0.1:11434` por defecto; con Docker, `http://host.docker.internal:11434`, que es el mismo ordenador). La dirección se cambia con `MANGO_OLLAMA_HOST`, que solo admite direcciones del propio ordenador. El servidor no arranca si el nombre del modelo acaba en `:cloud` o en `-cloud`, las formas de nombre de los modelos de nube; arrancar Ollama con `OLLAMA_NO_CLOUD=1` cubre los modelos de nube con otro nombre. El servidor pide a Ollama que mantenga el modelo cargado 30 minutos después de cada respuesta, un plazo fijado en el código; mientras sigue cargado, Ollama puede conservar el contexto de la última conversación en la memoria del ordenador. Lo libera al descargar el modelo, cuando pasan esos 30 minutos sin peticiones o antes con `ollama stop <modelo>`.
- **Funciones de consulta del agente:** el modelo consulta la rutina de un día y el catálogo con funciones que abren la base en modo solo lectura. En el servidor, sus argumentos y las articulaciones a evitar solo viven durante la petición: no se guardan en la base ni en ficheros, no se escriben en los registros del servidor y no salen en los mensajes de error.
- **Funciones de escritura del agente:** con seis funciones, el modelo guarda, edita y elimina rutinas y ejercicios solo tras la confirmación del usuario. El servidor muestra antes en la respuesta el cambio completo, con el texto exacto de los nombres que se van a guardar, y lo escribe solo si el mensaje del asistente justo anterior contiene la propuesta completa de ese cambio con el mismo texto, salvo los espacios y los saltos de línea, y el siguiente mensaje del usuario lo confirma; un mensaje con la palabra «no» o un signo de interrogación (`?` o `¿`) no confirma. Es el mismo tratamiento de rutinas que describe esta evaluación, con su misma base jurídica: estas funciones solo guardan día, nombre de rutina y, por ejercicio, nombre, series, repeticiones y peso. Sus argumentos se guardan en la base solo cuando el usuario confirma el cambio; no se escriben en los registros, que anotan solo el nombre de la operación guardada, y no salen en los mensajes de error.
- **Edición y eliminación:** editar o eliminar una rutina o un ejercicio cambia o borra el dato en la base, sin bloquearlo ni dejar copias. El motivo está en «Base jurídica».
- **Resultados de las funciones:** se envían solo a Ollama en el propio ordenador, por el mismo cliente y la misma dirección que la conversación, durante la petición. De la rutina, el día, el nombre y, por ejercicio, nombre, series, repeticiones y peso, sin identificadores internos; del catálogo, los ejercicios sin sus instrucciones. Como parte del contexto de la conversación, Ollama puede conservar en la memoria del ordenador las llamadas a funciones y sus resultados hasta 30 minutos después de la última respuesta, igual que los mensajes.
- **Métricas de uso (PostHog):** solo con el consentimiento del usuario, que la app pide en una casilla desactivada por defecto y envía en cada petición (`telemetry_consent`), el servidor manda a PostHog, en la región de la UE, un evento por petición a `/chat`, `/chat/recommendation` y `/chat/changes` con el resultado (completada, fallida o cancelada), la acción, el código de error y la duración. No lleva texto de la conversación, rutinas, identificador del usuario ni del chat: cada evento es anónimo, sin perfil de persona y sin geolocalización, y el adaptador descarta las propiedades que añade el SDK (sistema operativo y versiones). Como en cualquier petición de red, PostHog recibe la dirección IP pública desde la que se envía. El servidor no guarda los eventos. Sin `MANGO_POSTHOG_KEY` no se envía nada.
- **Conservación:** las rutinas y los ejercicios se guardan hasta que el usuario los elimina. Ninguna función los borra por plazo ni de forma automática, y eliminar una rutina elimina también sus ejercicios. Con Docker, la base está en un volumen del ordenador y se borra con `docker compose down -v`. La tabla de consumo de tokens de versiones anteriores (`consumo_chats`) se borra al arrancar el servidor. La conservación de los eventos en PostHog la fija el proyecto de PostHog y está sin decidir.
- **Fines:** recordar la rutina de cada día, dar consejos orientativos sobre lo que el usuario comenta y, con consentimiento, saber si el asistente cumple lo que se le pide.
- **Sistemas:** app móvil Tauri 2, servidor local, modelo local en Ollama y conexión por Tailscale desde fuera de casa, y PostHog (UE) como servicio externo para las métricas de uso.

Fuente: docs/CONSTITUTION.md, secciones «Alcance» y «Principios»; entrevista (2026-12-11); src-server/app/database/dao/routines.py y src-server/app/database/dao/exercises.py; src-server/app/api/chat.py, src-server/app/llm/model/ollama_chat.py y src-server/app/application.py; src-server/app/services/chat.py, src-server/app/services/chat_tools.py, src-server/app/services/routine_changes.py, src-server/app/database/model/sqlite_training_reader.py y src-server/app/database/model/sqlite_training_writer.py; src-server/app/services/model/chat_service.py y src-server/app/telemetry/model/posthog_telemetry.py

## 2. Necesidad y proporcionalidad

- **Minimización:** la base de datos se limita a rutinas y al catálogo de ejercicios, y excluye los datos de salud; las articulaciones a evitar en una consulta del catálogo no se persisten. Lo comprueban los tests del esquema (`test_schemas.py`): fallan si `rutinas` o `ejercicios` ganan una columna fuera de la lista. Los eventos de PostHog tienen una lista cerrada de propiedades, comprobada en `test_telemetry.py`.
- **Limitación de la finalidad:** los datos de la conversación solo sirven para responder en esa conversación.
- **Base jurídica:** el interesado y el responsable son la misma persona, que guarda sus rutinas para uso exclusivamente personal. Mientras el uso sea exclusivamente personal, confirmado por la persona responsable, guardar las rutinas encaja en la excepción del art. 2.2.c (actividad exclusivamente personal o doméstica, sin conexión con una actividad profesional o comercial). Si dejara de serlo, la base sería el consentimiento del usuario (RGPD 6.1.a). Por esa misma excepción, y porque los datos solo están en el ordenador del usuario, el bloqueo de datos de LOPDGDD 32 no se aplica al editar o eliminar rutinas y ejercicios. Lo decide la persona responsable del proyecto.
- **Base jurídica de las métricas de uso:** el consentimiento del usuario (RGPD 6.1.a), aparte del de la conversación y retirable en la misma pantalla; al retirarlo, la siguiente petición ya no genera evento.
- **Base jurídica de la conversación:** la conversación puede contener datos de salud, y su base jurídica es el consentimiento explícito del usuario (RGPD 6.1.a y 9.2.a). La excepción de uso exclusivamente personal solo vale mientras el uso lo sea.
- **Retirada del consentimiento en el servidor:** de la conversación no queda nada que borrar, porque el servidor no la guarda. Los eventos ya enviados a PostHog no se pueden localizar por persona, porque no llevan identificador.

Fuente: docs/CONSTITUTION.md, sección «Principios»; RGPD art. 2.2.c y considerando 18; RGPD art. 4.1, 6.1.a, 7 y 9.2.a; LOPDGDD art. 6, 9 y 32; src-server/app/database/sqlite/tests/test_schemas.py y src-server/app/api/tests/test_telemetry.py

> **Hueco:** El consentimiento de métricas guarda la versión del texto, no quién ni cuándo lo dio. Faltan el contrato de encargado del tratamiento con PostHog (RGPD 28) y el plazo de conservación de los eventos.

## 3. Riesgos para los derechos de los interesados

| Riesgo | Probabilidad | Gravedad | Ítem y artículo |
| --- | --- | --- | --- |
| Datos de salud de la conversación guardados por error en la base de datos o en registros | A valorar | Alta | DP-05, RGPD 9 y DP-01, RGPD 5 |
| Acceso de terceros a las rutinas o a la conversación a través de la conexión remota | A valorar | Media | DP-11, RGPD 32 |
| Servicios externos que reciben datos personales sin estar nombrados | A valorar | Media | DP-10, RGPD 28 |
| Valores por defecto menos restrictivos que los necesarios al añadir campos nuevos | A valorar | Baja | DP-09, RGPD 25 |

Fuente: .claude/skills/data-protection-guideline/assets/checklist.md; entrevista (2026-12-11)

> **Hueco:** La probabilidad y la gravedad no están valoradas. Las decide la persona responsable cuando exista el diseño.

## 4. Medidas previstas

| Riesgo | Medida | Estado |
| --- | --- | --- |
| Datos de salud guardados por error | La base solo tiene tablas de rutinas y del catálogo de ejercicios, sin datos de salud; el agente solo ejecuta funciones sobre rutinas y el catálogo; los registros del servidor no escriben el texto de la conversación | Parcial: la base solo tiene tablas de rutinas y del catálogo, y los tests del esquema (`test_schemas.py`) fallan si `rutinas` o `ejercicios` ganan una columna fuera de la lista. Los registros y las respuestas de error del servidor no llevan el texto de la conversación. Las funciones de consulta abren la base en modo solo lectura y no guardan, registran ni devuelven en errores sus argumentos. Las funciones de escritura guardan rutinas y ejercicios solo tras la confirmación del usuario, que ve antes los nombres exactos que se van a guardar; el prompt pide al modelo no escribir dolor, lesiones ni otros datos de salud en esos nombres, y ni los registros ni los errores repiten sus argumentos. La app está prevista |
| Acceso de terceros por la conexión remota | Acceso solo por Tailscale, sin exponer el servidor a internet, con control de acceso por dispositivo | Prevista, no implementada |
| Servicios externos sin nombrar | El único servicio externo es PostHog, con consentimiento previo y lista cerrada de propiedades; cualquier servicio nuevo se nombra en la spec | Parcial: la conversación y los resultados de las funciones solo van a Ollama en el propio ordenador, y a PostHog solo van las métricas descritas en la sección 1 |
| Valores por defecto permisivos | Cada campo nuevo se recoge solo si una finalidad escrita lo necesita | Prevista, no implementada |

Fuente: docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-11); src-server/app/database/sqlite/query/ y src-server/app/database/sqlite/tests/test_schemas.py; src-server/app/api/chat.py y src-server/app/application.py; src-server/app/services/chat.py, src-server/app/services/chat_tools.py, src-server/app/services/routine_changes.py y src-server/app/database/model/sqlite_training_reader.py; src-server/app/telemetry/model/posthog_telemetry.py

> **Hueco:** De estas medidas, solo están implementadas la parte de la base de datos y del servidor de la primera, con las funciones de escritura del agente sujetas a la confirmación del usuario, y la parte del servidor de la tercera. El resto espera al código de la app y de la conexión remota.

## Registro local de trazas

- **Monitoreo local de trazas:** no está activo.
- **Dónde se guardan:** no aplica.
- **Retención documentada:** no aplica. Si se activa Langfuse con setup-langfuse, la retención documentada es de 30 días.
- **Ámbito y acceso:** no aplica.

Fuente: .env.example

> **Hueco:** El fichero .env.example solo trae variables de Langfuse comentadas, que vienen del paquete. Si se activa el monitoreo, hay que describir qué trazas se guardan y comprobar que no recogen el texto de las conversaciones.

## Revisión

La persona responsable del proyecto revisa esta evaluación. Hay que repetirla si se guardan datos de la conversación, si se añade un servicio externo, si lo usan otras personas o si cambia el modelo.

Fuente: entrevista (2026-12-11)

> **Hueco:** Falta la fecha de la primera revisión.

Documento orientativo: no certifica cumplimiento ni es asesoramiento jurídico.
