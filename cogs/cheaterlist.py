import discord
from discord.ext import commands
from discord import app_commands

ALLOWED_ROLES = [
    "｜Manager", "｜Admin", "｜Mod", "｜Regulator", "｜Orientador", "｜Helper", "｜T-Helper"
]

def is_admin_or_allowed():
    async def predicate(interaction: discord.Interaction):
        member = interaction.guild.get_member(interaction.user.id) if interaction.guild else None
        if member and member.guild_permissions.administrator:
            return True
        return any(role.name in ALLOWED_ROLES for role in member.roles) if member else False
    return app_commands.check(predicate)

class CheaterList(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="cheaterlist", description="Agrega a un usuario a la cheaterlist.")
    @app_commands.describe(
        usuario="Usuario a agregar",
        nombremc="Nombre de Minecraft",
        razon="Razón de la sanción",
        duracion="Duración de la sanción (pon 0 para Permanente)"
    )
    @is_admin_or_allowed()
    async def cheaterlist(
        self,
        interaction: discord.Interaction,
        usuario: discord.Member,
        nombremc: str,
        razon: str,
        duracion: str
    ):
        try:
            if duracion.strip() == "0":
                duracion = "Permanente"
            embed = discord.Embed(
                title="🚫 CHEATERLIST 🚫",
                description=(
                    f"**Usuario:** {usuario.mention}\n"
                    f"**Nombre MC:** `{nombremc}`\n\n"
                    f"**Razón:**\n> {razon}\n\n"
                    f"**Duración:** `{duracion}`"
                ),
                color=discord.Color.red()
            )
            embed.set_thumbnail(url=getattr(usuario.display_avatar, "url", None))
            embed.set_footer(
                text="Staff DRK | Sistema Anticheat",
                icon_url=getattr(interaction.guild.icon, "url", None) if interaction.guild and interaction.guild.icon else None
            )
            await interaction.response.send_message(embed=embed)
        except Exception as e:
            print(f"[ERROR cheaterlist]: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message(
                    f"Ocurrió un error interno: {e}", ephemeral=True
                )

intents = discord.Intents.default()
intents.message_content = True
intents.members = True  # <-- ¡Agrega esto!

async def setup(bot):
    await bot.add_cog(CheaterList(bot))