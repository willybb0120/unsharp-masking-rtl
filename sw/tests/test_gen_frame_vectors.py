import os
from gen_frame_vectors import gen_frame_vectors


def test_frame_vectors_written(tmp_path):
    s = str(tmp_path / "s.hex"); g = str(tmp_path / "g.hex")
    h, w = gen_frame_vectors(24, s, g)
    assert (h, w) == (512, 512)
    assert len(open(s).read().split()) == 512 * 512
    assert len(open(g).read().split()) == 512 * 512
