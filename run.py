#!/usr/bin/env python3
"""
Drankense Bot - Punto de entrada principal
Este archivo inicia el bot de Discord
"""

if __name__ == "__main__":
    from src.main import main
    import asyncio
    
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Bot detenido por el usuario")
    except Exception as e:
        print(f"❌ Error al ejecutar el bot: {e}")