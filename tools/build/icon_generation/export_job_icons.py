"""导出制造岗位图标并更新岗位的默认图标引用。"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
BATCHES = {
    '01': 'artifact_manufacturing_job_icons.gfx',
    '02': 'artifact_observation_job_icons.gfx',
    '03': 'artifact_community_resource_job_icons.gfx',
    '04': 'artifact_energy_refining_job_icons.gfx',
    '05': 'artifact_research_memory_job_icons.gfx',
    '06': 'artifact_trade_covenant_relic_job_icons.gfx',
    '07': 'artifact_alloy_mining_life_job_icons.gfx',
    '08': 'artifact_watch_fleet_job_icons.gfx',
}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--pillow-dir', type=Path)
    cli.add_argument('--batch', choices=BATCHES, default='01')
    options = cli.parse_args()
    batch = ROOT / 'art/icons' / f'painted_job_batch{options.batch}'
    if options.pillow_dir:
        sys.path.insert(0, str(options.pillow_dir.resolve()))
    from PIL import Image, ImageOps

    assets = json.loads((batch / 'generation.json').read_text(encoding='utf-8'))['assets']
    edits, outputs, sprites = {}, {}, []
    for row in assets:
        key = row['key']
        path = ROOT / row['definition']
        text = edits.get(path, path.read_text(encoding='utf-8'))
        target = key + '_painted'
        old = re.escape(row['legacy_icon'])
        pattern = rf'({key}\s*=\s*\{{\s*(?:#[^\n]*\n\s*)*swappable_data\s*=\s*\{{\s*default\s*=\s*\{{\s*icon\s*=\s*)"?({old}|{target})"?(?=\s)'
        edits[path], count = re.subn(pattern, lambda match: match[1] + '"' + target + '"', text)
        assert count == 1, key
        with Image.open(batch / row['source']) as image:
            assert image.mode == 'RGBA'
            icon = ImageOps.pad(image, (30, 30), Image.Resampling.LANCZOS, (0, 0, 0, 0))
        low, high = icon.getchannel('A').getextrema()
        assert low == 0 and high >= 240, key
        texture = f'gfx/interface/icons/aemusa_painted_jobs/job_{key}_v1.dds'
        dds, png = BytesIO(), BytesIO()
        icon.save(dds, format='DDS')
        icon.save(png, format='PNG')
        with Image.open(dds) as check:
            assert check.size == (30, 30) and check.convert('RGBA').tobytes() == icon.tobytes()
        outputs[ROOT / 'mod' / texture] = dds.getvalue()
        outputs[batch / row['preview']] = png.getvalue()
        sprites.append(f'\tspriteType = {{ name = "GFX_job_{target}" texturefile = "{texture}" alwaystransparent = yes }}')
    gfx = ROOT / 'mod/interface' / BATCHES[options.batch]
    comments = {
        '01': '# 制造岗位专属图标。',
        '02': '# 观测与档案岗位专属图标。',
        '03': '# 社区服务与资源岗位专属图标。',
        '04': '# 供能与精炼岗位专属图标。',
        '05': '# 研究与记忆档案岗位专属图标。',
        '06': '# 贸易、契约与文物岗位专属图标。',
        '07': '# 合金、采掘与生命岗位专属图标。',
        '08': '# 黑门守望与舰务岗位专属图标。',
    }
    comment = comments[options.batch]
    edits[gfx] = comment + '\nspriteTypes = {\n' + '\n'.join(sprites) + '\n}\n'
    assert not gfx.exists() or gfx.read_text(encoding='utf-8') == edits[gfx]
    for path, data in outputs.items():
        assert not path.exists() or path.read_bytes() == data, path
    for path, data in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    for path, content in edits.items():
        if not path.exists() or path.read_text(encoding='utf-8') != content:
            path.write_text(content, encoding='utf-8')
    print(f'{len(assets)} job icons, 30x30 DDS roundtrip passed.')


if __name__ == '__main__':
    main()
