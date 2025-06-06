#!/bin/bash

# Instalar dependencias para Pillow y mysqlclient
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

# Iniciar Gunicorn con tu aplicación
gunicorn --bind=0.0.0.0:8000 sistema_viajes.wsgi