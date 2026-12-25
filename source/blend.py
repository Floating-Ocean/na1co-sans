# SPDX-License-Identifier: OFL-1.1
"""在构建时把西文字形和字宽映射到中文字体的 wght 轴。"""

import argparse
import re
from pathlib import Path
from statistics import median

from fontTools.misc.fixedTools import floatToFixedToFloat
from fontTools.otlLib.builder import buildStatTable
from fontTools.pens.basePen import BasePen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._f_v_a_r import NamedInstance
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from fontTools.ttLib.tables.TupleVariation import TupleVariation
from fontTools.varLib.instancer import instantiateVariableFont
from fontTools.varLib.models import VariationModel

STYLES = {
    100: "Thin",
    200: "ExtraLight",
    300: "Light",
    400: "Regular",
    500: "Medium",
    600: "SemiBold",
    700: "Bold",
    800: "ExtraBold",
    900: "Black",
}


def set_styles(font):
    """可变字体的命名实例和静态版采用同一套字重名称"""
    a = axis(font)
    weights = {w: s for w, s in STYLES.items() if a.minValue <= w <= a.maxValue}
    if not weights:
        return
    font["fvar"].instances.clear()
    values = []
    for weight, style in weights.items():
        instance = NamedInstance()
        instance.coordinates = {"wght": weight}
        instance.subfamilyNameID = font["name"].addName(style)
        instance.postscriptNameID = font["name"].addName(
            font["name"].getDebugName(6) + "-" + style
        )
        font["fvar"].instances.append(instance)
        values.append(
            {
                "value": weight,
                "name": style,
                "flags": 2 if weight == a.defaultValue else 0,
            }
        )
    buildStatTable(font, [{"tag": "wght", "name": "Weight", "values": values}])
    font["name"].removeUnusedNames(font)


class Outline(BasePen):
    """将二次曲线细分为线段，用多条水平扫描线测量竖笔"""

    def __init__(self, glyphs):
        super().__init__(glyphs)
        self.points = []
        self.edges = []

    def _moveTo(self, pt):
        self.points = [pt]

    def _lineTo(self, pt):
        self.edges.append((self.points[-1], pt))
        self.points.append(pt)

    def _closePath(self):
        self._lineTo(self.points[0])

    def _qCurveToOne(self, ctrl, end):
        start = self.points[-1]
        for i in range(1, 17):
            t = i / 16
            self._lineTo(
                tuple(
                    (1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c
                    for a, b, c in zip(start, ctrl, end)
                )
            )

    def stem(self):
        ys = [p[1] for edge in self.edges for p in edge]
        widths = []
        for k in range(20, 81, 3):
            y = min(ys) + (max(ys) - min(ys)) * k / 100
            xs = sorted(
                x + (u - x) * (y - v) / (z - v)
                for (x, v), (u, z) in self.edges
                if (v <= y < z) or (z <= y < v)
            )
            widths.extend(b - a for a, b in zip(xs[::2], xs[1::2]) if b > a)
        return median(widths)


def measure(font, weight, groups):
    gs = font.getGlyphSet(location={"wght": weight})
    cmap = font.getBestCmap()

    def sample(char):
        pen = Outline(gs)
        gs[cmap[ord(char)]].draw(pen)
        return pen.stem() * 1000 / font["head"].unitsPerEm

    return median(median(sample(c) for c in group) for group in groups)


def axis(font):
    if (
        not all(t in font for t in ("glyf", "gvar", "fvar"))
        or len(font["fvar"].axes) != 1
    ):
        raise ValueError("需要仅含 wght 轴的可变 TrueType 字体")
    a = font["fvar"].axes[0]
    if a.axisTag != "wght":
        raise ValueError("缺少 wght 轴")
    return a


def calibrate(cn, en, lo, hi, default, scale=1.15, ratio=1.15):
    weights = sorted(set(range(int(lo), int(hi) + 1, 25)) | {default, int(hi)})
    a = axis(en)
    candidates = sorted(
        set(range(int(a.minValue), int(a.maxValue) + 1, 5)) | {int(a.maxValue)}
    )
    samples = {
        v: scale * measure(en, v, ["HEFIN", "hilnu", "0689"]) for v in candidates
    }
    rows = []
    previous = min(candidates)
    for w in weights:
        width = measure(cn, w, ["日田目口", "山中川门", "工十王正"])
        v = min(
            (k for k in candidates if k >= previous),
            key=lambda k: abs(samples[k] - ratio * width),
        )
        previous = v
        rows.append(
            (w, v, round(width, 2), round(samples[v], 2), round(samples[v] / width, 3))
        )
    return rows


def snapshot(gs, name, scale, dy, space):
    src = gs[name]
    pen = TTGlyphPen(None)
    rec = DecomposingRecordingPen(gs)
    src.draw(rec)
    rec.replay(TransformPen(pen, (scale, 0, 0, scale, 0, dy)))
    glyph = pen.glyph()
    glyph.recalcBounds(None)
    advance = round(space if space is not None else src.width * scale)
    pts = GlyphCoordinates(getattr(glyph, "coordinates", []))
    pts.extend([(0, 0), (advance, 0), (0, 0), (0, 0)])
    return glyph, pts


def merge(cn, en, rows, args):
    # 在中文 avar 映射后的坐标构建西文增量，避免再次套用中文非线性曲线
    coords = [
        floatToFixedToFloat(cn.normalizeLocation({"wght": w})["wght"], 14)
        for w, *_ in rows
    ]
    model = VariationModel([{"wght": x} if x else {} for x in coords])
    masters = [en.getGlyphSet(location={"wght": v}) for _, v, *_ in rows]
    upm = cn["head"].unitsPerEm
    scale = args.scale * upm / en["head"].unitsPerEm
    dy = cn["hhea"].ascent - scale * en["hhea"].ascent + args.shift * upm
    cmap = en.getBestCmap()
    base = dict(cn.getBestCmap())
    order = list(cn.getGlyphOrder())
    if not all(c in cmap for c in range(32, 127)):
        raise ValueError("西文字体缺少基本 ASCII 字形")
    for code, src in sorted(cmap.items()):
        if not (
            32 <= code <= 126
            or 160 <= code <= 0x24F
            or code in (0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x2026)
        ):
            continue
        name = f"blend{code:04X}"
        if name in cn["glyf"]:
            raise ValueError(name)
        space = args.space * upm if code in (32, 160) else None
        data = [snapshot(gs, src, scale, dy, space) for gs in masters]
        glyph = data[model.reverseMapping[0]][0]
        for g, _ in data:
            if (getattr(g, "endPtsOfContours", []), getattr(g, "flags", [])) != (
                getattr(glyph, "endPtsOfContours", []),
                getattr(glyph, "flags", []),
            ):
                raise ValueError(f"字形不兼容 U+{code:04X}")
        deltas = model.getDeltas([p for _, p in data])
        cn["glyf"][name] = glyph
        order.append(name)
        cn["hmtx"][name] = (int(deltas[0][-3][0]), glyph.xMin)
        if "vmtx" in cn:
            cn["vmtx"][name] = (upm, cn["vhea"].ascent - glyph.yMax)
        cn["gvar"].variations[name] = [
            TupleVariation(support, [(round(x), round(y)) for x, y in d])
            for support, d in zip(model.supports[1:], deltas[1:])
            if any(x or y for x, y in d)
        ]
        for table in cn["cmap"].tables:
            if table.isUnicode() and table.format in (4, 12):
                table.cmap[code] = name
    if len(order) > 65535:
        raise ValueError("合并后超出 TrueType 字形数量上限")
    cn.setGlyphOrder(order)
    # 轮廓和前进宽度均由 gvar 提供，不保留旧的字宽索引
    for tag in ("HVAR", "VVAR", "DSIG"):
        if tag in cn:
            del cn[tag]
    assert set(base) <= set(cn.getBestCmap())
    return len(order)


def rename(f, en, family):
    sources = [
        t["name"].getDebugName(16) or t["name"].getDebugName(1) or "" for t in (f, en)
    ]
    names = f["name"]
    ps = family.replace(" ", "")
    copyright_text = "\n".join(t["name"].getDebugName(0) or "" for t in (f, en))
    # 部分字体的默认实例和 STAT 共用旧的子族名，改名时需保留实例标签
    if names.getDebugName(17):
        old_id = names.addName(names.getDebugName(17))
        for instance in f["fvar"].instances:
            if instance.subfamilyNameID == 17:
                instance.subfamilyNameID = old_id
        if "STAT" in f and f["STAT"].table.AxisValueArray:
            for record in f["STAT"].table.AxisValueArray.AxisValue:
                if record.ValueNameID == 17:
                    record.ValueNameID = old_id
    for i in [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 16, 17, 18, 20, 21, 22, 25]:
        names.removeNames(nameID=i)
    fields = {
        0: copyright_text,
        1: family,
        2: "Regular",
        3: "1.000;NONE;" + ps,
        4: family,
        5: "Version 1.000",
        6: ps,
        16: family,
        17: "Regular",
        25: ps,
        10: "Combined variable typeface. Original designs: " + ", ".join(sources),
    }
    for inst in f["fvar"].instances:
        if inst.postscriptNameID != 65535:
            names.removeNames(nameID=inst.postscriptNameID)
            fields[inst.postscriptNameID] = (
                ps + "-" + str(int(inst.coordinates["wght"]))
            )
    for i, v in fields.items():
        names.setName(v, i, 3, 1, 1033)
    f["OS/2"].achVendID = "NONE"
    f["head"].fontRevision = 1.0


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("chinese", type=Path)
    p.add_argument("latin", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--family", default="Na1coSans")
    p.add_argument("--ratio", type=float, default=1.15)
    p.add_argument("--scale", type=float, default=1.15)
    p.add_argument("--shift", type=float, default=-0.02)
    p.add_argument("--space", type=float, default=0.24)
    p.add_argument("--hhea", type=int, nargs=3, metavar=("ASCENT", "DESCENT", "GAP"))
    args = p.parse_args()
    if (
        not re.fullmatch("[A-Za-z][A-Za-z0-9 ]{1,45}", args.family)
        or min(args.scale, args.ratio, args.space) <= 0
    ):
        p.error("请检查字体名、比例和空格宽度")
    if args.output.suffix.lower() != ".ttf":
        p.error("输出路径应为 .ttf")
    if args.output.resolve() in (args.chinese.resolve(), args.latin.resolve()):
        p.error("不能覆盖输入字体")
    cn, en = TTFont(args.chinese), TTFont(args.latin)
    a, b = axis(cn), axis(en)
    lo = max(a.minValue, b.minValue)
    hi = min(a.maxValue, b.maxValue)
    if lo >= hi:
        p.error("两种字体没有公共的连续字重区间")
    if (lo, hi) != (a.minValue, a.maxValue):
        instantiateVariableFont(cn, {"wght": (lo, hi)}, inplace=True)
    if not lo.is_integer() or not hi.is_integer():
        p.error("仅支持整数字重边界")
    default = int(max(lo, min(400, hi)))
    rows = calibrate(cn, en, lo, hi, default, args.scale, args.ratio)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if axis(cn).defaultValue != default:
        instantiateVariableFont(
            cn, {"wght": (lo, default, hi)}, inplace=True, optimize=False
        )
    print(merge(cn, en, rows, args), "glyphs", flush=True)
    # 混排时仍用源字体的升部定位西文，合并后再设置输出行距
    if args.hhea:
        h = cn["hhea"]
        h.ascent, h.descent, h.lineGap = args.hhea
    rename(cn, en, args.family)
    set_styles(cn)
    cn.save(args.output)


if __name__ == "__main__":
    main()
