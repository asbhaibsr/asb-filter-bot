"""Bot jo bhi Telegram function bulata hai wo asli pyrofork me hai ya nahi, aur uske naam-wale option sahi hain ya nahi.
Chalao: python tests/check_api.py /path/to/pyrofork"""
import ast
import builtins
import pathlib
import sys

lib = pathlib.Path(sys.argv[1]) / "pyrogram"
root = pathlib.Path(__file__).resolve().parent.parent
sig = {}            # naam → option set (sab classes ka jod)
classes = {}
for f in list((lib / "methods").rglob("*.py")) + list((lib / "types").rglob("*.py")) + [lib / "client.py", lib / "file_id.py", lib / "session/session.py", lib / "session/auth.py", lib / "filters.py"]:
    tree = ast.parse(f.read_text(encoding="utf-8"))
    for n in ast.walk(tree):
        if isinstance(n, ast.ClassDef):
            for x in n.body:
                if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    a = x.args
                    names = {q.arg for q in a.args + a.kwonlyargs} | ({"**"} if a.kwarg else set())
                    if x.name == "__init__":
                        classes[n.name] = names
                    else:
                        sig.setdefault(x.name, set()).update(names)
                if isinstance(x, ast.Assign) and isinstance(x.targets[0], ast.Name) and isinstance(x.value, ast.Name) and x.value.id in sig:
                    sig[x.targets[0].id] = sig[x.value.id]
flt = {t.id for n in ast.parse((lib / "filters.py").read_text()).body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)} | {n.name for n in ast.parse((lib / "filters.py").read_text()).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
errs = {x for p in (lib.parent / "compiler/errors/source").glob("*.tsv") for x in ["".join(w.capitalize() for w in l.split("\t")[0].replace("_X", "").split("_")) for l in p.read_text().splitlines()]}
bad = []
TG = {"client", "message", "m", "q", "status", "k", "req", "sent", "c"}
OWN = {"get", "pop", "setdefault", "append", "items", "find", "find_one", "update_one", "delete_one", "count_documents", "split", "strip", "replace", "join", "group", "start", "end", "add", "values", "user", "clear", "count", "aggregate", "create_index", "insert_many", "insert_one", "to_list", "limit", "sort", "add_warn", "invite_link", "estimated_document_count", "lower", "isascii", "isprintable"}
seen = set()
for f in list(root.glob("*.py")) + list((root / "core").glob("*.py")) + list((root / "plugins").glob("*.py")) + list((root / "web").glob("*.py")):
    tree = ast.parse(f.read_text(encoding="utf-8"))
    imported = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("pyrogram"):
            for a in n.names:
                if n.module == "pyrogram.types" and a.name not in classes:
                    bad.append((f.name, n.lineno, "type nahi hai", a.name))
                if n.module == "pyrogram.errors" and a.name not in errs and a.name != "RPCError":
                    bad.append((f.name, n.lineno, "error nahi hai", a.name))
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "filters" and n.attr not in flt:
            bad.append((f.name, n.lineno, "filter nahi hai", n.attr))
        if isinstance(n, ast.Call):
            kw = {k.arg for k in n.keywords if k.arg}
            if isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) and n.func.value.id in TG and n.func.attr not in OWN:
                name = n.func.attr
                seen.add(name)
                if name not in sig:
                    bad.append((f.name, n.lineno, "function nahi hai", name))
                elif kw - sig[name] and "**" not in sig[name]:
                    bad.append((f.name, n.lineno, f"{name} ke option galat", kw - sig[name]))
            if isinstance(n.func, ast.Name) and n.func.id in classes and n.func.id in ("Client", "InlineKeyboardButton", "ChatPermissions", "ChatPrivileges", "BotCommand"):
                if kw - classes[n.func.id] and "**" not in classes[n.func.id]:
                    bad.append((f.name, n.lineno, f"{n.func.id} ke option galat", kw - classes[n.func.id]))
    # jo naam kahin bana hi nahi
    defined = set(dir(builtins)) | {"__file__", "__name__"}
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(n.name)
        if isinstance(n, ast.arg):
            defined.add(n.arg)
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            defined |= {(a.asname or a.name).split(".")[0] for a in n.names}
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            defined.add(n.id)
        if isinstance(n, ast.ExceptHandler) and n.name:
            defined.add(n.name)
    used = {n.id: n.lineno for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    for u, ln in used.items():
        if u not in defined:
            bad.append((f.name, ln, "naam bana nahi", u))
    top = {(a.asname or a.name).split(".")[0]: n.lineno for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
    attrs = set(used)
    for i, ln in top.items():
        if i not in attrs and f.name != "__init__.py":
            print("bekaar import:", f.name, ln, i)
print("jaanche:", ", ".join(sorted(seen)))
for b in bad:
    print("GALAT:", *b)
sys.exit(bool(bad))
