"""将本批文字生成母版导出为128像素图标，只更新P05/P06的显示引用。"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
BATCH = ROOT / 'art/icons/painted_batch02'
TARGET = ROOT / 'mod/gfx/interface/icons/aemusa_painted_batch02'
TECH = ROOT / 'mod/common/technology/aemusa_fate_escort_technology.txt'
GFX = ROOT / 'mod/interface/aemusa_fate_equipment_icons.gfx'


def write_new_or_same(path, data):
    # 任何不同的既有素材都保留，不以重建工具偷偷覆盖已评审版本。
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f'已有输出不同，请另建素材版本：{path}')
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    args_parser = argparse.ArgumentParser(description=__doc__)
    args_parser.add_argument('--pillow-dir', type=Path)
    args = args_parser.parse_args()
    if args.pillow_dir:
        sys.path.insert(0, str(args.pillow_dir.resolve()))
    from PIL import Image
    sys.path.insert(0, str(ROOT / 'tools/validation'))
    from check_mod import parse, scalar, walk

    records = json.loads((BATCH / 'generation.json').read_text(encoding='utf-8'))['assets']
    original = TECH.read_text(encoding='utf-8')
    current = original
    before = {e.key: e.value for e in parse(original)}
    exports, sprites, result = [], [], []
    for record in records:
        key = record['key']
        assert scalar(before[key], 'icon') in {record['legacy_icon'], key}
        source = BATCH / record['source']
        with Image.open(source) as image:
            assert image.mode == 'RGBA' and image.width == image.height
            assert image.getchannel('A').getextrema() == (0, 255)
            source_size = list(image.size)
            # 仅做目标尺寸导出；不裁改构图、重画、去背景或合成。
            resized = image.resize((128, 128), Image.Resampling.LANCZOS)
        png_buffer, dds_buffer = BytesIO(), BytesIO()
        resized.save(png_buffer, format='PNG')
        resized.save(dds_buffer, format='DDS')
        with Image.open(BytesIO(dds_buffer.getvalue())) as readback:
            assert readback.format == 'DDS' and readback.size == (128, 128)
            assert readback.convert('RGBA').tobytes() == resized.tobytes()
        png = BATCH / 'exports' / (record['target_name'] + '_128.png')
        dds = TARGET / (record['target_name'] + '.dds')
        exports.extend(((png, png_buffer.getvalue()), (dds, dds_buffer.getvalue())))
        pattern = r'(^' + re.escape(key) + r'\s*=\s*\{.*?\bicon\s*=\s*)"[^"]+"'
        current, count = re.subn(pattern, lambda m: m[1] + '"' + key + '"', current, count=1, flags=re.M|re.S)
        assert count == 1
        sprites.extend(('\tspriteType = {', f'\t\tname = "GFX_{key}"',
                        f'\t\ttexturefile = "{dds.relative_to(ROOT / "mod").as_posix()}"',
                        '\t\talwaystransparent = yes', '\t}'))
        result.append(dict(asset_id=record['asset_id'], title=record['title'], key=key,
                           source=source.relative_to(ROOT).as_posix(), source_size=source_size,
                           source_png=png.relative_to(ROOT).as_posix(), target=dds.relative_to(ROOT).as_posix(),
                           size=[128, 128], alpha_extrema=list(resized.getchannel('A').getextrema()),
                           target_gfx='GFX_' + key, previous_icon=record['legacy_icon'],
                           dds_png_roundtrip_equal=True, runtime_status='pending',
                           art_review_status='draft_integrated_pending_human_review'))

    def gameplay(entries):
        return [(e.key, gameplay(e.value) if isinstance(e.value, list) else e.value)
                for e in entries if e.key != 'icon']
    assert gameplay(parse(original)) == gameplay(parse(current))
    new_names = {r['target_gfx'] for r in result}
    for path in (ROOT / 'mod/interface').glob('*.gfx'):
        if path == GFX:
            continue
        assert not any(e.key == 'name' and e.value in new_names for e, _ in walk(parse(path.read_text(encoding='utf-8-sig'))))
    for path, data in exports:
        write_new_or_same(path, data)
    GFX.write_text('# 结局军备专属图标；母版和DDS仅留本地，具体外观与实机显示待验。\nspriteTypes = {\n'
                   + '\n'.join(sprites) + '\n}\n', encoding='utf-8')
    if current != original:
        TECH.write_text(current, encoding='utf-8')
    (BATCH / 'exports_manifest.json').write_text(json.dumps(dict(
        batch='painted_batch02', gameplay_unchanged=True, source_images_uploaded=False,
        format='DDS uncompressed RGBA8', runtime_status='pending', assets=result),
        ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('P05/P06: 2 transparent 128px DDS exports; distinct GFX; only technology icon fields changed.')


if __name__ == '__main__':
    main()
