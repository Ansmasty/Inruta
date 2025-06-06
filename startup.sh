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