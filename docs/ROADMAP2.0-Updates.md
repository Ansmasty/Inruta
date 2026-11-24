
# 🗺️ Roadmap Evolutivo de Ingeniería — Plataforma InRuta

Este documento define la delimitación formal del alcance actual (**Versión 7.2 — MVP Institucional Auditado**) y proyecta la evolución arquitectónica de **InRuta** hacia las versiones **8.0** y **9.0**, estableciendo qué funcionalidades quedan deliberadamente fuera del alcance de esta entrega académica y cómo está diseñado el sistema para incorporarlas.

---

## 📌 Estado Actual: Versión 7.2 (MVP Estudiantil y Seguridad Auditada)

El alcance de la versión **7.2** prioriza la seguridad transaccional, la privacidad de datos estudiantiles (Ley N° 19.628 / N° 21.719) y la trazabilidad completa del ciclo de vida del viaje:

- **Rutas y Cartografía:** Visualización referencial comuna a comuna y estacionamientos de sede mediante **Leaflet + OpenStreetMap**, sin costos de licenciamiento comercial.
- **Gestión de Estados del Viaje:** Transición controlada manualmente por los actores del viaje (`programado` ➔ `iniciado` ➔ `en_viaje` ➔ `terminado` / `cancelado`), confirmación cruzada de descenso (`reservado` ➔ `descendido` ➔ `confirmado`) y aislamiento de sesión activa (`rol_activo`).
- **Avatares de Usuario y Contacto:** Persistencia ligera en cliente aislada por cuenta (`localStorage` con clave `avatarImage_<username>`), compresión automática en `<canvas>` ($256 \times 256\text{ px}$ JPEG) con respaldo vectorial SVG de iniciales, y normalización automática de prefijo telefónico (`+569...`) para interoperabilidad con WhatsApp (`wa.me`).
- **Calidad y Seguridad:** Cobertura de pruebas automatizadas $\ge 95\%$, bloqueo pesimista `select_for_update()` contra condiciones de carrera, mitigación de enumeración de cuentas y anonimización criptográfica HMAC-SHA256 en el Centro de Control Administrativo.

---

## 🚀 Versión 8.0 — Geolocalización Exacta, Google Maps Platform y Almacenamiento Cloud

La **Versión 8.0** aborda las capacidades que requieren integraciones con APIs comerciales externas e infraestructura de almacenamiento de archivos en la nube:

### 1. Integración con Google Maps Platform (Rutas y Ubicaciones Exactas)

- **Selección de Dirección Exacta (*Google Places Autocomplete API* & *Geocoding API*):**
  - Reemplazo del selector estático de comunas por un buscador predictivo de direcciones exactas y selección mediante marcador arrastrable (*pin drop*) en el mapa para definir puntos precisos de subida y bajada.
- **Trazado Real por Calles (*Google Directions API* & *Routes API*):**
  - Sustitución de la línea referencial entre comunas por polilíneas reales sobre la red vial, considerando sentido de calles, tráfico en vivo, distancia exacta en kilómetros y cálculo de tiempo estimado de llegada (**ETA**).

### 2. Persistencia Multimedia en Cloud Object Storage / Compresión en BD

- **Almacenamiento Centralizado de Fotografías de Perfil y Vehículo:**
  - Migración del sistema de avatares desde `localStorage` hacia un bucket de objetos (**AWS S3 / Google Cloud Storage / Cloudflare R2**) o persistencia comprimida en formato **WebP** en base de datos.
  - Pipeline de procesamiento en backend (`Pillow`) con validación estricta de firma binaria (*magic bytes*), eliminación de metadatos EXIF (privacidad de ubicación de la foto) y recorte automático a $256 \times 256\text{ px}$.

### 3. Internacionalización (`i18n`) y Accesibilidad Avanzada (WCAG 2.1 AA)

- Habilitación completa de los catálogos de traducción de Django (`gettext`) para Inglés y Portugués, y filtros SVG nativos para daltonismo (*protanopia, deuteranopia y tritanopia*).

---

## 🛰️ Versión 9.0 — Telemetría GPS en Vivo, Incorporación Docente y Gobernanza RBAC

La **Versión 9.0** transforma el control manual del viaje en un sistema reactivo por GPS e incorpora la expansión de la comunidad hacia el cuerpo docente bajo un esquema de gobernanza y administración propio:

### 1. Estados Dinámicos Automatizados por Geocercas (*Geofencing*)

- **Sincronización en Tiempo Real con el Mapa (*Django Channels + WebSockets*):**
  - Transmisión continua de coordenadas del conductor mediante la API `navigator.geolocation.watchPosition` hacia canales WebSocket autenticados.
- **Transición Automática de Estados según Posición en el Mapa:**
  - `programado` ➔ `iniciado` (**En Sede**): Se activa automáticamente cuando el GPS del conductor ingresa al polígono geográfico (*geofence*) de los estacionamientos de la sede dentro de la ventana horaria del viaje.
  - `iniciado` ➔ `en_viaje` (**En Ruta**): Transición automática cuando el vehículo abandona el perímetro de la sede superando los $15\text{ km/h}$.
  - `reservado` ➔ `descendido` (**Llegada a Parada**): Detección automática de proximidad (radio $< 100\text{ m}$) respecto al punto de bajada del pasajero, disparando instantáneamente el prompt de confirmación en el teléfono del usuario.
  - `en_viaje` ➔ `terminado`: Cierre automático del viaje al arribar al destino final y registrar el descenso de todos los pasajeros a bordo.

### 2. Alertas Proactivas de Proximidad y Seguridad (*Web Push / FCM*)

- Notificaciones Push nativas cuando el conductor se encuentra a menos de 5 minutos del punto de encuentro o cuando se detecta una detención prolongada o desvío no programado respecto a la ruta trazada en Google Maps.

### 3. Sistema de Incorporación y Verificación Institucional de Docentes

Por principio de seguridad por diseño (*Zero Trust* y prevención de *Role Spoofing*), **se descarta el uso de un simple checkbox público «Soy docente»** en el formulario de registro, ya que permitiría a cualquier estudiante auto-asignarse el rol sin verificación. En su lugar, la arquitectura v9.0 contempla:

- **Formulario Dinámico Vinculado a Convenio / Dominio Institucional:**
  - Detección automática del estamento académico mediante validación contra padrón institucional o subdominio docente en convenio (o federación **SSO Microsoft Entra ID**), adaptando dinámicamente el formulario de registro (reemplazando *Carrera cursada* por *Área Académica / Escuela* y habilitando estacionamientos exclusivos de docentes por sede).
- **Evolución del Modelo de Datos (`es_docente`) y Transición Estudiante ➔ Docente:**
  - Extensión de la entidad `Usuario` con el atributo booleano auditado `es_docente = models.BooleanField(default=False)` y la tabla transaccional `SolicitudAcreditacionDocente`.
  - Permite que un usuario ya registrado (por ejemplo, un exalumno titulado o ayudante que pasa a ser profesor) solicite desde su perfil el ascenso al estamento docente adjuntando su respaldo institucional, quedando en estado `pendiente_aprobacion` hasta su validación administrativa.

### 4. Panel de Administración Personalizado de Usuarios y Roles (RBAC Propio, sin Django Admin)

Evolución del actual **Centro de Control de InRuta (`administracion`)** hacia una consola integral de gestión de identidades y control de acceso basado en roles (**RBAC**), construida 100% con la interfaz propia del sistema y desacoplada del `/admin` genérico de Django:

- **Bandeja de Aprobación de Rol Docente:** Flujo de revisión donde el administrador institucional aprueba o rechaza solicitudes de acreditación docente (`SolicitudAcreditacionDocente`), activando `usuario.es_docente = True` y notificando automáticamente al usuario mediante el motor de alertas.
- **Gestión del Ciclo de Vida de Cuentas y Moderación:** Panel visual para consultar usuarios por sede/estamento, aplicar suspensiones temporales o definitivas ante infracciones a los Términos de Uso (con registro del motivo y evidencia), reactivar cuentas o forzar el restablecimiento de credenciales.
- **Administración Granular de Roles y Bitácora de Auditoría:** Asignación controlada de perfiles (`Estudiante`, `Docente Verificado`, `Coordinador de Sede`, `Auditor ESG`, `Administrador General`), registrando cada cambio de privilegio en una tabla inmutable de auditoría (`quién`, `a quién`, `rol anterior`, `rol nuevo`, `timestamp` e `IP`).
