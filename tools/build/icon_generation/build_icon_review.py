"""生成首批六图的本地对照页与消费者清单；仅读取既有图片，不重绘或改运行注册。"""
import argparse
from collections import Counter
import html
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'art/icons/painted_batch01'
sys.path.insert(0, str(ROOT / 'tools/validation'))
from check_mod import parse, scalar, walk


def relative_url(path):
    return quote(Path(os.path.relpath(path, OUT)).as_posix(), safe='/')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    args_parser = argparse.ArgumentParser(description=__doc__)
    args_parser.add_argument('--pillow-dir', type=Path)
    args = args_parser.parse_args()
    if args.pillow_dir:
        sys.path.insert(0, str(args.pillow_dir.resolve()))
    from PIL import Image
    manifest = json.loads((OUT / 'installation.json').read_text(encoding='utf-8'))
    assets = {row['target_gfx']: dict(row, consumers=[]) for row in manifest['assets']}
    localizations = {}
    for path in sorted((ROOT / 'mod/localisation/simp_chinese').glob('*.yml')):
        localizations.update(re.findall(r'^\s+([^\s:]+):\d*\s+"(.*)"$', path.read_text(encoding='utf-8-sig'), re.M))

    def title(key):
        value = localizations.get(key, key)
        for _ in range(5):
            expanded = re.sub(r'\$([^$]+)\$', lambda m: localizations.get(m[1], m[0]), value)
            if expanded == value:
                break
            value = expanded
        return value

    # 扫描实际定义，按最外层游戏对象归属；同一对象多次使用只计一次。
    for path in sorted((ROOT / 'mod/common').rglob('*.txt')):
        category = path.relative_to(ROOT / 'mod/common').parts[0]
        for definition in parse(path.read_text(encoding='utf-8-sig')):
            if not isinstance(definition.value, list):
                continue
            object_key = scalar(definition.value, 'key') or definition.key
            found = {}
            for field, _ in walk(definition.value):
                if field.key == 'icon' and isinstance(field.value, str):
                    key = field.value if field.value.startswith('GFX_') else 'GFX_' + field.value
                    if key in assets:
                        found[key] = ('explicit_icon', field.line)
            # 此处仅确认定义key与已注册sprite的默认对应，不把源码匹配写成实机显示通过。
            implicit = 'GFX_' + object_key
            if (category in {'ascension_perks', 'buildings', 'technology'}
                    and scalar(definition.value, 'icon') is None and implicit in assets):
                found[implicit] = ('implicit_key_match', definition.line)
            for key, (method, line) in found.items():
                assets[key]['consumers'].append(dict(key=object_key, title=title(object_key),
                    category=category, lookup=method, file=path.relative_to(ROOT).as_posix(), line=line))

    cards = []
    for key, row in assets.items():
        old_png = (ROOT / row['preserved_legacy_texture']).with_suffix('.png')
        new_png = ROOT / row['source_png']
        for png, dds in ((old_png, ROOT / row['preserved_legacy_texture']), (new_png, ROOT / row['target'])):
            with Image.open(png) as p, Image.open(dds) as d:
                assert p.size == d.size == tuple(row['size'])
                assert p.convert('RGBA').tobytes() == d.convert('RGBA').tobytes()
        registration = ROOT / row['registration']
        matching = [e.value for e, _ in walk(parse(registration.read_text(encoding='utf-8')))
                    if e.key == 'spriteType' and scalar(e.value, 'name') == key]
        assert len(matching) == 1
        assert scalar(matching[0], 'texturefile') == Path(row['target']).relative_to('mod').as_posix()
        assert row['consumers'], key
        row['legacy_preview'] = old_png.relative_to(ROOT).as_posix()
        row['preview_matches_both_runtime_textures'] = True
        group = '飞升' if key.startswith('GFX_ap_') else '建筑' if key.startswith('GFX_building_') else '科技'
        row['group'] = group
        summary = ''.join('<li><span>' + html.escape(c['title']) + '</span><small>'
                          + html.escape(c['key']) + ' · '
                          + ('显式引用' if c['lookup'] == 'explicit_icon' else '默认键匹配')
                          + '</small></li>' for c in row['consumers'])
        size = row['size'][0]
        note = ('黑门暗面仍有晶片／碎片感，128像素细节可继续收敛。' if 'black_gate' in key
                else '64像素轮廓仍需正式评审，当前保持候选。' if group == '飞升'
                else '绘画方向已有正向反馈，具体外观仍待确认。')
        cards.append(f'''<article data-group="{group}">
<header><h2>{html.escape(row['title'])}</h2><span>{group} · {size}×{size}</span></header>
<div class="comparison"><figure><div class="well"><img src="{relative_url(old_png)}" width="{size}" height="{size}" alt="{html.escape(row['title'])}旧占位图"></div><figcaption>旧占位</figcaption></figure>
<figure><div class="well"><img src="{relative_url(new_png)}" width="{size}" height="{size}" alt="{html.escape(row['title'])}当前绘画候选"></div><figcaption>当前候选</figcaption></figure></div>
<p>{note}</p><details><summary>查看 {len(row['consumers'])} 个使用对象</summary><ul>{summary}</ul>
<p class="technical">{html.escape(key)}</p></details></article>''')
    report = dict(batch='painted_batch01', unique_icon_targets=len(assets),
                  mapped_consumer_references=sum(len(a['consumers']) for a in assets.values()),
                  lookup_scope='explicit icon fields and implicit key matches in mod/common; runtime not verified',
                  new_images_generated=0, runtime_status='pending', assets=list(assets.values()))
    (OUT / 'consumer_map.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    page = '''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file:; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>首批六张图标 · 本地对照</title><style>
*{box-sizing:border-box}body{margin:0;background:#101a26;color:#eaf0f5;font:16px/1.55 'Microsoft YaHei',sans-serif}
main{max-width:1240px;margin:auto;padding:32px 24px 56px}h1{font-size:30px;margin:0 0 10px}h2{font-size:19px;margin:0}
p{color:#b5c5d6}nav{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:24px 0}
button{font:inherit;color:inherit;background:#203146;border:1px solid #4a617a;border-radius:7px;padding:7px 14px;cursor:pointer}
button[aria-pressed=true]{background:#3d5980;border-color:#9bbbe1}.spacer{flex:1}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(360px,1fr));gap:20px}
article{background:#172536;border:1px solid #34475c;border-radius:12px;padding:20px}
article header{display:flex;justify-content:space-between;gap:12px;align-items:baseline}header span{font-size:13px;color:#aabfd4;white-space:nowrap}
.comparison{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:18px}figure{margin:0;text-align:center}
.well{min-height:180px;display:flex;align-items:center;justify-content:center;background:#0d1724;border-radius:8px;overflow:auto}
.well img{object-fit:contain;flex:none}body.light .well{background:#e4e9ee}body.zoom .well{min-height:280px}
body.zoom .comparison{grid-template-columns:repeat(auto-fit,minmax(260px,1fr))}body.zoom .well img{transform:scale(2)}
figcaption{color:#b8cadc;font-size:14px;margin-top:8px}article p{font-size:14px;margin:16px 0 0}
summary{cursor:pointer;color:#d1e6ff;margin-top:18px}ul{padding-left:20px}li{margin:10px 0}small{display:block;color:#a7b6c8;overflow-wrap:anywhere;font-size:12px}
.technical{overflow-wrap:anywhere;font-family:monospace}footer{margin-top:30px;color:#a7b6c8;font-size:14px}a{color:#bbd9ff}
@media(max-width:430px){main{padding:22px 12px}.cards{grid-template-columns:1fr}article{padding:14px}}
</style><main><h1>首批六张图标 · 本地对照</h1>
<p>左侧为保留的旧占位，右侧为已接入的绘画候选。默认按128／64像素原生尺寸显示；图像来自现有本地文件，没有重绘或上传。</p>
<nav aria-label="对照筛选"><button data-filter="全部" aria-pressed="true">全部</button><button data-filter="建筑" aria-pressed="false">建筑</button><button data-filter="科技" aria-pressed="false">科技</button><button data-filter="飞升" aria-pressed="false">飞升</button><span class="spacer"></span><button id="tone" aria-pressed="false">浅色背景</button><button id="zoom" aria-pressed="false">放大2倍</button></nav>
<section class="cards">__CARDS__</section>
<footer>共有6个独立图标目标；同图被多个对象引用不计为新增绘图。显式引用和默认键匹配分别标示，源码匹配不等于实机显示通过。外观与发布审核仍待确认。<br><a href="consumer_map.json">完整消费者清单</a> · <a href="README.md">来源和接入说明</a></footer>
</main><script>
document.querySelectorAll('[data-filter]').forEach(button=>button.addEventListener('click',()=>{
document.querySelectorAll('[data-filter]').forEach(b=>b.setAttribute('aria-pressed',String(b===button)));
document.querySelectorAll('article').forEach(card=>card.hidden=button.dataset.filter!=='全部'&&card.dataset.group!==button.dataset.filter);
}));
for(const [id,cls] of [['tone','light'],['zoom','zoom']]){const button=document.getElementById(id);button.addEventListener('click',()=>{const active=document.body.classList.toggle(cls);button.setAttribute('aria-pressed',String(active));});}
</script></html>'''
    (OUT / 'review.html').write_text(page.replace('__CARDS__', '\n'.join(cards))+'\n', encoding='utf-8')
    print(json.dumps(dict(icons=6, consumers=report['mapped_consumer_references'],
                         per_icon={a['title']:len(a['consumers']) for a in assets.values()},
                         methods=dict(Counter(c['lookup'] for a in assets.values() for c in a['consumers'])),
                         images_modified=0), ensure_ascii=False))


if __name__ == '__main__':
    main()
