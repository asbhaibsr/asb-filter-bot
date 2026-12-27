# ASB Filter Bot

Copyright by - @asbhaibsr. Bina ijazat istemal mana hai.

**Ye repo hamesha PRIVATE rakhna.** `config.py` me database aur API ki cheezein hain.

## Koyeb par chalana

1. Koyeb → **Create Service → GitHub** → `asb-filter-bot` chuno
2. Instance: **Free** · Port: **8000** (Builder jo bhi ho, Buildpack ya Dockerfile, dono chalte hain)
3. Environment variable, bas ek: `BOT_TOKEN` = @BotFather wala token
4. **Deploy**

**Repo private hai aur Koyeb "not found" bole:** github.com/settings/installations → Koyeb → Configure → Repository access me `asb-filter-bot` jodo → Save. Repo public karne ki zaroorat nahi.

Bot ko in sab me **admin** banao: file channel, join channel, log channel, group.
Phir bot ko `/start` karo. Wo khud bata dega kya theek hai aur kya baaki hai (`/admin` → Setup check).

## Commands

**User:** /start /request /top /new /premium /refer /alerts /me /redeem /asb /help

**Maalik:** /admin me sab kuch button se. Seedhe:

| Command | Kaam |
|---|---|
| `/index` | Jude channel ki nayi files padho |
| `/index all` | Saare channel shuru se padho |
| `/index -100…` ya `@naam` ya `t.me/…` link | Naya channel jodo aur poora padho |
| `/channels` | Jude channel aur unki ginti |
| `/shortlink on` / `off` / `site key` | Shortlink |
| `/addpremium ID din`, `/removepremium ID`, `/premiumusers` | Premium |
| `/broadcast` (poochta hai: users / groups / dono), reply me `/gcast` = sirf groups, `/ucast` = sirf users | Sabko message |
| `/linksmode on` / `off`, `/links` | 🔗 Links mode: search ka result nahi — koi kuch bhi likhe, hamare channel + kamai ke button. Wahin ⏰ auto message (har 6 / 12 / 24 ghante groups ko) |
| `/requests`, `/ban ID`, `/unban ID` | Users |
| `/delfile naam` | File list se hatao |
| `/stats`, `/check`, `/logs`, `/restart` | Haalat |

Channel ka koi message bot ko forward karo to wo channel jodne ka button aata hai.
Koi file bot ko bhejo to wo file channel me jaati hai aur uska link mil jata hai.

## Kahan kya likha hai

| Jagah | Kaam |
|---|---|
| `config.py` | IDs, database, links |
| `core/ui.py`, `core/results.py` | Bot ke saare message, button aur search ka look |
| `core/indexer.py` | Channel ki files padhna |
| `core/access.py` | Channel join → shortlink → file ka raasta |
| `core/text.py` | File ka naam aur galat spelling samajhna |
| `core/store.py` | Database (nayi cheezein `asf_` naam se, purana data sirf padha jata hai) |
| `core/stream.py`, `web/` | Stream / Download |
| `plugins/admin.py` | Admin panel |
| `plugins/group_manage.py` | Group commands (default band) |

## Test

`python -m pytest tests`

## Credit

`plugins/group_manage.py` aur `core/gm.py` ka kuch hissa [VJ-FILTER-BOT](https://github.com/VJBots/VJ-FILTER-BOT) (@VJ_Bots, YT @Tech_VJ, GPL-2.0) se hai. Uska license `LICENSE-group-manage.txt` me hai.
