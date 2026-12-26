from core import text as T

FILES = [
    ("@asbhai_bsr Pushpa 2 The Rule 2024 Hindi 1080p WEB-DL x264.mkv", dict(ti="pushpa 2 the rule", y=2024, q="1080p", l=["Hindi"])),
    ("Kalki.2898.AD.2024.720p.HDRip.Tamil+Telugu.mkv", dict(ti="kalki 2898 ad", y=2024, q="720p", l=["Tamil", "Telugu"])),
    ("Mirzapur_S03E07_480p_Hin.mkv", dict(ti="mirzapur", s=3, e=7, q="480p", l=["Hindi"])),
    ("Panchayat Season 2 Episode 5 (720p).mp4", dict(ti="panchayat", s=2, e=5, q="720p")),
    ("1920 (2008) Hindi 480p.mkv", dict(ti="1920", y=2008, q="480p")),
    ("Bhool Bhulaiyaa 3 [2024] 4K UHD.mkv", dict(ti="bhool bhulaiyaa 3", y=2024, q="2160p")),
    ("3 Idiots 2009 BluRay 1080p.mkv", dict(ti="3 idiots", y=2009)),
]


def test_file_names():
    for n, want in FILES:
        got = T.parse_file(n)
        for k, v in want.items():
            assert got[k] == v, (n, k, got[k], v)
        assert "@" not in got["name"] and "asbhai" not in got["name"]


def test_nameless_file_uses_caption():
    got = T.parse_file("video.mp4", "<b>Jawan 2023 Hindi 720p</b>\n@xyz")
    assert got["ti"] == "jawan" and got["y"] == 2023 and got["l"] == ["Hindi"]


def test_query():
    q = T.parse_query("bhai pushpa 2 movie hindi me chahiye 1080p")
    assert q["w"] == ["pushpa", "2"] and q["l"] == ["Hindi"] and q["q"] == "1080p" and not q["chat"]
    assert T.parse_query("mirzapur s03e07")["w"] == ["mirzapur"] and T.parse_query("mirzapur s03e07")["e"] == 7
    assert T.parse_query("mirzapur season 3")["s"] == 3 and T.parse_query("mirzapur season 3")["w"] == ["mirzapur"]
    assert T.parse_query("1920")["w"] == ["1920"]
    assert T.parse_query("jawan 2023") ["w"] == ["jawan"] and T.parse_query("jawan 2023")["y"] == 2023
    assert T.parse_query("hindi medium")["w"] == ["medium"]
    for c in ("hi", "hello bhai", "kaise ho", "good morning", "thanks bhai", "ok"):
        assert T.parse_query(c)["chat"], c
    assert not T.parse_query("main hoon na")["w"] == []


def test_spelling():
    v = T.Vocab()
    for n, _ in FILES + [("Jawan 2023.mkv", 0), ("Animal 2023.mkv", 0), ("Stree 2 2024.mkv", 0), ("Bahubali 2015.mkv", 0)]:
        for w in T.parse_file(n)["t"]:
            v.add(w)
    for bad, good in (("pushpaa", "pushpa"), ("pushfa", "pushpa"), ("jawaan", "jawan"), ("bhulaiya", "bhulaiyaa"), ("mirjapur", "mirzapur"),
                      ("panchayt", "panchayat"), ("anmal", "animal"), ("bahuballi", "bahubali"), ("mirza", "mirzapur")):
        assert v.fix(bad) == good, (bad, v.fix(bad))
    assert v.repair(["kal", "ki"])[0] == ["kalki"]
    assert v.repair(["bhoolbhulaiyaa"])[0] == ["bhoolbhulaiyaa"] or v.repair(["bhoolbhulaiyaa"])[0] == ["bhool", "bhulaiyaa"]
    assert v.repair(["zzzqqq"]) == ([], ["zzzqqq"])


def test_nice():
    for n, want in (("ASB Film 2 2026 Hindi 720p.mkv", "ASB Film 2"), ("asb.film.2026.mkv", "Asb Film"), ("Spider-Man Kahani 2026.mkv", "Spider-Man Kahani"), ("1920 (2008) 480p.mkv", "1920"), ("Safar S01E02.mkv", "Safar")):
        assert T.nice(T.parse_file(n)) == want, (n, T.nice(T.parse_file(n)))


def test_small():
    assert T.size(1503238553) == "1.4 GB" and T.size(734003200) == "700 MB"
    assert T.file_key("A.B mkv", 5) == T.file_key("a b MKV", 5) != T.file_key("a b mkv", 6)
    assert T.span(86400) == "1 din" and T.span(5400) == "1 ghante 30 min" and T.span(5) == "1 min"
