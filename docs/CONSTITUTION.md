# Constitución

## Objetivo

Mango AI Assistant es un asistente de IA para entrenar mejor: guarda, edita, elimina y consulta rutinas de entrenamiento, te recuerda lo que toca cada día y te aconseja cuando le cuentas cómo te ha ido. Lo usa una sola persona, desde su móvil, también fuera de casa. El éxito es un asistente que gestiona las rutinas por conversación y responde con precisión («el lunes toca pierna: sentadillas 3x4 con 100 kg»), con todo ejecutándose en el ordenador del usuario, y que se puede demostrar en la entrega del proyecto final.

## Alcance

Entra:

- App móvil en Tauri 2 (Android primero) con un frontend sencillo de conversación.
- Servidor local en el ordenador del usuario con base de datos SQLite.
- Agente de IA local (Ollama) que crea, edita, elimina y consulta rutinas mediante funciones (tool calling).
- Consejos orientativos del agente a partir de lo que el usuario comenta en la conversación.
- Acceso desde fuera de casa por Tailscale.

Queda fuera:

- Despliegue en la nube o en servidores de terceros.
- Cuentas, multiusuario y sincronización entre personas.
- Memoria del agente sobre conversaciones pasadas.
- Consejo médico o diagnóstico.
- Versión para iOS y aplicación de escritorio.

## Principios

- Los datos de entrenamiento y las conversaciones no salen del ordenador del usuario: no se llama a servicios externos.
- La base de datos guarda las rutinas (día, ejercicio, series, repeticiones y peso) y un catálogo propio de ejercicios para recomendar. El catálogo describe ejercicios y no incluye datos del usuario. También guarda el consumo de tokens de cada chat: un identificador aleatorio, los recuentos de tokens y de llamadas al modelo y la fecha de la última actualización, sin texto de la conversación. No guarda lesiones, dolor, estado de ánimo ni ningún comentario de la conversación.
- El agente no recuerda entre conversaciones lo que el usuario cuenta de su cuerpo o su estado; solo consulta las rutinas guardadas.
- Toda función que el agente puede ejecutar sobre las rutinas lleva tests.
- El agente no da consejos médicos: sus consejos son orientativos y no sustituyen a un profesional.
- La documentación y los comentarios del código no citan issues ni pull requests.

## Datos personales

- **Rol en el tratamiento:** responsable.
- **Interesados:** el propio usuario, mayor de 14 años.
- **Categorías especiales:** sí, datos de salud (lesiones, dolor y estado físico). Solo se tratan durante la conversación con el modelo local, que puede conservar el contexto en la memoria del ordenador hasta 30 minutos después de la última respuesta, y no se guardan en la base de datos.
- **Estado de la DPIA:** pendiente.
