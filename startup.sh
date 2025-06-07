set -e  # Detiene el script si hay errores

echo "Entorno de ejecución: $SITE_ROOT"
echo "Django settings: $DJANGO_SETTINGS_MODULE"

# Crear directorios necesarios
echo "Creando directorios necesarios..."
mkdir -p $SITE_ROOT/logs
chmod 755 $SITE_ROOT/logs

echo "Instalando dependencias del sistema..."
apt-get update
apt-get install -y default-libmysqlclient-dev pkg-config build-essential

# Instalar dependencias con opciones binarias para evitar problemas de compilación
echo "Instalando dependencias de Python..."
pip install --no-cache-dir --only-binary=:all: -r requirements.txt || pip install -r requirements.txt

echo "Configurando Django..."
cd $SITE_ROOT/sistema_viajes

echo "Comprobando configuración de Django..."
python -c "import django; print(f'Django version: {django.__version__}')"
python manage.py check --settings=sistema_viajes.azure

echo "Ejecutando migraciones..."
python manage.py migrate --noinput --settings=sistema_viajes.azure
if [ $? -ne 0 ]; then
    echo "Las migraciones fallaron, pero continuando..."
fi

echo "Recolectando archivos estáticos..."
python manage.py collectstatic --noinput --settings=sistema_viajes.azure
if [ $? -ne 0 ]; then
    echo "La recolección de estáticos falló, pero continuando..."
fi

echo "Iniciando Gunicorn en $(date)..."
exec gunicorn sistema_viajes.wsgi:application --bind=0.0.0.0:8000 --timeout=600 --workers=2 --log-file=$SITE_ROOT/logs/gunicorn.log