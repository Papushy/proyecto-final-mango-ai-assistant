<!-- setup-compliance sha256=a295ae77e8fc19f13ec6f785ecb2aee7e292509b0772bc2fe6aae302c9563797 -->
# Evaluación de impacto en la protección de datos (DPIA)

Reglamento (UE) 2016/679, art. 35. Fecha: 2026-12-11.

## Datos del proyecto

- **Rol en el tratamiento:** responsable.
- **Interesados:** el propio usuario, mayor de 14 años.
- **Categorías especiales:** sí, datos de salud (lesiones, dolor y estado físico). Solo se tratan durante la conversación con el modelo local y no se guardan en la base de datos.
- **Estado de la DPIA:** pendiente. Este documento es su base.

Fuente: docs/CONSTITUTION.md, sección «Datos personales»

## 1. Descripción del tratamiento y sus fines

- **Datos que se guardan:** solo rutinas de entrenamiento: el día y el nombre de cada rutina, y el nombre, las series, las repeticiones, el peso y el orden de cada ejercicio. Se guardan en un fichero SQLite en el ordenador del usuario (`src-server/app/database/create_database/data/mango.db`), fuera del repositorio.
- **Datos que no se guardan:** lo que el usuario cuenta de su cuerpo o su estado (lesiones, dolor, cansancio). El modelo local lo recibe durante la conversación y el asistente no lo recuerda entre conversaciones.
- **Conservación:** las rutinas y los ejercicios se guardan hasta que el usuario los elimina. Ninguna función los borra por plazo ni de forma automática, y eliminar una rutina elimina también sus ejercicios.
- **Fines:** recordar la rutina de cada día y dar consejos orientativos sobre lo que el usuario comenta.
- **Sistemas:** app móvil Tauri 2, servidor local, modelo local en Ollama y conexión por Tailscale desde fuera de casa.

Fuente: docs/CONSTITUTION.md, secciones «Alcance» y «Principios»; entrevista (2026-12-11); src-server/app/database/routines.py y src-server/app/database/exercises.py

> **Hueco:** Falta fijar cuánto tiempo viven los mensajes de la conversación en memoria o en los registros del servidor.

## 2. Necesidad y proporcionalidad

- **Minimización:** la base de datos se limita a rutinas y excluye los datos de salud. Es un principio comprobable en cada pull request.
- **Limitación de la finalidad:** los datos de la conversación solo sirven para responder en esa conversación.
- **Base jurídica:** el interesado y el responsable son la misma persona, que guarda sus rutinas para uso exclusivamente personal. Mientras el uso sea exclusivamente personal, confirmado por la persona responsable, guardar las rutinas encaja en la excepción del art. 2.2.c (actividad exclusivamente personal o doméstica, sin conexión con una actividad profesional o comercial). Si dejara de serlo, la base sería el consentimiento del usuario (RGPD 6.1.a).

Fuente: docs/CONSTITUTION.md, sección «Principios»; RGPD art. 2.2.c y considerando 18; RGPD art. 6.1.a

> **Hueco:** Falta decidir si esa excepción cubre también los datos de salud que pasan por la conversación o, si no la cubre, qué excepción del art. 9.2 del RGPD aplica. La persona responsable decide si aplica el consentimiento explícito del propio usuario.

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
| Datos de salud guardados por error | La base solo tiene tablas de rutinas; el agente solo ejecuta funciones sobre rutinas; los registros del servidor no escriben el texto de la conversación | Parcial: la base solo tiene tablas de rutinas, y los tests fallan si una tabla gana una columna fuera de la lista. El resto de la medida está prevista, no implementada |
| Acceso de terceros por la conexión remota | Acceso solo por Tailscale, sin exponer el servidor a internet, con control de acceso por dispositivo | Prevista, no implementada |
| Servicios externos sin nombrar | El sistema no llama a servicios externos; cualquier servicio nuevo se nombra en la spec | Prevista, no implementada |
| Valores por defecto permisivos | Cada campo nuevo se recoge solo si una finalidad escrita lo necesita | Prevista, no implementada |

Fuente: docs/CONSTITUTION.md, sección «Principios»; entrevista (2026-12-11); src-server/app/database/create_database/queries/ y src-server/app/database/create_database/tests/test_schemas.py

> **Hueco:** De estas medidas, solo está implementada la parte de la base de datos de la primera. El resto espera al código del agente, de los registros del servidor y de la conexión remota.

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
