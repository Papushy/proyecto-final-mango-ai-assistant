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

- Despliegue en la nube o en servidores de terceros. La única salida de datos son las métricas de uso descritas en «Principios».
- Cuentas, multiusuario y sincronización entre personas.
- Memoria del agente sobre conversaciones pasadas.
- Consejo médico o diagnóstico.
- Versión para iOS y aplicación de escritorio.

## Principios

- Los datos de entrenamiento y las conversaciones no salen del ordenador del usuario. La única llamada a un servicio externo es el envío de métricas de uso del agente a PostHog (región de la UE), desactivado hasta que el usuario lo consiente en la app: de cada petición al asistente, el resultado (completada, fallida o cancelada), la acción, el código de error y la duración, sin texto de la conversación, rutinas ni identificadores del usuario.
- La base de datos guarda las rutinas (día, ejercicio y, si están anotados, series, repeticiones y peso) y un catálogo propio de ejercicios para recomendar. El catálogo describe ejercicios y no incluye datos del usuario. No guarda lesiones, dolor, estado de ánimo ni ningún comentario de la conversación.
- El agente no recuerda entre conversaciones lo que el usuario cuenta de su cuerpo o su estado; solo consulta las rutinas guardadas.
- Toda función que el agente puede ejecutar sobre las rutinas lleva tests.
- El agente no propone series, repeticiones ni peso salvo que el usuario los pida o haya marcado en la app que es principiante, y todo peso que propone es orientativo.
- El agente no da consejos médicos: sus consejos son orientativos y no sustituyen a un profesional.
- La documentación y los comentarios del código no citan issues ni pull requests.

## Datos personales

- **Rol en el tratamiento:** responsable.
- **Interesados:** el propio usuario, mayor de 14 años.
- **Categorías especiales:** sí, datos de salud (lesiones, dolor y estado físico). Solo se tratan durante la conversación con el modelo local, que puede conservar el contexto en la memoria del ordenador hasta 30 minutos después de la última respuesta, y no se guardan en la base de datos.
- **Estado de la DPIA:** pendiente.
