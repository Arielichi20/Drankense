"""
Cog de demostración - Comandos básicos y de prueba
"""

import discord
from discord.ext import commands


class Demostracion(commands.Cog):
    """Comandos de demostración y prueba"""
    
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name='hello', help='Saludo amigable del bot')
    async def hello(self, ctx):
        """Comando de saludo básico"""
        embed = discord.Embed(
            title="¡Hola! 👋",
            description="¡Ayo! ¿Cómo estás?",
            color=discord.Color.green()
        )
        embed.set_footer(text=f"Solicitado por {ctx.author.display_name}")
        await ctx.send(embed=embed)

    @commands.command(name='info', help='Información del servidor')
    async def info(self, ctx):
        """Muestra información básica del servidor"""
        guild = ctx.guild
        embed = discord.Embed(
            title=f"Información de {guild.name}",
            color=discord.Color.blue()
        )
        embed.add_field(name="Miembros", value=guild.member_count, inline=True)
        embed.add_field(name="Canales", value=len(guild.channels), inline=True)
        embed.add_field(name="Roles", value=len(guild.roles), inline=True)
        embed.set_thumbnail(url=guild.icon.url if guild.icon else None)
        await ctx.send(embed=embed)


async def setup(bot):
    """Función para configurar el cog"""
    await bot.add_cog(Demostracion(bot))