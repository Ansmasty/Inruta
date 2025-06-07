set -e  # Detiene el script si hay errores

echo "Entorno de ejecución: $SITE_ROOT"
echo "Django settings: $DJANGO_SETTINGS_MODULE"

# Crear directorios necesarios
echo "Creando directorios necesarios..."
mkdir -p /home/site/wwwroot/logs
chmod 755 /home/site/wwwroot/logs

echo "Instalando dependencias del sistema..."
apt-get update
apt-get install -y python3.13 python3.13-dev default-libmysqlclient-dev pkg-config build-essential

# Activar entorno virtual si existe
if [ -d "/home/site/wwwroot/venv" ]; then
  source /home/site/wwwroot/venv/bin/activate
fi

# Instalar dependencias de Python
echo "Instalando dependencias de Python..."
pip install --no-cache-dir -r /home/site/wwwroot/requirements.txt

echo "Configurando Django..."
cd /home/site/wwwroot/sistema_viajes

echo "Comprobando configuración de Django..."
python -c "import django; print(f'Django version: {django.__version__}')"
python manage.py check --settings=sistema_viajes.azure

echo "Ejecutando migraciones..."
python manage.py migrate --noinput --settings=sistema_viajes.azure

echo "Recolectando archivos estáticos..."
python manage.py collectstatic --noinput --settings=sistema_viajes.azure

echo "Iniciando Gunicorn en $(date)..."
exec gunicorn sistema_viajes.wsgi:application --bind=0.0.0.0:8000 --timeout=600 --workers=2 --log-file=/home/site/wwwroot/logs/gunicorn.log