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

## Baaki sab bot ke andar se

`/admin` me: shortlink on/off, API key, join channel, premium dena, plan ke daam, gift code, caption, delete time, broadcast, requests, ban, backup.

## Kahan kya likha hai

| Jagah | Kaam |
|---|---|
| `config.py` | IDs, database, links |
| `core/ui.py` | Bot ke saare message aur button |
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
