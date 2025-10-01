import discord
from discord.ext import commands
from discord import app_commands

ALLOWED_ROLES = [
    "｜Manager", "｜Admin", "｜Mod", "｜Regulator", "｜Orientador", "｜Helper", "｜T-Helper"
]

def is_admin_or_allowed():
    async def predicate(interaction: discord.Interaction):
        if interaction.user.guild_permissions.administrator:
            return True
        return any(role.name in ALLOWED_ROLES for role in interaction.user.roles)
    return app_commands.check(predicate)

class CheaterList(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="cheaterlist", description="Agrega a un usuario a la cheaterlist.")
    @is_admin_or_allowed()
    async def cheaterlist(
        self,
        interaction: discord.Interaction,
        usuario: discord.Member,
        nombremc: str,
        razon: str,
        duracion: str
    ):
        embed = discord.Embed(
            title="🚫 **CHEATERLIST** 🚫",
            description=(
                f"**Usuario:** {usuario.mention}\n"
                f"**Nombre MC:** `{nombremc}`\n\n"
                f"**Razón:**\n> {razon}\n\n"
                f"**Duración:** `{duracion}`"
            ),
            color=discord.Color.red()
        )
        embed.set_thumbnail(url=usuario.avatar.url if usuario.avatar else discord.Embed.Empty)
        embed.set_footer(
            text="Staff DRK | Sistema Anticheat",
            icon_url=interaction.guild.icon.url if interaction.guild.icon else None
        )

        await interaction.response.send_message(embed=embed)

async def setup(bot):
    await bot.add_cog(CheaterList(bot))