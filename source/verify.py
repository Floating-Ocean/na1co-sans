# SPDX-License-Identifier: OFL-1.1
"""检查合并字体的轴、字符覆盖、原字宽、插值和选定字形"""

import argparse
import itertools
from pathlib import Path

import ots
import uharfbuzz as hb
from blend import STYLES, axis, calibrate, han_weight, has_weight_curve, measure
from fontTools.ttLib import TTFont
from PIL import ImageFont


def kerning(font, text, **features):
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, features)
    glyphs = [g.codepoint for g in buf.glyph_infos]
    assert glyphs == [font.get_nominal_glyph(ord(c)) for c in text], text
    return sum(p.x_advance for p in buf.glyph_positions) - sum(
        font.get_glyph_h_advance(g) for g in glyphs
    )


def check(chinese, latin, output, scale, ratio):
    c, l, f = [TTFont(path) for path in (chinese, latin, output)]
    lo = int(max(axis(c).minValue, axis(l).minValue))
    source_hi = int(min(axis(c).maxValue, axis(l).maxValue))
    calibrated = has_weight_curve(c, lo, source_hi)
    hi = 1000 if calibrated else source_hi
    assert (axis(f).minValue, axis(f).maxValue) == (lo, hi)
    assert set(c.getBestCmap()) <= set(f.getBestCmap())
    assert all(
        f.getGlyphID(f.getBestCmap()[cp]) >= len(c.getGlyphOrder())
        for cp in range(32, 127)
    )
    ots.sanitize(str(output), check=True)
    base, font = [hb.Font(hb.Face(path.read_bytes())) for path in (chinese, output)]
    rows = calibrate(c, l, lo, source_hi, int(axis(f).defaultValue), scale, ratio)
    matched = [r[1] for r in rows]
    assert matched == sorted(matched)
    assert [rows[i][0] for i in (0, -1)] == [lo, hi]
    assert {
        i.coordinates["wght"]: f["name"].getDebugName(i.subfamilyNameID)
        for i in f["fvar"].instances
    } == {w: s for w, s in STYLES.items() if lo <= w <= hi}
    widths = []
    for w in range(lo, hi + 1):
        font.set_variations({"wght": w})
        buf = hb.Buffer()
        buf.add_str("第3名 李华 LiHua_03 通过率 35.29%")
        buf.guess_segment_properties()
        hb.shape(font, buf)
        assert all(g.codepoint for g in buf.glyph_infos), w
        widths.append(sum(p.x_advance for p in buf.glyph_positions))
    max_change = max(abs(a - b) for a, b in itertools.pairwise(widths))
    print("axis", lo, hi, "steps", len(widths), "largest change", max_change)
    print("codepoints", len(f.getBestCmap()))
    assert max_change < f["head"].unitsPerEm / 20
    probe = ImageFont.truetype(str(output), 100)
    for w in sorted({lo, hi, int(axis(f).defaultValue), (lo + hi) // 2, lo + 1}):
        probe.set_variation_by_axes([w])
        assert probe.getmask("第3名 LiHua_03").getbbox()
        base.set_variations({"wght": han_weight(w) if calibrated else w})
        font.set_variations({"wght": w})
        for attr in ("get_glyph_h_advance", "get_glyph_v_advance"):
            x, y = getattr(base, attr), getattr(font, attr)
            error = max(abs(x(i) - y(i)) for i in range(base.face.glyph_count))
            print(w, attr, error)
            assert error <= 2
    source = hb.Font(hb.Face(latin.read_bytes()))
    factor = scale * font.face.upem / source.face.upem
    for w, _, expected_cn, expected_en, spacing in rows:
        font.set_variations({"wght": w})
        source.set_variations({"wght": spacing})
        for pair in ("WA", "AV", "To", "AC", "ÀV", ".@", "ff", "fi", "fj", "fl", "tt"):
            expected = kerning(source, pair, liga=False) * factor
            assert abs(kerning(font, pair) - round(expected)) <= 1, (w, pair)
        assert kerning(font, "中WA") == kerning(font, "WA") < 0
        assert kerning(font, "WA", kern=False) == kerning(font, "HH A A 第3名") == 0
        if w == 1000:
            for pair in ("&A", "&X", "KX", "Yē", "Tř", "Ąj"):
                assert kerning(font, pair) > kerning(source, pair) * factor, pair
        cn = measure(f, w, ["日田目口", "山中川门", "工十王正"])
        en = measure(f, w, ["HEFIN", "hilnu", "0689"])
        print(w, round(cn, 2), round(en, 2), round(en / cn, 3))
        assert abs(cn - expected_cn) < 3
        assert abs(en - expected_en) < 3


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ["chinese", "latin", "output"]:
        parser.add_argument(name, type=Path)
    parser.add_argument("--scale", type=float, default=1.15)
    parser.add_argument("--ratio", type=float, default=1.15)
    check(**vars(parser.parse_args()))
