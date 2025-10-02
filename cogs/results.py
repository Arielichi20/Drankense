import discord
from discord.ext import commands
from discord import app_commands
import requests
import re

MODALIDADES = ["NethPot", "Sword", "CrystalPvP", "MacePvP"]
REGIONES = ["SA", "EU", "AS", "NA"]
TESTER_ROLES = [
    "｜Tester-Sword",
    "｜Tester-Mace",
    "｜Tester-Nethpot",
    "｜Tester-Crystal",
    "｜Lead-Tester",
    "｜Tester"
]

def is_tester_or_admin():
    async def predicate(ctx):
        if ctx.author.guild_permissions.administrator:
            return True
        # Solo pasa si el usuario tiene exactamente uno de los roles de TESTER_ROLES
        return any(role.name in TESTER_ROLES for role in ctx.author.roles)
    return commands.check(predicate)

class Results(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # Lógica compartida
    async def send_results(
        self, tester, usuario, nickname, region, modalidad_rol, nuevo_tier, send_func, guild, interaction=None
    ):
        # --- PASO 1: Imprime los nombres de los roles para depuración ---
        print([repr(r.name) for r in usuario.roles])

        # --- PASO 2: Solo eliminar roles de la modalidad seleccionada (soporta HT5｜NethPot) ---
        pattern = re.compile(
            r"^(HT|LT)\d+\s*[\|｜]\s*" + re.escape(modalidad_rol.name) + r"$",
            re.IGNORECASE
        )
        roles_antiguos = [
            r for r in usuario.roles
            if pattern.match(r.name)
        ]
        tier_anterior = " ".join([r.mention for r in roles_antiguos]) if roles_antiguos else "Ninguno"

        for rol in roles_antiguos:
            try:
                await usuario.remove_roles(rol)
            except Exception as e:
                print(f"No pude quitar el rol {rol.name}: {e}")

        await usuario.add_roles(nuevo_tier)

        # Obtener UUID usando la API de Mojang
        uuid = None
        try:
            response = requests.get(f"https://api.mojang.com/users/profiles/minecraft/{nickname}")
            if response.status_code == 200:
                uuid = response.json().get("id")
        except Exception as e:
            print(f"Error obteniendo UUID: {e}")

        if uuid:
            skin_url = f"https://render.crafty.gg/3d/bust/{uuid}"
        else:
            # Render siempre con CraftHead usando el nickname
            skin_url = f"https://crafthead.net/cube/{nickname}/512.png"

        embed = discord.Embed(
            title=f"Resultados del test 🏆",
            color=discord.Color.red()
        )
        embed.set_thumbnail(url=skin_url)
        embed.add_field(name="Tester:", value=tester.mention, inline=False)
        embed.add_field(name="Usuario testeado:", value=usuario.mention, inline=False)
        embed.add_field(name="Username (MC):", value=nickname, inline=False)
        embed.add_field(name="Región:", value=region, inline=False)
        embed.add_field(name="Modalidad:", value=modalidad_rol.mention, inline=False)
        embed.add_field(name="Previous Rank:", value=tier_anterior, inline=False)
        embed.add_field(name="Rank Earned:", value=nuevo_tier.mention, inline=False)

        # Enviar siempre al canal de resultados
        canal_resultados = guild.get_channel(1409308425577562172)
        if canal_resultados:
            await canal_resultados.send(embed=embed)
            # No respondas al usuario, solo termina la función
        else:
            await send_func(embed)

    @commands.command(
        name="results",
        help="Asigna un nuevo tier a un usuario y muestra los resultados.\nUso: -results @usuario nickname region @Modalidad @RolTier"
    )
    @is_tester_or_admin()
    async def results(self, ctx, usuario: discord.Member, *args):
        await ctx.message.delete()
        if len(args) < 4:
            await ctx.send("Uso: -results @usuario nickname region @Modalidad @RolTier")
            return

        nickname = " ".join(args[:-3])
        region = args[-3].upper()
        modalidad_mention = args[-2]
        rol_mention = args[-1]

        if region not in REGIONES:
            await ctx.send(f"Región inválida. Usa una de: {', '.join(REGIONES)}")
            return

        modalidad_rol = discord.utils.get(ctx.guild.roles, mention=modalidad_mention)
        if not modalidad_rol or modalidad_rol.name not in MODALIDADES:
            await ctx.send(f"Modalidad inválida. Menciónala correctamente y usa una de: {', '.join(MODALIDADES)}")
            return

        nuevo_tier = discord.utils.get(ctx.guild.roles, mention=rol_mention)
        if not nuevo_tier:
            await ctx.send("No encontré el rol de tier. Menciónalo correctamente.")
            return

        await self.send_results(
            ctx.author, usuario, nickname, region, modalidad_rol, nuevo_tier, lambda embed: ctx.send(embed=embed), ctx.guild
        )

    # Slash command
    @app_commands.command(
        name="results",
        description="Asigna un nuevo tier a un usuario y muestra los resultados"
    )
    @app_commands.describe(
        usuario="Usuario a testear",
        nickname="Nombre de Minecraft",
        region="Región (SA, EU, AS, NA)",
        modalidad="Rol de modalidad",
        nuevo_tier="Rol de nuevo tier"
    )
    async def slash_results(
        self,
        interaction: discord.Interaction,
        usuario: discord.Member,
        nickname: str,
        region: str,
        modalidad: discord.Role,
        nuevo_tier: discord.Role
    ):
        try:
            if region.upper() not in REGIONES:
                await interaction.response.send_message(
                    f"Región inválida. Usa una de: {', '.join(REGIONES)}", ephemeral=True
                )
                return
            if modalidad.name not in MODALIDADES:
                await interaction.response.send_message(
                    f"Modalidad inválida. Usa una de: {', '.join(MODALIDADES)}", ephemeral=True
                )
                return

            await self.send_results(
                interaction.user, usuario, nickname, region.upper(), modalidad, nuevo_tier,
                lambda embed: None, interaction.guild, interaction=interaction
            )

            # Responde con un carácter invisible para que no se muestre nada
            if not interaction.response.is_done():
                await interaction.response.send_message(content="Resultados enviados.", ephemeral=True)
        except Exception as e:
            print(f"[ERROR results]: {e}")
            if not interaction.response.is_done():
                await interaction.response.send_message(
                    f"Ocurrió un error interno: {e}", ephemeral=True
                )

async def setup(bot):
    await bot.add_cog(Results(bot))