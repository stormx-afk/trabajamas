#!/usr/bin/env bash
# Script que Render ejecuta en cada despliegue
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate
# Sin datos de prueba: borra los de ejemplo (si quedaban) y prepara la cuenta del moderador
python manage.py preparar_produccion
