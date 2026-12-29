# SPDX-License-Identifier: OFL-1.1
"""将 TTF 转为 WOFF2，回读校验字符映射、名称与字重"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import ots
from fontTools.ttLib import TTFont
from fontTools.ttLib.woff2 import compress


def export(path, directory):
    target = directory / path.with_suffix(".woff2").name
    compress(path, target)
    ots.sanitize(str(target), check=True)
    a, b = TTFont(path), TTFont(target)
    assert a.getBestCmap() == b.getBestCmap()
    assert a["name"].getDebugName(6) == b["name"].getDebugName(6)
    assert a["OS/2"].usWeightClass == b["OS/2"].usWeightClass
    for tag in ("fvar", "avar", "gvar", "GDEF", "GPOS", "GSUB"):
        assert a.getTableData(tag) == b.getTableData(tag) if tag in a else tag not in b
    print(target, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("fonts", type=Path, nargs="+")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    args.directory.mkdir(exist_ok=True, parents=True)
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        tasks = [pool.submit(export, path, args.directory) for path in args.fonts]
        for task in tasks:
            task.result()
