import discord
from discord.ext import commands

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
            await ctx.send("❌ Algunos cogs no se recargaron:\n" + "\n".join(errores))
        else:
            await ctx.send("✅ El bot se ha recargado correctamente.")

async def setup(bot):
    await bot.add_cog(Reboot(bot))