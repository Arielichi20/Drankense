import discord
from discord.ext import commands
from discord import app_commands

ALLOWED_ROLES = [
    "｜Manager", "｜Admin", "｜Mod", "｜Regulator", "｜Orientador", "｜Helper", "｜T-Helper"
]

def is_admin_or_allowed_ctx():
    async def predicate(ctx):
        if ctx.author.guild_permissions.administrator:
            return True
        return any(role.name in ALLOWED_ROLES for role in ctx.author.roles)
    return commands.check(predicate)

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

    # Slash command
    @app_commands.command(name="cheaterlist", description="Agrega a un usuario a la cheaterlist.")
    @app_commands.describe(
        usuario="Usuario a agregar",
        nombremc="Nombre de Minecraft",
        razon="Razón de la sanción (obligatorio)",
        duracion="Duración de la sanción (obligatorio, pon 0 para Permanente)"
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
            if not razon or razon.strip() == "":
                await interaction.response.send_message(
                    "Debes especificar una razón para la cheaterlist.", ephemeral=True
                )
                return

            if duracion.strip() == "0":
                duracion = "Permanente"

            # Manejo seguro de avatar e icono
            avatar_url = usuario.display_avatar.url if hasattr(usuario, "display_avatar") else None
            guild_icon = interaction.guild.icon.url if interaction.guild and interaction.guild.icon else None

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
            if avatar_url:
                embed.set_thumbnail(url=avatar_url)
            if guild_icon:
                embed.set_footer(text="Staff DRK | Sistema Anticheat", icon_url=guild_icon)
            else:
                embed.set_footer(text="Staff DRK | Sistema Anticheat")

            await interaction.response.send_message(embed=embed)
        except Exception as e:
            await interaction.response.send_message(
                f"Ocurrió un error interno: {e}", ephemeral=True
            )

    # Prefijo clásico
    @commands.command(
        name="cheaterlist",
        help="Agrega a un usuario a la cheaterlist.\nUso: >cheaterlist @usuario nombremc razón duración (usa 0 para Permanente)"
    )
    @is_admin_or_allowed_ctx()
    async def cheaterlist_prefix(self, ctx, usuario: discord.Member, nombremc: str, *, razon_y_duracion: str):
        await ctx.message.delete()
        # Separa la razón y la duración por el último espacio
        if " " in razon_y_duracion:
            razon, duracion = razon_y_duracion.rsplit(" ", 1)
            if duracion.strip() == "0":
                duracion = "Permanente"
        else:
            await ctx.send("Debes especificar la razón y la duración.\nUso: >cheaterlist @usuario nombremc razón duración", delete_after=8)
            return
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
        embed.set_thumbnail(url=usuario.avatar.url if usuario.avatar else None)
        embed.set_footer(
            text="Staff DRK | Sistema Anticheat",
            icon_url=ctx.guild.icon.url if ctx.guild and ctx.guild.icon else None
        )
        await ctx.send(embed=embed)

async def setup(bot):
    await bot.add_cog(CheaterList(bot))