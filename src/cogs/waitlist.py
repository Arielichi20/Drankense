import asyncio
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, cast

import discord
from discord.ext import commands, tasks
from discord import app_commands

from utils.icon_factory import embed_icon

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
CONFIG_FILE = DATA_DIR / "waitlist_config.json"
STATE_FILE = DATA_DIR / "waitlist_state.json"

DEFAULT_CONFIG = {
    # Esperamos colas por modalidad
    "modalities": ["NethPot", "Sword", "CrystalPvP", "MacePvP"],
    # Canal del panel por modalidad
    "channels": {"NethPot": 0, "Sword": 0, "CrystalPvP": 0, "MacePvP": 0},
    # Canal central del request (menú con selección de modalidad)
    "request_channel_id": 0,
    # Mientras no esté listo el plugin de verificación
    "require_verified": False,
    "verified_role": "Verified",  # rol que asigna DiscordAuth
    "tester_role": "｜Tester",     # rol de tester
    # modality -> id del mensaje del panel
    "queue_message_ids": {}
}


@dataclass
class QueueEntry:
    user_id: int
    preferred_server: str


class WaitlistView(discord.ui.View):
    def __init__(self, cog: "Waitlist", modality: str):
        super().__init__(timeout=None)
        self.cog = cog
        self.modality = modality

    @discord.ui.button(label="Join Queue", style=discord.ButtonStyle.green, custom_id="waitlist:join")
    async def join(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.handle_join(interaction, self.modality)

    @discord.ui.button(label="Leave Queue", style=discord.ButtonStyle.secondary, custom_id="waitlist:leave")
    async def leave(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.handle_leave(interaction, self.modality)

    @discord.ui.button(label="Tester: Go Online/Offline", style=discord.ButtonStyle.primary, custom_id="waitlist:tester_toggle")
    async def tester_toggle(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.handle_tester_toggle(interaction, self.modality)


class RequestTestView(discord.ui.View):
    """Vista central con botones por modalidad para abrir el formulario."""
    def __init__(self, cog: "Waitlist"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="NethPot", style=discord.ButtonStyle.blurple, custom_id="waitlist:req:nethpot")
    async def btn_nethpot(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.open_request_modal(interaction, "NethPot")

    @discord.ui.button(label="CrystalPvP", style=discord.ButtonStyle.blurple, custom_id="waitlist:req:cpvp")
    async def btn_cpvp(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.open_request_modal(interaction, "CrystalPvP")

    @discord.ui.button(label="MacePvP", style=discord.ButtonStyle.blurple, custom_id="waitlist:req:mace")
    async def btn_mace(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.open_request_modal(interaction, "MacePvP")

    @discord.ui.button(label="Sword", style=discord.ButtonStyle.blurple, custom_id="waitlist:req:sword")
    async def btn_sword(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.open_request_modal(interaction, "Sword")


class Waitlist(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.config: Dict = self._load_json(CONFIG_FILE, DEFAULT_CONFIG)
        self.state: Dict = self._load_json(STATE_FILE, {"queues": {}, "testers": {}})
        self._lock = asyncio.Lock()
        # normalize structures
        self.state.setdefault("queues", {})
        self.state.setdefault("testers", {})
        # Compatibilidad: si existe "regions" en config vieja, migramos a modalities
        if "regions" in self.config and "modalities" not in self.config:
            self.config["modalities"] = self.config.pop("regions")
        for m in self.config.get("modalities", []):
            self.state["queues"].setdefault(m, [])
            self.state["testers"].setdefault(m, [])
        # Guardar estado inicial de forma síncrona
        self._atomic_write(STATE_FILE, json.dumps(self.state, ensure_ascii=False, indent=2))
        self.refresh_boards.start()

    def cog_unload(self):
        if self.refresh_boards.is_running():
            self.refresh_boards.cancel()

    # -------------------- JSON helpers --------------------
    def _load_json(self, path: Path, default: Dict) -> Dict:
        try:
            if path.exists():
                return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
        path.write_text(json.dumps(default, ensure_ascii=False, indent=2), encoding="utf-8")
        return json.loads(json.dumps(default))

    def _atomic_write(self, path: Path, text: str):
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)

    async def save_state(self):
        # Escritura atómica con lock
        async with self._lock:
            self._atomic_write(STATE_FILE, json.dumps(self.state, ensure_ascii=False, indent=2))

    async def save_config(self):
        async with self._lock:
            self._atomic_write(CONFIG_FILE, json.dumps(self.config, ensure_ascii=False, indent=2))

    # -------------------- Utility --------------------
    def _has_verified(self, member: discord.Member) -> bool:
        if not self.config.get("require_verified", False):
            return True
        name = self.config.get("verified_role")
        return any(r.name == name for r in member.roles) or member.guild_permissions.administrator

    def _is_tester(self, member: discord.Member) -> bool:
        name = self.config.get("tester_role")
        return any(r.name == name for r in member.roles) or member.guild_permissions.administrator

    def _modality_channel(self, guild: discord.Guild, modality: str) -> Optional[discord.TextChannel]:
        cid = int(self.config.get("channels", {}).get(modality) or 0)
        if cid:
            ch = guild.get_channel(cid)
            if isinstance(ch, discord.TextChannel):
                return ch
        return None

    # -------------------- Panels & Embeds --------------------
    def _request_embed(self) -> discord.Embed:
        """Embed del menú principal para seleccionar modalidad, como en tu ejemplo."""
        try:
            file_icon, url_icon = embed_icon("game")
        except Exception:
            file_icon, url_icon = (None, None)
        embed = discord.Embed(title="Solicitudes de Test", color=discord.Color.blurple())
        if url_icon:
            embed.set_author(name="Drakense Premium", icon_url=url_icon)
        embed.description = (
            "Selecciona una modalidad para solicitar test.\n\n"
            "• NETHPOT — Testeate en la modalidad \"NetheritePots\".\n"
            "• CPVP — Testeate en la modalidad \"CrystalPvP\".\n"
            "• MACEPVP — Testeate en la modalidad \"MacePvP\".\n"
            "• SWORD — Testeate en la modalidad \"Sword\".\n"
        )
        embed.set_footer(text="No compartas contraseñas ni información sensible.")
        # devolvemos también el file por separado para enviarlo con el mensaje
        embed._attached_icon = file_icon  # type: ignore[attr-defined]
        return embed
    def _panel_embed(self, guild: discord.Guild, modality: str) -> discord.Embed:
        testers = self.state["testers"].get(modality, [])
        q = self.state["queues"].get(modality, [])
        testers_online = len(testers)

        if testers_online == 0:
            title = f"No Testers Online"
            color = discord.Color.dark_grey()
            file_icon, url_icon = None, None
            try:
                file_icon, url_icon = embed_icon("warning")
            except Exception:
                pass
        else:
            title = f"Tester(s) Available"
            color = discord.Color.green()
            file_icon, url_icon = None, None
            try:
                file_icon, url_icon = embed_icon("success")
            except Exception:
                pass

        embed = discord.Embed(title=title, color=color)
        if url_icon:
            embed.set_author(name=f"Waitlist {modality}", icon_url=url_icon)
        embed.add_field(name="Queue (Top 20)", value=self._format_queue(guild, modality, q[:20]) or "—", inline=False)
        embed.add_field(name="Active Testers", value=self._format_testers(guild, modality) or "—", inline=False)
        embed.set_footer(text="Updates every 10s • Click to Join/Leave")
        return embed

    def _format_queue(self, guild: discord.Guild, modality: str, q: List[Dict]) -> str:
        lines = []
        for idx, entry in enumerate(q, start=1):
            uid = int(entry.get("user_id") or 0)
            user = guild.get_member(uid)
            tag = user.mention if user else f"<@{entry.get('user_id')}>"
            pref = entry.get("preferred_server") or "—"
            lines.append(f"{idx}. {tag}  (`{pref}`)")
        return "\n".join(lines)

    def _format_testers(self, guild: discord.Guild, modality: str) -> str:
        ids = self.state["testers"].get(modality, [])
        tags = []
        for uid in ids:
            u = guild.get_member(uid)
            tags.append(u.mention if u else f"<@{uid}>")
        return ", ".join(tags)

    async def _ensure_panel(self, guild: discord.Guild, modality: str) -> Optional[Tuple[discord.TextChannel, discord.Message]]:
        channel = self._modality_channel(guild, modality)
        if not channel:
            return None
        msg_id = int(self.config.get("queue_message_ids", {}).get(modality) or 0)
        msg: Optional[discord.Message] = None
        if msg_id:
            try:
                msg = await channel.fetch_message(msg_id)
            except Exception:
                msg = None
        if not msg:
            # create new panel
            embed = self._panel_embed(guild, modality)
            view = WaitlistView(self, modality)
            msg = await channel.send(embed=embed, view=view)
            self.config.setdefault("queue_message_ids", {})[modality] = msg.id
            await self.save_config()
        return channel, msg

    async def update_panel(self, guild: discord.Guild, modality: str):
        res = await self._ensure_panel(guild, modality)
        if not res:
            return
        channel, msg = res
        try:
            embed = self._panel_embed(guild, modality)
            view = WaitlistView(self, modality)
            await msg.edit(embed=embed, view=view)
        except discord.NotFound:
            # recreate
            embed = self._panel_embed(guild, modality)
            view = WaitlistView(self, modality)
            new_msg = await channel.send(embed=embed, view=view)
            self.config.setdefault("queue_message_ids", {})[modality] = new_msg.id
            await self.save_config()

    # -------------------- Background refresh --------------------
    @tasks.loop(seconds=10)
    async def refresh_boards(self):
        try:
            for guild in self.bot.guilds:
                for modality in self.config.get("modalities", []):
                    await self.update_panel(guild, modality)
        except Exception:
            # keep loop alive
            pass

    # -------------------- Queue operations --------------------
    async def open_request_modal(self, interaction: discord.Interaction, modality: str):
        """Abre el formulario con Nick/Región/Servidor y mete al usuario a la cola al enviar."""
        if modality not in self.config.get("modalities", []):
            await interaction.response.send_message("Modalidad no válida.", ephemeral=True)
            return

        class RequestModal(discord.ui.Modal, title=f"{modality}"):
            nick = discord.ui.TextInput(label="Nick MC", required=True, max_length=32)
            region = discord.ui.TextInput(label="Región", required=True, placeholder="NA/EU/AS/SA", max_length=10)
            server = discord.ui.TextInput(label="Servidor", required=True, placeholder="Kohi, MMC, etc.", max_length=32)

            async def on_submit(self, modal_interaction: discord.Interaction):
                await self_on_submit(modal_interaction)

        async def self_on_submit(modal_interaction: discord.Interaction):
            # verificación opcional
            if not self._has_verified(cast(discord.Member, interaction.user)):
                await modal_interaction.response.send_message(
                    "Debes verificar tu cuenta para solicitar test.", ephemeral=True
                )
                return
            async with self._lock:
                q = self.state["queues"].setdefault(modality, [])
                # Evitar duplicados: quitar entradas previas del usuario
                q[:] = [e for e in q if e.get("user_id") != interaction.user.id]
                q.append({
                    "user_id": interaction.user.id,
                    "preferred_server": str(RequestModal.server),
                    "nick": str(RequestModal.nick),
                    "region": str(RequestModal.region),
                })
            await self.save_state()
            await modal_interaction.response.send_message(
                f"Solicitud enviada a {modality}. Posición en cola: {len(q)}", ephemeral=True
            )

        await interaction.response.send_modal(RequestModal())

    async def handle_join(self, interaction: discord.Interaction, modality: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return
        if not self._has_verified(interaction.user):
            await interaction.response.send_message(
                "Debes verificar tu cuenta de Minecraft con Discord para unirte (rol de Verified requerido).",
                ephemeral=True,
            )
            return
        # Ask for preferred server via modal
        class PrefModal(discord.ui.Modal, title=f"Join Waitlist {modality}"):
            server = discord.ui.TextInput(label="Preferred Server", required=False, placeholder="Opcional (e.g., Kohi, MMC)")
            async def on_submit(self, modal_interaction: discord.Interaction):
                await self_on_submit(modal_interaction)
        async def self_on_submit(modal_interaction: discord.Interaction):
            async with self._lock:
                q = self.state["queues"].setdefault(modality, [])
                # remove if already in queue
                q[:] = [e for e in q if e.get("user_id") != interaction.user.id]
                q.append({"user_id": interaction.user.id, "preferred_server": str(PrefModal.server)})
            await self.save_state()
            await modal_interaction.response.send_message(f"Te uniste a la waitlist de {modality}. Posición: {len(q)}", ephemeral=True)
        await interaction.response.send_modal(PrefModal())

    async def handle_leave(self, interaction: discord.Interaction, modality: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return
        async with self._lock:
            q = self.state["queues"].setdefault(modality, [])
            prev = len(q)
            q[:] = [e for e in q if e.get("user_id") != interaction.user.id]
        await self.save_state()
        if len(q) < prev:
            await interaction.response.send_message("Saliste de la waitlist.", ephemeral=True)
        else:
            await interaction.response.send_message("No estabas en la waitlist.", ephemeral=True)

    async def handle_tester_toggle(self, interaction: discord.Interaction, modality: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return
        if not self._is_tester(interaction.user):
            await interaction.response.send_message("Solo testers pueden usar esto.", ephemeral=True)
            return
        async with self._lock:
            testers: List[int] = self.state["testers"].setdefault(modality, [])
            if interaction.user.id in testers:
                testers.remove(interaction.user.id)
            else:
                testers.append(interaction.user.id)
        await self.save_state()
        if interaction.user.id in self.state["testers"][modality]:
            await interaction.response.send_message(f"Ahora estás ONLINE en {modality}.", ephemeral=True)
        else:
            await interaction.response.send_message(f"Ahora estás OFFLINE en {modality}.", ephemeral=True)

    # -------------------- Commands --------------------
    @app_commands.command(name="waitlist_setup", description="Configura canales/modalidades/roles para la waitlist")
    @app_commands.describe(
        modality="Modalidad a configurar (NethPot, Sword, CrystalPvP, MacePvP)",
        panel_channel="Canal donde va el panel de esa modalidad",
        verified_role="Nombre del rol Verified (de DiscordAuth)",
        tester_role="Nombre del rol de tester"
    )
    @app_commands.checks.has_permissions(administrator=True)
    async def waitlist_setup(self, interaction: discord.Interaction, modality: Optional[str], panel_channel: Optional[discord.TextChannel], verified_role: Optional[str], tester_role: Optional[str]):
        changed = []
        if modality:
            async with self._lock:
                if modality not in self.config.get("modalities", []):
                    self.config.setdefault("modalities", []).append(modality)
                if panel_channel:
                    self.config.setdefault("channels", {})[modality] = panel_channel.id
                    changed.append(f"Canal de {modality} -> {panel_channel.mention}")
        if verified_role:
            async with self._lock:
                self.config["verified_role"] = verified_role
            changed.append(f"Verified role -> {verified_role}")
        if tester_role:
            async with self._lock:
                self.config["tester_role"] = tester_role
            changed.append(f"Tester role -> {tester_role}")
        await self.save_config()
        if not changed:
            await interaction.response.send_message("Nada que actualizar.", ephemeral=True)
            return
        await interaction.response.send_message("Actualizado: " + ", ".join(changed), ephemeral=True)

    @app_commands.command(name="waitlist_request_panel", description="Publica el panel central de solicitud de test")
    @app_commands.describe(channel="Canal destino (si se omite usa el configurado)")
    @app_commands.checks.has_permissions(administrator=True)
    async def waitlist_request_panel(self, interaction: discord.Interaction, channel: Optional[discord.TextChannel] = None):
        if not interaction.guild:
            return
        ch = channel
        if not ch:
            cid = int(self.config.get("request_channel_id") or 0)
            ch = interaction.guild.get_channel(cid) if cid else None
        if not ch:
            await interaction.response.send_message("Configura primero el canal de request en /waitlist_setup o pásalo aquí.", ephemeral=True)
            return
        if not isinstance(ch, discord.TextChannel):
            await interaction.response.send_message("El canal debe ser de texto.", ephemeral=True)
            return
        view = RequestTestView(self)
        embed = self._request_embed()
        file_icon = getattr(embed, "_attached_icon", None)
        if file_icon:
            await ch.send(embed=embed, view=view, file=cast(discord.File, file_icon))
        else:
            await ch.send(embed=embed, view=view)
        async with self._lock:
            self.config["request_channel_id"] = ch.id
        await self.save_config()
        await interaction.response.send_message(f"Panel central publicado en {ch.mention}.", ephemeral=True)

    @app_commands.command(name="waitlist_require_verified", description="Activa/Desactiva verificación obligatoria")
    @app_commands.describe(enabled="true para exigir Verified, false para permitir sin plugin")
    @app_commands.checks.has_permissions(administrator=True)
    async def waitlist_require_verified(self, interaction: discord.Interaction, enabled: bool):
        async with self._lock:
            self.config["require_verified"] = bool(enabled)
        await self.save_config()
        await interaction.response.send_message(
            f"require_verified = {enabled}.", ephemeral=True
        )

    @app_commands.command(name="waitlist_show", description="Muestra la cola actual de una modalidad")
    @app_commands.describe(modality="Modalidad a consultar")
    async def waitlist_show(self, interaction: discord.Interaction, modality: str):
        if modality not in self.config.get("modalities", []):
            await interaction.response.send_message("Modalidad no válida.", ephemeral=True)
            return
        q = self.state["queues"].get(modality, [])
        guild = interaction.guild
        if not guild:
            return
        content = self._format_queue(guild, modality, q[:20]) or "—"
        await interaction.response.send_message(
            f"Cola {modality} (top 20):\n{content}", ephemeral=True
        )

    @app_commands.command(name="waitlist_panel", description="Publica el panel de una modalidad")
    @app_commands.describe(modality="Modalidad a publicar")
    @app_commands.checks.has_permissions(administrator=True)
    async def waitlist_panel(self, interaction: discord.Interaction, modality: str):
        if not interaction.guild:
            return
        if modality not in self.config.get("modalities", []):
            await interaction.response.send_message("Modalidad no válida.", ephemeral=True)
            return
        ch = self._modality_channel(interaction.guild, modality)
        if not ch:
            await interaction.response.send_message("Configura primero el canal con /waitlist_setup.", ephemeral=True)
            return
        embed = self._panel_embed(interaction.guild, modality)
        view = WaitlistView(self, modality)
        msg = await ch.send(embed=embed, view=view)
        self.config.setdefault("queue_message_ids", {})[modality] = msg.id
        await self.save_config()
        await interaction.response.send_message(f"Panel publicado en {ch.mention}.", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Waitlist(bot))
