"""
Configuración de tokens y secretos del bot Drankense
Este archivo maneja la carga segura de variables de entorno.
"""

import os
from dotenv import load_dotenv

# Cargar variables de entorno desde .env
load_dotenv()

# Tokens y configuración
TOKEN = os.getenv('TOKEN')
VISION_ID = os.getenv('VISION_ID')

# Validar que las variables estén configuradas
if not TOKEN:
    raise ValueError("❌ TOKEN no configurado en el archivo .env")

if not VISION_ID:
    raise ValueError("❌ VISION_ID no configurado en el archivo .env")

# Configuración adicional opcional
PREFIX = os.getenv('PREFIX', '>')
DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'