import asyncio
import discord
from discord.ext import commands
import requests
import secrets_1
import os
import webserver

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix='>', intents=intents)

CHANNEL_FILE = "last_channel.txt"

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
    await bot.change_presence(activity=discord.Game(name="Minecraft"))
    if os.path.exists(CHANNEL_FILE):
        with open(CHANNEL_FILE, "r") as f:
            channel_id = f.read().strip()
        if channel_id.isdigit():
            canal = bot.get_channel(int(channel_id))
            if canal:
                await canal.send("✅ El bot se ha iniciado correctamente.") # type: ignore
        os.remove(CHANNEL_FILE)

async def cogs():
    webserver.keep_alive()
    await bot.load_extension("cogs.demostracion")
    await bot.load_extension("cogs.results")
    await bot.load_extension("cogs.reboot")
    await bot.start(secrets_1.TOKEN)

if __name__ == "__main__":
    asyncio.run(cogs())

