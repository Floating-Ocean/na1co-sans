#!/bin/sh
# SPDX-License-Identifier: OFL-1.1
# 从仓库内的两个源字体重建所有格式
set -eu
cd "$(dirname "$0")/.."
python="${PYTHON:-python3}"
cn='source/SourceHanSansCN[wght].ttf'
en='source/EightMileSans[wght].ttf'
vf='variable/Na1coSans[wght].ttf'
"$python" source/blend.py "$cn" "$en" "$vf" --family Na1coSans --hhea 1000 -319 0
"$python" source/verify.py "$cn" "$en" "$vf"
"$python" source/static.py "$vf" ttf
"$python" source/check_static.py "$vf" ttf/*.ttf
"$python" source/webfonts.py webfonts "$vf" ttf/*.ttf
