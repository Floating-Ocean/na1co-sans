# SPDX-License-Identifier: OFL-1.1
"""检查静态版的命名、字重、字符映射和排版宽度"""

import argparse
from pathlib import Path

import ots
import uharfbuzz as hb
from blend import measure
from fontTools.ttLib import TTFont
from PIL import ImageFont
from verify import kerning


def check(source, paths):
    variable = TTFont(source)
    metrics = ("ascent", "descent", "lineGap")
    family = variable["name"].getBestFamilyName()
    ref = hb.Font(hb.Face(source.read_bytes()))
    used = set()
    for path in paths:
        ots.sanitize(str(path), check=True)
        f = TTFont(path)
        for field in metrics:
            assert getattr(f["hhea"], field) == getattr(variable["hhea"], field), path
        w = f["OS/2"].usWeightClass
        assert w not in used, path
        used.add(w)
        assert not set(f.keys()).intersection(
            {"gvar", "fvar", "avar", "HVAR", "VVAR", "MVAR"}
        ), path
        assert f.getBestCmap() == variable.getBestCmap(), path
        assert f["name"].getBestFamilyName() == family, path
        assert f["name"].getDebugName(6) == path.stem, path
        assert f["name"].getDebugName(0) == variable["name"].getDebugName(0), path
        assert bool(f["OS/2"].fsSelection & 32) == (w == 700), path
        assert (
            ImageFont.truetype(str(path), 60).getmask("第3名 李华 LiHua_03").getbbox()
        )
        ref.set_variations({"wght": w})
        face = hb.Font(hb.Face(path.read_bytes()))
        assert face.face.glyph_count == ref.face.glyph_count
        error = max(
            abs(face.get_glyph_h_advance(i) - ref.get_glyph_h_advance(i))
            for i in range(ref.face.glyph_count)
        )
        print(path.name, w, error)
        assert error <= 1, path
        for text in ("中WA", "AV", "To", "office waffle fjord little", "&A", "KX"):
            assert kerning(face, text) == kerning(ref, text), (path, text)
        for sample in ("日田目口", "HEFIN", "0123456789"):
            width = measure(f, w, [sample])
            assert abs(width - measure(variable, w, [sample])) < 3, (path, sample)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path)
    parser.add_argument("static", type=Path, nargs="+")
    args = parser.parse_args()
    check(args.font, args.static)
