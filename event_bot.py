import discord
from discord.ext import commands
from discord import app_commands
import json, os

BOT_TOKEN   = "BOT_TOKEN"
EVENTS_FILE = "events.json"

EMOJI_YES   = "✅"
EMOJI_NO    = "❌"
EMOJI_MAYBE = "❔"
ALL_EMOJIS  = (EMOJI_YES, EMOJI_NO, EMOJI_MAYBE)


def load_events():
    if os.path.exists(EVENTS_FILE):
        with open(EVENTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_events(data):
    with open(EVENTS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

events_data = load_events()

intents = discord.Intents.default()
intents.members         = True
intents.message_content = True
intents.reactions       = True
intents.voice_states    = True
bot = commands.Bot(command_prefix="!", intents=intents)


def col_pad(items: list) -> str:
    max_len = max((len(n) for n in items), default=8)
    return "⠀" * max(20, max_len + 10)

def fmt_col(items: list) -> str:
    body = "\n".join(items) if items else "—"
    return f"{body}\n{col_pad(items)}"

def build_embed(event: dict) -> discord.Embed:
    embed = discord.Embed(title=event.get("title", "Event"), color=0xFFD700)
    lines = []
    if event.get("event_type"):  lines.append(event["event_type"])
    if event.get("assembly"):    lines.append(f"Сбор {event['assembly']}")
    if event.get("start"):       lines.append(f"Старт {event['start']}")
    if event.get("date"):        lines.append(f"Дата: {event['date']}")
    if event.get("size"):        lines.append(f"Формат: {event['size']}")
    if event.get("layer"):       lines.append(f"Леер: {event['layer']}")
    if event.get("server"):      lines.append(f"Сервер: {event['server']}")
    if event.get("description"): lines.append(f"\n{event['description']}")
    embed.description = "\n".join(lines)
    a = event.get("accepted", [])
    d = event.get("declined", [])
    t = event.get("tentative", [])
    total = event.get("total", 0)
    name_a = f"{EMOJI_YES} Приняло ({len(a)}/{total})" if total > 0 else f"{EMOJI_YES} Приняло ({len(a)})"
    name_d = f"{EMOJI_NO} Отказало ({len(d)})"
    name_t = f"{EMOJI_MAYBE} Не уверен ({len(t)})"
    embed.add_field(name=name_a, value=fmt_col(a), inline=True)
    embed.add_field(name=name_d, value=fmt_col(d), inline=True)
    embed.add_field(name=name_t, value=fmt_col(t), inline=True)
    embed.set_footer(text=f"Создано: {event.get('created_by', '?')}")
    return embed


class EditEventModal(discord.ui.Modal, title="Редактировать событие"):
    def __init__(self, message_id: str):
        super().__init__()
        self.message_id = message_id
        ev = events_data.get(message_id, {})
        self.f_title   = discord.ui.TextInput(label="Название",     default=ev.get("title",""),       required=True)
        self.f_desc    = discord.ui.TextInput(label="Описание",    default=ev.get("description",""), required=False, style=discord.TextStyle.paragraph)
        self.f_assembl = discord.ui.TextInput(label="Время сбора",  default=ev.get("assembly",""),    required=False)
        self.f_start   = discord.ui.TextInput(label="Время старта", default=ev.get("start",""),       required=False)
        self.f_server  = discord.ui.TextInput(label="Сервер",       default=ev.get("server",""),      required=False)
        for f in (self.f_title, self.f_desc, self.f_assembl, self.f_start, self.f_server):
            self.add_item(f)

    async def on_submit(self, interaction: discord.Interaction):
        ev = events_data.get(self.message_id)
        if not ev:
            await interaction.response.send_message("Событие не найдено.", ephemeral=True)
            return
        ev["title"]       = self.f_title.value
        ev["description"] = self.f_desc.value
        ev["assembly"]    = self.f_assembl.value
        ev["start"]       = self.f_start.value
        ev["server"]      = self.f_server.value
        save_events(events_data)
        ch = bot.get_channel(ev["channel_id"])
        if ch:
            msg = await ch.fetch_message(int(self.message_id))
            await msg.edit(embed=build_embed(ev))
        await interaction.response.send_message("✅ Событие обновлено!", ephemeral=True)


def get_last_event(channel_id: int):
    msg_id = events_data.get(f"last_{channel_id}")
    if msg_id and msg_id in events_data:
        return msg_id, events_data[msg_id]
    return None, None


@bot.event
async def on_ready():
    print(f"✅ Бот запущен как {bot.user}")
    try:
        synced = await bot.tree.sync()
        print(f"✅ Синхронизовано команд: {len(synced)}")
    except Exception as e:
        print(f"❌ Ошибка: {e}")


@bot.tree.command(name="create_event", description="Создать новое событие")
@app_commands.describe(
    title="Название", event_type="Скрим/Турнир",
    date="Дата", assembly="Время сбора МСК/UTC",
    start="Время старта МСК/UTC", size="Размер", layer="Narva_AAS_v1",
    server="Номер сервера", total="Всего участников (для счётчика X/Y)",
    description="Дополнительное описание"
)
async def create_event(
    interaction: discord.Interaction,
    title: str, event_type: str = "",
    date: str = "", assembly: str = "", start: str = "",
    size: str = "", layer: str = "", server: str = "",
    total: int = 0, description: str = ""
):
    event = dict(
        title=title, event_type=event_type, date=date,
        assembly=assembly, start=start, size=size,
        layer=layer, server=server, description=description,
        total=total, accepted=[], declined=[], tentative=[],
        user_ids={}, user_emoji={},
        created_by=str(interaction.user),
        channel_id=interaction.channel_id, guild_id=interaction.guild_id,
    )
    await interaction.response.send_message("✅ Создаю…", ephemeral=True, delete_after=2)
    msg = await interaction.channel.send(embed=build_embed(event))
    for emoji in ALL_EMOJIS:
        await msg.add_reaction(emoji)
    events_data[str(msg.id)] = event
    events_data[f"last_{interaction.channel_id}"] = str(msg.id)
    save_events(events_data)


@bot.event
async def on_raw_reaction_add(payload: discord.RawReactionActionEvent):
    if payload.user_id == bot.user.id:
        return
    msg_id = str(payload.message_id)
    event  = events_data.get(msg_id)
    if not event:
        return
    emoji = str(payload.emoji)
    if emoji not in ALL_EMOJIS:
        return
    guild  = bot.get_guild(payload.guild_id)
    member = guild and guild.get_member(payload.user_id)
    if not member:
        return
    uid      = str(payload.user_id)
    new_name = member.display_name
    old_name = event.setdefault("user_ids", {}).get(uid)
    for lst in ("accepted", "declined", "tentative"):
        for candidate in {new_name, old_name} - {None}:
            if candidate in event[lst]:
                event[lst].remove(candidate)
    {"✅": event["accepted"], "❌": event["declined"], "❔": event["tentative"]}[emoji].append(new_name)
    event["user_ids"][uid]   = new_name
    event["user_emoji"][uid] = emoji
    save_events(events_data)
    channel = bot.get_channel(payload.channel_id)
    if channel:
        try:
            msg = await channel.fetch_message(payload.message_id)
            for r in msg.reactions:
                if str(r.emoji) != emoji and str(r.emoji) in ALL_EMOJIS:
                    try: await msg.remove_reaction(r.emoji, member)
                    except: pass
            await msg.edit(embed=build_embed(event))
        except Exception as e:
            print(f"reaction_add error: {e}")


@bot.event
async def on_raw_reaction_remove(payload: discord.RawReactionActionEvent):
    if payload.user_id == bot.user.id:
        return
    msg_id = str(payload.message_id)
    event  = events_data.get(msg_id)
    if not event:
        return
    emoji = str(payload.emoji)
    if emoji not in ALL_EMOJIS:
        return
    uid     = str(payload.user_id)
    current = event.get("user_emoji", {}).get(uid)
    if current is not None and current != emoji:
        return
    guild  = bot.get_guild(payload.guild_id)
    member = guild and guild.get_member(payload.user_id)
    if not member:
        return
    name     = member.display_name
    old_name = event.get("user_ids", {}).get(uid)
    for lst_key in ("accepted", "declined", "tentative"):
        for candidate in {name, old_name} - {None}:
            if candidate in event[lst_key]:
                event[lst_key].remove(candidate)
    event.get("user_ids",   {}).pop(uid, None)
    event.get("user_emoji", {}).pop(uid, None)
    save_events(events_data)
    channel = bot.get_channel(payload.channel_id)
    if channel:
        try:
            msg = await channel.fetch_message(payload.message_id)
            await msg.edit(embed=build_embed(event))
        except Exception as e:
            print(f"reaction_remove error: {e}")


@bot.tree.command(name="edit_event", description="[ADMIN] Редактировать последнее событие")
@app_commands.default_permissions(administrator=True)
async def edit_event(interaction: discord.Interaction):
    msg_id, _ = get_last_event(interaction.channel_id)
    if not msg_id:
        await interaction.response.send_message("❌ Событий не найдено.", ephemeral=True)
        return
    await interaction.response.send_modal(EditEventModal(msg_id))


@bot.tree.command(name="delete_event", description="[ADMIN] Удалить последнее событие")
@app_commands.default_permissions(administrator=True)
async def delete_event(interaction: discord.Interaction):
    msg_id, event = get_last_event(interaction.channel_id)
    if not msg_id:
        await interaction.response.send_message("❌ Событий не найдено.", ephemeral=True)
        return
    ch = bot.get_channel(event["channel_id"])
    if ch:
        try:
            msg = await ch.fetch_message(int(msg_id))
            await msg.delete()
        except: pass
    del events_data[msg_id]
    del events_data[f"last_{interaction.channel_id}"]
    save_events(events_data)
    await interaction.response.send_message("🗑️ Событие удалено.", ephemeral=True)


@bot.tree.command(name="check_missing", description="[ADMIN] Кто не ответил на последнее событие")
@app_commands.describe(role="Роль для проверки")
@app_commands.default_permissions(administrator=True)
async def check_missing(interaction: discord.Interaction, role: discord.Role):
    msg_id, event = get_last_event(interaction.channel_id)
    if not msg_id:
        await interaction.response.send_message("❌ Событий не найдено.", ephemeral=True)
        return
    reacted = set(event["accepted"] + event["declined"] + event["tentative"])
    missing = [
        m for m in interaction.guild.members
        if role in m.roles and not m.bot and m.display_name not in reacted
    ]
    if not missing:
        await interaction.response.send_message(
            f"✅ Все с ролью **{role.name}** ответили!", ephemeral=True)
        return
    embed = discord.Embed(
        title       = f"Не ответили: {event['title']}",
        description = "\n".join(m.mention for m in missing),
        color       = discord.Color.red()
    )
    embed.set_footer(text=f"Роль: {role.name}  |  Не ответили: {len(missing)}")
    await interaction.response.send_message(embed=embed, ephemeral=True)


@bot.tree.command(name="check_voice", description="[ADMIN] Кто из принявших сейчас в голосовом канале")
@app_commands.describe(voice_name="Название голосового канала для проверки")
@app_commands.default_permissions(administrator=True)
async def check_voice(interaction: discord.Interaction, voice_name: str):
    msg_id, event = get_last_event(interaction.channel_id)
    if not msg_id:
        await interaction.response.send_message("❌ Событий не найдено.", ephemeral=True)
        return

    accepted = event.get("accepted", [])
    if not accepted:
        await interaction.response.send_message("Список принявших пуст.", ephemeral=True)
        return

    # Найти канал по названию (без учёта регистра)
    vc = discord.utils.find(
        lambda c: isinstance(c, discord.VoiceChannel) and c.name.lower() == voice_name.lower(),
        interaction.guild.channels
    )
    if vc is None:
        await interaction.response.send_message(
            f"❌ Голосовой канал **{voice_name}** не найден.\n"
            f"Доступные каналы: {', '.join(c.name for c in interaction.guild.voice_channels)}",
            ephemeral=True
        )
        return

    # Кто сейчас в этом канале
    in_vc_names = {m.display_name for m in vc.members}

    present = [name for name in accepted if name in in_vc_names]
    missing = [name for name in accepted if name not in in_vc_names]

    embed = discord.Embed(
        title=f"🔊 {vc.name} — {event['title']}",
        color=0xFFD700
    )
    embed.add_field(
        name=f"✅ В канале ({len(present)})",
        value="\n".join(present) or "—",
        inline=True
    )
    embed.add_field(
        name=f"❌ Не в канале ({len(missing)})",
        value="\n".join(missing) or "—",
        inline=True
    )
    embed.set_footer(text=f"Всего принявших: {len(accepted)}")
    await interaction.response.send_message(embed=embed, ephemeral=True)


bot.run(BOT_TOKEN)
