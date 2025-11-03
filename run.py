#!/usr/bin/env python3
"""
Drankense Bot - Punto de entrada principal
Este archivo inicia el bot de Discord desde la raíz del proyecto.

Uso:
    python run.py

Requisitos:
    - Archivo .env configurado con TOKEN y VISION_ID
    - Dependencias instaladas: pip install -r requirements.txt
"""

import sys
import asyncio
from pathlib import Path

# Añadir el directorio del proyecto al path de Python
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def main():
    """Función principal de entrada"""
    try:
        # Verificar que existe el archivo .env
        env_file = project_root / ".env"
        if not env_file.exists():
            print("❌ Error: No se encontró el archivo .env")
            print("💡 Copia .env.example a .env y configura tus tokens")
            sys.exit(1)
        
        # Importar y ejecutar el bot
        from src.main import main as bot_main
        print("🚀 Iniciando Drankense Bot...")
        asyncio.run(bot_main())
        
    except KeyboardInterrupt:
        print("\n🛑 Bot detenido por el usuario")
        sys.exit(0)
    except ImportError as e:
        print(f"❌ Error de importación: {e}")
        print("💡 Verifica que todas las dependencias estén instaladas: pip install -r requirements.txt")
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error inesperado: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()