import discord
from discord.ext import commands
from utils.icon_factory import embed_icon
from typing import cast

COGS = [
    "cogs.demostracion",
    "cogs.results",
    "cogs.reboot"
]

class Reboot(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="reboot")
    @commands.has_permissions(administrator=True)
    async def reboot(self, ctx):
        errores = []
        for cog in COGS:
            try:
                await self.bot.reload_extension(cog)
            except Exception as e:
                errores.append(f"{cog}: {e}")
        if errores:
            # Embed de error con icono
            try:
                file_icon, url_icon = embed_icon("error")
            except Exception:
                file_icon, url_icon = (None, None)
            embed = discord.Embed(title="Reinicio de Cogs", description="Algunos cogs no se recargaron:", color=discord.Color.red())
            embed.add_field(name="Errores", value="\n".join(errores), inline=False)
            if url_icon:
                embed.set_author(name="Reboot", icon_url=url_icon)
            if file_icon:
                await ctx.send(embed=embed, file=cast(discord.File, file_icon))
            else:
                await ctx.send(embed=embed)
        else:
            # Embed de éxito con icono
            try:
                file_icon, url_icon = embed_icon("success")
            except Exception:
                file_icon, url_icon = (None, None)
            embed = discord.Embed(title="Reinicio de Cogs", description="El bot se ha recargado correctamente.", color=discord.Color.green())
            if url_icon:
                embed.set_author(name="Reboot", icon_url=url_icon)
            if file_icon:
                await ctx.send(embed=embed, file=cast(discord.File, file_icon))
            else:
                await ctx.send(embed=embed)

async def setup(bot):
    await bot.add_cog(Reboot(bot))