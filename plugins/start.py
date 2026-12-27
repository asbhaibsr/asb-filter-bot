# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# /start, /help, /asb (ASB Rewards, Games, Links) aur bot ke andar likhe message par hamare link.

from pyrogram import Client, enums, filters

import config
from core import jobs, promo, rich, ui, wait
from core.state import S, db, is_owner
from core.util import esc


def start_kb(owner=False):
    return ui.kb(ui.add_btn(), [ui.b("📖 Commands", "help"), ui.b("🚀 Kaise lagayein", "h|setup")], *promo.buttons(),
                 [ui.b("🛠 Admin dashboard", "adm")] if owner else [])


async def show(q, text, markup):
    try:
        await q.answer()
    except Exception:
        pass
    await rich.edit(q.message, text, markup)


@Client.on_message(filters.command("start") & filters.private)
async def start_cmd(client, message):
    user = message.from_user
    if not user:
        return
    wait.drop(user.id)
    new = await db.touch(user.id, user.first_name, user.username)
    if new:
        try:
            await client.send_message(config.LOG_CHANNEL, f"🆕 <b>Naya user</b>\n{esc(user.first_name)} {'@' + user.username if user.username else ''}\n<code>{user.id}</code>")
        except Exception:
            pass
    arg = message.command[1] if len(message.command) > 1 else ""
    if arg == "asb":
        return await message.reply(ui.asb_text(), reply_markup=ui.asb_kb())
    if arg == "help":
        return await message.reply(ui.HELP, reply_markup=ui.help_kb(), disable_web_page_preview=True)
    await rich.send(client, user.id, ui.home_text(user.first_name), start_kb(is_owner(user.id)))
    if is_owner(user.id):
        await jobs.set_commands(client)                    # maalik ke commands tabhi lagte hain jab wo bot khol chuka ho


@Client.on_message(filters.command(["help", "asb"]) & filters.private)
async def pm_cmds(client, message):
    if message.command[0].lower() == "asb":
        return await message.reply(ui.asb_text(), reply_markup=ui.asb_kb(back=False))
    await message.reply(ui.HELP, reply_markup=ui.help_kb(), disable_web_page_preview=True)


@Client.on_message(filters.command(["help", "asb"]) & filters.group)
async def group_help(client, message):
    if message.command[0].lower() == "asb":
        return await message.reply(ui.asb_text(), reply_markup=ui.asb_kb(back=False))
    k = await message.reply(ui.HELP, reply_markup=ui.help_kb(home=False), disable_web_page_preview=True)
    from core.util import later_delete
    await later_delete(message.chat.id, [k.id, message.id], 10)              # group saaf rahe


@Client.on_callback_query(filters.regex(r"^(home|help|asb|x)$"))
async def menu_btn(client, q):
    user, what = q.from_user, q.data
    if what == "x":
        return await q.answer()
    if what == "home":
        wait.drop(user.id)
        return await show(q, ui.home_text(user.first_name), start_kb(is_owner(user.id)))
    if what == "help":
        return await show(q, ui.HELP, ui.help_kb())
    if what == "asb":
        return await show(q, ui.asb_text(), ui.asb_kb())


@Client.on_callback_query(filters.regex(r"^h\|"))
async def help_btn(client, q):
    key = q.data.split("|", 1)[1]
    private = q.message.chat.type == enums.ChatType.PRIVATE if getattr(q.message.chat, "type", None) else True
    if key in ("menu", "gmenu"):
        return await show(q, ui.HELP, ui.help_kb(home=key == "menu"))
    await show(q, *ui.help_page(key, home=private))


@Client.on_message(filters.private & filters.text & ~filters.regex(r"^/") & filters.incoming, group=2)
async def pm_text(client, message):
    """Bot ko koi kuch bhi likhe: hamare saare channel aur kamai ke button."""
    user = message.from_user
    if not user or user.is_bot:
        return
    await db.touch(user.id, user.first_name, user.username)
    if S["lmode"]:
        return await promo.reply(client, message)
    await message.reply("🛡 Main group ka security bot hoon. Mujhe group me jodo aur admin banao.", reply_markup=ui.kb(ui.add_btn(), [ui.b("📖 Commands", "help")]))
