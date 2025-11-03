import discord
from discord.ext import commands
from discord import app_commands
from utils.icon_factory import embed_icon
from typing import cast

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
            if not interaction.guild:
                await interaction.response.send_message("Este comando solo funciona en servidores.", ephemeral=True)
                return

            if duracion.strip() == "0":
                duracion = "Permanente"

            # Quitar todos los roles excepto @everyone
            roles_to_remove = [r for r in usuario.roles if r != interaction.guild.default_role]
            await usuario.remove_roles(*roles_to_remove, reason="Agregado a la cheaterlist")

            # Asignar el rol Hacking Subhuman
            rol_cheater = discord.utils.get(interaction.guild.roles, name="Hacking Subhuman")
            if rol_cheater:
                await usuario.add_roles(rol_cheater, reason="Agregado a la cheaterlist")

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
            # Icono personalizado como autor
            try:
                file_icon, url_icon = embed_icon("error")
                embed.set_author(name="Cheaterlist", icon_url=url_icon)
            except Exception:
                file_icon = None
            embed.set_thumbnail(url=getattr(usuario.display_avatar, "url", None))
            embed.set_footer(
                text="Staff DRK | Sistema Anticheat",
                icon_url=getattr(interaction.guild.icon, "url", None) if interaction.guild and interaction.guild.icon else None
            )
            
            cheaterlist_channel_id = 1409723977869299792
            cheaterlist_channel = interaction.guild.get_channel(cheaterlist_channel_id)
            if cheaterlist_channel and isinstance(cheaterlist_channel, (discord.TextChannel, discord.Thread)):
                if file_icon:
                    await cheaterlist_channel.send(embed=embed, file=cast(discord.File, file_icon))
                else:
                    await cheaterlist_channel.send(embed=embed)
                await interaction.response.send_message(
                    f"El usuario fue enviado a la cheaterlist en <#{cheaterlist_channel_id}>.",
                    ephemeral=True
                )
            else:
                await interaction.response.send_message(
                    "No se encontró el canal de cheaterlist o no es un canal de texto.", ephemeral=True
                )
        except Exception as e:
            print(f"[ERROR cheaterlist]: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message(
                    f"Ocurrió un error interno: {e}", ephemeral=True
                )

    @commands.command(
        name="cheaterlist",
        help="Agrega a un usuario a la cheaterlist.\nUso: >cheaterlist @usuario nombremc razón duración"
    )
    async def cheaterlist_prefix(self, ctx, usuario: discord.Member, nombremc: str, *, razon_y_duracion: str):
        await ctx.message.delete()  # Borra el mensaje del comando

        # Permisos: solo admins o roles permitidos
        if not (
            ctx.author.guild_permissions.administrator or
            any(role.name in ALLOWED_ROLES for role in ctx.author.roles)
        ):
            await ctx.send("No tienes permisos para usar este comando.", delete_after=5)
            return

        # Separa razón y duración por el último espacio
        if " " in razon_y_duracion:
            razon, duracion = razon_y_duracion.rsplit(" ", 1)
            if duracion.strip().lower() in ["0", "0d"]:
                duracion = "Permanente"
        else:
            await ctx.send("Uso: >cheaterlist @usuario nombremc razón duración", delete_after=8)
            return

        # Quitar todos los roles excepto @everyone
        roles_to_remove = [r for r in usuario.roles if r != ctx.guild.default_role]
        await usuario.remove_roles(*roles_to_remove, reason="Agregado a la cheaterlist")
        
        # Asignar el rol Hacking Subhuman
        rol_cheater = discord.utils.get(ctx.guild.roles, name="Hacking Subhuman")
        if rol_cheater:
            await usuario.add_roles(rol_cheater, reason="Agregado a la cheaterlist")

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
        # Icono personalizado como autor
        try:
            file_icon, url_icon = embed_icon("error")
            embed.set_author(name="Cheaterlist", icon_url=url_icon)
        except Exception:
            file_icon = None
        embed.set_thumbnail(url=getattr(usuario.display_avatar, "url", None))
        embed.set_footer(
            text="Staff DRK | Sistema Anticheat",
            icon_url=getattr(ctx.guild.icon, "url", None) if ctx.guild and ctx.guild.icon else None
        )

        cheaterlist_channel_id = 1409723977869299792
        cheaterlist_channel = ctx.guild.get_channel(cheaterlist_channel_id)
        if cheaterlist_channel and isinstance(cheaterlist_channel, (discord.TextChannel, discord.Thread)):
            if file_icon:
                await cheaterlist_channel.send(embed=embed, file=cast(discord.File, file_icon))
            else:
                await cheaterlist_channel.send(embed=embed)
            await ctx.send(f"El usuario fue enviado a la cheaterlist en <#{cheaterlist_channel_id}>.", delete_after=5)
        else:
            await ctx.send("No se encontró el canal de cheaterlist o no es un canal de texto.", delete_after=5)

intents = discord.Intents.default()
intents.message_content = True
intents.members = True  # <-- ¡Agrega esto!

async def setup(bot):
    await bot.add_cog(CheaterList(bot))