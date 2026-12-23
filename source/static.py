# SPDX-License-Identifier: OFL-1.1
"""从可变字体导出独立字重，兼容仅识别传统四种样式的应用"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from blend import STYLES, axis
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont


def export(source, directory, weight):
    font = TTFont(source)
    family = font["name"].getBestFamilyName()
    style = STYLES.get(weight, f"Weight {weight}")
    full = f"{family} {style}"
    ps = f"{family}-{style}".replace(" ", "")
    instantiateVariableFont(font, {"wght": weight}, inplace=True, optimize=False)
    if "STAT" in font:
        del font["STAT"]
    names = font["name"]
    names.removeUnusedNames(font)
    legacy = weight in (400, 700)
    for key, value in {
        1: family if legacy else full,
        2: style if legacy else "Regular",
        3: "1.000;NONE;" + ps,
        4: full,
        6: ps,
        16: family,
        17: style,
        25: None,
    }.items():
        names.removeNames(nameID=key)
        if value:
            names.setName(value, key, 3, 1, 1033)
    os2 = font["OS/2"]
    os2.usWeightClass = weight
    os2.fsSelection = (os2.fsSelection & ~0x60) | (0x20 if weight == 700 else 0x40)
    font["head"].macStyle = (font["head"].macStyle & ~1) | int(weight == 700)
    path = directory / (ps + ".ttf")
    font.save(path)
    print(weight, path, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--weights", nargs="+", type=int)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    a = axis(TTFont(args.font))
    weights = args.weights or [w for w in STYLES if a.minValue <= w <= a.maxValue]
    if not weights or any(not a.minValue <= w <= a.maxValue for w in weights):
        parser.error(f"字重须位于 {a.minValue:g}–{a.maxValue:g}")
    args.directory.mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        tasks = [
            pool.submit(export, args.font, args.directory, w)
            for w in dict.fromkeys(weights)
        ]
        for task in tasks:
            task.result()


if __name__ == "__main__":
    main()
