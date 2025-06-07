#!/bin/bash

echo "Iniciando script de startup en $(date)"

# Configurar rutas correctamente
SITE_ROOT="/home/site/wwwroot"
cd $SITE_ROOT

# Activar entorno virtual o crear uno si no existe
if [ ! -d "$SITE_ROOT/antenv" ]; then
    echo "Creando nuevo entorno virtual en antenv..."
    python -m venv antenv
fi

echo "Activando entorno virtual..."
source $SITE_ROOT/antenv/bin/activate

# Instalar dependencias del sistema (solo si tienes permisos)
if command -v apt-get &> /dev/null; then
    echo "Instalando dependencias del sistema..."
    apt-get update
    apt-get install -y python3-dev default-libmysqlclient-dev build-essential \
                      libjpeg-dev libpng-dev libtiff-dev \
                      libfreetype6-dev libwebp-dev libopenjp2-7-dev \
                      zlib1g-dev
else
    echo "No se pueden instalar dependencias del sistema (no hay apt-get o no hay permisos)"
fi

# Instalar o actualizar pip
echo "Actualizando pip..."
pip install --upgrade pip

# Instalar dependencias de Python
echo "Instalando dependencias de Python..."
pip install -r requirements.txt

# Configuración de Django
echo "Configurando Django..."
cd $SITE_ROOT/sistema_viajes

# Ejecutar migraciones
echo "Ejecutando migraciones..."
python manage.py migrate --noinput

# Recolectar archivos estáticos
echo "Recolectando archivos estáticos..."
python manage.py collectstatic --noinput

# Iniciar Gunicorn
echo "Iniciando Gunicorn en $(date)..."
gunicorn sistema_viajes.wsgi:application --bind=0.0.0.0:8000 --timeout=600 --workers=2