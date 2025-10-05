import discord
from discord.ext import commands
from discord import app_commands
import json
import os

BANLIST_FILE = "banlist.json"

def load_banlist():
    if not os.path.exists(BANLIST_FILE):
        return []
    with open(BANLIST_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_banlist(banlist):
    with open(BANLIST_FILE, "w", encoding="utf-8") as f:
        json.dump(banlist, f, ensure_ascii=False, indent=2)

class BanList(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # Comando con prefix >
    @commands.command(name="banregistro")
    @commands.has_role("Staff")
    async def ban_registro(self, ctx, usuario: str, infraccion: str, sancion: str, pruebas: str, plataforma: str):
        banlist = load_banlist()
        registro = {
            "usuario": usuario,
            "infraccion": infraccion,
            "sancion": sancion,
            "staff": str(ctx.author),
            "pruebas": pruebas,
            "plataforma": plataforma
        }
        banlist.append(registro)
        save_banlist(banlist)
        await ctx.send("Ban registrado correctamente.")

    @commands.command(name="banlist")
    @commands.has_role("Staff")
    async def mostrar_banlist(self, ctx):
        banlist = load_banlist()
        if not banlist:
            await ctx.send("No hay bans registrados.")
            return
        for ban in banlist:
            embed = discord.Embed(color=discord.Color.red())
            embed.add_field(name="Usuario", value=ban["usuario"], inline=False)
            embed.add_field(name="Infracción", value=ban["infraccion"], inline=False)
            embed.add_field(name="Sanción", value=ban["sancion"], inline=False)
            embed.add_field(name="Staff encargado", value=ban["staff"], inline=False)
            embed.add_field(name="Pruebas", value=ban["pruebas"], inline=False)
            embed.add_field(name="Discord o Minecraft", value=ban["plataforma"], inline=False)
            await ctx.send(embed=embed)

    # Slash command /banregistro
    @app_commands.command(name="banregistro", description="Registra un ban en la lista")
    @app_commands.describe(
        usuario="Usuario baneado",
        infraccion="Infracción cometida",
        sancion="Sanción aplicada",
        pruebas="Pruebas del ban",
        plataforma="Discord o Minecraft"
    )
    async def slash_ban_registro(self, interaction: discord.Interaction, usuario: str, infraccion: str, sancion: str, pruebas: str, plataforma: str):
        if not any(role.name == "Staff" for role in interaction.user.roles):
            await interaction.response.send_message("No tienes permisos para usar este comando.", ephemeral=True)
            return
        banlist = load_banlist()
        registro = {
            "usuario": usuario,
            "infraccion": infraccion,
            "sancion": sancion,
            "staff": str(interaction.user),
            "pruebas": pruebas,
            "plataforma": plataforma
        }
        banlist.append(registro)
        save_banlist(banlist)
        await interaction.response.send_message("Ban registrado correctamente.", ephemeral=True)

    # Slash command /banlist
    @app_commands.command(name="banlist", description="Muestra la lista de bans")
    async def slash_banlist(self, interaction: discord.Interaction):
        if not any(role.name == "Staff" for role in interaction.user.roles):
            await interaction.response.send_message("No tienes permisos para usar este comando.", ephemeral=True)
            return
        banlist = load_banlist()
        if not banlist:
            await interaction.response.send_message("No hay bans registrados.", ephemeral=True)
            return
        for ban in banlist:
            embed = discord.Embed(color=discord.Color.red())
            embed.add_field(name="Usuario", value=ban["usuario"], inline=False)
            embed.add_field(name="Infracción", value=ban["infraccion"], inline=False)
            embed.add_field(name="Sanción", value=ban["sancion"], inline=False)
            embed.add_field(name="Staff encargado", value=ban["staff"], inline=False)
            embed.add_field(name="Pruebas", value=ban["pruebas"], inline=False)
            embed.add_field(name="Discord o Minecraft", value=ban["plataforma"], inline=False)
            await interaction.response.send_message(embed=embed, ephemeral=True)

    async def cog_load(self):
        self.bot.tree.add_command(self.slash_ban_registro)
        self.bot.tree.add_command(self.slash_banlist)

def setup(bot):
    bot.add_cog(BanList(bot))