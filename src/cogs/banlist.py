"""
Cog de Banlist - Sistema de gestión de usuarios baneados
Permite agregar, eliminar y consultar usuarios en la banlist del servidor.
"""

import json
import os
from typing import List, Dict, Any
from pathlib import Path

import discord
from discord.ext import commands
from discord import app_commands
from utils.icon_factory import embed_icon
from typing import cast


# Configuración
ALLOWED_ROLES = [
    "｜Manager", "｜Admin", "｜Mod", "｜Regulator", 
    "｜Orientador", "｜Helper", "｜T-Helper"
]
BANLIST_FILE = Path("data/banlist.json")

# Crear directorio data si no existe
BANLIST_FILE.parent.mkdir(exist_ok=True)


def is_staff():
    """Decorator para verificar si el usuario tiene permisos de staff"""
    async def predicate(interaction: discord.Interaction):
        member = interaction.guild.get_member(interaction.user.id) if interaction.guild else None
        if not member:
            return False
        
        # Verificar si es administrador
        if member.guild_permissions.administrator:
            return True
        
        # Verificar si tiene algún rol permitido
        return any(role.name in ALLOWED_ROLES for role in member.roles)
    
    return app_commands.check(predicate)


def load_banlist() -> List[Dict[str, Any]]:
    """Cargar la banlist desde el archivo JSON"""
    if not BANLIST_FILE.exists():
        return []
    
    try:
        with open(BANLIST_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, FileNotFoundError):
        return []


def save_banlist(ban_data: List[Dict[str, Any]]) -> None:
    """Guardar la banlist en el archivo JSON"""
    try:
        with open(BANLIST_FILE, "w", encoding="utf-8") as f:
            json.dump(ban_data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Error al guardar banlist: {e}")

class BanList(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="banadd", description="Agrega un usuario a la lista de baneados (adjunta archivos en pruebas)")
    @is_staff()
    @app_commands.describe(
        usuario="Usuario de Discord o nombre de Minecraft",
        infraccion="Motivo de la infracción",
        sancion="Tipo de sanción",
        staff="Staff encargado",
        plataforma="Discord o Minecraft"
    )
    async def banadd(
        self,
        interaction: discord.Interaction,
        usuario: str,
        infraccion: str,
        sancion: str,
        staff: str,
        plataforma: str
    ):
        # Recoge los archivos adjuntos del mensaje
        pruebas = []
        # Verifica si hay archivos adjuntos
        if hasattr(interaction, "message") and interaction.message and interaction.message.attachments:
            pruebas = [a.url for a in interaction.message.attachments]
        else:
            pruebas = ["Sin archivos adjuntos"]

        banlist = load_banlist()
        registro = {
            "usuario": usuario,
            "infraccion": infraccion,
            "sancion": sancion,
            "staff": staff,
            "pruebas": pruebas,
            "plataforma": plataforma
        }
        banlist.append(registro)
        save_banlist(banlist)
        # Respuesta con icono de éxito
        try:
            file_icon, url_icon = embed_icon("success")
        except Exception:
            file_icon, url_icon = (None, None)

        description = f"**{usuario}** ha sido agregado a la lista de baneados."
        if pruebas == ["Sin archivos adjuntos"]:
            description += "\n⚠️ No se detectaron archivos adjuntos. Si quieres agregar pruebas, súbelas junto con el comando."

        embed = discord.Embed(description=description, color=discord.Color.green())
        if url_icon:
            embed.set_author(name="Banlist", icon_url=url_icon)

        if not interaction.response.is_done():
            if file_icon:
                await interaction.response.send_message(embed=embed, ephemeral=True, file=cast(discord.File, file_icon))
            else:
                await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="banlist", description="Muestra la lista de personas baneadas")
    @is_staff()
    async def banlist(self, interaction: discord.Interaction):
        banlist = load_banlist()
        if not banlist:
            await interaction.response.send_message("No hay personas baneadas registradas.", ephemeral=True)
            return

        # Preparar icono para los embeds
        try:
            file_icon, url_icon = embed_icon("hammer")
        except Exception:
            file_icon, url_icon = (None, None)

        embeds = []
        for ban in banlist[-10:]:
            embed = discord.Embed(color=discord.Color.red())
            embed.description = (
                f"**{ban['usuario']}**\n"
                f"**Infraccion:** {ban['infraccion']}\n"
                f"**Sancion:** {ban['sancion']}\n"
                f"**Staff encargado:** {ban['staff']}\n"
                f"**Pruebas:**\n" +
                "\n".join(ban['pruebas']) +
                f"\n**Discord o Minecraft:** {ban['plataforma']}"
            )
            if url_icon:
                embed.set_author(name="Banlist", icon_url=url_icon)
            embeds.append(embed)

        if not interaction.response.is_done():
            if file_icon:
                await interaction.response.send_message(embeds=embeds, ephemeral=True, file=cast(discord.File, file_icon))
            else:
                await interaction.response.send_message(embeds=embeds, ephemeral=True)

async def setup(bot):
    await bot.add_cog(BanList(bot))