# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Group ke message do bhasha me: hi (Hinglish) aur en (English). Group admin /settings → 🌐 se badalta hai.

TEXT = {
    "alert_head": {"hi": "🛡 <b>GROUP SECURITY ALERT</b>", "en": "🛡 <b>GROUP SECURITY ALERT</b>"},
    "warn_line": {"hi": "⚠️ Warning <b>{n}/{limit}</b>", "en": "⚠️ Warning <b>{n}/{limit}</b>"},
    "member": {"hi": "👤 Member: {who}", "en": "👤 Member: {who}"},
    "reason": {"hi": "📌 Wajah: <b>{why}</b>", "en": "📌 Reason: <b>{why}</b>"},
    "action": {"hi": "⚙️ Action: <b>{act}</b>", "en": "⚙️ Action: <b>{act}</b>"},
    "polite1": {"hi": "Kripya group me izzat wali bhasha use karein. Baar-baar rule todne par mute lag sakta hai.",
                "en": "Please use respectful language in this group. Repeated violations can lead to a temporary mute."},
    "polite2": {"hi": "‼️ <b>Aakhri chetavani.</b> Agli galti par aap mute ho jaoge.",
                "en": "‼️ <b>Final warning.</b> The next violation will mute you."},
    "muted_for": {"hi": "🔇 {who} ko <b>{time}</b> ke liye mute kiya gaya.", "en": "🔇 {who} has been muted for <b>{time}</b>."},
    "review": {"hi": "👮 Admin dekhenge: {who} baar-baar rule tod rahe hain.", "en": "👮 Admin review: {who} keeps breaking the rules."},
    "stay_safe": {"hi": "✅ Stay Safe", "en": "✅ Stay Safe"},
    "btn_rules": {"hi": "📜 Group Rules", "en": "📜 Group Rules"},
    "btn_unwarn": {"hi": "❌ Warn hatao (admin)", "en": "❌ Remove warn (admin)"},
    "btn_unmute": {"hi": "🔊 Unmute (admin)", "en": "🔊 Unmute (admin)"},
    "btn_ban": {"hi": "🔨 Ban (admin)", "en": "🔨 Ban (admin)"},
    "deleted": {"hi": "Message delete", "en": "Message deleted"},
    "deleted_warn": {"hi": "Message delete + warning", "en": "Message deleted + warning"},
    "deleted_mute": {"hi": "Message delete + mute", "en": "Message deleted + mute"},
    "why_abuse": {"hi": "Gaali / gandi bhasha", "en": "Abusive language"},
    "why_media": {"hi": "Mana ki hui sticker / GIF / photo", "en": "Prohibited sticker / GIF / image"},
    "why_nsfw": {"hi": "Gandi (adult) photo / GIF", "en": "Adult / NSFW media"},
    "btn_not_nsfw": {"hi": "↩️ Galat pakda (admin)", "en": "↩️ Wrongly caught (admin)"},
    "why_link": {"hi": "Link bhejna mana hai", "en": "Links are not allowed"},
    "why_channel": {"hi": "Channel ke naam se message mana hai", "en": "Messages sent as a channel are not allowed"},
    "night_on": {"hi": "🌙 <b>Night mode</b>\nGroup {to}:00 baje tak band hai. Subah milte hain! 😴", "en": "🌙 <b>Night mode</b>\nThe group is closed until {to}:00. See you in the morning! 😴"},
    "why_phish": {"hi": "Shaky / fraud link", "en": "Suspicious / phishing link"},
    "why_giveaway": {"hi": "Nakli giveaway / fraud message", "en": "Fake giveaway / scam message"},
    "why_flood": {"hi": "Bahut tez message (flood)", "en": "Flooding"},
    "why_spam": {"hi": "Ek hi message baar baar (spam)", "en": "Repeated messages (spam)"},
    "why_stickers": {"hi": "Bahut saare sticker / GIF", "en": "Sticker / GIF spam"},
    "why_lock": {"hi": "Ye cheez abhi group me band hai", "en": "This is locked in the group"},
    "why_newbie": {"hi": "Naye member abhi link / media nahi bhej sakte", "en": "New members can't send links / media yet"},
    "why_lockdown": {"hi": "Group abhi lockdown me hai", "en": "The group is in lockdown"},
    "captcha": {"hi": "👋 {who}, swagat hai!\n\n🤖 Aap insaan ho ye batane ke liye <b>{q}</b> ka sahi jawab dabao.\n⏳ {min} minute me nahi dabaya to group se hata diye jaoge.",
                "en": "👋 Welcome {who}!\n\n🤖 To prove you are human, tap the right answer to <b>{q}</b>.\n⏳ If you don't answer within {min} minutes you will be removed."},
    "captcha_ok": {"hi": "✅ {who} verify ho gaye. Swagat hai!", "en": "✅ {who} is verified. Welcome!"},
    "captcha_wrong": {"hi": "❌ Galat jawab. Dobara try karo.", "en": "❌ Wrong answer, try again."},
    "captcha_notyou": {"hi": "Ye aapke liye nahi hai 🙂", "en": "This is not for you 🙂"},
    "raid": {"hi": "🚨 <b>Raid pakda gaya!</b> {n} log 1 minute me aaye. Group {min} minute ke liye lockdown me hai. Admin /unlockdown se khol sakte hain.",
             "en": "🚨 <b>Raid detected!</b> {n} people joined within a minute. The group is locked for {min} minutes. Admins can use /unlockdown."},
    "lockdown_on": {"hi": "🚨 <b>Emergency lockdown!</b> Abhi sirf admin message bhej sakte hain.", "en": "🚨 <b>Emergency lockdown!</b> Only admins can send messages now."},
    "lockdown_off": {"hi": "✅ Lockdown khatam. Sab message bhej sakte hain.", "en": "✅ Lockdown lifted. Everyone can chat again."},
    "impersonate": {"hi": "🕵️ <b>Shak:</b> {who} ka naam admin {admin} jaisa hai. Admin dhyan dein.", "en": "🕵️ <b>Suspicious:</b> {who} has a name like admin {admin}. Admins, please check."},
    "bot_kicked": {"hi": "🤖 Bot {who} ko hataya — sirf admin bot jod sakte hain.", "en": "🤖 Removed bot {who} — only admins can add bots."},
    "not_approved": {"hi": "🔒 Is group me bot abhi chalu nahi hai. Chalu karwane ke liye @{owner} se baat karo.",
                     "en": "🔒 The bot is not active in this group yet. Contact @{owner} to enable it."},
    "report_sent": {"hi": "🚩 Report admins tak pahunch gayi. Shukriya!", "en": "🚩 Report sent to the admins. Thank you!"},
    "rules_none": {"hi": "Is group me abhi rules set nahi hain.", "en": "No rules are set in this group yet."},
}


def t(key, lang="hi", **kw):
    row = TEXT.get(key, {})
    s = row.get(lang) or row.get("hi") or key
    for k, v in kw.items():
        s = s.replace("{" + k + "}", str(v))
    return s
