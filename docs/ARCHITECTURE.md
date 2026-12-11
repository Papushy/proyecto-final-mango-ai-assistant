# Mapa de capas

Estas rutas son la única referencia válida para ubicar archivos. Este fichero recoge decisiones estables del proyecto y solo cambia la parte afectada cuando una tarea cambia una de ellas. Los detalles de cada tarea van en el plan de su issue.

## Mapa de capas: servidor (`src-server/`)

El servidor es una sola carpeta pequeña. Hoy solo existe la base de datos; cada capa que falta fija su ruta en la tarea que la cree.

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | Aún no existe | La fija la tarea que cree la API |
| Aplicación | Aún no existe | El acceso a datos de rutinas y ejercicios ya existe en Infraestructura (`src-server/app/database/`); la capa de Aplicación la fija la tarea que cree la API o el agente |
| Dominio | No aplica | Variante ligera: sin capa de dominio propia |
| Infraestructura | `src-server/app/database/` | Esquemas SQL en `create_database/queries/`, numerados, cada uno con su función y aplicados en orden; fichero de la base en `create_database/data/`, fuera del repositorio |
| Shared | No aplica | |
| Platform | No aplica | |
| Raíz de composición | `src-server/main.py` (aún no existe) | El arranque de FastAPI (`uvicorn main:app`) |
| Pruebas | `src-server/<carpeta>/tests/` | Junto a la carpeta que prueban |

## Mapa de capas: app móvil

Aún no existe. La tarea que cree la app añade aquí su tabla.

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `src-server/main.py` | Raíz de composición | Delgado: crea la app de FastAPI y conecta las piezas |

## Intensidad y organización

- Intensidad: servidor, ligera. Guarda y lee rutinas sin reglas de negocio; pasa a completa con la primera regla de negocio.
- Organización: solo por capa, con un solo dominio (rutinas).
- Nombres de archivo: `snake_case` en Python; esquemas SQL como `NNN_descripcion.sql`.
- Unidades por archivo: varias funciones relacionadas por módulo.

## Estilo de los casos de uso

Funciones.

## Vocabulario de operaciones

Los identificadores del código van en inglés. La spec y la documentación nombran las operaciones con los verbos del negocio en español: guardar, editar, eliminar y consultar (R-EST-09). El nombre en inglés de cada operación, también el de lectura, lo fija el plan de la tarea que la crea (R-EST-10). El esquema SQL (tablas, columnas y valores) sigue en español: es el modelo de datos.

- Verbo de lectura: `consultar` en la spec y la documentación; su nombre en el código lo fija el plan de la tarea que cree la lectura.

## Errores de dominio

- Cómo se entregan: excepciones de Python.
- Catálogo: no hay; se crea con la primera regla de negocio.

## Verificación de fronteras

- Herramienta: ninguna. Fronteras no comprobadas.
- Comando: no aplica.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-12-11 | R-EST-06 (DEF) | Sin herramienta de verificación de fronteras | El servidor es una carpeta pequeña y la persona responsable prefiere no añadir herramientas |
| 2026-12-11 | R-GEN-05 | Variante ligera en el servidor | No hay reglas de negocio |
| 2026-12-11 | R-EST-09, R-EST-10 | Identificadores del código en inglés; los verbos del negocio en español quedan para la spec y la documentación | Decisión de la persona responsable. El esquema SQL sigue en español por ser el modelo de datos |
