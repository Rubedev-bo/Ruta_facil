# RutaFácil — Entrega DEV2

Implementación propuesta para la versión de los archivos compartidos por Miguel. No reemplaza los módulos de autenticación, administración, flota, chofer o reportes.

## Instalación local

1. Abrir la terminal de VS Code en `RutaFacil-Git`, activar el entorno virtual y detener Flask.
2. Ejecutar el instalador Python descargado. Se guardan copias de los archivos reemplazados fuera del repositorio.
3. Actualizar PostgreSQL **local** como propietario con `sql/dev2_operaciones.sql`. No se borran datos. No es una migración de Alembic.
4. Arrancar con `flask --app run.py run --port 5001`. Abrir `http://127.0.0.1:5001/api/operaciones/panel`.
5. Para restablecer los tres usuarios de prueba de la empresa 2, el instalador admite `--claves-locales`. Solicita una contraseña sin almacenarla en código ni Git.

## Alcance

- RF-03 / D4: creación, listado, detalle, edición de solicitudes pendientes, cancelación lógica auditada, validaciones de fechas, coordenadas y pasajeros enteros positivos.
- RF-04: utiliza DEV1 para Top 3; selección mediante ID de alternativa; sustitución con motivo exigido; revalidación de disponibilidad, capacidad, documentación, descanso y costos. La ampliación opcional `limite=None` de la función DEV1 mantiene su comportamiento predeterminado de tres.
- RF-05 / RN-05: asignación, trazabilidad, odómetro obligatorio, final mayor o igual al inicial y control de excepciones por administrador. Se mantienen los endpoints de liquidación del equipo.
- UI: panel autónomo autenticado mediante la API JWT, con formulario, tarjetas comparativas, cinco columnas Kanban y modales.
- Se conservan estados históricos y se traducen los alias al leer y en las transiciones. Las nuevas operaciones usan los nombres del documento. Los módulos que comparen directamente los estados antiguos requieren revisión de integración.

## Pruebas que debe ejecutar el equipo

- Acceder con administrador u operador y verificar que el chofer no tenga acceso a las API de operaciones.
- Registrar solicitud con paquete activo, hotel, cliente y pasajeros > 0; rechazar 0, negativos, decimales y fechas invertidas.
- Preparar catálogo, vehículos operativos con SOAT/ITV vigentes y choferes elegibles en el módulo del DEV1. Evaluar las alternativas con sus costos.
- Confirmar una alternativa; comprobar que no se duplique la asignación.
- Sustituir una combinación elegible fuera del Top 3: sin motivo debe fallar, con motivo debe conservar la justificación.
- Rechazar salto de estados del operador, cancelación desde En Ruta, odómetro vacío/negativo y final inferior al inicial.
- Confirmar que un administrador puede autorizar una excepción con motivo; comprobar historial.
- Conciliar y cerrar con DEV3, verificar estado Liquidado y su inmutabilidad.
- Verificar separación entre empresas.
- Revisar las llamadas a `cambiar_estado` y comparaciones directas con Borrador/Confirmado/En Curso en los módulos del equipo.
- Verificar la forma de respuesta de `POST /api/auth/login` (el panel espera el campo access_token y opcionalmente roles).

## Limitaciones de esta entrega

Validación estática de Python y JavaScript y pruebas aisladas de la máquina de estados. No se ha ejecutado contra el PostgreSQL de Miguel ni contra el repositorio completo. No se han simulado rutas OSRM, credenciales, paquetes, flota o liquidaciones como si estuvieran verificadas. Los estados antiguos de servicios previos sin odómetro requieren regularización justificada por el administrador antes de finalizarlos. El panel se encuentra en una URL propia y no modifica el menú compartido ni la PWA. La integración deberá revisar si DEV3 llama a la máquina de estados sin pasar odómetro.
