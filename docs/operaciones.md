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

