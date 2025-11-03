import asyncio
import discord
from discord.ext import commands, tasks
import sys
import os
import itertools

# Añadir el directorio padre al path para importar config
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import secrets

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix='>', intents=intents)

CHANNEL_FILE = "last_channel.txt"

statuses = itertools.cycle([
    discord.Game("Minecraft"),
    discord.Activity(type=discord.ActivityType.listening, name="Música"),
    discord.Activity(type=discord.ActivityType.watching, name="El servidor"),
    discord.Activity(type=discord.ActivityType.playing, name="Testeando a Malos"),
    discord.Activity(type=discord.ActivityType.competing, name="Contra los Hackers")
])

@bot.command()
async def ping(ctx):
    await ctx.send('pong')

@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        print(f"Slash commands sincronizados: {len(synced)} comandos")
    except Exception as e:
        print(f"Error al sincronizar slash commands: {e}")
    print(f'Acaba de entrar {bot.user}')

    # Arranca el loop que cambiará el estado
    change_status.start()

    if os.path.exists(CHANNEL_FILE):
        with open(CHANNEL_FILE, "r") as f:
            channel_id = f.read().strip()
        if channel_id.isdigit():
            canal = bot.get_channel(int(channel_id))
            if canal and isinstance(canal, discord.TextChannel):
                await canal.send("✅ El bot se ha iniciado correctamente.")
        os.remove(CHANNEL_FILE)
@tasks.loop(seconds=3600)
async def change_status():
    await bot.change_presence(activity=next(statuses))

async def main():
    """Función principal para iniciar el bot"""
    await bot.load_extension("src.cogs.demostracion")
    await bot.load_extension("src.cogs.results")
    await bot.load_extension("src.cogs.reboot")
    await bot.load_extension("src.cogs.cheaterlist")
    await bot.load_extension("src.cogs.banlist")
    await bot.start(secrets.TOKEN)

async def cogs():
    """Función de compatibilidad (deprecada, usar main())"""
    await main()

if __name__ == "__main__":
    asyncio.run(main())
