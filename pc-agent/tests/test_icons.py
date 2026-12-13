import io

from PIL import Image

from statusagent.icons import IconProvider, icon_key, square, to_mono, to_rgb565


def png(w, h, color):
    buf = io.BytesIO()
    Image.new("RGBA", (w, h), color).save(buf, "PNG")
    return buf.getvalue()


def ico(color):
    buf = io.BytesIO()
    Image.new("RGBA", (64, 64), color).save(buf, "ICO", sizes=[(16, 16), (64, 64)])
    return buf.getvalue()


ACT = {"game": "Hunt: Showdown 1896", "game_exe": "huntgame.exe", "steam_appid": 594650,
       "_exe_path": r"C:\Games\HuntGame.exe", "discord": None}


def test_icon_key_changes_with_game():
    assert icon_key({"game": None}) is None
    assert icon_key(ACT) != icon_key({**ACT, "game": "Other"})
    assert len(icon_key(ACT)) == 10


def test_rgb565_and_mono():
    img = Image.new("RGB", (8, 1), (255, 0, 0))
    assert to_rgb565(img)[:2] == (0xF800).to_bytes(2, "little")
    assert to_rgb565(img, big_endian=True)[:2] == b"\xf8\x00"
    assert len(to_rgb565(img)) == 16
    assert to_mono(Image.new("RGB", (10, 2), (255, 255, 255))) == b"\xff\xc0\xff\xc0"


def test_square_crops_center():
    img = Image.new("RGBA", (200, 100), (0, 0, 255, 255))
    out = square(img, 32)
    assert out.size == (32, 32) and out.getpixel((16, 16)) == (0, 0, 255)


def test_priority_user_dir_first(tmp_path):
    (tmp_path / "huntgame.png").write_bytes(png(10, 10, (0, 255, 0, 255)))
    p = IconProvider(str(tmp_path), fetch=lambda u: png(10, 10, (255, 0, 0, 255)),
                     exe_icon=lambda path: ico((0, 0, 255, 255)))
    data, ctype = p.render(ACT, 16, "png")
    assert ctype == "image/png"
    assert Image.open(io.BytesIO(data)).getpixel((8, 8))[:3] == (0, 255, 0)


def test_exe_icon_then_steam():
    urls = []
    p = IconProvider("", fetch=lambda u: urls.append(u) or png(460, 215, (255, 0, 0, 255)),
                     exe_icon=lambda path: ico((0, 0, 255, 255)))
    data, _ = p.render(ACT, 32, "rgb565")
    assert len(data) == 32 * 32 * 2 and data[:2] == (0x001F).to_bytes(2, "little")
    assert urls == []

    p2 = IconProvider("", fetch=lambda u: urls.append(u) or png(460, 215, (255, 0, 0, 255)),
                      exe_icon=lambda path: None)
    data, _ = p2.render(ACT, 16, "rgb565be")
    assert data[:2] == b"\xf8\x00" and "594650" in urls[0]


def test_discord_image_fallback_and_none():
    act = {"game": "X", "discord": {"game": {"image": "https://cdn.example/x.png"}}}
    p = IconProvider("", fetch=lambda u: png(20, 20, (1, 2, 3, 255)), exe_icon=lambda path: None)
    assert p.render(act, 8, "png") is not None
    p_none = IconProvider("", fetch=lambda u: None, exe_icon=lambda path: None)
    assert p_none.render(act, 8, "png") is None
    assert p_none.render({"game": None}, 8, "png") is None


def test_cache_hits_once():
    calls = []
    p = IconProvider("", fetch=lambda u: None, exe_icon=lambda path: calls.append(1) or ico((9, 9, 9, 255)))
    p.render(ACT, 16, "png"); p.render(ACT, 64, "png")
    assert len(calls) == 1
