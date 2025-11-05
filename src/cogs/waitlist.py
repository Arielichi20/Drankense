import asyncio
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple, cast

import discord
from discord.ext import commands, tasks
from discord import app_commands

from utils.icon_factory import embed_icon

# Emojis personalizados por modalidad (IDs provistos)
EMOJI_IDS: Dict[str, int] = {
    "NethPot": 1412541485961842788,
    "Sword": 1412565860358557786,
    "CrystalPvP": 1412541441414136019,
    "DiamondPot": 1412541549975310409,
}

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
CONFIG_FILE = DATA_DIR / "waitlist_config.json"
STATE_FILE = DATA_DIR / "waitlist_state.json"

DEFAULT_CONFIG = {
    # Modalidades habilitadas (quitamos MacePvP, añadimos DiamondPot)
    "modalities": ["NethPot", "Sword", "CrystalPvP", "DiamondPot"],
    # Canal del panel por modalidad
    "channels": {"NethPot": 1435088413333127288, "Sword": 1435088462750417066, "CrystalPvP": 1435088548880580670, "DiamondPot": 1435088648109555793},
    # Canal central del request (menú con selección de modalidad)
    "request_channel_id": 0,
    # Mientras no esté listo el plugin de verificación
    "require_verified": False,
    "verified_role": "Verified",  # rol que asigna DiscordAuth
    "tester_role": "｜Tester",     # rol de tester
    # modality -> id del mensaje del panel
    "queue_message_ids": {},
    # Asignación automática del matchmaker (True) o solo por botón manual (False)
    "auto_assign": True,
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
        # Inferir modalidad desde el canal del panel para soportar vistas persistentes
        modality = self.cog._modality_from_channel(cast(discord.abc.GuildChannel, interaction.channel))
        modality = modality or self.modality
        if not modality:
            await interaction.response.send_message("No pude inferir la modalidad para este canal.", ephemeral=True)
            return
        await self.cog.handle_join(interaction, modality)

    @discord.ui.button(label="Leave Queue", style=discord.ButtonStyle.secondary, custom_id="waitlist:leave")
    async def leave(self, interaction: discord.Interaction, button: discord.ui.Button):
        modality = self.cog._modality_from_channel(cast(discord.abc.GuildChannel, interaction.channel)) or self.modality
        if not modality:
            await interaction.response.send_message("No pude inferir la modalidad para este canal.", ephemeral=True)
            return
        await self.cog.handle_leave(interaction, modality)

    @discord.ui.button(label="Tester: Go Online/Offline", style=discord.ButtonStyle.primary, custom_id="waitlist:tester_toggle")
    async def tester_toggle(self, interaction: discord.Interaction, button: discord.ui.Button):
        modality = self.cog._modality_from_channel(cast(discord.abc.GuildChannel, interaction.channel)) or self.modality
        if not modality:
            await interaction.response.send_message("No pude inferir la modalidad para este canal.", ephemeral=True)
            return
        await self.cog.handle_tester_toggle(interaction, modality)

    @discord.ui.button(label="Tester: Tomar siguiente", style=discord.ButtonStyle.success, custom_id="waitlist:take_next")
    async def tester_take_next(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Solo testers pueden usarlo. Crea un ticket asignándose el siguiente de la cola.
        modality = self.cog._modality_from_channel(cast(discord.abc.GuildChannel, interaction.channel)) or self.modality
        if not modality:
            await interaction.response.send_message("No pude inferir la modalidad para este canal.", ephemeral=True)
            return
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return
        # Debe ser tester o administrador
        if not self.cog._is_tester(interaction.user):
            await interaction.response.send_message("Solo testers o administradores pueden tomar el siguiente.", ephemeral=True)
            return
        testers = self.cog.state.get("testers", {}).get(modality, [])
        # Si es administrador, permitir que tome aun sin estar ONLINE: lo añadimos como ONLINE.
        is_admin = interaction.user.guild_permissions.administrator
        if interaction.user.id not in testers:
            if is_admin:
                async with self.cog._lock:
                    self.cog.state.setdefault("testers", {}).setdefault(modality, []).append(interaction.user.id)
                await self.cog.save_state()
                try:
                    await self.cog.update_panel(interaction.guild, modality)
                except Exception:
                    pass
            else:
                await interaction.response.send_message("Ponte ONLINE en esta modalidad con el botón de tester.", ephemeral=True)
                return
        # No permitir 2 tickets activos para el mismo tester
        active = self.cog.state.get("active", {}).get(modality, [])
        if any(int(s.get("tester_id") or 0) == interaction.user.id for s in active):
            await interaction.response.send_message("Ya tienes una sesión activa en esta modalidad.", ephemeral=True)
            return
        # Intentar asignar explícitamente a este tester
        made = await self.cog.assign_one(interaction.guild, modality, tester_id=interaction.user.id)
        if made:
            await interaction.response.send_message("Ticket creado y asignado a ti.", ephemeral=True)
        else:
            await interaction.response.send_message("No se pudo crear ticket ahora (sin cola, sin permisos o fallo al crear hilo).", ephemeral=True)


class RequestSelect(discord.ui.Select):
    def __init__(self, cog: "Waitlist"):
        self.cog = cog
        options: List[discord.SelectOption] = []
        # Construimos opciones desde la config actual para sincronizar UI con modalidades reales
        for modality in cog.config.get("modalities", []):
            # Descripciones legibles
            desc_map = {
                "NethPot": "Testeate en la modalidad \"NetheritePots\".",
                "CrystalPvP": "Testeate en la modalidad \"CrystalPvP\".",
                "DiamondPot": "Testeate en la modalidad \"DiamondPot\".",
                "Sword": "Testeate en la modalidad \"Sword\".",
            }
            emoji = None
            eid = EMOJI_IDS.get(modality)
            if eid:
                # PartialEmoji para emojis del servidor (se requiere name en tipado)
                emoji = discord.PartialEmoji(name="mod", id=eid)
            label = modality.upper()
            options.append(discord.SelectOption(label=label, value=modality, description=desc_map.get(modality, None), emoji=emoji))

        super().__init__(
            placeholder="Selecciona una modalidad…",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="waitlist:req:select",
        )

    async def callback(self, interaction: discord.Interaction):
        modality = self.values[0]
        # Ya no abrimos formulario aquí; guiamos al usuario al panel de la modalidad
        guild = interaction.guild
        ch = self.cog._modality_channel(guild, modality) if guild else None
        if ch:
            await interaction.response.send_message(
                f"Abre {ch.mention} y pulsa ‘Join Queue’ para completar tus datos y unirte a {modality}.",
                ephemeral=True,
            )
        else:
            await interaction.response.send_message(
                "Canal de la modalidad no configurado. Un admin debe usar /waitlist_setup.",
                ephemeral=True,
            )


class RequestTestView(discord.ui.View):
    """Vista central con un menú select por modalidad."""
    def __init__(self, cog: "Waitlist"):
        super().__init__(timeout=None)
        self.add_item(RequestSelect(cog))


class CloseTicketView(discord.ui.View):
    def __init__(self, cog: "Waitlist", modality: str):
        super().__init__(timeout=None)
        self.cog = cog
        self.modality = modality

    @discord.ui.button(label="Cerrar ticket", style=discord.ButtonStyle.danger, custom_id="waitlist:close_ticket")
    async def close(self, interaction: discord.Interaction, button: discord.ui.Button):
        # Solo testers asignados o administradores pueden cerrar
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return
        guild = interaction.guild
        thread = interaction.channel
        if not isinstance(thread, (discord.Thread,)):
            await interaction.response.send_message("Este comando debe usarse dentro del hilo del ticket.", ephemeral=True)
            return
        thread_t = cast(discord.Thread, thread)
        # Buscar la sesión activa por thread_id
        found_mod: Optional[str] = None
        sess_idx: Optional[int] = None
        sess: Optional[Dict] = None
        for m, sessions in self.cog.state.get("active", {}).items():
            for i, s in enumerate(list(sessions)):
                if int(s.get("thread_id") or 0) == thread.id:
                    found_mod = m
                    sess_idx = i
                    sess = s
                    break
            if found_mod is not None:
                break
        if not sess or found_mod is None or sess_idx is None:
            await interaction.response.send_message("No encontré una sesión activa para este hilo.", ephemeral=True)
            return
        # Permisos: tester asignado o admin
        assigned_tester = int(sess.get("tester_id") or 0)
        if (interaction.user.id != assigned_tester) and (not interaction.user.guild_permissions.administrator):
            await interaction.response.send_message("Solo el tester asignado o un administrador puede cerrar el ticket.", ephemeral=True)
            return
        # Operación potencialmente lenta: defer para evitar "Error en esta interacción"
        if not interaction.response.is_done():
            try:
                await interaction.response.defer(ephemeral=True)
            except Exception:
                pass
        # Remover de activos y archivar hilo
        async with self.cog._lock:
            try:
                self.cog.state.setdefault("active", {}).setdefault(found_mod, [])
                if 0 <= sess_idx < len(self.cog.state["active"][found_mod]):
                    self.cog.state["active"][found_mod].pop(sess_idx)
            except Exception:
                pass
        await self.cog.save_state()
        try:
            await thread_t.send("Ticket cerrado por el tester. Archivaré el hilo…")
        except Exception:
            pass
        try:
            await thread_t.edit(archived=True, locked=True)
        except Exception:
            pass
        # Actualizar panel y lanzar una asignación inmediata si hay cola
        await self.cog.update_panel(guild, found_mod)
        try:
            await self.cog.assign_one(guild, found_mod)
        except Exception:
            pass
        try:
            await interaction.followup.send("Ticket cerrado y siguiente asignación disparada (si hay cola).", ephemeral=True)
        except Exception:
            pass


class Waitlist(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.config: Dict = self._load_json(CONFIG_FILE, DEFAULT_CONFIG)
        self.state: Dict = self._load_json(STATE_FILE, {"queues": {}, "testers": {}, "active": {}})
        self._lock = asyncio.Lock()
        # normalize structures
        self.state.setdefault("queues", {})
        self.state.setdefault("testers", {})
        # Compatibilidad: si existe "regions" en config vieja, migramos a modalities
        if "regions" in self.config and "modalities" not in self.config:
            self.config["modalities"] = self.config.pop("regions")
        # Migración: quitar MacePvP y añadir DiamondPot
        mods = self.config.get("modalities", [])
        if "MacePvP" in mods:
            mods = [m for m in mods if m != "MacePvP"]
        if "DiamondPot" not in mods:
            mods.append("DiamondPot")
        self.config["modalities"] = mods
        # Alinear canales con nuevas modalidades
        channels = self.config.get("channels", {})
        channels.pop("MacePvP", None)
        channels.setdefault("DiamondPot", 0)
        self.config["channels"] = channels
        for m in self.config.get("modalities", []):
            self.state["queues"].setdefault(m, [])
            self.state["testers"].setdefault(m, [])
            self.state.setdefault("active", {}).setdefault(m, [])
        # Guardar estado inicial de forma síncrona
        self._atomic_write(STATE_FILE, json.dumps(self.state, ensure_ascii=False, indent=2))
        # Registrar vistas persistentes para que los botones/select funcionen tras reinicios
        # Asegura default del flag auto_assign si falta en configs antiguas
        self.config.setdefault("auto_assign", True)
        try:
            # Un RequestTestView global (custom_id único)
            self.bot.add_view(RequestTestView(self))
            # Un WaitlistView genérico con custom_ids persistentes (la modalidad se infiere por canal)
            self.bot.add_view(WaitlistView(self, modality=""))
        except Exception:
            pass
        self.refresh_boards.start()
        # iniciar asignador de tickets
        self.matchmaker.start()

    def cog_unload(self):
        if self.refresh_boards.is_running():
            self.refresh_boards.cancel()
        if hasattr(self, "matchmaker") and self.matchmaker.is_running():
            self.matchmaker.cancel()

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

    def _modality_from_channel(self, channel: Optional[discord.abc.GuildChannel]) -> Optional[str]:
        """Dado un canal de texto, devuelve la modalidad configurada para ese canal."""
        try:
            if not isinstance(channel, discord.TextChannel):
                return None
            cid = channel.id
            for mod, ch_id in self.config.get("channels", {}).items():
                if int(ch_id or 0) == cid:
                    return mod
        except Exception:
            return None
        return None

    # -------------------- Panels & Embeds --------------------
    def _request_embed(self) -> Tuple[discord.Embed, Optional[discord.File]]:
        """Embed del menú principal para seleccionar modalidad; devuelve también el archivo del icono."""
        file_icon_t: Optional[discord.File] = None
        try:
            file_icon, url_icon = embed_icon("game")
            file_icon_t = cast(discord.File, file_icon)
        except Exception:
            url_icon = None
        embed = discord.Embed(title="Solicitudes de Test", color=discord.Color.blurple())
        if url_icon:
            embed.set_author(name="Drakense Premium", icon_url=url_icon)
        embed.add_field(
            name="🎯 Reglas para solicitar test",
            value=(
                "• Sé respetuoso: nada de toxicidad, insultos o spam.\n"
                "• Sigue las indicaciones del tester y el formato del test.\n"
                "• Prohibidos cheats, macros y mods no permitidos.\n"
                "• No pidas ni negocies el tier; se decide por rendimiento.\n"
                "• Si puedes, graba tu POV o toma capturas (útil para apelaciones).\n"
                "• Puedes apelar con evidencia; otro tester puede revisar tu caso.\n"
                "• Responde cuando te llamen; si no, puedes perder el turno.\n"
                "• Nada de favoritismos: la cola se respeta por orden."
            ),
            inline=False,
        )
        embed.set_footer(text="No compartas contraseñas ni información sensible.")
        return embed, file_icon_t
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
        embed.add_field(name="Queue (Top 20) • Nick • Región • Servidor", value=self._format_queue(guild, modality, q[:20]) or "—", inline=False)
        embed.add_field(name="Active Testers", value=self._format_testers(guild, modality) or "—", inline=False)
        embed.set_footer(text="Updates every 10s • Click to Join/Leave")
        return embed

    def _format_queue(self, guild: discord.Guild, modality: str, q: List[Dict]) -> str:
        lines = []
        for idx, entry in enumerate(q, start=1):
            uid = int(entry.get("user_id") or 0)
            user = guild.get_member(uid)
            tag = user.mention if user else f"<@{entry.get('user_id')}>"
            # Fallback de nick si falta: usa display_name del miembro
            nick = entry.get("nick") or (user.display_name if user else "?")
            region = entry.get("region") or "?"
            pref = entry.get("preferred_server") or "—"
            lines.append(f"{idx}. {tag} • `{nick}` • `{region}` • (`{pref}`)")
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
        return channel, cast(discord.Message, msg)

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

    # -------------------- Matchmaking & Tickets --------------------
    async def assign_one(self, guild: discord.Guild, modality: str, tester_id: Optional[int] = None) -> bool:
        """Intenta asignar 1 usuario al primer tester disponible (capacidad 1 por tester).

        Devuelve True si se creó una sesión; False si no hay slots o no hay cola.
        """
        testers: List[int] = self.state.get("testers", {}).get(modality, [])
        q: List[Dict] = self.state.get("queues", {}).get(modality, [])
        active: List[Dict] = self.state.get("active", {}).get(modality, [])
        if not testers or not q:
            return False
        # Capacidad: 1 por tester
        counts: Dict[int, int] = {tid: 0 for tid in testers}
        for sess in active:
            tid = int(sess.get("tester_id", 0))
            if tid in counts:
                counts[tid] += 1
        # Si se especifica tester_id, usarlo si está libre; si no, falla
        if tester_id is not None:
            if tester_id not in testers or counts.get(tester_id, 0) >= 1:
                return False
            free_testers = [tester_id]
        else:
            free_testers = [tid for tid in testers if counts.get(tid, 0) < 1]
            if not free_testers:
                return False
        # Tomar el primero de la cola
        entry = q[0]
        front_user_id = int(entry.get("user_id") or 0)
        if any(sess.get("user_id") == front_user_id for sess in active):
            # Ya tiene sesión, sáltalo para evitar duplicados
            async with self._lock:
                if self.state.get("queues", {}).get(modality) and \
                   int(self.state["queues"][modality][0].get("user_id") or 0) == front_user_id:
                    self.state["queues"][modality].pop(0)
            await self.save_state()
            await self.update_panel(guild, modality)
            return False

        chosen_tester_id = free_testers[0]
        # Usa nick del formulario; si falta, cae al display_name del usuario
        member = guild.get_member(front_user_id)
        nick = str(entry.get("nick") or (member.display_name if member else "?"))
        region = str(entry.get("region") or "?")
        pref_server = str(entry.get("preferred_server") or "—")
        channel = self._modality_channel(guild, modality)
        if not channel:
            return False
        tester_mem = guild.get_member(chosen_tester_id)

        thread: Optional[discord.Thread] = None
        # Intento privado
        try:
            thread = await channel.create_thread(
                name=f"Test {modality} • {nick}",
                type=discord.ChannelType.private_thread,
                auto_archive_duration=60,
            )
        except Exception:
            thread = None
        # Fallback público desde mensaje
        if thread is None:
            try:
                starter = await channel.send(
                    content=(
                        f"Creando ticket para {member.mention if member else front_user_id} "
                        f"con {tester_mem.mention if tester_mem else chosen_tester_id}…"
                    )
                )
                thread = await starter.create_thread(
                    name=f"Test {modality} • {nick}",
                    auto_archive_duration=60,
                )
                try:
                    await starter.edit(content=f"Ticket creado: {thread.mention}")
                except Exception:
                    pass
            except Exception:
                thread = None
        if not thread:
            try:
                await channel.send(
                    f"No se pudo crear ticket para {member.mention if member else front_user_id}. "
                    f"Revisa permisos del bot: Create Private Threads, Create Public Threads, Manage Threads, Add Members."
                )
            except Exception:
                pass
            return False

        try:
            if member:
                await thread.add_user(member)
            if tester_mem:
                await thread.add_user(tester_mem)
        except Exception:
            pass

        try:
            await thread.send(
                content=(
                    f"Bienvenidos {member.mention if member else front_user_id} y "
                    f"{tester_mem.mention if tester_mem else chosen_tester_id}!\n"
                    f"Modalidad: **{modality}**\nNick: `{nick}` • Región: `{region}` • Servidor: `{pref_server}`\n\n"
                    "El tester guiará el proceso. ¡Suerte!"
                )
            )
            # Agregar botón de cierre
            await thread.send(
                content="Cuando el test termine, cierra el ticket:",
                view=CloseTicketView(self, modality)
            )
        except Exception:
            pass

        # Actualizar estado
        async with self._lock:
            if self.state.get("queues", {}).get(modality) and \
               int(self.state["queues"][modality][0].get("user_id") or 0) == front_user_id:
                self.state["queues"][modality].pop(0)
            self.state.setdefault("active", {}).setdefault(modality, []).append({
                "user_id": front_user_id,
                "tester_id": chosen_tester_id,
                "thread_id": thread.id,
                "nick": nick,
                "region": region,
                "preferred_server": pref_server,
            })
        await self.save_state()
        await self.update_panel(guild, modality)
        return True
    @tasks.loop(seconds=5)
    async def matchmaker(self):
        """Asigna testers a usuarios en primera posición y crea un hilo (ticket) por test.

        Estrategia: elegir el tester con menos sesiones activas y crear un private thread
        en el canal de la modalidad. Si falla, intenta public thread; si no, avisa en el canal.
        """
        try:
            # Respetar el flag de auto asignación
            if not self.config.get("auto_assign", True):
                return
            for guild in self.bot.guilds:
                for modality in self.config.get("modalities", []):
                    # Asigna tantos como testers libres haya (capacidad 1 por tester)
                    while True:
                        made = await self.assign_one(guild, modality)
                        if not made:
                            break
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
            # Refrescar panel y avisar en el canal de la modalidad
            for g in self.bot.guilds:
                await self.update_panel(g, modality)
            try:
                for g in self.bot.guilds:
                    ch = self._modality_channel(g, modality)
                    if ch:
                        await ch.send(
                            f"Nueva solicitud para {modality}: {interaction.user.mention} "
                            f"(`{RequestModal.nick}` • {RequestModal.region} • {RequestModal.server})"
                        )
                        break
            except Exception:
                pass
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
        # Recoger Nick/Región/Servidor al pulsar Join
        class JoinModal(discord.ui.Modal, title=f"Join {modality}"):
            nick = discord.ui.TextInput(label="Nick MC", required=True, max_length=32)
            region = discord.ui.TextInput(label="Región", required=True, placeholder="NA/EU/AS/SA", max_length=10)
            server = discord.ui.TextInput(label="Servidor", required=True, placeholder="Kohi, MMC, etc.", max_length=32)
            async def on_submit(self, modal_interaction: discord.Interaction):
                await self_on_submit(modal_interaction)
        async def self_on_submit(modal_interaction: discord.Interaction):
            async with self._lock:
                q = self.state["queues"].setdefault(modality, [])
                # remove if already in queue
                q[:] = [e for e in q if e.get("user_id") != interaction.user.id]
                q.append({
                    "user_id": interaction.user.id,
                    "preferred_server": str(JoinModal.server),
                    "nick": str(JoinModal.nick),
                    "region": str(JoinModal.region),
                })
            await self.save_state()
            # Refrescar panel y avisar en el canal de la modalidad
            for g in self.bot.guilds:
                await self.update_panel(g, modality)
            try:
                for g in self.bot.guilds:
                    ch = self._modality_channel(g, modality)
                    if ch:
                        await ch.send(
                            f"Nueva solicitud para {modality}: {interaction.user.mention} "
                            f"(`{JoinModal.nick}` • {JoinModal.region} • {JoinModal.server})"
                        )
                        break
            except Exception:
                pass
            await modal_interaction.response.send_message(
                f"Te uniste a la waitlist de {modality}. Posición: {len(q)}",
                ephemeral=True,
            )
        await interaction.response.send_modal(JoinModal())

    async def handle_leave(self, interaction: discord.Interaction, modality: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return
        async with self._lock:
            q = self.state["queues"].setdefault(modality, [])
            prev = len(q)
            q[:] = [e for e in q if e.get("user_id") != interaction.user.id]
        await self.save_state()
        for g in self.bot.guilds:
            await self.update_panel(g, modality)
        if len(q) < prev:
            await interaction.response.send_message("Saliste de la waitlist.", ephemeral=True)
        else:
            await interaction.response.send_message("No estabas en la waitlist.", ephemeral=True)

    async def handle_tester_toggle(self, interaction: discord.Interaction, modality: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return
        if not self._is_tester(interaction.user):
            await interaction.response.send_message("Solo testers o administradores pueden usar esto.", ephemeral=True)
            return
        async with self._lock:
            testers: List[int] = self.state["testers"].setdefault(modality, [])
            if interaction.user.id in testers:
                testers.remove(interaction.user.id)
                now_online = False
            else:
                testers.append(interaction.user.id)
                now_online = True
        await self.save_state()
        for g in self.bot.guilds:
            await self.update_panel(g, modality)
        if now_online:
            await interaction.response.send_message(f"Ahora estás ONLINE en {modality}. Iniciando asignaciones si hay cola…", ephemeral=True)
            # Disparar asignaciones de inmediato en background para empezar la cola
            async def _kickoff():
                try:
                    for g in self.bot.guilds:
                        while True:
                            made = await self.assign_one(g, modality)
                            if not made:
                                break
                except Exception:
                    pass
            asyncio.create_task(_kickoff())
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
        try:
            if not interaction.guild:
                await interaction.response.send_message("Este comando debe usarse en un servidor.", ephemeral=True)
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

            # Asegura la respuesta del slash aunque el envío tarde
            if not interaction.response.is_done():
                await interaction.response.defer(ephemeral=True)

            view = RequestTestView(self)
            embed, file_icon = self._request_embed()
            if file_icon:
                await ch.send(embed=embed, view=view, file=cast(discord.File, file_icon))
            else:
                await ch.send(embed=embed, view=view)
            async with self._lock:
                self.config["request_channel_id"] = ch.id
            await self.save_config()

            await interaction.followup.send(f"Panel central publicado en {ch.mention}.", ephemeral=True)
        except Exception as e:
            # Intenta informar cualquier fallo para evitar "app no respondió"
            try:
                if not interaction.response.is_done():
                    await interaction.response.send_message(f"Error: {e}", ephemeral=True)
                else:
                    await interaction.followup.send(f"Error: {e}", ephemeral=True)
            except Exception:
                pass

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

    @app_commands.command(name="waitlist_auto_assign", description="Activa/Desactiva el asignador automático (matchmaker)")
    @app_commands.describe(enabled="true para automático, false para solo botón manual")
    @app_commands.checks.has_permissions(administrator=True)
    async def waitlist_auto_assign(self, interaction: discord.Interaction, enabled: bool):
        async with self._lock:
            self.config["auto_assign"] = bool(enabled)
        await self.save_config()
        await interaction.response.send_message(
            f"auto_assign = {enabled}.", ephemeral=True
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

    # ---------- Diagnostics ----------
    @app_commands.command(name="waitlist_diag", description="Diagnóstico de permisos y estado para una modalidad")
    @app_commands.describe(modality="Modalidad a diagnosticar")
    @app_commands.checks.has_permissions(administrator=True)
    async def waitlist_diag(self, interaction: discord.Interaction, modality: str):
        guild = interaction.guild
        if not guild:
            return
        if modality not in self.config.get("modalities", []):
            await interaction.response.send_message("Modalidad no válida.", ephemeral=True)
            return
        ch = self._modality_channel(guild, modality)
        me = guild.me or guild.get_member(self.bot.user.id)  # type: ignore
        if not ch or not isinstance(ch, discord.TextChannel):
            await interaction.response.send_message(
                "Canal no configurado o no es TextChannel. Usa /waitlist_setup para asignarlo.", ephemeral=True
            )
            return
        perms = ch.permissions_for(me)
        testers = self.state.get("testers", {}).get(modality, [])
        q = self.state.get("queues", {}).get(modality, [])
        active = self.state.get("active", {}).get(modality, [])
        can_trigger = bool(testers and q)
        first = q[0] if q else None
        parts = [
            f"Canal: {ch.mention} (id={ch.id}, type={type(ch).__name__})",
            f"Testers online: {len(testers)} -> {', '.join(f'<@{t}>' for t in testers) or '—'}",
            f"Queue size: {len(q)}" + (f" | First: <@{first.get('user_id')}> nick=`{first.get('nick','?')}`" if first else ""),
            f"Active sessions: {len(active)}",
            "Permisos del bot en el canal:",
            f"- view_channel={perms.view_channel}",
            f"- send_messages={perms.send_messages}",
            f"- manage_threads={perms.manage_threads}",
            f"- create_public_threads={perms.create_public_threads}",
            f"- create_private_threads={perms.create_private_threads}",
            f"- send_messages_in_threads={perms.send_messages_in_threads}",
            f"- read_message_history={perms.read_message_history}",
            f"- add_reactions={perms.add_reactions}",
            f"Matchmaker podría disparar ahora: {can_trigger}",
        ]
        await interaction.response.send_message("\n".join(parts), ephemeral=True)

    @app_commands.command(name="waitlist_force_assign", description="Intenta crear 1 ticket ahora para la modalidad (debug)")
    @app_commands.describe(modality="Modalidad a forzar")
    @app_commands.checks.has_permissions(administrator=True)
    async def waitlist_force_assign(self, interaction: discord.Interaction, modality: str):
        guild = interaction.guild
        if not guild:
            return
        if modality not in self.config.get("modalities", []):
            await interaction.response.send_message("Modalidad no válida.", ephemeral=True)
            return
        try:
            testers: List[int] = self.state.get("testers", {}).get(modality, [])
            q: List[Dict] = self.state.get("queues", {}).get(modality, [])
            active: List[Dict] = self.state.get("active", {}).get(modality, [])
            if not testers:
                await interaction.response.send_message("No hay testers online.", ephemeral=True)
                return
            if not q:
                await interaction.response.send_message("No hay usuarios en la cola.", ephemeral=True)
                return
            front_user_id = int(q[0].get("user_id") or 0)
            if any(sess.get("user_id") == front_user_id for sess in active):
                await interaction.response.send_message("El primero ya tiene sesión activa.", ephemeral=True)
                return
            # Simula una pasada del matchmaker para esta modalidad
            counts: Dict[int, int] = {tid: 0 for tid in testers}
            for sess in active:
                tid = int(sess.get("tester_id", 0))
                if tid in counts:
                    counts[tid] += 1
            chosen_tester_id = min(testers, key=lambda t: counts.get(t, 0))
            entry = q[0]
            member = guild.get_member(front_user_id)
            nick = str(entry.get("nick") or (member.display_name if member else "?"))
            region = str(entry.get("region") or "?")
            pref_server = str(entry.get("preferred_server") or "—")
            ch = self._modality_channel(guild, modality)
            if not ch:
                await interaction.response.send_message("Canal no configurado.", ephemeral=True)
                return
            member = guild.get_member(front_user_id)
            tester_mem = guild.get_member(chosen_tester_id)
            # Intento privado
            thread = None
            try:
                thread = await ch.create_thread(
                    name=f"Test {modality} • {nick}",
                    type=discord.ChannelType.private_thread,
                    auto_archive_duration=60,
                )
            except Exception as e_priv:
                thread = None
                priv_err = repr(e_priv)
            else:
                priv_err = "ok"
            if thread is None:
                # Público desde mensaje
                try:
                    starter = await ch.send(
                        content=(
                            f"Creando ticket para {member.mention if member else front_user_id} "
                            f"con {tester_mem.mention if tester_mem else chosen_tester_id}…"
                        )
                    )
                    thread = await starter.create_thread(
                        name=f"Test {modality} • {nick}",
                        auto_archive_duration=60,
                    )
                    try:
                        await starter.edit(content=f"Ticket creado: {thread.mention}")
                    except Exception:
                        pass
                    pub_err = "ok"
                except Exception as e_pub:
                    thread = None
                    pub_err = repr(e_pub)
            if not thread:
                await interaction.response.send_message(
                    "No se pudo crear el ticket. Privado=" + priv_err + " | Público=" + pub_err,
                    ephemeral=True,
                )
                return
            try:
                if member:
                    await thread.add_user(member)
                if tester_mem:
                    await thread.add_user(tester_mem)
            except Exception as e_add:
                # continuar aunque falle añadir
                pass
            async with self._lock:
                if self.state.get("queues", {}).get(modality) and int(self.state["queues"][modality][0].get("user_id") or 0) == front_user_id:
                    self.state["queues"][modality].pop(0)
                self.state.setdefault("active", {}).setdefault(modality, []).append({
                    "user_id": front_user_id,
                    "tester_id": chosen_tester_id,
                    "thread_id": thread.id,
                    "nick": nick,
                    "region": region,
                    "preferred_server": pref_server,
                })
            await self.save_state()
            await self.update_panel(guild, modality)
            await interaction.response.send_message(f"Ticket creado manualmente: {thread.mention}", ephemeral=True)
        except Exception as e:
            await interaction.response.send_message(f"Error: {e}", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(Waitlist(bot))
