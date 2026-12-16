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

- **Datos que se guardan:** rutinas de entrenamiento (día y nombre de cada rutina; nombre, series, repeticiones, peso y orden de cada ejercicio), el consumo de tokens de cada chat, descrito en «Consumo de tokens por chat», y un catálogo propio de ejercicios comunes para recomendar. El catálogo no son datos personales: describe ejercicios con nombre, grupos musculares, material, nivel, instrucciones y articulaciones que carga. Las articulaciones que el usuario pide evitar al consultar el catálogo no se guardan en la base, en ficheros ni en registros. Todo está en un fichero SQLite en el ordenador del usuario (`src-server/app/database/data/mango.db`), fuera del repositorio.
- **Datos que no se guardan:** lo que el usuario cuenta de su cuerpo o su estado (lesiones, dolor, cansancio). El modelo local lo recibe durante la conversación y el asistente no lo recuerda entre conversaciones. Las lesiones marcadas en el formulario de recomendación llegan solo al servidor local, que las usa para filtrar el catálogo en esa petición: no se envían al modelo ni se guardan.
- **Mensajes de la conversación:** en el servidor solo viven durante la petición a `/chat`. El servidor no los guarda en la base de datos, en ficheros ni en los registros, y el único destino al que los envía es Ollama en el propio ordenador (`http://127.0.0.1:11434` por defecto; con Docker, `http://host.docker.internal:11434`, que es el mismo ordenador). La dirección se cambia con `MANGO_OLLAMA_HOST`, que solo admite direcciones del propio ordenador. El servidor no arranca si el nombre del modelo acaba en `:cloud` o en `-cloud`, las formas de nombre de los modelos de nube; arrancar Ollama con `OLLAMA_NO_CLOUD=1` cubre los modelos de nube con otro nombre. El servidor pide a Ollama que mantenga el modelo cargado 30 minutos después de cada respuesta, un plazo fijado en el código; mientras sigue cargado, Ollama puede conservar el contexto de la última conversación en la memoria del ordenador. Lo libera al descargar el modelo, cuando pasan esos 30 minutos sin peticiones o antes con `ollama stop <modelo>`.
- **Funciones de consulta del agente:** el modelo consulta la rutina de un día y el catálogo con funciones que abren la base en modo solo lectura. En el servidor, sus argumentos y las articulaciones a evitar solo viven durante la petición: no se guardan en la base ni en ficheros, no se escriben en los registros del servidor y no salen en los mensajes de error.
- **Funciones de escritura del agente:** con seis funciones, el modelo guarda, edita y elimina rutinas y ejercicios solo tras la confirmación del usuario. El servidor muestra antes en la respuesta el cambio completo, con el texto exacto de los nombres que se van a guardar, y lo escribe solo si el mensaje del asistente justo anterior contiene la propuesta completa de ese cambio con el mismo texto, salvo los espacios y los saltos de línea, y el siguiente mensaje del usuario lo confirma; un mensaje con la palabra «no» o un signo de interrogación (`?` o `¿`) no confirma. Es el mismo tratamiento de rutinas que describe esta evaluación, con su misma base jurídica: estas funciones solo guardan día, nombre de rutina y, por ejercicio, nombre, series, repeticiones y peso. Sus argumentos se guardan en la base solo cuando el usuario confirma el cambio; no se escriben en los registros, que anotan solo el nombre de la operación guardada, y no salen en los mensajes de error.
- **Edición y eliminación:** editar o eliminar una rutina o un ejercicio cambia o borra el dato en la base, sin bloquearlo ni dejar copias. El motivo está en «Base jurídica».
- **Resultados de las funciones:** se envían solo a Ollama en el propio ordenador, por el mismo cliente y la misma dirección que la conversación, durante la petición. De la rutina, el día, el nombre y, por ejercicio, nombre, series, repeticiones y peso, sin identificadores internos; del catálogo, los ejercicios sin sus instrucciones. Como parte del contexto de la conversación, Ollama puede conservar en la memoria del ordenador las llamadas a funciones y sus resultados hasta 30 minutos después de la última respuesta, igual que los mensajes.
- **Consumo de tokens por chat:** la tabla `consumo_chats` de la misma base guarda, por chat, un identificador UUID aleatorio que no se deriva de ningún dato del usuario, los tokens del prompt y los generados, el número de llamadas al modelo y la fecha y hora UTC de la última actualización. No guarda texto de la conversación, argumentos de funciones ni datos de salud. Se trata como dato personal del usuario. Solo se consulta en el servidor local, con `GET /usage` y `GET /usage/{chat_id}`, que lo devuelven en JSON, y no se envía a ningún servicio externo. Si guardarlo falla, el registro anota solo el tipo de error.
- **Conservación:** las rutinas y los ejercicios se guardan hasta que el usuario los elimina. Ninguna función los borra por plazo ni de forma automática, y eliminar una rutina elimina también sus ejercicios. Con Docker, la base está en un volumen del ordenador y se borra con `docker compose down -v`. El consumo de tokens se conserva sin plazo mientras exista la base, como las rutinas: ninguna función lo borra por plazo ni de forma automática y no hay ruta para borrarlo. Se borra al borrar el fichero `mango.db`. Hoy no se puede borrar el consumo sin borrar también las rutinas.
- **Fines:** recordar la rutina de cada día, dar consejos orientativos sobre lo que el usuario comenta y que el usuario controle el gasto de tokens del modelo local.
- **Sistemas:** app móvil Tauri 2, servidor local, modelo local en Ollama y conexión por Tailscale desde fuera de casa.

Fuente: docs/CONSTITUTION.md, secciones «Alcance» y «Principios»; entrevista (2026-12-11); src-server/app/database/dao/routines.py y src-server/app/database/dao/exercises.py; src-server/app/api/chat.py, src-server/app/llm/model/ollama_chat.py y src-server/app/application.py; src-server/app/services/chat.py, src-server/app/services/chat_tools.py, src-server/app/services/routine_changes.py, src-server/app/database/model/sqlite_training_reader.py y src-server/app/database/model/sqlite_training_writer.py; src-server/app/database/sqlite/query/consumo_chats/005_create_chat_usage.sql, src-server/app/database/model/sqlite_usage_store.py y src-server/app/api/usage.py

## 2. Necesidad y proporcionalidad

- **Minimización:** la base de datos se limita a rutinas, al catálogo de ejercicios y al consumo de tokens por chat, y excluye los datos de salud; las articulaciones a evitar en una consulta del catálogo no se persisten. Lo comprueban los tests del esquema (`test_schemas.py`): fallan si `rutinas`, `ejercicios` o `consumo_chats` ganan una columna fuera de la lista. La tabla de consumo, `consumo_chats`, solo tiene el identificador del chat, los recuentos de tokens y de llamadas y la fecha, sin texto de la conversación; además, un test comprueba que las respuestas de `/usage` no llevan el texto de un chat.
- **Limitación de la finalidad:** los datos de la conversación solo sirven para responder en esa conversación.
- **Base jurídica:** el interesado y el responsable son la misma persona, que guarda sus rutinas para uso exclusivamente personal. Mientras el uso sea exclusivamente personal, confirmado por la persona responsable, guardar las rutinas encaja en la excepción del art. 2.2.c (actividad exclusivamente personal o doméstica, sin conexión con una actividad profesional o comercial). Si dejara de serlo, la base sería el consentimiento del usuario (RGPD 6.1.a). Por esa misma excepción, y porque los datos solo están en el ordenador del usuario, el bloqueo de datos de LOPDGDD 32 no se aplica al editar o eliminar rutinas y ejercicios. Lo decide la persona responsable del proyecto.
- **Base jurídica del consumo de tokens:** la misma que la de las rutinas. Mientras el uso sea exclusivamente personal, guardar el consumo por chat encaja en la excepción del art. 2.2.c y el considerando 18; si deja de serlo, la base es el consentimiento del usuario (RGPD 6.1.a).
- **Base jurídica de la conversación:** la conversación puede contener datos de salud, y su base jurídica es el consentimiento explícito del usuario (RGPD 6.1.a y 9.2.a). La excepción de uso exclusivamente personal solo vale mientras el uso lo sea.
- **Retirada del consentimiento en el servidor:** de la conversación no queda nada que borrar, porque el servidor no la guarda. El consumo de tokens sí se guarda, y hoy solo se borra borrando el fichero `mango.db`, que borra también las rutinas.

Fuente: docs/CONSTITUTION.md, sección «Principios»; RGPD art. 2.2.c y considerando 18; RGPD art. 4.1, 6.1.a, 7 y 9.2.a; LOPDGDD art. 6, 9 y 32; src-server/app/database/sqlite/query/consumo_chats/005_create_chat_usage.sql, src-server/app/database/sqlite/tests/test_schemas.py y src-server/app/api/tests/test_usage.py

> **Hueco:** Falta que la app, que aún no existe, pida el consentimiento antes del primer mensaje, registre quién lo dio, cuándo y para qué texto, y permita retirarlo de forma tan fácil como se dio.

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
| Datos de salud guardados por error | La base solo tiene tablas de rutinas y del catálogo de ejercicios, sin datos de salud; el agente solo ejecuta funciones sobre rutinas y el catálogo; los registros del servidor no escriben el texto de la conversación | Parcial: la base solo tiene tablas de rutinas, del catálogo y del consumo de tokens por chat, y los tests del esquema (`test_schemas.py`) fallan si `rutinas`, `ejercicios` o `consumo_chats` ganan una columna fuera de la lista. La tabla de consumo, `consumo_chats`, solo guarda el identificador del chat, recuentos y la fecha, y las respuestas de `/usage` no llevan texto de la conversación. Los registros y las respuestas de error del servidor no llevan el texto de la conversación. Las funciones de consulta abren la base en modo solo lectura y no guardan, registran ni devuelven en errores sus argumentos. Las funciones de escritura guardan rutinas y ejercicios solo tras la confirmación del usuario, que ve antes los nombres exactos que se van a guardar; el prompt pide al modelo no escribir dolor, lesiones ni otros datos de salud en esos nombres, y ni los registros ni los errores repiten sus argumentos. La app está prevista |
| Acceso de terceros por la conexión remota | Acceso solo por Tailscale, sin exponer el servidor a internet, con control de acceso por dispositivo | Prevista, no implementada |
| Servicios externos sin nombrar | El sistema no llama a servicios externos; cualquier servicio nuevo se nombra en la spec | Parcial: el servidor solo envía la conversación y los resultados de las funciones del agente a Ollama en el propio ordenador, con la dirección fijada en el código. La app está prevista |
| Valores por defecto permisivos | Cada campo nuevo se recoge solo si una finalidad escrita lo necesita | Prevista, no implementada |

Fuente: docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-11); src-server/app/database/sqlite/query/ y src-server/app/database/sqlite/tests/test_schemas.py; src-server/app/api/chat.py y src-server/app/application.py; src-server/app/services/chat.py, src-server/app/services/chat_tools.py, src-server/app/services/routine_changes.py y src-server/app/database/model/sqlite_training_reader.py; src-server/app/database/sqlite/query/consumo_chats/005_create_chat_usage.sql y src-server/app/api/usage.py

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
