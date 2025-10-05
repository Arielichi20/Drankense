import asyncio
import discord
from discord.ext import commands, tasks
import requests
import secrets_1
import os
import itertools

intents = discord.Intents.default()
intents.message_content = True
intents.members = True  # <-- ¡Esto es lo importante!

bot = commands.Bot(command_prefix='>', intents=intents)

CHANNEL_FILE = "last_channel.txt"

# Lista de actividades que irá rotando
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
            if canal:
                await canal.send("✅ El bot se ha iniciado correctamente.") # type: ignore
        os.remove(CHANNEL_FILE)

# Loop que cambia la presencia cada 1 hora
@tasks.loop(seconds=3600)
async def change_status():
    await bot.change_presence(activity=next(statuses))

async def cogs():
    await bot.load_extension("cogs.demostracion")
    await bot.load_extension("cogs.results")
    await bot.load_extension("cogs.reboot")
    await bot.load_extension("cogs.cheaterlist")
    await bot.load_extension("cogs.reporte")
    await bot.start(secrets_1.TOKEN)

if __name__ == "__main__":
    asyncio.run(cogs())
