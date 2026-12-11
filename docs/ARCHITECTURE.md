# Mapa de capas

Este fichero recoge decisiones estables y transversales del proyecto. Se escribe al crearlo y después solo cambia la parte afectada cuando una tarea cambia una de estas decisiones. Los detalles de cada tarea (nombres de operaciones, ficheros que toca, pasos de implementación) van en el plan de su issue.

El proyecto tiene dos partes: el servidor local en Python, en `server/`, y la app móvil Tauri 2. La app aún no existe; su mapa se añade cuando se cree.

## Mapa de capas: servidor

Los comandos del servidor se lanzan desde `server/`, y el paquete de código es `server/mango/`.

| Rol | Ruta o glob | Notas |
| --- | --- | --- |
| Presentación | `server/mango/presentacion/` | Prevista para la API FastAPI y las funciones del agente. Aún no existe. |
| Aplicación | `server/mango/servicios/` | Variante ligera: servicios que reúnen aplicación y dominio, sus tipos de entrada y salida, el catálogo de errores y los puertos. |
| Dominio | `server/mango/servicios/` | Sin capa propia mientras el servidor siga en la variante ligera. |
| Infraestructura | `server/mango/infraestructura/` | Acceso a SQLite con el módulo `sqlite3` y consultas parametrizadas, sin ORM. Scripts de esquema en `migraciones/`. |
| Shared | No hay | Si hace falta, `server/mango/compartido/`. |
| Platform | No hay | |
| Raíz de composición | `server/mango/arranque.py`, `server/semilla.py` | `arranque.py` abre la base, aplica los scripts de esquema y conecta repositorios y servicios. `semilla.py` es el script de demo que usa esa conexión para llenar una base vacía. |
| Pruebas | `server/tests/` | Las pruebas de `servicios/` e `infraestructura/` siguen el árbol de `server/mango/`. Las de la semilla (`test_semilla.py`) y de `.gitignore` (`test_ignorar_base.py`) están en la raíz de `server/tests/`. |

## Framework

| Ruta impuesta | Rol | Restricción |
| --- | --- | --- |
| `server/mango/infraestructura/migraciones/NNN_descripcion.sql` | Infraestructura | Solo SQL de esquema. Se aplican en orden de número al arrancar y la tabla `version_esquema` guarda el último aplicado. Un script aplicado no se edita: un cambio de esquema va en un script nuevo. |
| `server/tests/`, `server/pyproject.toml` | Pruebas | Configuración y pruebas de pytest. |

## Intensidad y organización

- Intensidad:
  - `rutinas`: ligera. Pasa a completa con su primera regla de negocio (R-GEN-05).
- Organización: solo por capa. El servidor tiene un solo dominio, las rutinas.
- Nombres de archivo: `snake_case.py`, en español y con el vocabulario del negocio.
- Unidades por archivo: un servicio por concepto del negocio, con sus tipos, en un archivo de `servicios/`; un repositorio por tecnología y concepto en `infraestructura/`.

## Estilo de los casos de uso

Una clase de servicio por concepto del negocio, con un método por operación. El estilo es único en todo el servidor (R-PAR-08).

## Vocabulario de operaciones

Casos de uso, métodos, rutas y clientes de API se nombran con verbos del negocio, sin nombres genéricos de CRUD ni verbos del protocolo cuando el negocio tiene un término propio (R-EST-09). El término de cada operación se toma de las que ya existen en el código; uno nuevo se fija en el plan de su tarea, no aquí (R-EST-10).

- Verbo de lectura: `consultar`.

## Errores de dominio

- Cómo se entregan: excepciones de Python, creadas con la fábrica del catálogo.
- Dónde vive el catálogo: `server/mango/servicios/errores.py`.
- `kind` además de VALIDATION, NOT_FOUND y CONFLICT: ninguno.
- Qué se hace fuera del dominio: la infraestructura traduce los fallos de SQLite con significado de negocio a los códigos del catálogo y conserva la causa; el resto sale como error técnico. Los mensajes de error y los registros no llevan los datos de las rutinas.

Una sola forma en todo el servidor (R-ERR-05).

## Verificación de fronteras

- Herramienta: import-linter, configurado en `server/.importlinter`.
- Comando: `lint-imports`, desde `server/`.
- Integración continua: el proyecto aún no la tiene. R-EST-06 se verifica a mano con `lint-imports` antes de pedir revisión.

**R-EST-06 (DEF)** El proyecto DEBERÍA verificar en integración continua las reglas R-GEN-04, R-DOM-01, R-PRE-04, R-SHR-01 y R-EST-02 con una herramienta automática de análisis de dependencias del ecosistema del proyecto, configurada con contratos de capas y de importaciones prohibidas sobre las rutas del mapa.

## Excepciones y decisiones

| Fecha | Regla | Decisión | Motivo |
| --- | --- | --- | --- |
| 2026-12-11 | R-APL-05 | Cada método de escritura del repositorio abre y cierra su transacción, y cada operación del servicio hace como mucho una escritura. | Variante ligera con SQLite local: la transacción de la operación coincide con la del repositorio. |
