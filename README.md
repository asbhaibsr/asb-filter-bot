# ASB Group Guard (@asfilter_bot)

Copyright by - @asbhaibsr. Bina ijazat istemal mana hai.

**Ye repo PRIVATE rakhna.** `config.py` me database aur API ki cheezein hain.

Ye bot ab **movie / file bot nahi** hai. Ye group ka security guard hai: gaali, gandi sticker / GIF / photo, spam, flood, fraud link,
raid se group ko bachata hai, aur Rose jaisa group manage karta hai. Hamare saare ASB link (channel, ASB Links, ASB Rewards, Games)
/start, welcome aur bot ke har jawab me rehte hain.

⛔ **Apne aap koi broadcast nahi jata.** Sabko message sirf jab maalik khud bheje (/broadcast, /gcast, /ucast ya dashboard se).

## Koyeb par chalana

1. Koyeb → **Create Service → GitHub** → `asb-filter-bot` chuno (pehle se juda hai to bas **Redeploy**)
2. Instance: **Free** · Port: **8000**
3. Environment variable, bas ek: `BOT_TOKEN`
4. Gandi photo / GIF ke liye **koi key nahi chahiye** — bot ka apna model andar hai. (`OPENAI_API_KEY` sirf extra, zaroori nahi.)
5. **Deploy**

Bot ko har group me **admin** banao: delete messages, ban users, pin, invite rights. Log channel me bhi admin.

## Ijazat (authorized groups)

Aapke apne group **-1004474565575** (main) aur **-1005975987317** hamesha chalu hain, bina kisi button ke (`config.py → OWN_GROUPS`).
Aur apne group jodne hon to Koyeb me `EXTRA_GROUPS=-100…,-100…`.

Baaki groups me bot sirf tab kaam karta hai jab maalik ne ijazat di ho (MongoDB me `asf_meta → settings.groups`).
Kisi naye group me jode jaane par maalik ko button aata hai: **✅ Haan, chalu karo / ❌ Nahi**. `/admin → 👥 Groups` me bhi.

## Kya kya hai

| Cheez | Kaise |
|---|---|
| 🧠 Gaali | Hindi, Hinglish, English. Badli spelling, number (`ch0d`), nishan (`ch*tiya`, `m.c`), alag akshar (`c h u t i y a`), ajeeb font, lambi kheenchi (`chuuuutiya`), Devanagari. Aam shabd (chutti, gandi, class, chod do…) gaali nahi. Group apne shabd jode: `/addword`, kabhi gaali nahi: `/allowword`. `strict` mode me halki gaali bhi. |
| 🔞 Gandi photo / GIF | Bot khud dekhta hai: photo, sticker, video sticker, GIF, video (3 frame). Koi key / internet / paisa nahi. Had: `/settings` → 🔞 Gandi photo had (kam / theek / sakht). 95%+ pakki gandi = seedha mute, kam = warning. Admin ka "↩️ Galat pakda" button. Reply karke `/scan` = kitni gandi. |
| 🖼 Sticker / GIF / photo | Reply karke `/blockmedia` (wahi file + milti julti — fingerprint), `/blockpack` (poora pack). Maalik saare groups ke liye `/gblock`. |
| ⚠️ Warning | 1 = warning, 2 = aakhri warning, 3 = mute (time `/settings` se). Baar baar = lamba mute + admin ke liye Ban button. Band media par seedha mute / ban (setting). |
| 🛡 Suraksha | Flood, ek hi message baar baar, sticker spam, fraud / phishing link, nakli giveaway, har link band (`/antilink`), raid (1 min me 10 log → lockdown), bot rok, nakli admin ka naam, naye member ki rok, captcha |
| ➕ Top bots jaise | 🌙 Night mode (`/nightmode 23 7`, India time) · 🌍 Global ban (`/gban`, sirf maalik, saare groups) · 📢 Channel ke naam se message rok · 🚫 `/disable` command (aam member ke liye) · 🧹 Command message saaf · 🐢 `/slowmode` · 🏆 `/top` `/topall` · 🧾 `/setlog` log channel · 🈲 Chinese / Russian / Arabic / button wale message lock · 🤝 `/approve` |
| 📖 Menu | /start aur /help: saaf menu, har hissa (Member, Suraksha, Gaali & photo, Lock & night, Welcome, Notes, Ginti, Maalik) ek button par, wahi message badalta hai. Group me /help 10 min baad apne aap saaf. |
| ⚙️ Panel | Group me `/settings` — sab kuch button se, Hinglish / English |
| 📊 Hisaab | Group me `/stats`, `/reports`, `/warnings`. Maalik ka `/admin` dashboard: saare groups, members, delete, gaali, media, warnings, mute / ban, aakhri actions, har group ki ginti |
| 💾 Backup | Naya bot pehli baar chalte hi poora purana data file me log channel + maalik ko. Har hafte backup. Group ka `/backup` `/restore` |

Saari commands bot me `/help` likh kar dekho.

## 🔞 Gandi photo model — sach

- Model: Yahoo **Open NSFW** (ResNet-50 patla), ~24 MB, bot ke andar. Free Koyeb par ek photo lagbhag aadha second.
- Memory: model + onnxruntime lagbhag **+120 MB** (pehli photo aane par load). Bot ke saath 512 MB me aaram se.
- Asli photo (insaan) wali gandi photo achhe se pakadta hai. **Cartoon / anime / drawing wali gandi photo kam pakadta hai**,
  aur beach / swimsuit / bahut skin wali saaf photo kabhi kabhi galat pakad sakta hai — isliye 95% se kam par sirf warning,
  aur admin ke paas "↩️ Galat pakda" button. Jo bach jaye: reply karke `/blockmedia` ya `/blockpack`.
- Ek saath bahut saari photo aaye to line lambi hone par kuch bina jaanche nikal sakti hain (bot atakta nahi).

## Data

Purana data kabhi delete nahi hota: purane bot ke `users` / `groups` sirf padhe jate hain. Movie files wali databases ab kholi hi nahi jatin,
unka data waisa hi pada hai. Purana movie bot ka code `backup-movie-bot-2026-12-27` branch me hai.
Naya data: `asf_users`, `asf_groups`, `asf_meta`, `asf_gm_*` (settings, warns, notes, filters, media, logs, ginti).

## Kahan kya likha hai

| Jagah | Kaam |
|---|---|
| `core/abuse.py` | Gaali pakadne ka engine |
| `core/media.py` | Sticker / GIF / photo (fingerprint, pack, AI) |
| `core/nsfw.py`, `models/open_nsfw.onnx` | Bot ka apna gandi photo model (Yahoo Open NSFW, BSD license: `models/LICENSE-open-nsfw.txt`) |
| `core/guard.py` | Link, fraud, giveaway, flood, spam, raid, lock ki pehchan |
| `core/lang.py` | Hinglish / English message |
| `plugins/guard.py` | Har message ki jaanch, warning ladder, naye member, captcha, welcome |
| `plugins/group_cmds.py` | Group admin ke commands |
| `plugins/panel.py` | `/settings` panel aur warning ke button |
| `plugins/admin.py`, `plugins/commands.py` | Maalik ka dashboard, broadcast, groups ki ijazat |

## Pyrofork ke hisaab se jaanch

`tools/pyrofork_check.py` pyrofork ka asli source padh kar (chalaye bina) har import, method, keyword aur attribute jaanchta hai.
Isi se pakda: khali `ChatPermissions()` pyrofork 2.3.45 me kuch band nahi karta, isliye mute / lockdown ab `core/perms.py` se hote hain.

## Test

- `python -m pytest tests` — nakli Telegram par saara bot (tez)
- `pip install -r requirements.txt pytest` phir `ASB_STUBS=0 python -m pytest tests/real` — **asli pyrofork 2.3.45** ke saath:
  asli Client, plugin loader, filters, Message / CallbackQuery, aur asli mute / lockdown code (Telegram ko jaane wali request tak).
  Har command aur har button dabaya jata hai; koi crash ho to test fail. Internet / asli database nahi chahiye.

## Credit

Group commands ka kuch hissa [VJ-FILTER-BOT](https://github.com/VJBots/VJ-FILTER-BOT) (@VJ_Bots, YT @Tech_VJ, GPL-2.0) se hai. Uska license `LICENSE-group-manage.txt` me hai.
