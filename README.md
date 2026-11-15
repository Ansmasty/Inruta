# InRuta

Plataforma web responsiva de coordinación de traslados colaborativos orientada a la comunidad vespertina de **INACAP Sede Concepción-Talcahuano**. Conecta a estudiantes conductores y pasajeros pertenecientes a la institución para planificar viajes compartidos de forma segura, trazable y con métricas de impacto comunitario.

---

## 1. Descripción del proyecto y alcance del MVP

InRuta resuelve la coordinación informal de traslados hacia y desde la sede académica durante la jornada vespertina, ofreciendo un flujo completo de operación, trazabilidad y administración institucional:

* **Acceso institucional restringido:** Registro exclusivo mediante correo institucional `@inacapmail.cl` con activación y recuperación de contraseña por tokens de un solo uso.
* **Gestión de traslados y cupos:** Publicación de rutas y horarios por conductores, búsqueda y reserva de asientos para pasajeros, seguimiento de estado del viaje (`programado`, `iniciado`, `en_viaje`, `terminado`, `cancelado`, `no_realizado`) y visualización geográfica en mapa.
* **Alertas y reputación:** Notificaciones internas deduplicadas ante cambios de estado, cancelaciones o reservas, junto con evaluaciones mutuas y ranking de colaboradores.
* **Administración y analítica institucional:** Panel exclusivo para personal autorizado (`is_staff`) con métricas agregadas por sede, carrera y período, previsualización y exportación de reportes anonimizados en CSV y PDF.

---

## 2. Stack tecnológico

Versiones fijadas en [requirements.txt](requirements.txt) y [requirements-dev.txt](requirements-dev.txt), junto con las librerías de interfaz incluidas en las plantillas:

| Capa | Tecnología | Versión | Uso principal |
| :--- | :--- | :--- | :--- |
| Lenguaje | Python | `3.13` | Runtime principal en CI y Azure App Service |
| Framework web | Django | `5.2.18` (LTS) | Backend MVC, ORM, autenticación, CSRF y plantillas |
| Base de datos | MySQL (InnoDB) + `mysqlclient` | `8.0` / `2.3.0` | Persistencia relacional, restricciones `CHECK` y zonas horarias |
| Servidor WSGI | Gunicorn | `26.2.0` | Servidor de aplicaciones en producción Linux (`startup.sh`) |
| Archivos estáticos | WhiteNoise | `6.12.0` | Servido comprimido y con manifiesto desde Django |
| Correo transaccional | `django-anymail` (Brevo) | `15.2` | Envío de enlaces de activación y recuperación vía API |
| Configuración | `python-decouple` | `3.8` | Lectura de variables de entorno (Twelve-Factor App) |
| CORS | `django-cors-headers` | `4.9.0` | Soporte controlado de orígenes cruzados cuando se habilita |
| Reportes PDF | ReportLab | `5.0.1` | Exportación de reportes institucionales en formato PDF |
| Frontend | Bootstrap / Leaflet / SweetAlert2 | `5.3.3` / `1.9.4` / `11` | Diseño responsivo, mapas interactivos y alertas de UI |
| Calidad y pruebas | `coverage` / `pycodestyle` / `mypy` / `django-stubs` | `7.6.4` / `2.12.1` / `1.14.1` / `6.1.2` | Cobertura mínima 95 %, estilo PEP 8 y tipado estático |

---

## 3. Arquitectura del sistema

### 3.1. Infraestructura en la nube

InRuta opera con una arquitectura distribuida de tres capas desacopladas en **Microsoft Azure**, con integración y despliegue continuo desde **GitHub Actions**:

```mermaid
flowchart LR
    Cliente["Navegador Web (Bootstrap 5 + Leaflet)"] -->|"HTTPS / TLS"| AppService["Azure App Service Linux (Python 3.13 + Gunicorn + WhiteNoise)"]
    AppService -->|"MySQL + TLS (MYSQL_SSL_CA)"| MySQL["Azure Database for MySQL Flexible Server 8.0"]
    AppService -->|"API HTTPS (Anymail)"| Brevo["Brevo (Correo Transaccional)"]
    GitHub["GitHub Actions (rama produccion)"] -->|"CI + Zip Deploy (startup.sh)"| AppService
```

* **Aplicación web:** Azure App Service (Linux) ejecutando Gunicorn sobre Python 3.13 mediante [startup.sh](startup.sh), sirviendo archivos estáticos procesados con WhiteNoise y enviando logs estructurados a `stdout`/`stderr`.
* **Base de datos remota:** Azure Database for MySQL Flexible Server 8.0 (`utf8mb4`, motor InnoDB), con conexión cifrada por TLS y tablas de zonas horarias IANA activas para `America/Santiago`.
* **Servicios externos:** Brevo para el envío transaccional de correos de activación y recuperación de contraseña.

### 3.2. Estructura del repositorio

```text
Inruta/
├── .github/workflows/
│   ├── ci.yml                     # Pipeline de calidad, tipado y pruebas
│   └── produccion_inruta.yml      # Build, collectstatic y despliegue a Azure
├── docs/
│   ├── operaciones.md             # Guía operativa (Twelve-Factor, SSH, logs, zonas)
│   └── roadmap1.0.md              # Diseño del módulo de viajes y máquina de estados
├── sistema_viajes/
│   ├── administracion/            # Panel KPI, ranking admin y exportación CSV/PDF
│   ├── alertas/                   # Notificaciones internas deduplicadas
│   ├── cuentas/                   # Modelo Usuario, tokens, límites de tasa y auth
│   ├── nucleo/                    # Utilidades transversales, HTTP y referencias HMAC
│   ├── reputacion/                # Evaluaciones mutuas, recompensas y ranking
│   ├── sistema_viajes/            # Configuración por entorno ({base,local,produccion,pruebas})
│   ├── static/                    # Recursos estáticos (CSS, JS modular, imágenes)
│   ├── trazabilidad/              # Auditoría de eventos del ciclo de vida de viajes
│   ├── usuarios/                  # Migraciones, plantillas HTML, tests y capa compatibilidad
│   ├── viajes/                    # Viajes, trayectos, reservas y cancelaciones
│   └── manage.py                  # Punto de entrada CLI de Django
├── .coveragerc                    # Configuración de cobertura de pruebas
├── .env.ejemplo                   # Plantilla de variables de entorno (sin secretos)
├── mypy.ini                       # Configuración de verificación estática de tipos
├── requirements.txt               # Dependencias fijadas de producción
├── requirements-dev.txt           # Dependencias de desarrollo y CI
└── startup.sh                     # Script de arranque de Gunicorn en Azure Linux
```

### 3.3. Responsabilidades de las aplicaciones Django

| Aplicación | Responsabilidad principal |
| :--- | :--- |
| `nucleo` | Constantes compartidas, decoradores HTTP (`solo_post`), utilidades de fechas, resolución segura de IP tras proxy (`obtener_ip_cliente`) y seudonimización HMAC-SHA256 (`crear_referencia_usuario`). |
| `cuentas` | Modelo personalizado `Usuario` (`AUTH_USER_MODEL`), catálogos `Sede` y `Carrera`, `TokenUsuario`, registro restringido a `@inacapmail.cl`, activación/recuperación de cuentas y limitación de tasa en caché. |
| `viajes` | Gestión de `Viaje`, `TrayectoGeografico`, `ReservaViaje` y `HistorialCancelacionViaje`; transiciones de estado y reserva atómica de cupos con bloqueo de fila. |
| `alertas` | Emisión y consulta de notificaciones internas (`Alerta`) con hash SHA-256 de deduplicación y prioridad operativa. |
| `trazabilidad` | Registro auditable de eventos operacionales del viaje (`RegistroEventoViaje`) para análisis histórico y métricas. |
| `reputacion` | Calificaciones entre participantes (`EvaluacionUsuario`), catálogo de reconocimientos (`Recompensa`, `OtorgamientoRecompensa`) y ranking comunitario. |
| `administracion` | Panel institucional protegido (`is_staff`), cálculo cacheado de KPIs, filtros temporales (`DefinicionMetrica`), previsualización y exportación anonimizada a CSV/PDF (`HistorialExportacion`). |
| `usuarios` | Centraliza las migraciones de base de datos (`app_label='usuarios'`), las plantillas HTML en `templates/`, la suite de pruebas en `tests/` y módulos fachada de compatibilidad regresiva. |

---

## 4. Instalación y ejecución local

### 4.1. Requisitos previos

* **Python 3.13** instalado en el sistema.
* **MySQL 8.0** en ejecución (motor InnoDB, codificación `utf8mb4`) con las tablas de zona horaria cargadas para que `CONVERT_TZ(..., 'UTC', 'America/Santiago')` no retorne `NULL` (ver sección 7 de [docs/operaciones.md](docs/operaciones.md) para Windows y Linux).
* **Git**.
* En **Linux (Debian/Ubuntu)**, librerías de desarrollo para compilar `mysqlclient`:
  ```bash
  sudo apt-get update && sudo apt-get install -y libmysqlclient-dev pkg-config build-essential
  ```

### 4.2. Clonar el repositorio y crear el entorno virtual

```bash
git clone https://github.com/Ansmasty/Inruta.git
cd Inruta
python -m venv venv
```

Activar el entorno virtual según el sistema operativo:

* **Windows (PowerShell):**
  ```powershell
  .\venv\Scripts\Activate.ps1
  ```
* **Windows (CMD):**
  ```cmd
  venv\Scripts\activate.bat
  ```
* **Linux / macOS:**
  ```bash
  source venv/bin/activate
  ```

### 4.3. Instalar dependencias

Para entorno completo de desarrollo y pruebas:

```bash
pip install -r requirements-dev.txt
```

*(Si solo se requieren dependencias de ejecución en producción, usar `pip install -r requirements.txt`).*

### 4.4. Configurar variables de entorno y base de datos local

1. Copiar la plantilla [.env.ejemplo](.env.ejemplo) como `.env` en la raíz del repositorio (nunca versionar `.env`):
   * **Windows (PowerShell):** `Copy-Item .env.ejemplo .env`
   * **Linux / macOS:** `cp .env.ejemplo .env`
2. Generar una `SECRET_KEY` criptográfica:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(50))"
   ```
3. Crear la base de datos en MySQL 8.0 local:
   ```sql
   CREATE DATABASE inruta_local CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
4. Completar `.env` con las credenciales locales (`DJANGO_ENV=local`, `DEBUG=True`, `SECRET_KEY`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST=127.0.0.1`, `DB_PORT=3306` y `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` para imprimir correos en consola durante el desarrollo).

### 4.5. Migrar, crear superusuario y levantar el servidor

Todos los comandos administrativos de Django apuntan a [sistema_viajes/manage.py](sistema_viajes/manage.py):

```bash
python sistema_viajes/manage.py migrate
python sistema_viajes/manage.py createsuperuser
python sistema_viajes/manage.py runserver
```

La aplicación quedará disponible en `http://127.0.0.1:8000/`.

---

## 5. Calidad, tipado y suite de pruebas

El proyecto replica exactamente las validaciones definidas en [.github/workflows/ci.yml](.github/workflows/ci.yml) y utiliza [mypy.ini](mypy.ini) junto con [.coveragerc](.coveragerc). Las pruebas requieren conexión a una instancia MySQL 8.0 con tablas de zona horaria cargadas y configuración `sistema_viajes.settings.pruebas`.

### Verificación de estilo (PEP 8, máximo 79 columnas)

```bash
pycodestyle --max-line-length=79 --exclude="*/migrations/*" sistema_viajes/
```

### Verificación de tipado estático (`mypy`)

* **Windows (PowerShell):**
  ```powershell
  $env:PYTHONPATH = "sistema_viajes"
  python -m mypy sistema_viajes/
  ```
* **Linux / macOS:**
  ```bash
  PYTHONPATH=sistema_viajes python -m mypy sistema_viajes/
  ```

### Chequeos de integridad de Django y migraciones

```bash
python sistema_viajes/manage.py check --settings=sistema_viajes.settings.pruebas
python sistema_viajes/manage.py makemigrations --check --dry-run --settings=sistema_viajes.settings.pruebas
```

### Suite de pruebas y cobertura mínima (>= 95 %)

```bash
cd sistema_viajes
coverage run --rcfile=../.coveragerc manage.py test --settings=sistema_viajes.settings.pruebas
coverage report --rcfile=../.coveragerc -m --fail-under=95
```

---

## 6. Seguridad y privacidad implementadas

* **Identidad institucional y tokens seguros:** El registro valida estrictamente correos terminados en `@inacapmail.cl`. Los tokens de activación y recuperación (`TokenUsuario`) se emiten de un solo uso, invalidan tokens previos pendientes, tienen expiración configurable y se almacenan únicamente como resumen **SHA-256** (nunca en texto plano).
* **Integridad transaccional de cupos:** Las reservas y modificaciones de viaje ejecutan bloqueo pesimista de fila (`select_for_update()`) dentro de bloques `transaction.atomic()`, respaldados a nivel de motor por la restricción `CheckConstraint` `viaje_cupos_no_negativos` (`cupos >= 0`) y `evaluacion_no_autoasignada` en evaluaciones.
* **Mitigación de fuerza bruta (HTTP 429):** Los endpoints de inicio de sesión, acceso administrativo y recuperación de contraseña aplican limitación de tasa en ventana deslizante de **15 minutos** (`5` intentos por usuario/correo y `30` por IP), respondiendo con código HTTP `429`. La IP real se resuelve desde `X-Forwarded-For` respetando `NUMERO_PROXIES_CONFIABLES` (`obtener_ip_cliente`) para evitar *IP spoofing*.
* **Control de acceso y prevención BOLA/IDOR:** Todas las rutas privadas exigen `@login_required` y el módulo administrativo restringe acceso mediante `user_passes_test` (`is_staff`). Las operaciones sobre viajes y reservas verifican explícitamente la titularidad del actor (`conductor` o `pasajero`), rechazando accesos indebidos con `PermissionDenied` (HTTP `403`). Todas las consultas emplean el ORM de Django sin SQL crudo interpolado.
* **Endurecimiento HTTP y transporte cifrado:** En producción (`sistema_viajes.settings.produccion`) `DEBUG` está fijado en `False`; se exige `HTTPS` (`SECURE_SSL_REDIRECT`), cabecera `HSTS` (`31536000` s con `includeSubDomains` y `preload`), cookies `Secure`, validación `ALLOWED_HOSTS` y `CSRF_TRUSTED_ORIGINS`, `X_FRAME_OPTIONS = 'DENY'`, `SECURE_CONTENT_TYPE_NOSNIFF = True` y conexión **TLS** hacia Azure MySQL mediante `MYSQL_SSL_CA`.
* **Minimización de datos y anonimización:** El modelo `Usuario` prescinde de datos personales sensibles como RUT o dirección domiciliaria exacta. Al generar exportaciones CSV y PDF desde el panel administrativo, los identificadores internos de usuario se sustituyen por referencias seudonimizadas mediante **HMAC-SHA256** (`USR-...`).

---

## 7. Despliegue continuo y documentación operativa

El flujo de trabajo separa desarrollo y producción mediante ramas protegidas:

1. **Integración continua ([.github/workflows/ci.yml](.github/workflows/ci.yml)):** Se ejecuta en *pull requests* y *pushes* a ramas distintas de `produccion`, levantando un servicio MySQL 8.0 efímero para validar `pycodestyle`, `mypy`, `manage.py check`, consistencia de migraciones y pruebas con cobertura >= 95 %.
2. **Despliegue a producción ([.github/workflows/produccion_inruta.yml](.github/workflows/produccion_inruta.yml)):** Se activa al publicar cambios en la rama `produccion` (o manualmente vía `workflow_dispatch`):
   * Ejecuta nuevamente el workflow de CI (`verificacion_ci`).
   * Instala dependencias de [requirements.txt](requirements.txt), corre `collectstatic` con configuración de producción y empaqueta el artefacto `release.zip` excluyendo `.git`, `.github`, `venv`, archivos `.env*` y dependencias de desarrollo.
   * Despliega sobre **Azure App Service (`inruta`)** mediante el secreto `AZURE_WEBAPP_PUBLISH_PROFILE` del entorno `Production`, donde Oryx instala dependencias y [startup.sh](startup.sh) inicia Gunicorn.
   * Verifica la disponibilidad pública realizando peticiones `GET` con reintentos hasta recibir `HTTP 200` en `/iniciar-sesion/`.

Para procedimientos detallados de operación en Azure (variables Twelve-Factor, ejecución manual de migraciones por SSH/Kudu, creación de superusuario, lectura de logs en `stdout`, ajuste en caliente de `LOG_LEVEL` y carga de zonas horarias), consultar:

* [Guía de Operaciones de InRuta](docs/operaciones.md)
* [Roadmap Técnico: Módulo de Viajes y Ciclo de Vida](docs/roadmap1.0.md)
