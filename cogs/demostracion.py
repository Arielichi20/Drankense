import discord
from discord.ext import commands

class Demostracion(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command()
    async def hello(self, ctx):
        await ctx.send('Ayo!')

async def setup(bot):
    await bot.add_cog(Demostracion(bot))