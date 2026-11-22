
# 🗺️ Roadmap Evolutivo de Ingeniería — Plataforma InRuta

Este documento define la delimitación formal del alcance actual (**Versión 7.1 — MVP Institucional Auditado**) y proyecta la evolución arquitectónica de **InRuta** hacia las versiones **8.0** y **9.0**, estableciendo qué funcionalidades quedan deliberadamente fuera del alcance de esta entrega académica y cómo está diseñado el sistema para incorporarlas.

---

## 📌 Estado Actual: Versión 7.1 (MVP Institucional y Seguridad Auditada)

El alcance de la versión **7.1** prioriza la seguridad transaccional, la privacidad de datos estudiantiles (Ley N° 19.628 / N° 21.719) y la trazabilidad completa del ciclo de vida del viaje:

- **Rutas y Cartografía:** Visualización referencial comuna a comuna y estacionamientos de sede mediante **Leaflet + OpenStreetMap**, sin costos de licenciamiento comercial.
- **Gestión de Estados del Viaje:** Transición controlada manualmente por los actores del viaje (`programado` ➔ `iniciado` ➔ `en_viaje` ➔ `terminado` / `cancelado`) y confirmación cruzada de descenso (`reservado` ➔ `descendido` ➔ `confirmado`).
- **Avatares de Usuario:** Persistencia ligera en cliente aislada por cuenta (`localStorage` con clave `avatarImage_<username>`) y generación dinámica de avatares vectoriales (SVG) por iniciales, evitando costos de almacenamiento de objetos en la etapa MVP.
- **Calidad y Seguridad:** Cobertura de pruebas automatizadas $\ge 95\%$, bloqueo pesimista `select_for_update()` contra condiciones de carrera, mitigación de enumeración de cuentas y anonimización criptográfica HMAC-SHA256.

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

## 🛰️ Versión 9.0 — Telemetría GPS en Vivo y Estados Dinámicos Automatizados

La **Versión 9.0** transforma el control manual del viaje en un sistema reactivo impulsado por telemetría GPS en tiempo real:

### 1. Estados Dinámicos Automatizados por Geocercas (*Geofencing*)

- **Sincronización en Tiempo Real con el Mapa (*Django Channels + WebSockets*):**
  - Transmisión continua de coordenadas del conductor mediante la API `navigator.geolocation.watchPosition` hacia canales WebSocket autenticados.
- **Transición Automática de Estados según Posición en el Mapa:**
  - `programado` ➔ `iniciado` (**En Sede**): Se activa automáticamente cuando el GPS del conductor ingresa al polígono geográfico (*geofence*) de los estacionamientos de la sede INACAP dentro de la ventana horaria del viaje.
  - `iniciado` ➔ `en_viaje` (**En Ruta**): Transición automática cuando el vehículo abandona el perímetro de la sede superando los $15\text{ km/h}$.
  - `reservado` ➔ `descendido` (**Llegada a Parada**): Detección automática de proximidad (radio $< 100\text{ m}$) respecto al punto de bajada del pasajero, disparando instantáneamente el prompt de confirmación en el teléfono del estudiante.
  - `en_viaje` ➔ `terminado`: Cierre automático del viaje al arribar al destino final y registrar el descenso de todos los pasajeros a bordo.

### 2. Alertas Proactivas de Proximidad y Seguridad (*Web Push / FCM*)

- Notificaciones Push nativas cuando el conductor se encuentra a menos de 5 minutos del punto de encuentro o cuando se detecta una detención prolongada o desvío no programado respecto a la ruta trazada en Google Maps.

### 3. Federación de Identidad Institucional (*SSO Microsoft Entra ID / INACAP*)

- Integración directa con el directorio activo de INACAP mediante **OAuth 2.0 / OpenID Connect**, verificando en tiempo real la vigencia académica del estudiante cada semestre.
