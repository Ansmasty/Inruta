# Roadmap Técnico: Módulo de Viajes y Ciclo de Vida (InRuta)

Este documento detalla la arquitectura, el modelo de datos, la máquina de estados, las reglas de negocio y las fases de implementación para el **Módulo de Viajes y Ciclo de Vida**.

---

## 1. Máquina de Estados del Viaje

Definimos un flujo secuencial y controlado donde cada transición es auditable y protegida con validaciones de rol y permisos.

```mermaid
stateDiagram-v2
    [*] --> programado: Publicación del viaje
    programado --> iniciado: Conductor inicia (en estacionamiento de sede)
    programado --> cancelado: Cancelación anticipada (sin penalización)
    programado --> no_realizado: Expiración por tiempo / inasistencia
  
    iniciado --> en_viaje: Salida efectiva de la sede
    iniciado --> cancelado: Cancelación en punto de encuentro (con penalización)
  
    en_viaje --> terminado: Llegada a destino
    en_viaje --> cancelado: Emergencia en ruta (con penalización y auditoría)
  
    terminado --> [*]
    cancelado --> [*]
    no_realizado --> [*]
```

### Definición de Estados

| Estado                 | Código          | Descripción y Contexto Operacional                                                                                                     |
| :--------------------- | :--------------- | :-------------------------------------------------------------------------------------------------------------------------------------- |
| **Programado**   | `programado`   | El viaje está publicado. Los cupos están disponibles para reservas de pasajeros.                                                      |
| **Iniciado**     | `iniciado`     | El conductor activa el inicio. Ambos se encuentran en la zona de estacionamiento de la sede (preparación / abordaje).                  |
| **En viaje**     | `en_viaje`     | Doble validación: el vehículo sale físicamente de la sede rumbo al destino (preparado conceptualmente para geolocalización futura). |
| **Terminado**    | `terminado`    | El vehículo arribó al destino; se cierra el trayecto y se habilita la evaluación de participantes.                                   |
| **Cancelado**    | `cancelado`    | El viaje fue suspendido por conductor o cancelado por pasajeros (según reglas de penalización).                                       |
| **No realizado** | `no_realizado` | El horario expiró sin inicio o hubo inasistencia sin cancelación formal.                                                              |

---

## 2. Especificación del Modelo de Datos

### A. Modificaciones en [`Viaje`](file:///c:/InRuta/Inruta/sistema_viajes/usuarios/models.py#L69)

Se preservan `hora` y `activo` para mantener total compatibilidad regresiva con vistas actuales, agregando:

* `fecha`: `DateField` (predeterminado a fecha actual de Chile).
* `salida_desde`: `TimeField` (hora mínima de partida).
* `salida_hasta`: `TimeField` (hora máxima de partida, permitiendo rangos que cruzan medianoche).
* `estado`: `CharField(max_length=20, choices=ESTADOS_VIAJE, default='programado')`.
* **Timestamps de ciclo de vida:**
  * `iniciado_en`: `DateTimeField(null=True, blank=True)`
  * `en_viaje_en`: `DateTimeField(null=True, blank=True)`
  * `terminado_en`: `DateTimeField(null=True, blank=True)`
  * `cancelado_en`: `DateTimeField(null=True, blank=True)`
* `motivo_cancelacion`: `TextField(null=True, blank=True)`

### B. Modelo `HistorialCancelacionViaje` (Auditoría Forense)

Registra cada evento de cancelación de forma inmutable:

* `viaje`: Llave foránea a [`Viaje`](file:///c:/InRuta/Inruta/sistema_viajes/usuarios/models.py#L69).
* `actor`: Llave foránea a [`Usuario`](file:///c:/InRuta/Inruta/sistema_viajes/usuarios/models.py#L9) (quién ejecutó la cancelación).
* `es_conductor`: Booleano (diferencia cancelación de cupo vs cancelación total del viaje).
* `fecha_cancelacion`: `DateTimeField(auto_now_add=True)`.
* `motivo`: `CharField(max_length=255)` (catálogo estructurado + motivo libre).
* `estado_anterior`: Estado en el que se encontraba el viaje al momento de cancelar (`programado`, `iniciado`, `en_viaje`).
* `penalizacion_aplicada`: Booleano (se aplica si el viaje ya estaba `iniciado` o `en_viaje`, o con menos de $X$ minutos de anticipación).
* `tiempo_anticipacion_minutos`: Entero (minutos de diferencia respecto a la hora estimada de salida).

### C. Rediseño del Modelo [`Alerta`](file:///c:/InRuta/Inruta/sistema_viajes/usuarios/models.py#L429)

* `prioridad`: `'baja'`, `'media'`, `'alta'`, `'urgente'`.
* `enlace_accion`: URL de acceso directo (ej: vista de seguimiento o detalle de viaje).
* `hash_deduplicacion`: SHA-256 de `usuario_id + tipo + viaje_id + fecha` para evitar alertas redundantes.
* `tipos_evento`:
  * `'viaje_modificado'`
  * `'viaje_iniciado'`
  * `'viaje_viajando'` (o en camino)
  * `'viaje_terminado'`
  * `'viaje_cancelado'`
  * `'cupo_reservado'`
  * `'cupo_liberado'`

---

## 3. Reglas de Negocio Clave

1. **Idempotencia en Transiciones:**
   * Llamar a "Iniciar" sobre un viaje ya `iniciado` retorna éxito sin duplicar eventos ni alertas.
   * Lo mismo aplica para "En viaje" y "Terminar".
2. **Concurrencia en Reservas:**
   * Utilización de transacciones atómicas `transaction.atomic()` combinadas con bloqueo de fila `select_for_update()` en [`Viaje`](file:///c:/InRuta/Inruta/sistema_viajes/usuarios/models.py#L69).
   * Restricción estricta de 1 reserva activa por usuario y validación atómica de cupos remanentes ($> 0$).
3. **Notificación Focalizada:**
   * Se elimina cualquier notificación masiva a usuarios no involucrados.
   * Solo reciben notificaciones el conductor y los pasajeros que han reservado en el viaje respectivo.

---

## 4. Desglose de Fases de Implementación

```mermaid
flowchart TD
    F1["Fase 1: Modelos y Migraciones"] --> F2["Fase 2: Concurrencia, Reglas y Alertas"]
    F2 --> F3["Fase 3: Vistas y Controladores"]
    F3 --> F4["Fase 4: Interfaces y Templates"]
    F4 --> F5["Fase 5: Pruebas y Validación"]
```

### Fase 1: Modelos y Migración de Datos

- [X] Actualizar definición de [`Viaje`](file:///c:/InRuta/Inruta/sistema_viajes/usuarios/models.py#L69) con nuevos estados, timestamps y métodos de validación de horarios y cruce de medianoche.
- [X] Crear modelo `HistorialCancelacionViaje`.
- [X] Actualizar modelo [`Alerta`](file:///c:/InRuta/Inruta/sistema_viajes/usuarios/models.py#L429) con prioridades, enlaces de acción y hash de deduplicación.
- [X] Generar migración de esquema y script de migración de datos para viajes preexistentes.

NOTE

  **Módulo:***Viajes y Ciclo de Vida (Fase 1: Modelos y Validaciones)*

 **Fecha y Hora de Pausa:**11 de Octubre de 2026

falta por hacer

* **Generar migración de Django:**Ejecutar `makemigrations`para crear el archivo de migración de esquema.

  * **Data Migration (Migración de datos existentes):**Crear el script para poblar los viajes antiguos (asignar `fecha`desde `creado_en`, mapear `hora`a `salida_desde`y asignar estado `programado`/`terminado`según `activo`).
  * **Aplicar cambios a BD:**Ejecutar `migrate`en MySQL.
  * **Avanzar a Fase 2:**Servicios de reserva atómica/concurrente con `select_for_update()`y despacho selectivo de alertas sin spam.

### Fase 2: Servicios de Lógica de Negocio y Alertas

- [X] Implementar servicio transaccional de reservas y cancelaciones con `select_for_update()`.
- [X] Implementar evaluador de penalizaciones (regla de anticipación y estado `iniciado` / `en_viaje`).
- [X] Implementar despachador de alertas deduplicadas y directas a involucrados.

### Fase 3: Endpoints y Controladores en [`views.py`](file:///c:/InRuta/Inruta/sistema_viajes/usuarios/views.py)

- [X] Endpoint idempotente para Iniciar (`programado` $\rightarrow$ `iniciado`).
- [X] Endpoint idempotente para Salida/En Viaje (`iniciado` $\rightarrow$ `en_viaje`).
- [X] Endpoint idempotente para Finalizar (`en_viaje` $\rightarrow$ `terminado`).
- [X] Endpoint para Cancelar (con registro de motivo y cálculo de penalización).

### Fase 4: Templates y Diseño UI

- [X] **Panel de Viaje Activo (Conductor):** Acciones claras de cambio de estado (Iniciar $\rightarrow$ Salir $\rightarrow$ Terminar), lista de pasajeros confirmados y modal de cancelación justificada.
- [X] **Vista de Seguimiento (Pasajero):** Stepper visual de etapas (`Programado` $\rightarrow$ `En espera/Iniciado` $\rightarrow$ `En ruta` $\rightarrow$ `Completado`), información de llegada y contacto seguro.
- [X] **Historial de Viajes:** Pestañas (Próximos, En curso, Histórico finalizado, Cancelados).
- [X] Integración estilística con Bootstrap 5, Boxicons, `.shadow-card`, `.btn-black`, `.btn-red`.

### falta por hacer: 

aqui quede 25/10/2026 12:55hrs

### Fase 5: Pruebas Automatizadas y Verificación

- [ ] Tests de transición de estados y permisos por rol.
- [ ] Tests de reserva concurrente (simulación de doble reserva simultánea del último cupo).
- [ ] Tests de cálculo de penalización en cancelaciones fuera de plazo.
- [ ] Tests de rangos horarios con cruce de medianoche (ej. 23:45 a 00:15).





---
# Módulo de UX, Evaluaciones y Favoritos

## 1. Diagnóstico y Estado Actual
* **Módulo de Viajes y Ciclo de Vida:** 100% Completado y Validado (Modelos, Servicios de Concurrencia, Endpoints, Descenso individual y Pantallas dedicadas de Conductor, Pasajero e Historial).
* **Módulo de UX, Evaluaciones y Favoritos:** Planificado para ejecución en 4 etapas más fase de pruebas integrales.
---
## 2. Desglose de Etapas de Implementación

### Etapa 1: Evaluación Express & Regla de los 10 Segundos

- [ ] **Ampliación del Modelo `EvaluacionUsuario`:**
  - Agregar `rol_evaluado` (`conductor` / `pasajero`).
  - Agregar `tags` (JSON/Array de etiquetas rápidas seleccionadas).
  - Agregar `tiempo_respuesta_segundos` (métrica de usabilidad).
- [ ] **Endpoint Backend de Evaluación Express (`/evaluaciones/crear/`):**
  - Validación de interacción en viaje terminado (`viaje.estado == 'terminado'` o `reserva.estado == 'confirmado'`).
  - Idempotencia y restricción estricta de una sola evaluación por tupla `(evaluador, evaluado, viaje)`.
  - Prohibición estricta de auto-evaluación.
- [ ] **Métricas de Experiencia UX:**
  - Registrar tasa de omisión/abandono del modal versus envíos efectivos.
  - Registro de tiempo de respuesta sin almacenar información sensible.
- [ ] **Disparador para Conductor:**
  - Habilitar modal rápido de evaluación a pasajeros una vez finalizado el viaje.

---

### Etapa 2: Pantallas de Evaluaciones (Pendientes y Recibidas)

- [ ] **Pantalla de Evaluaciones Pendientes (`/evaluaciones/pendientes/`):**
  - Listar exclusivamente viajes terminados donde el usuario aún no evalúa a su contraparte.
  - Botón de acceso directo para abrir el modal express y saldar la evaluación.
- [ ] **Pantalla de Evaluaciones Recibidas (`/evaluaciones/recibidas/`):**
  - Promedio de calificación estelar (1 a 5 estrellas) con redondeo a un decimal.
  - Contador total de evaluaciones válidas recibidas.
  - Nube o desglose de etiquetas más frecuentes (*Puntual*, *Manejo seguro*, *Auto limpio*, etc.).
  - **Anonimato estricto:** Mostrar comentarios y tendencias sin revelar la identidad de los evaluadores.
- [ ] **Protección de Reputación:**
  - Detección y descarte de reciprocidad anómala o evaluaciones cruzadas repetitivas.
  - Separación de reputación por rol (reputación como Conductor vs. reputación como Pasajero).

---

### Etapa 3: Sistema de Favoritos Bidireccional

- [ ] **Modelo de Base de Datos `FavoritoUsuario`:**
  - `usuario` (quién guarda en favoritos).
  - `favorito` (usuario guardado).
  - `rol_favorito` (`conductor` / `pasajero`).
  - `motivo` (breve y privado, opcional).
  - Restricción única `(usuario, favorito)` y anti-auto-favorito.
- [ ] **Regla de Negocio de Validación:**
  - Exigir que exista al menos un viaje terminado compartido previo entre ambos usuarios para habilitar el guardado.
- [ ] **Pantalla Dedicada de Gestión de Favoritos (`/favoritos/`):**
  - Listado de conductores y pasajeros favoritos.
  - Filtro por rol y buscador en tiempo real.
  - Opción de retirar de favoritos con confirmación rápida.
  - Acceso directo a ver si tienen viajes programados disponibles.

---

### Etapa 4: Perfil Público Restringido y Denuncias

- [ ] **Perfil Público Comunitario (`/perfil/<username>/publico/`):**
  - Mostrar: Nombre, carrera, sede, reputación estelar acumulada, total de viajes completados y botón de favorito.
  - **Privacidad estricta:** Ocultar correo institucional, número telefónico, contraseñas y datos sensibles.
- [ ] **Módulo de Denuncias y Sanciones (`DenunciaUsuario`):**
  - Reporte de mal comportamiento con categorías estructuradas (impuntualidad severa, conducta inapropiada, cobro irregular).
  - Registro de evidencia y estado del reporte (`pendiente`, `en_revision`, `resuelta`, `desestimada`).
  - Flujo de apelación para usuarios sancionados.

---

### Etapa 5: Pruebas Integrales y Automatizadas de Todo el Sistema

- [ ] **Pruebas de Concurrencia de Viajes y Reservas:**
  - Simulación de múltiples reservas simultáneas sobre el último cupo disponible (`select_for_update`).
  - Verificación de bloqueo si el conductor intenta auto-reservarse.
  - Verificación de bloqueo de dobles reservas por el mismo usuario.
- [ ] **Pruebas de Máquina de Estados e Idempotencia:**
  - Validar transiciones legales (`programado` -> `iniciado` -> `en_viaje` -> `terminado`).
  - Verificar que dobles clics no arrojen error ni dupliquen eventos o alertas.
  - Validar cálculo de penalizaciones en cancelaciones con viaje en marcha.
- [ ] **Pruebas de Evaluaciones y Reputación:**
  - Validación de la regla de los 10 segundos y guardado de etiquetas.
  - Verificación de que no se puedan emitir evaluaciones duplicadas para el mismo viaje.
  - Verificación de que solo se pueda agregar a favoritos tras un viaje completado juntos.
  - Comprobación del cálculo ponderado de reputación por rol.
- [ ] **Pruebas de Zonas Horarias y Rango Horario:**
  - Validación de viajes con cruce de medianoche (ej: 23:45 a 00:15).
  - Verificación de rechazo de fechas pasadas en horario de Santiago de Chile.
