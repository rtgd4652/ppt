"""从实际建筑接线和本机 DDS 生成建筑图标审阅页。"""
import argparse
from collections import Counter
from html import escape
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools/validation'))
from check_mod import parse, scalar, walk


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pillow-dir', type=Path)
    args = parser.parse_args()
    if args.pillow_dir:
        sys.path.insert(0, str(args.pillow_dir.resolve()))
    from PIL import Image

    mod = ROOT / 'mod'
    review = ROOT / 'art/icons/building_review'
    previews = review / 'previews'
    sprites, names = {}, Counter()
    for path in (mod / 'interface').glob('*.gfx'):
        for entry, _ in walk(parse(path.read_text(encoding='utf-8-sig'))):
            if entry.key == 'spriteType' and isinstance(entry.value, list):
                name = scalar(entry.value, 'name')
                names[name] += 1
                sprites[name] = scalar(entry.value, 'texturefile')
    titles = {}
    for path in (mod / 'localisation/simp_chinese').glob('*.yml'):
        titles.update(re.findall(r'^\s*(\w+):\d*\s+"([^"]*)"', path.read_text(encoding='utf-8-sig'), re.M))

    rows = []
    counts = Counter()
    for directory, kind in (('buildings', '行星建筑'), ('starbase_buildings', '星港建筑')):
        for path in sorted((mod / 'common' / directory).glob('*.txt')):
            for entry in parse(path.read_text(encoding='utf-8-sig')):
                if not isinstance(entry.value, list):
                    continue
                icon = scalar(entry.value, 'icon')
                assert icon, entry.key
                sprite = icon if icon.startswith('GFX_') else 'GFX_' + icon
                assert names[sprite] == 1, (entry.key, sprite)
                texture = sprites[sprite]
                assert texture and re.search(r'/aemusa_painted_batch\d+/', texture), (entry.key, texture)
                title = titles.get(entry.key, titles.get('sm_' + entry.key, entry.key))
                rows.append((title, entry.key, kind, texture))
                counts[kind] += 1
    assert len({row[3] for row in rows}) == len(rows), '建筑仍在共享纹理'
    previews.mkdir(parents=True, exist_ok=True)
    cards = []
    for number, (title, key, kind, texture) in enumerate(rows, 1):
        png = previews / f'{key}.png'
        with Image.open(mod / texture) as image:
            rgba = image.convert('RGBA')
            assert image.format == 'DDS' and image.size == (128, 128), texture
            a = rgba.getchannel('A')
            assert a.getextrema()[0] == 0 and a.getextrema()[1] >= 240, texture
            rgba.save(png)
        src = escape(os.path.relpath(png, review).replace(os.sep, '/'))
        cards.append(f'<article id="{number}"><img src="{src}" alt="{escape(title)}" '
                     f'width="128" height="128"><h2>{number:02d} · {escape(title)}</h2>'
                     f'<p>{kind}</p><code>{escape(key)}</code></article>')
    summary = ' · '.join(f'{count} 个{kind}' for kind, count in counts.items())
    html = f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>建筑图标审阅</title>
<style>
*{{box-sizing:border-box}} body{{margin:0;background:#121b23;color:#ecf4fa;font:15px system-ui,sans-serif}}
header,main{{max-width:1440px;margin:auto;padding:24px}} h1{{margin:0}} p{{color:#bdcbd7}}
main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(215px,1fr));gap:12px;padding-top:0}}
article{{padding:14px;background:#1b2934;border:1px solid #334753;border-radius:8px}}
article:target{{border-color:#74e9ef}} img{{display:block;margin:0 auto 12px}}
h2{{font-size:16px;margin:0}} article p{{margin:6px 0}} code{{overflow-wrap:anywhere;color:#a9c4d5;font-size:11px}}
</style>
<header><h1>建筑图标审阅</h1><p>{summary} · 128 × 128</p>
<p>可按编号或建筑名称指出需要调整的地方。</p></header>
<main>{''.join(cards)}</main></html>
"""
    (review / 'index.html').write_text(html, encoding='utf-8')
    print(f'{summary}，共 {len(rows)} 张独立 DDS，均已回读。')


if __name__ == '__main__':
    main()
