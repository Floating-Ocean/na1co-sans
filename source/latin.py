# SPDX-License-Identifier: OFL-1.1
"""把 Eight Mile Sans 的字偶距映射到合并字体的字重轴。"""

from collections import defaultdict

from fontTools.otlLib import builder as ot
from fontTools.varLib.builder import buildVarData, buildVarDevTable, buildVarRegion
from fontTools.varLib.models import piecewiseLinearMap
from fontTools.varLib.varStore import NO_VARIATION_INDEX, VarStoreInstancer

# 按轮廓净距实测的调整下限（千分之一 em）。900 以上字宽不变，笔画仍在加粗。
KERN_LIMITS = {
    ("&", "AÀÁÂÃÄÅĀĂĄǍÆX"): {250: -74, 400: -68, 700: -50, 900: -44, 1000: -32},
    ("&", "Z"): {900: -60, 1000: -48},
    ("K", "X"): {500: -74, 700: -70, 900: -65, 1000: -48},
    ("Ą", "j"): {250: 120, 400: 124, 700: 132, 900: 132, 1000: 144},
    ("YÝŶŸ", "ēō"): {500: -180, 700: -156, 900: -145, 1000: -136},
    ("TŤȚYÝŶŸ", "řþ"): {400: -140, 600: -110, 900: -104, 1000: -90},
}


def kern_features(layout):
    for record in layout.FeatureList.FeatureRecord:
        if record.FeatureTag == "kern":
            yield record.Feature


def class_pairs(table, names, limits, singles, convert):
    left, right = defaultdict(list), defaultdict(list)
    for g in table.Coverage.glyphs:
        if g in names:
            left[table.ClassDef1.classDefs.get(g, 0)].append(names[g])
    for g, j in table.ClassDef2.classDefs.items():
        if g in names:
            right[j].append(names[g])

    # 仅把可能碰撞的成员提为单独字对，已有的单独规则优先。
    for a, b in limits:
        j = table.ClassDef2.classDefs.get(b)
        if j and a in table.Coverage.glyphs:
            i = table.ClassDef1.classDefs.get(a, 0)
            singles.setdefault((a, b), table.Class1Record[i].Class2Record[j].Value1)
    return {
        (tuple(first), tuple(second)): convert(
            table.Class1Record[i].Class2Record[j].Value1
        )
        for i, first in left.items()
        for j, second in right.items()
    }


def add_kerning(cn, en, names, coords, rows, scale):
    source = en["GDEF"].table.VarStore
    samples = [
        VarStoreInstancer(source, en["fvar"].axes, en.normalizeLocation({"wght": w}))
        for *_, w in rows
    ]
    store = cn["GDEF"].table.VarStore
    items = {}
    default = coords.index(0)
    cmap = en.getBestCmap()
    unit = cn["head"].unitsPerEm / 1000
    limits = {
        (cmap[ord(a)], cmap[ord(b)]): curve
        for (left, right), curve in KERN_LIMITS.items()
        for a in left
        for b in right
        if cmap.get(ord(a)) in names and cmap.get(ord(b)) in names
    }

    def convert(value, pair=None):
        device = getattr(value, "XAdvDevice", None)
        index = (
            (device.StartSize << 16) | device.EndSize if device else NO_VARIATION_INDEX
        )
        values = [round((value.XAdvance + sample[index]) * scale) for sample in samples]
        if pair in limits:
            curve = limits[pair]
            for i, (w, *_) in enumerate(rows):
                values[i] = max(values[i], round(piecewiseLinearMap(w, curve) * unit))
        base = values.pop(default)
        deltas = tuple(v - base for v in values)
        result = ot.buildValue({"XAdvance": base})
        if any(deltas):
            inner = items.setdefault(deltas, len(items))
            result.XAdvDevice = buildVarDevTable((len(store.VarData) << 16) | inner)
        return result, None

    glyphs = cn.getReverseGlyphMap()
    src, dst = en["GPOS"].table, cn["GPOS"].table
    indices = {i for f in kern_features(src) for i in f.LookupListIndex}
    for index in sorted(indices):
        lookup = src.LookupList.Lookup[index]
        tables, singles = [], {}
        for table in lookup.SubTable:
            if table.ValueFormat1 not in (4, 68) or table.ValueFormat2:
                raise ValueError("仅支持水平前进宽度字偶距")
            if table.Format == 1:
                for a, group in zip(table.Coverage.glyphs, table.PairSet):
                    for p in group.PairValueRecord:
                        if a in names and p.SecondGlyph in names:
                            singles.setdefault((a, p.SecondGlyph), p.Value1)
            else:
                pairs = class_pairs(table, names, limits, singles, convert)
                if pairs:
                    tables.append(ot.buildPairPosClassesSubtable(pairs, glyphs))
        pairs = {
            (names[a], names[b]): convert(v, (a, b)) for (a, b), v in singles.items()
        }
        tables = ot.buildPairPosGlyphs(pairs, glyphs) + tables
        if not tables:
            continue
        i = len(dst.LookupList.Lookup)
        dst.LookupList.Lookup.append(ot.buildLookup(tables, lookup.LookupFlag))
        dst.LookupList.LookupCount += 1
        for feature in kern_features(dst):
            if i not in feature.LookupListIndex:
                feature.LookupListIndex.append(i)
                feature.LookupCount += 1

    # 追加相邻采样点间的插值区间，保留原有 GDEF 索引。
    if items:
        regions = store.VarRegionList
        first = len(regions.Region)
        supports = zip([coords[0]] + coords, coords, coords[1:] + [coords[-1]])
        regions.Region.extend(
            buildVarRegion({"wght": s}, ["wght"]) for s in supports if s[1] != 0
        )
        regions.RegionCount = len(regions.Region)
        store.VarData.append(buildVarData(range(first, regions.RegionCount), items))
        store.VarDataCount = len(store.VarData)
