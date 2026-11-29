"""导出区划叠加图标并更新九个现有区划的引用。"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys

from export_fate_equipment_icons import write_new_or_same

ROOT = Path(__file__).resolve().parents[3]
BATCH = ROOT / 'art/icons/painted_district_batch01'
DEFINITIONS = ROOT / 'mod/common/districts/aemusa_districts.txt'
GFX = ROOT / 'mod/interface/artifact_district_overlay_icons.gfx'


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pillow-dir', type=Path)
    args = parser.parse_args()
    if args.pillow_dir:
        sys.path.insert(0, str(args.pillow_dir.resolve()))
    from PIL import Image, ImageOps

    manifest = json.loads((BATCH / 'generation.json').read_text(encoding='utf-8'))
    size = tuple(manifest['size'])
    original = DEFINITIONS.read_text(encoding='utf-8')
    updated = original
    keys = [row['key'] for row in manifest['assets']]
    assert len(keys) == len(set(keys))
    assert set(keys) == set(re.findall(r'^(district_artifact_\w+)\s*=\s*\{', original, re.M))
    sprites, outputs = [], []
    for row in manifest['assets']:
        key = row['key']
        sprite = f'GFX_{key}_painted'
        texture = f'gfx/interface/icons/aemusa_painted_districts/{key}_v1.dds'
        pattern = rf'(^[ \t]*{re.escape(key)}\s*=\s*\{{(?:(?!^\}}).)*?\boverlay_icon\s*=\s*)"?GFX_district_artifact_\w+"?'
        updated, count = re.subn(pattern, lambda m: m[1] + sprite, updated, flags=re.M | re.S)
        assert count == 1, key
        with Image.open(BATCH / row['source']) as source:
            assert source.mode == 'RGBA' and source.getchannel('A').getextrema()[0] == 0, key
            icon = ImageOps.pad(source, size, Image.Resampling.LANCZOS, (0, 0, 0, 0))
        low, high = icon.getchannel('A').getextrema()
        assert low == 0 and high >= 240, key
        png, dds = BytesIO(), BytesIO()
        icon.save(png, format='PNG')
        icon.save(dds, format='DDS')
        with Image.open(BytesIO(dds.getvalue())) as readback:
            assert readback.format == 'DDS' and readback.size == size
            assert readback.convert('RGBA').tobytes() == icon.tobytes(), key
        outputs.extend(((BATCH / row['preview'], png.getvalue()),
                        (ROOT / 'mod' / texture, dds.getvalue())))
        sprites.append(f'\tspriteType = {{ name = "{sprite}" texturefile = "{texture}" alwaystransparent = yes }}')
    for path, data in outputs:
        assert not path.exists() or path.read_bytes() == data, path
    gfx = '# 神器文明区划专属叠加图标。\nspriteTypes = {\n' + '\n'.join(sprites) + '\n}\n'
    assert not GFX.exists() or GFX.read_text(encoding='utf-8') == gfx
    for path, data in outputs:
        write_new_or_same(path, data)
    if not GFX.exists():
        GFX.write_text(gfx, encoding='utf-8')
    if original != updated:
        DEFINITIONS.write_text(updated, encoding='utf-8')
    print(f'{len(keys)} 张区划叠加图标已接入，{size[0]}×{size[1]} DDS 逐像素回读通过。')


if __name__ == '__main__':
    main()
