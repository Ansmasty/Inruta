echo "Iniciando script de startup en $(date)"

SITE_ROOT="/home/site/wwwroot"
cd $SITE_ROOT

echo "Versión de Python:"
python --version

if [ ! -d "$SITE_ROOT/antenv" ]; then
    echo "Creando nuevo entorno virtual en antenv..."
    python -m venv antenv
    if [ $? -ne 0 ]; then
        echo "Falló la creación del entorno virtual, intentando con python3..."
        python3 -m venv antenv
    fi
fi

echo "Activando entorno virtual..."
source $SITE_ROOT/antenv/bin/activate

echo "Actualizando pip..."
pip install --upgrade pip setuptools wheel

echo "Instalando dependencias de Python..."
pip install --only-binary=:all: -r requirements.txt
if [ $? -ne 0 ]; then
    echo "Instalación completa falló, intentando instalar paquetes individualmente..."
    pip install Django==4.2.10
    pip install python-dotenv==1.0.0
    pip install --only-binary=:all: pillow
    pip install --only-binary=:all: mysqlclient
    pip install django-storages==1.14
    pip install azure-storage-blob==12.17.0
    pip install whitenoise==6.5.0
    pip install gunicorn==21.2.0
fi

echo "Configurando Django..."
cd $SITE_ROOT/sistema_viajes

echo "Ejecutando migraciones..."
python manage.py migrate --noinput
if [ $? -ne 0 ]; then
    echo "Las migraciones fallaron, pero continuando..."
fi

echo "Recolectando archivos estáticos..."
python manage.py collectstatic --noinput
if [ $? -ne 0 ]; then
    echo "La recolección de estáticos falló, pero continuando..."
fi

echo "Iniciando Gunicorn en $(date)..."
gunicorn sistema_viajes.wsgi:application --bind=0.0.0.0:8000 --timeout=600 --workers=2