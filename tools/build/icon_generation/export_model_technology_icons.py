"""将既有本地模型透明预览派生为P03/F08科技图标，不改模型或玩法。"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys

from export_fate_equipment_icons import write_new_or_same

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'art/icons/model_technology_batch01'
TARGET = ROOT / 'mod/gfx/interface/icons/aemusa_model_technology'
GFX = ROOT / 'mod/interface/artifact_model_technology_icons.gfx'
SPECS = (
    dict(asset_id='ASSET-ICON-P03-HULL-001', title='命运舰体接口', key='tech_aemusa_fate_hull_interface',
         definition='mod/common/technology/aemusa_fate_hull_technology.txt', previous_icon='tech_artifact_destiny_lord',
         source='art/models/aemusa_fate_escort_32/previews/hero.png', stem='amt01_fate_hull_diagonal',
         source_snapshot='amt01_fate_hull_source_v01.png', rotation_degrees=25,
         previous_preview='art/icons/model_technology_batch01/exports/amt01_fate_hull_128.png'),
    dict(asset_id='ASSET-ICON-F08-WORLDFORMER-001', title='传承造境工程', key='tech_artifact_postcrisis_megastructure_engineering',
         definition='mod/common/technology/artifact_postcrisis_megastructure_technology.txt', previous_icon='tech_artifact_resonance_manufacturing',
         source='art/icons/world_former_batch01/sources/world_former_active_v01.png', stem='amt01_world_former'),
)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pillow-dir', type=Path)
    args = parser.parse_args()
    if args.pillow_dir:
        sys.path.insert(0, str(args.pillow_dir.resolve()))
    from PIL import Image, ImageOps
    sys.path.insert(0, str(ROOT / 'tools/validation'))
    from check_mod import parse, scalar, walk

    def gameplay(entries):
        return [(e.key, gameplay(e.value) if isinstance(e.value, list) else e.value)
                for e in entries if e.key != 'icon']

    pending, definitions, records, sprites = [], {}, [], []
    for spec in SPECS:
        source = ROOT / spec['source']
        preserved = OUT / 'sources' / spec.get('source_snapshot', spec['stem'] + '_source_v01.png')
        source_data = source.read_bytes()
        if preserved.exists() and preserved.read_bytes() != source_data:
            raise ValueError(f'原模型预览已变化，请另建版本，不覆盖旧母版：{source}')
        pending.append((preserved, source_data))
        with Image.open(BytesIO(source_data)) as image:
            assert image.mode == 'RGBA' and image.getchannel('A').getextrema() == (0, 255)
            bounds = image.getchannel('A').point(lambda x: 255 if x > 8 else 0).getbbox()
            assert bounds
            cropped = image.crop(bounds)
            if spec.get('rotation_degrees'):
                # 舰体较长，版面旋转使轮廓更充分利用方形卡面；不重画或拉伸舰体。
                cropped = cropped.rotate(spec['rotation_degrees'], resample=Image.Resampling.BICUBIC, expand=True)
                rotated_bounds = cropped.getchannel('A').point(lambda x: 255 if x > 8 else 0).getbbox()
                cropped = cropped.crop(rotated_bounds)
            fitted = ImageOps.contain(cropped, (116, 116), Image.Resampling.LANCZOS)
            icon = Image.new('RGBA', (128, 128), (0, 0, 0, 0))
            icon.paste(fitted, ((128-fitted.width)//2, (128-fitted.height)//2))
            source_size = list(image.size)
        png, dds = BytesIO(), BytesIO()
        icon.save(png, format='PNG')
        icon.save(dds, format='DDS')
        with Image.open(BytesIO(dds.getvalue())) as decoded:
            assert decoded.format == 'DDS' and decoded.size == (128, 128)
            assert decoded.convert('RGBA').tobytes() == icon.tobytes()
        png_path = OUT / 'exports' / (spec['stem'] + '_128.png')
        dds_path = TARGET / (spec['stem'] + '.dds')
        pending.extend(((png_path, png.getvalue()), (dds_path, dds.getvalue())))
        key = spec['key']
        path = ROOT / spec['definition']
        original = path.read_text(encoding='utf-8')
        body = next(e.value for e in parse(original) if e.key == key)
        assert scalar(body, 'icon') in {key, spec['previous_icon']}
        pattern = r'(^' + re.escape(key) + r'\s*=\s*\{.*?\bicon\s*=\s*)"[^"]+"'
        changed, count = re.subn(pattern, lambda m: m[1] + '"' + key + '"', original, count=1, flags=re.M|re.S)
        assert count == 1
        changed = changed.replace('# 复用已注册DDS；E11科技键本身没有独立图标。', '# 使用本机运行态平台派生的独立图标。')
        assert gameplay(parse(original)) == gameplay(parse(changed))
        definitions[path] = (original, changed)
        sprites.extend(('\tspriteType = {', f'\t\tname = "GFX_{key}"',
                        f'\t\ttexturefile = "{dds_path.relative_to(ROOT / "mod").as_posix()}"',
                        '\t\talwaystransparent = yes', '\t}'))
        records.append(dict(**spec, preserved_source=preserved.relative_to(ROOT).as_posix(),
                            source_size=source_size, alpha_crop=list(bounds), fitted_size=list(fitted.size),
                            png=png_path.relative_to(ROOT).as_posix(), target=dds_path.relative_to(ROOT).as_posix(),
                            size=[128, 128], alpha_extrema=list(icon.getchannel('A').getextrema()),
                            dds_png_roundtrip_equal=True, target_gfx='GFX_' + key,
                            art_review_status='draft_integrated_pending_human_review', runtime_status='pending'))
    wanted = {record['target_gfx'] for record in records}
    for path in (ROOT / 'mod/interface').glob('*.gfx'):
        if path != GFX:
            assert not any(e.key == 'name' and e.value in wanted for e, _ in walk(parse(path.read_text(encoding='utf-8-sig'))))
    for path, data in pending:
        write_new_or_same(path, data)
    for path, (original, changed) in definitions.items():
        assert path.read_text(encoding='utf-8') == original, f'文件同时被修改，停止覆盖：{path}'
        if original != changed:
            path.write_text(changed, encoding='utf-8')
    GFX.write_text('# 既有模型预览派生的P03/F08独立科技图标；图片仅留本机。\nspriteTypes = {\n'
                   + '\n'.join(sprites) + '\n}\n', encoding='utf-8')
    (OUT / 'exports_manifest.json').write_text(json.dumps(dict(batch='model_technology_batch01',
        new_drawing_masters=0, technology_targets=2, local_derivatives_only=True,
        model_and_gameplay_changed=False, source_images_uploaded=False, assets=records),
        ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('P03/F08: 2 local 128px technology derivatives; no new drawing/model/gameplay changes.')


if __name__ == '__main__':
    main()
