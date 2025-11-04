"""
Drankense Bot - Archivo principal del bot de Discord
Bot para gestión de servidores con sistema de banlist, cheaterlist y más funcionalidades.
"""

import asyncio
import os
import itertools
import logging
from pathlib import Path

import discord
from discord.ext import commands, tasks

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Importar configuración
try:
    from config.secrets import TOKEN, VISION_ID
    
    # Validar que el TOKEN esté configurado
    if not TOKEN:
        logger.error("❌ TOKEN no configurado en el archivo .env")
        raise ValueError("TOKEN no configurado")
        
except ImportError:
    logger.error("No se pudo importar la configuración. Asegúrate de que existe config/secrets.py")
    raise

# Configuración del bot
COMMAND_PREFIX = '>'
CHANNEL_FILE = Path("last_channel.txt")

# Configurar intents
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

# Crear instancia del bot
bot = commands.Bot(
    command_prefix=COMMAND_PREFIX,
    intents=intents,
    help_command=None  # Deshabilitar comando help por defecto
)

# Estados del bot
STATUS_CYCLE = itertools.cycle([
    discord.Game("Minecraft"),
    discord.Activity(type=discord.ActivityType.listening, name="Música"),
    discord.Activity(type=discord.ActivityType.watching, name="El servidor"),
    discord.Activity(type=discord.ActivityType.playing, name="Testeando a Malos"),
    discord.Activity(type=discord.ActivityType.competing, name="Contra los Hackers")
])

# Lista de cogs a cargar
COGS = [
    "src.cogs.results", 
    "src.cogs.reboot",
    "src.cogs.cheaterlist",
    "src.cogs.banlist",
    "src.cogs.waitlist",
]

@bot.event
async def on_ready():
    """Evento que se ejecuta cuando el bot está listo"""
    try:
        synced = await bot.tree.sync()
        logger.info(f"Slash commands sincronizados: {len(synced)} comandos")
    except Exception as e:
        logger.error(f"Error al sincronizar slash commands: {e}")
    
    logger.info(f'✅ {bot.user} ha iniciado correctamente')
    change_status.start()  # Iniciar ciclo de cambio de estado
    
    # Enviar mensaje de inicio si hay un canal guardado
    await send_startup_message()


@bot.event
async def on_command_error(ctx, error):
    """Manejo de errores de comandos"""
    if isinstance(error, commands.CommandNotFound):
        await ctx.send("❌ Comando no encontrado. Usa `>help` para ver los comandos disponibles.")
    elif isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ No tienes permisos para ejecutar este comando.")
    else:
        logger.error(f"Error en comando {ctx.command}: {error}")
        await ctx.send("❌ Ocurrió un error al ejecutar el comando.")


@tasks.loop(hours=1)  # Cambiar estado cada hora
async def change_status():
    """Cambiar el estado del bot periódicamente"""
    try:
        new_status = next(STATUS_CYCLE)
        await bot.change_presence(activity=new_status)
        logger.debug(f"Estado cambiado a: {new_status}")
    except Exception as e:
        logger.error(f"Error al cambiar estado: {e}")


async def send_startup_message():
    """Enviar mensaje de inicio si existe un canal guardado"""
    if not CHANNEL_FILE.exists():
        return
    
    try:
        channel_id = CHANNEL_FILE.read_text().strip()
        if channel_id.isdigit():
            channel = bot.get_channel(int(channel_id))
            if channel and isinstance(channel, discord.TextChannel):
                await channel.send("✅ El bot se ha iniciado correctamente.")
        CHANNEL_FILE.unlink()  # Eliminar archivo después de usar
    except Exception as e:
        logger.error(f"Error al enviar mensaje de inicio: {e}")


async def load_cogs():
    """Cargar todos los cogs del bot"""
    for cog in COGS:
        try:
            await bot.load_extension(cog)
            logger.info(f"✅ Cog cargado: {cog}")
        except Exception as e:
            logger.error(f"❌ Error al cargar cog {cog}: {e}")


async def main():
    """Función principal para iniciar el bot"""
    logger.info("🚀 Iniciando Drankense Bot...")
    
    try:
        await load_cogs()
        await bot.start(TOKEN)
    except asyncio.CancelledError:
        # Apagado solicitado por el host (p. ej., detener contenedor)
        logger.info("🛑 Apagado solicitado (asyncio.CancelledError). Cerrando bot...")
        try:
            await bot.close()
        except Exception:
            pass
    except KeyboardInterrupt:
        # Ctrl+C o stop de la consola
        logger.info("🛑 Interrupción (KeyboardInterrupt). Cerrando bot...")
        try:
            await bot.close()
        except Exception:
            pass
    except Exception as e:
        logger.exception("❌ Error crítico al ejecutar el bot")
        raise
    finally:
        logger.info("👋 Bot detenido.")


if __name__ == "__main__":
    asyncio.run(main())
