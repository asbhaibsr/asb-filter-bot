# Test ke liye chhota nakli MongoDB (sirf wahi cheezein jo bot use karta hai)
import copy
import re


def _get(d, k):
    for p in k.split("."):
        if not isinstance(d, dict) or p not in d:
            return None
        d = d[p]
    return d


def ok(doc, q):
    for k, c in q.items():
        if k == "$or":
            if not any(ok(doc, x) for x in c):
                return False
            continue
        v = _get(doc, k)
        cs = c if isinstance(c, dict) and any(str(x).startswith("$") for x in c) else {"$eq": c}
        for op, x in cs.items():
            vs = v if isinstance(v, list) else [v]
            if op == "$eq":
                r = v == x or x in vs
            elif op == "$ne":
                r = not (v == x or (isinstance(v, list) and x in v))
            elif op == "$in":
                r = any(i in x for i in vs)
            elif op == "$all":
                r = all(i in vs for i in x)
            elif op == "$exists":
                r = (v is not None) == x
            elif op == "$regex":
                r = any(isinstance(i, str) and re.search(x, i) for i in vs)
            elif op in ("$gt", "$gte", "$lt", "$lte"):
                r = v is not None and {"$gt": v > x, "$gte": v >= x, "$lt": v < x, "$lte": v <= x}[op]
            else:
                raise NotImplementedError(op)
            if not r:
                return False
    return True


class Cur:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, k, d=1):
        for key, dr in reversed(k if isinstance(k, list) else [(k, d)]):
            self.rows.sort(key=lambda r: (_get(r, key) is not None, _get(r, key) or 0), reverse=dr < 0)
        return self

    def limit(self, n):
        self.rows = self.rows[:n] if n else self.rows
        return self

    def skip(self, n):
        self.rows = self.rows[n:]
        return self

    async def to_list(self, n=None):
        return [copy.deepcopy(r) for r in self.rows[:n]]

    def __aiter__(self):
        self.i = iter(list(self.rows))
        return self

    async def __anext__(self):
        try:
            return copy.deepcopy(next(self.i))
        except StopIteration:
            raise StopAsyncIteration


class Res:
    def __init__(self, up=None, mod=0, dele=0):
        self.upserted_id, self.modified_count, self.matched_count, self.deleted_count = up, mod, mod, dele


class Col:
    def __init__(self, name, db):
        self.name, self.db, self.d, self.writes = name, db, {}, 0

    def _wr(self):
        self.writes += 1
        if self.db.full:
            raise RuntimeError("over quota")

    async def create_index(self, *a, **k):
        return "x"

    async def find_one(self, q=None, p=None):
        for r in self.d.values():
            if ok(r, q or {}):
                return copy.deepcopy(r)

    def find(self, q=None, p=None):
        return Cur([r for r in self.d.values() if ok(r, q or {})])

    async def count_documents(self, q):
        return sum(ok(r, q) for r in self.d.values())

    async def estimated_document_count(self):
        return len(self.d)

    def aggregate(self, pipe):
        assert "$unwind" in pipe[0] and "$group" in pipe[1]
        c = {}
        for r in self.d.values():
            for w in r.get("t", []):
                c[w] = c.get(w, 0) + 1
        return Cur([{"_id": k, "c": v} for k, v in c.items()])

    def _apply(self, r, u, new):
        for op, kv in u.items():
            assert op in ("$set", "$setOnInsert", "$inc", "$max", "$addToSet", "$push", "$pull", "$unset"), op
            for k, v in kv.items():
                assert "." not in k
                if op == "$set" or (op == "$setOnInsert" and new):
                    r[k] = copy.deepcopy(v)
                elif op == "$inc":
                    r[k] = r.get(k, 0) + v
                elif op == "$max":
                    r[k] = max(r.get(k, v), v)
                elif op == "$unset":
                    r.pop(k, None)
                elif op == "$addToSet":
                    r.setdefault(k, [])
                    if v not in r[k]:
                        r[k].append(v)
                elif op == "$push":
                    r.setdefault(k, []).extend(v["$each"] if isinstance(v, dict) and "$each" in v else [v])
                    if isinstance(v, dict) and "$slice" in v:
                        r[k] = r[k][v["$slice"]:]
                elif op == "$pull":
                    r[k] = [x for x in r.get(k, []) if not (ok(x, v) if isinstance(v, dict) else x == v)]
                    if not r[k]:
                        r.pop(k)
        seen = [k for kv in u.values() for k in kv]
        assert len(seen) == len(set(seen)), "ek hi field do jagah (Mongo error deta)"

    async def update_one(self, q, u, upsert=False):
        self._wr()
        for r in self.d.values():
            if ok(r, q):
                self._apply(r, u, False)
                return Res(mod=1)
        if upsert:
            r = {k: v for k, v in q.items() if not isinstance(v, dict)}
            r.setdefault("_id", len(self.d) + 1)
            self._apply(r, u, True)
            self.d[r["_id"]] = r
            return Res(up=r["_id"])
        return Res()

    async def find_one_and_update(self, q, u, upsert=False, return_document=None):
        await self.update_one(q, u, upsert)
        return await self.find_one(q)

    async def insert_one(self, d):
        self._wr()
        d = copy.deepcopy(d)
        d.setdefault("_id", "x%d" % (len(self.d) + 1))
        assert d["_id"] not in self.d
        self.d[d["_id"]] = d
        return Res(up=d["_id"])

    async def insert_many(self, ds, ordered=True):
        for d in ds:
            await self.insert_one(d)

    async def delete_many(self, q):
        self.writes += 1
        bad = [k for k, r in self.d.items() if ok(r, q)]
        for k in bad:
            del self.d[k]
        return Res(dele=len(bad))

    async def delete_one(self, q):
        self.writes += 1
        for k, r in list(self.d.items()):
            if ok(r, q):
                del self.d[k]
                return Res(dele=1)
        return Res()


class DB:
    def __init__(self, uri):
        self.uri, self.c, self.full, self.dead = uri, {}, False, False

    def __getitem__(self, n):
        return self.c.setdefault(n, Col(n, self))

    async def command(self, c):
        if self.dead:
            raise ConnectionError("dead")
        return {"ok": 1, "storageSize": 600 * 2**20 if self.full else 2**20, "indexSize": 0}


class Mongo:
    """factory(uri)[dbname] — ek uri = ek DB"""
    def __init__(self):
        self.dbs = {}

    def __call__(self, uri):
        db = self.dbs.setdefault(uri, DB(uri))
        return type("C", (), {"__getitem__": lambda s, n: db})()
