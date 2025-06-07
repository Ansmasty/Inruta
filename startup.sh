python sistema_viajes/manage.py migrate --noinput
python sistema_viajes/manage.py migrate --noinput

python sistema_viajes/manage.py collectstatic --noinput

cd sistema_viajes
gunicorn --bind=0.0.0.0:8000 --timeout 600 sistema_viajes.wsgi:application