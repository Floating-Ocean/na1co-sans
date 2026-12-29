# Na1coSans

用思源黑体和 Eight Mile Sans 做的一款中西文混排字体。

![Na1coSans 字体样张。凌晨 3 点的海，Ocean at 03:00。下方是从 300 到 900 的七档字重对比。](source/specimen.png)

[可变 TTF](variable/Na1coSans%5Bwght%5D.ttf) · [静态 TTF](ttf/) · [网页版 WOFF2](webfonts/)

最初挑字体时，我们都很喜欢这个 **3**。可把它放进「第3名」里，数字就显得小了一圈，位置也偏低。后来排版代码里陆续加了对数字、百分号、下划线的特殊处理。既然每次画榜单都得调一遍，干脆把这些调整做进字体里。

名字是把 Ocean 倒过来写，再把中间的 e 换成 qwedc001 里的 1。

## 做了哪些调整

西文字母和数字放大了 15%，再上下挪一点，让它们和汉字看起来一样高。空格留了 0.24 em。

字重更麻烦些。按固定比例搭配，粗体看着挺好，换到细体，「第3名」里的 3 就特别抢眼。现在以 OPPOSans 为参照，用一组汉字、字母和数字量笔画粗细，给每档中文找一个合适的西文字重。

西文字偶距随字重变化。Regular 的 `WA` 收紧 0.10 em，`ff`、`fi` 等字母仍分开排印。

最细的 250 档，西文已经用到 Eight Mile Sans 的下限，仍然稍粗。目前只有直立体，也没有移植西文字体的连字和组合附标定位规则。

## 使用

支持可变字体的应用直接装 [Na1coSans\[wght\].ttf](variable/Na1coSans%5Bwght%5D.ttf)，字重范围 **250–1000**，默认 400。[静态版](ttf/) 从 Light（300）到 Black（900），每 100 一档。250、350、550 等字重可直接用可变版设置。

网页上，把[可变版 WOFF2](webfonts/Na1coSans%5Bwght%5D.woff2) 放到站点的 `/fonts/` 目录。

```css
@font-face {
  font-family: "Na1coSans";
  src: url("/fonts/Na1coSans[wght].woff2") format("woff2");
  font-weight: 250 1000;
  font-display: swap;
}

body { font-family: "Na1coSans", sans-serif; }
```

## 构建

源字体和脚本都在 [source/](source/)。以下命令在仓库根目录执行，使用 Python 3.12。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r source/requirements.txt
PYTHON=.venv/bin/python sh source/build.sh
```

[构建脚本](source/build.sh) 用 FontTools 合并字形、生成可变字体和 7 个静态字重，再用 Brotli 压缩成 WOFF2。构建时会用 OpenType Sanitizer、HarfBuzz 和 Pillow 检查字体。想换一组字体试试，可以从 [blend.py](source/blend.py) 入手。

下面两条命令分别重画首页样张和生成离线试排页 `build/Na1coSans.html`。

```sh
.venv/bin/python source/specimen.py
.venv/bin/python source/preview.py 'variable/Na1coSans[wght].ttf' OFL.txt
```

## Credits & License

中文来自 Adobe 的 [思源黑体 CN](https://github.com/adobe-fonts/source-han-sans)。西文字母、数字和部分标点来自 Eight Mile Services Ltd 的 [Eight Mile Sans](https://github.com/IbiliAze/eight-mile-sans)，它由 Rodrigo Fuenzalida 设计的 [Outfit](https://github.com/Outfitio/Outfit-Fonts) 修改而来。

Na1coSans 字体和本项目的构建脚本按 [SIL Open Font License 1.1](OFL.txt) 发布。上游许可见[思源黑体](source/OFL-CJK.txt)和 [Eight Mile Sans](source/OFL-Latin.txt)。
