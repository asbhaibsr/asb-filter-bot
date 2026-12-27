# ASB Filter Bot
# Copyright by - @asbhaibsr
# Jaanch: python tools/pyrofork_check.py <pyrofork ka source folder> .  (library chalaye bina, sirf padh kar)
"""Pyrofork ke asli source (sirf padh kar, chalaye bina) se bot ke har call ko jaanchna:
- 'from pyrogram... import X' sach me hai?
- client.method(...) / message.reply(...) jaise call ke keyword naam sahi hain?
- types.X(...) ke keyword sahi hain? enums.X.Y hai?"""
import ast, os, sys, collections
REF, BOT = sys.argv[1], sys.argv[2]
methods = collections.defaultdict(set)      # naam -> param naam
classes = {}                                # type naam -> params
exports = collections.defaultdict(set)      # module -> naam
enums = collections.defaultdict(set)
for root, _, files in os.walk(os.path.join(REF, "pyrogram")):
    for f in files:
        if not f.endswith(".py"):
            continue
        p = os.path.join(root, f)
        mod = os.path.relpath(p, REF)[:-3].replace(os.sep, ".")
        if mod.endswith(".__init__"):
            mod = mod[:-9]
        try:
            t = ast.parse(open(p, encoding="utf-8").read())
        except Exception:
            continue
        for n in t.body:
            if isinstance(n, (ast.ImportFrom)):
                for a in n.names:
                    exports[mod].add(a.asname or a.name)
            if isinstance(n, ast.Assign):
                for tg in n.targets:
                    if isinstance(tg, ast.Name):
                        exports[mod].add(tg.id)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                exports[mod].add(n.name)
            if isinstance(n, ast.ClassDef):
                exports[mod].add(n.name)
                if "enums" in mod:
                    for b in n.body:
                        if isinstance(b, ast.Assign):
                            enums[n.name] |= {x.id for x in b.targets if isinstance(x, ast.Name)}
                for b in n.body:
                    if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        args = b.args
                        names = {a.arg for a in args.args + args.kwonlyargs}
                        if args.kwarg:
                            names.add("**")
                        if b.name == "__init__":
                            classes[n.name] = names
                        else:
                            methods[b.name] |= names
# star import: "from .x import *" → us module ke saare naam
import glob
def resolve(mod, seen=None):
    seen = seen or set()
    if mod in seen:
        return set()
    seen.add(mod)
    names = set(exports.get(mod, set()))
    base = os.path.join(REF, *mod.split("."))
    path = base + ".py" if os.path.isfile(base + ".py") else os.path.join(base, "__init__.py")
    try:
        t = ast.parse(open(path, encoding="utf-8").read())
    except Exception:
        return names
    pkg = mod if path.endswith("__init__.py") else mod.rsplit(".", 1)[0]
    for n in t.body:
        if isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names):
            sub = pkg + ("." + n.module if n.module else "") if n.level else n.module
            names |= resolve(sub, seen)
    return names
# errors: compiler/errors/source/*.tsv → CamelCase class
errs = set()
for f in glob.glob(os.path.join(REF, "compiler/errors/source/*.tsv")):
    for line in open(f, encoding="utf-8").read().splitlines()[1:]:
        if line.strip():
            eid = line.split("\t")[0].replace("_X", "").replace("_0", "")
            errs.add("".join(x.capitalize() for x in eid.split("_")))
errs |= {"RPCError", "BadRequest", "Forbidden", "FloodWait", "UserIsBlocked", "SeeOther", "Unauthorized", "NotAcceptable", "InternalServerError"}
exports["pyrogram.errors"] |= errs
for k in list(exports):
    exports[k] |= resolve(k)
# Message / User / Chat ke attribute
attrs = set()
for cls_file in ("pyrogram/types/messages_and_media/message.py", "pyrogram/types/user_and_chats/user.py", "pyrogram/types/user_and_chats/chat.py",
                 "pyrogram/types/bots_and_keyboards/callback_query.py"):
    t = ast.parse(open(os.path.join(REF, cls_file), encoding="utf-8").read())
    for n in ast.walk(t):
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "self":
            attrs.add(n.attr)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            attrs.add(n.name)
problems = []
RECV = {"client", "message", "m", "q", "rep", "k", "msg", "orig", "query", "callback_query", "c"}
for root, _, files in os.walk(BOT):
    if "tests" in root or ".git" in root or "ref" in root:
        continue
    for f in files:
        if not f.endswith(".py"):
            continue
        p = os.path.join(root, f)
        t = ast.parse(open(p, encoding="utf-8").read())
        rel = os.path.relpath(p, BOT)
        for n in ast.walk(t):
            if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith("pyrogram"):
                for a in n.names:
                    if a.name not in exports.get(n.module, set()) and not os.path.isdir(os.path.join(REF, *n.module.split("."), a.name)):
                        problems.append(f"{rel}:{n.lineno} import {n.module}.{a.name} nahi mila")
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                name = n.func.attr
                recv = n.func.value
                rname = recv.id if isinstance(recv, ast.Name) else (recv.attr if isinstance(recv, ast.Attribute) else "")
                kws = [k.arg for k in n.keywords if k.arg]
                if rname in ("types",) or (name in classes and rname in ("types", "pyrogram")):
                    ps = classes.get(name)
                    if ps is None:
                        problems.append(f"{rel}:{n.lineno} types.{name} nahi mila")
                    else:
                        for k in kws:
                            if k not in ps and "**" not in ps:
                                problems.append(f"{rel}:{n.lineno} {name}({k}=) galat")
                elif rname in RECV or (isinstance(recv, ast.Attribute) and recv.attr == "client"):
                    if name in methods:
                        for k in kws:
                            if k not in methods[name] and "**" not in methods[name]:
                                problems.append(f"{rel}:{n.lineno} {rname}.{name}({k}=) galat")
                    elif rname == "client":
                        problems.append(f"{rel}:{n.lineno} client.{name}() pyrofork me nahi")
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in classes:
                for k in [k.arg for k in n.keywords if k.arg]:
                    if k not in classes[n.func.id] and "**" not in classes[n.func.id]:
                        problems.append(f"{rel}:{n.lineno} {n.func.id}({k}=) galat")
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in ("m", "message", "rep", "q", "orig") and not n.attr.startswith("_"):
                if n.attr not in attrs:
                    problems.append(f"{rel}:{n.lineno} {n.value.id}.{n.attr} attribute pyrofork me nahi")
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Attribute) and isinstance(n.value.value, ast.Name) and n.value.value.id == "enums":
                if n.value.attr in enums and n.attr not in enums[n.value.attr]:
                    problems.append(f"{rel}:{n.lineno} enums.{n.value.attr}.{n.attr} nahi")
# pyrofork me reply()/reply_text() ka doosra hissa "quote" hai: button positional diye to chupchap gayab
LIM = {"reply": 1, "reply_text": 1, "edit_text": 1, "edit": 1, "send_message": 2, "edit_message_text": 3}
for root, _, files in os.walk(BOT):
    if "tests" in root or ".git" in root or "tools" in root:
        continue
    for f in files:
        if f.endswith(".py"):
            p = os.path.join(root, f)
            for n in ast.walk(ast.parse(open(p, encoding="utf-8").read())):
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in LIM:
                    rec = n.func.value
                    if isinstance(rec, ast.Name) and rec.id in ("rich", "promo", "ui", "gm", "db", "S"):
                        continue
                    if any(isinstance(a, ast.Starred) for a in n.args) or len(n.args) > LIM[n.func.attr]:
                        problems.append(f"{os.path.relpath(p, BOT)}:{n.lineno} .{n.func.attr}() me zyada positional (button reply_markup= se do)")
print("\n".join(sorted(set(problems))) or "sab theek")
print(len(methods), "methods,", len(classes), "types")
