"""从实际接线和本机 DDS 生成建筑或科技图标审阅页。"""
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
    parser.add_argument('--technology', action='store_true', help='生成科技图标总览')
    args = parser.parse_args()
    if args.pillow_dir:
        sys.path.insert(0, str(args.pillow_dir.resolve()))
    from PIL import Image

    mod = ROOT / 'mod'
    subject = '科技' if args.technology else '建筑'
    review = ROOT / 'art/icons' / ('technology_review' if args.technology else 'building_review')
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
    directories = (('technology', '公共科技'),) if args.technology else (
        ('buildings', '行星建筑'), ('starbase_buildings', '星港建筑'))
    areas = {'engineering': '工程学', 'physics': '物理学', 'society': '社会学'}
    for directory, kind in directories:
        for path in sorted((mod / 'common' / directory).glob('*.txt')):
            for entry in parse(path.read_text(encoding='utf-8-sig')):
                if not isinstance(entry.value, list) or (args.technology and not entry.key.startswith('tech_')):
                    continue
                icon = scalar(entry.value, 'icon')
                assert icon, entry.key
                sprite = icon if icon.startswith('GFX_') else 'GFX_' + icon
                assert names[sprite] == 1, (entry.key, sprite)
                texture = sprites[sprite]
                assert texture and (args.technology or re.search(r'/aemusa_painted_batch\d+/', texture)), (entry.key, texture)
                title = titles.get(entry.key, titles.get('sm_' + entry.key, entry.key))
                group = kind
                area = areas.get(scalar(entry.value, 'area'), '')
                if args.technology and path.name == 'aemusa_legacy_technology.txt':
                    group = '兼容科技'
                elif args.technology and entry.key.startswith('tech_aemusa_'):
                    group = '个人科技'
                rows.append((title, entry.key, group, texture, area))
                counts[group] += 1
    assert len({row[3] for row in rows}) == len(rows), f'{subject}仍在共享纹理'
    if args.technology:
        order = {'公共科技': 0, '个人科技': 1, '兼容科技': 2}
        rows.sort(key=lambda row: (order[row[2]], row[4], row[0]))
    previews.mkdir(parents=True, exist_ok=True)
    cards = []
    for number, (title, key, kind, texture, area) in enumerate(rows, 1):
        png = previews / f'{key}.png'
        with Image.open(mod / texture) as image:
            rgba = image.convert('RGBA')
            assert image.format == 'DDS' and image.size == (128, 128), texture
            a = rgba.getchannel('A')
            assert a.getextrema()[0] == 0 and a.getextrema()[1] >= 240, texture
            rgba.save(png)
        src = escape(os.path.relpath(png, review).replace(os.sep, '/'))
        label = f'{kind} · {area}' if args.technology and area else kind
        cards.append(f'<article id="{number}"><img src="{src}" alt="{escape(title)}" '
                     f'width="128" height="128"><h2>{number:02d} · {escape(title)}</h2>'
                     f'<p>{label}</p><code>{escape(key)}</code></article>')
    summary = ' · '.join(f'{count} 个{kind}' for kind, count in counts.items())
    search = ''
    search_script = ''
    if args.technology:
        search = '<label for="query">筛选科技</label> <input id="query" type="search" placeholder="编号、名称或领域">'
        search_script = """<script>
const query = document.getElementById('query');
const cards = document.querySelectorAll('article');
query.addEventListener('input', () => {
  const term = query.value.trim().toLowerCase();
  for (const card of cards) card.hidden = !card.textContent.toLowerCase().includes(term);
});
</script>"""
    html = f"""<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{subject}图标审阅</title>
<style>
*{{box-sizing:border-box}} body{{margin:0;background:#121b23;color:#ecf4fa;font:15px system-ui,sans-serif}}
header,main{{max-width:1440px;margin:auto;padding:24px}} h1{{margin:0}} p{{color:#bdcbd7}}
main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(215px,1fr));gap:12px;padding-top:0}}
article{{padding:14px;background:#1b2934;border:1px solid #334753;border-radius:8px}}
article:target{{border-color:#74e9ef}} img{{display:block;margin:0 auto 12px}}
h2{{font-size:16px;margin:0}} article p{{margin:6px 0}} code{{overflow-wrap:anywhere;color:#a9c4d5;font-size:11px}}
input{{background:#1b2934;color:#ecf4fa;border:1px solid #628092;border-radius:6px;padding:8px 10px}}
</style>
<header><h1>{subject}图标审阅</h1><p>{summary} · 128 × 128</p>
<p>可按编号或{subject}名称指出需要调整的地方。</p>{search}</header>
<main>{''.join(cards)}</main>{search_script}</html>
"""
    (review / 'index.html').write_text(html, encoding='utf-8')
    print(f'{summary}，共 {len(rows)} 张独立 DDS，均已回读。')


if __name__ == '__main__':
    main()
