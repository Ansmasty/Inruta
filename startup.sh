#!/bin/bash

cd /home/site/wwwroot/

# Activar entorno virtual si existe
if [ -d "/home/site/wwwroot/env" ]; then
  source /home/site/wwwroot/env/bin/activate
fi

# Instalar dependencias
pip install -r requirements.txt

# Ejecutar migraciones
python InRuta/sistema_viajes/manage.py migrate --noinput

# Recolectar archivos estáticos
python InRuta/sistema_viajes/manage.py collectstatic --noinput

# Iniciar Gunicorn
cd InRuta/sistema_viajes/
gunicorn sistema_viajes.wsgi:application --bind=0.0.0.0:8000

apt-get update
apt-get install -y python3-dev default-libmysqlclient-dev build-essential \
                   libjpeg-dev libpng-dev libtiff-dev \
                   libfreetype6-dev libwebp-dev libopenjp2-7-dev \
                   zlib1g-dev

# Navegar al directorio del proyecto
cd /home/site/wwwroot

# Instalar dependencias de Python
pip install -r requirements.txt

# Realizar migraciones de la base de datos
cd InRuta/sistema_viajes
python manage.py migrate

# Recopilar archivos estáticos
python manage.py collectstatic --noinput
