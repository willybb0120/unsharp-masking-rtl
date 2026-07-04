import numpy as np
from usm.image_io import save_gray, load_gray, to_hex, from_hex


def test_hex_roundtrip():
    img = np.array([[0, 15, 255], [16, 128, 240]], dtype=np.uint8)
    text = to_hex(img)
    lines = text.strip().split("\n")
    assert lines[0] == "00" and lines[1] == "0f" and lines[2] == "ff"
    back = from_hex(text, height=2, width=3)
    assert np.array_equal(back, img)


def test_save_load_roundtrip(tmp_path):
    img = np.random.randint(0, 256, size=(8, 8), dtype=np.uint8)
    path = str(tmp_path / "t.png")
    save_gray(path, img)
    back = load_gray(path)
    assert np.array_equal(back, img)
