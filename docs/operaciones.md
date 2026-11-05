# Guía de Operaciones de InRuta (Twelve-Factor App)

Este documento describe los procesos operativos de la aplicación **InRuta**
(Django 5.0 + MySQL) desplegada en **Azure App Service Linux** con Gunicorn.

---

## 1. Variables de entorno por ambiente

La configuración sigue el principio III de Twelve-Factor App y se divide en
`sistema_viajes.settings.{base,local,produccion,pruebas}`. Ningún secreto debe
versionarse en el repositorio.

| Variable | `local` | `produccion` | `pruebas` | Descripción |
| :--- | :---: | :---: | :---: | :--- |
| `DJANGO_SETTINGS_MODULE` | Opcional (`local`) | Obligatoria (`produccion`) | Obligatoria (`pruebas`) | Módulo de configuración de Django activo. |
| `DJANGO_ENV` | Opcional (`local`) | Opcional (`produccion`) | Opcional (`local`) | Selector de entorno auxiliar (`local` o `produccion`). |
| `SECRET_KEY` | Obligatoria | Obligatoria | Obligatoria | Clave criptográfica de Django (sin valor por defecto). |
| `DEBUG` | Opcional (`True`) | Ignorada (`False` fijo) | Opcional (`True`) | Activa o desactiva el modo de depuración en local. |
| `LOG_LEVEL` | Opcional (`DEBUG` si `DEBUG=True`) | Opcional (`INFO`) | Opcional (`CRITICAL` en `usuarios`/`django.request`) | Nivel de registro enviado a `stdout` (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`). |
| `DB_NAME` | Obligatoria | Obligatoria | Obligatoria | Nombre de la base de datos MySQL. |
| `DB_USER` | Obligatoria | Obligatoria | Obligatoria | Usuario de conexión a MySQL. |
| `DB_PASSWORD` | Obligatoria | Obligatoria | Obligatoria | Contraseña del usuario de MySQL. |
| `DB_HOST` | Obligatoria | Obligatoria | Obligatoria | Host o FQDN del servidor MySQL. |
| `DB_PORT` | Opcional (`3306`) | Opcional (`3306`) | Opcional (`3306`) | Puerto TCP del servidor MySQL. |
| `MYSQL_SSL_CA` | Opcional | Opcional | Opcional | Ruta absoluta al certificado CA para TLS hacia MySQL. |
| `ALLOWED_HOSTS` | Opcional (`localhost,127.0.0.1,[::1]`) | Obligatoria | Opcional | Lista de dominios permitidos separados por coma. |
| `CSRF_TRUSTED_ORIGINS` | Opcional (`http://localhost:8000,...`) | Obligatoria | Opcional | Lista de orígenes HTTPS confiables para CSRF separados por coma. |
| `CLAVE_API_BREVO` | Opcional | Obligatoria | Opcional | Clave de API de Brevo (Anymail) para envío de correos transaccionales. |
| `EMAIL_BACKEND` | Opcional (`console.EmailBackend`) | Opcional (`anymail.backends.brevo.EmailBackend`) | Sobrescrita en memoria por Django | Backend de correo electrónico. |
| `CORREO_REMITENTE` | Opcional (`no-reply@inruta.cl`) | Opcional (`no-reply@inruta.cl`) | Opcional (`no-reply@inruta.cl`) | Dirección remitente por defecto (`DEFAULT_FROM_EMAIL`). |
| `TIEMPO_TOKEN_ACTIVACION_MINUTOS` | Opcional (`1440`) | Opcional (`1440`) | Opcional (`1440`) | Vigencia en minutos del enlace de activación de cuenta. |
| `TIEMPO_TOKEN_RECUPERACION_MINUTOS` | Opcional (`60`) | Opcional (`60`) | Opcional (`60`) | Vigencia en minutos del enlace de recuperación de contraseña. |
| `SECURE_SSL_REDIRECT` | No aplica | Opcional (`True`) | No aplica | Redirección forzada de HTTP a HTTPS. |
| `SECURE_HSTS_SECONDS` | No aplica | Opcional (`31536000`) | No aplica | Duración de la cabecera Strict-Transport-Security en segundos. |
| `CORS_ALLOWED_ORIGINS` | No aplica | Opcional (vacía) | No aplica | Orígenes permitidos para CORS separados por coma (si aplica). |
| `PORT` | No aplica | Opcional (`8000`) | No aplica | Puerto de escucha de Gunicorn en el contenedor de Azure. |
| `WEB_CONCURRENCY` | No aplica | Opcional (`3`) | No aplica | Número de procesos trabajadores (`workers`) de Gunicorn. |
| `NUMERO_PROXIES_CONFIABLES` | Opcional (`0`) | Opcional (`1`) | Opcional (`0`) | Cantidad de proxies inversos confiables frente a la aplicación para extraer la IP del cliente vía `X-Forwarded-For`. |


---

## 2. Ejecución manual de migraciones en producción (Azure SSH / Kudu)

De acuerdo con el principio XII de Twelve-Factor App, las migraciones de base de
datos se ejecutan como procesos puntuales (*one-off processes*) y no dentro de
`startup.sh`.

1. Abrir la consola **SSH** del App Service en el Portal de Azure
   (**Herramientas de desarrollo → SSH → Ir**) o conectarse mediante Azure CLI:
   ```bash
   az webapp ssh --resource-group <grupo-recursos> --name inruta
   ```
2. Situarse en el directorio del proyecto Django dentro del contenedor activo
   (Con Oryx en App Service Linux el entorno virtual suele activarse al iniciar
   la sesión SSH en `/home/site/wwwroot` o `/tmp/<id>`):
   ```bash
   cd sistema_viajes
   ```
3. Verificar el plan de migraciones pendientes antes de aplicar cambios:
   ```bash
   python manage.py showmigrations --settings=sistema_viajes.settings.produccion
   python manage.py migrate --plan --settings=sistema_viajes.settings.produccion
   ```
4. Ejecutar las migraciones de forma no interactiva:
   ```bash
   python manage.py migrate --noinput --settings=sistema_viajes.settings.produccion
   ```

---

## 3. Creación del primer usuario administrador

Con las migraciones aplicadas y desde la misma sesión **SSH / Kudu** en el
directorio `sistema_viajes`:

### Opción interactiva
```bash
python manage.py createsuperuser --settings=sistema_viajes.settings.produccion
```

### Opción no interactiva (usando variables de entorno efímeras en la sesión)
```bash
DJANGO_SUPERUSER_USERNAME="<usuario_admin>" \
DJANGO_SUPERUSER_EMAIL="<correo_admin@inacapmail.cl>" \
DJANGO_SUPERUSER_PASSWORD="<contrasena_segura>" \
python manage.py createsuperuser \
  --noinput \
  --nombre_completo "Administrador Institucional" \
  --carrera "Administracion" \
  --sede "Sede Central" \
  --settings=sistema_viajes.settings.produccion
```

---

## 4. Consulta de logs de la aplicación en Azure App Service

La aplicación y Gunicorn escriben todos sus eventos de registro en `stdout` /
`stderr` con el formato:
`YYYY-MM-DDTHH:MM:SS±HHMM NIVEL nombre.modulo mensaje`.

### Desde el Portal de Azure
- Ir al recurso App Service **`inruta`** → **Supervisión → Secuencia de registros (Log stream)** para observar la salida estándar en tiempo real.

### Desde Azure CLI
```bash
az webapp log tail --resource-group <grupo-recursos> --name inruta
```

---

## 5. Cambio de `LOG_LEVEL` en caliente sin redesplegar

El nivel de detalle de los registros se controla mediante la variable de
entorno `LOG_LEVEL` (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`). Para
modificarlo sin ejecutar un nuevo despliegue de código:

### Desde Azure CLI
```bash
az webapp config appsettings set \
  --resource-group <grupo-recursos> \
  --name inruta \
  --settings LOG_LEVEL=WARNING
```

### Desde el Portal de Azure
1. Ir al App Service **`inruta`** → **Configuración → Variables de entorno (Environment variables)**.
2. Agregar o editar la configuración de aplicación `LOG_LEVEL` con el valor deseado (por ejemplo `DEBUG` para diagnóstico temporal o `INFO` para operación normal).
3. Hacer clic en **Aplicar** y confirmar: Azure App Service reiniciará los procesos de Gunicorn automáticamente con el nuevo nivel sin requerir compilación ni redespliegue.

---

## 6. Resolución de IP de clientes y mitigación de ataques de fuerza bruta

### 6.1. Determinación de la IP real del cliente (`obtener_ip_cliente`)

En arquitecturas con proxies inversos y balanceadores de carga (como Azure App Service Linux, donde existe un proxy frontal administrado), la dirección IP que se comunica directamente con Gunicorn no es la del cliente final sino la del proxy (`REMOTE_ADDR`).

La aplicación implementa la función `obtener_ip_cliente(request)` gobernada por el ajuste `NUMERO_PROXIES_CONFIABLES`:
- **`NUMERO_PROXIES_CONFIABLES = 0` (local y pruebas):** La aplicación asume conexión directa y resuelve la dirección IP directamente desde `request.META['REMOTE_ADDR']`.
- **`NUMERO_PROXIES_CONFIABLES = 1` (producción en Azure):** La aplicación toma la $N$-ésima entrada contando desde la **derecha** en el encabezado `X-Forwarded-For` (`partes[-NUMERO_PROXIES_CONFIABLES]`). Esta directiva previene ataques de *IP spoofing*, impidiendo que clientes maliciosos inyecten valores arbitrarios en el encabezado `X-Forwarded-For` para evadir los límites de tasa.
- **Manejo de anomalías:** Si el encabezado `X-Forwarded-For` no existe o no contiene suficientes entradas para satisfacer `NUMERO_PROXIES_CONFIABLES`, se utiliza de forma segura `REMOTE_ADDR`.
- **Sanitización de IP:** La dirección resultante se sanitiza eliminando corchetes de formato IPv6 (`[` y `]`) y sufijos de puerto (tanto en IPv4 como `192.168.1.1:8080` como en IPv6 como `[2001:db8::1]:8080`).

### 6.2. Límites de tasa por caché (Rate Limiting)

Para proteger los endpoints críticos de autenticación y recuperación contra ataques de fuerza bruta, enumeración de credenciales y saturación de recursos, se aplican los siguientes límites en una ventana deslizante de **15 minutos**:

| Endpoint / Vista | Límite por Usuario / Correo | Límite por Dirección IP | Comportamiento al exceder |
| :--- | :---: | :---: | :--- |
| `InicioDeSesion` | 5 intentos fallidos | 30 intentos fallidos | HTTP 429 (`JsonResponse`) |
| `admin_login` | 5 intentos fallidos | 30 intentos fallidos | HTTP 429 (Renderiza `admin_login.html`) |
| `solicitar_recuperacion` | 5 solicitudes | 30 solicitudes | HTTP 429 (`JsonResponse`, cuenta cada solicitud) |

### 6.3. Limitación operativa de `LocMemCache` (Caché en memoria por proceso)

En entornos de desarrollo local y ejecución de pruebas, Django utiliza el backend `LocMemCache`.

**Consideración de arquitectura:**
`LocMemCache` almacena los contadores de intentos en la memoria del proceso individual de Python. En entornos de producción con múltiples procesos trabajadores de Gunicorn (`WEB_CONCURRENCY > 1`), cada *worker* mantiene su propio espacio de memoria aislado. En consecuencia, un atacante cuyas peticiones se distribuyan entre diferentes procesos podría acumular intentos de forma fraccionada antes de alcanzar el umbral por proceso.

Para despliegues en alta disponibilidad o entornos con alta concurrencia que requieran una aplicación estricta y compartida de los límites entre todos los procesos y réplicas, se recomienda configurar un backend de caché centralizado y compartido de respaldo (como Redis mediante `django-redis` o Azure Cache for Redis), respetando el principio IV de Twelve-Factor App.

---

## 7. Tablas de zonas horarias en MySQL para TruncDate (CONVERT_TZ)

El módulo analítico (`ServicioDashboard._serie_temporal`) delega la
agrupación temporal al motor de base de datos con
`TruncDate('ocurrido_en', tzinfo=zona)`. En MySQL, esta agregación
invoca la función interna `CONVERT_TZ(..., '+00:00', 'America/Santiago')`.

Si las tablas de zona horaria de MySQL (`mysql.time_zone*`) están vacías,
`CONVERT_TZ` retorna silenciosamente `NULL`, provocando que las
agrupaciones por fecha fallen o se descarten.

### 7.1. Servidores Linux y contenedores Docker (CI / Producción)
Poblar las tablas cargando las definiciones de zona horaria del sistema
operativo mediante `mysql_tzinfo_to_sql`:
```bash
mysql_tzinfo_to_sql /usr/share/zoneinfo | mysql -u root -p mysql
```
En flujos de CI o entornos con contenedores Docker:
```bash
docker exec <contenedor_mysql> sh -c \
  "mysql_tzinfo_to_sql /usr/share/zoneinfo | mysql -u root -p<clave> mysql"
```

### 7.2. Azure Database for MySQL Flexible Server
En Azure Database for MySQL Flexible Server las tablas de zona horaria
vienen configuradas. Se debe comprobar que la función esté operativa:
```sql
SELECT CONVERT_TZ(NOW(), 'UTC', 'America/Santiago');
```
Si la consulta retorna un valor timestamp válido (no `NULL`), el motor
soporta conversiones con nombre de zona IANA.

### 7.3. Entornos locales de desarrollo en Windows
Windows no incluye el directorio POSIX `/usr/share/zoneinfo`. Para poblar
las tablas en MySQL para Windows:
1. Descargar el paquete oficial de zonas horarias POSIX desde MySQL
   Developer Zone (`timezone_posix.sql.zip`).
2. Importar el script SQL directamente en el esquema `mysql`:
   ```cmd
   mysql -u root -p mysql < timezone_posix.sql
   ```



