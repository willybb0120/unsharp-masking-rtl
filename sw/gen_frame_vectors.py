import os
from usm.image_io import load_gray, to_hex
from usm.fixed_model import unsharp_fixed


def gen_frame_vectors(k_q44: int, stream_path: str, gold_path: str):
    here = os.path.dirname(os.path.abspath(__file__))
    img = load_gray(os.path.join(here, "images", "cameraman.png"))
    out = unsharp_fixed(img, k_q44 / 16.0, k_frac_bits=4,
                        blur_frac_bits=0, rounding=True)
    for path in (stream_path, gold_path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
    open(stream_path, "w").write(to_hex(img))
    open(gold_path, "w").write(to_hex(out))
    return img.shape


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    v = os.path.join(here, "..", "rtl", "tb", "vectors")
    gen_frame_vectors(24, os.path.join(v, "frame_stream.hex"),
                          os.path.join(v, "frame_gold.hex"))
    print("wrote frame_stream.hex / frame_gold.hex (k=1.5)")
