"""按既有传统图标尺寸导出 DDS，并切换原有 GFX 注册。"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys

from export_fate_equipment_icons import write_new_or_same

ROOT = Path(__file__).resolve().parents[3]
BATCH = ROOT / 'art/icons/painted_tradition_batch01'
GFX = ROOT / 'mod/interface/aemusa_progression_icons.gfx'


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pillow-dir', type=Path)
    args = parser.parse_args()
    if args.pillow_dir:
        sys.path.insert(0, str(args.pillow_dir.resolve()))
    from PIL import Image, ImageOps

    data = json.loads((BATCH / 'generation.json').read_text(encoding='utf-8'))
    gfx_text = GFX.read_text(encoding='utf-8')
    outputs = []
    for row in data['assets']:
        source = BATCH / row['source']
        old = ROOT / 'mod' / row['previous_texture']
        size = tuple(row['size'])
        with Image.open(old) as legacy:
            assert legacy.size == size, row['sprite']
        with Image.open(source) as image:
            assert image.mode == 'RGBA' and image.getchannel('A').getextrema()[0] == 0, source
            icon = ImageOps.pad(image, size, Image.Resampling.LANCZOS, (0, 0, 0, 0))
        alpha_min, alpha_max = icon.getchannel('A').getextrema()
        assert alpha_min == 0 and alpha_max >= 240, source
        png, dds = BytesIO(), BytesIO()
        icon.save(png, format='PNG')
        icon.save(dds, format='DDS')
        with Image.open(BytesIO(dds.getvalue())) as decoded:
            assert decoded.format == 'DDS' and decoded.size == size
            assert decoded.convert('RGBA').tobytes() == icon.tobytes()
        outputs.extend(((BATCH / row['preview'], png.getvalue()),
                        (ROOT / 'mod' / row['texture'], dds.getvalue())))
        sprite = re.escape(row['sprite'])
        pattern = rf'(\bname\s*=\s*"{sprite}"\s+textureFile\s*=\s*")([^"]+)(")'
        matches = list(re.finditer(pattern, gfx_text))
        assert len(matches) == 1 and matches[0][2] in {row['previous_texture'], row['texture']}, sprite
        gfx_text = re.sub(pattern, lambda m: m[1] + row['texture'] + m[3], gfx_text)

    for path, content in outputs:
        assert not path.exists() or path.read_bytes() == content, path
    for path, content in outputs:
        write_new_or_same(path, content)
    if GFX.read_text(encoding='utf-8') != gfx_text:
        GFX.write_text(gfx_text, encoding='utf-8')
    print(f'{len(data["assets"])} 项传统图标已按原尺寸逐像素回读，注册路径核对通过。')


if __name__ == '__main__':
    main()
