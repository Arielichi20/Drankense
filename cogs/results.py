import discord
from discord.ext import commands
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
        return any(role.name in TESTER_ROLES for role in ctx.author.roles)
    return commands.check(predicate)

class Results(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(
        name="results",
        help="Asigna un nuevo tier a un usuario y muestra los resultados.\nUso: >results @usuario nickname region @Modalidad @RolTier"
    )
    @is_tester_or_admin()
    async def results(self, ctx, usuario: discord.Member, *args):
        await ctx.message.delete()  # <--- Borra el mensaje del comando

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
            # Fallback: usa CraftHead o Minotar con el nickname
            skin_url = f"https://crafthead.net/cube/{nickname}/512.png"

        embed = discord.Embed(
            title=f"Resultados del test 🏆",
            color=discord.Color.red()
        )
        embed.set_thumbnail(url=skin_url)
        embed.add_field(name="Tester:", value=ctx.author.mention, inline=False)
        embed.add_field(name="Usuario testeado:", value=usuario.mention, inline=False)
        embed.add_field(name="Username (MC):", value=nickname, inline=False)
        embed.add_field(name="Región:", value=region, inline=False)
        embed.add_field(name="Modalidad:", value=modalidad_rol.mention, inline=False)
        embed.add_field(name="Previous Rank:", value=tier_anterior, inline=False)
        embed.add_field(name="Rank Earned:", value=nuevo_tier.mention, inline=False)

        try:
            await ctx.send(embed=embed)
        except Exception as e:
            await ctx.send(f"Ocurrió un error: {e}")
            print(e)

async def setup(bot):
    await bot.add_cog(Results(bot))


