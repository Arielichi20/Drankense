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

class Reporte(commands.Cog):  # Cambiado de BanList a Reporte
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="banlist_text")
    @commands.has_role("Staff")
    async def mostrar_banlist_text(self, ctx):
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

    @app_commands.command(name="banlist", description="Muestra la lista de bans")
    async def slash_banlist(self, interaction: discord.Interaction):
        if not interaction.guild or not any(role.name == "Staff" for role in interaction.user.roles):
            await interaction.response.send_message("No tienes permisos para usar este comando.", ephemeral=True)
            return
        banlist = load_banlist()
        if not banlist:
            await interaction.response.send_message("No hay bans registrados.", ephemeral=True)
            return
        embed = discord.Embed(title="Lista de Bans", color=discord.Color.red())
        for ban in banlist[-20:]:  # Solo los últimos 20 para evitar límite de Discord
            value = (
                f"**Infracción:** {ban['infraccion']}\n"
                f"**Sanción:** {ban['sancion']}\n"
                f"**Staff encargado:** {ban['staff']}\n"
                f"**Pruebas:** {ban['pruebas']}\n"
                f"**Discord o Minecraft:** {ban['plataforma']}"
            )
            embed.add_field(name=ban["usuario"], value=value, inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def cog_load(self):
        self.bot.tree.add_command(self.slash_banlist)

async def setup(bot):
    await bot.add_cog(Reporte(bot))  # Cambiado de BanList a Reporte