"""将两阶段本地渲染转换为原生33×37图标，保持巨构机制与界面尺寸。"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'art/icons/world_former_batch01'
TARGET = ROOT / 'mod/gfx/interface/icons/aemusa_world_former'
GFX = ROOT / 'mod/interface/artifact_postcrisis_megastructure_icons.gfx'


def write_new_or_same(path, data):
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f'已有图标不同，停止覆盖：{path}')
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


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

    original = GFX.read_text(encoding='utf-8')
    text = original
    manifest = json.loads((OUT/'render_manifest.json').read_text(encoding='utf-8'))
    records, prepared, selected = [], [], set()
    for stage, row in enumerate(manifest['assets']):
        part = row['stage']
        assert part == ('base', 'active')[stage]
        with Image.open(ROOT / row['source']) as source:
            assert source.mode == 'RGBA' and source.getchannel('A').getextrema() == (0, 255)
            # 只裁透明余白并等比缩到原生画布；不改模型颜色、轮廓或设备。
            bounds = source.getchannel('A').point(lambda x: 255 if x > 8 else 0).getbbox()
            assert bounds
            fitted = ImageOps.contain(source.crop(bounds), (31, 35), Image.Resampling.LANCZOS)
            icon = Image.new('RGBA', (33, 37), (0, 0, 0, 0))
            icon.paste(fitted, ((33-fitted.width)//2, (37-fitted.height)//2))
        png_buffer, dds_buffer = BytesIO(), BytesIO()
        icon.save(png_buffer, format='PNG')
        icon.save(dds_buffer, format='DDS')
        with Image.open(BytesIO(dds_buffer.getvalue())) as readback:
            assert readback.size == (33, 37)
            assert readback.convert('RGBA').tobytes() == icon.tobytes()
        png = OUT / 'exports' / f'apw01_{part}_33x37.png'
        dds = TARGET / f'apw01_{part}.dds'
        prepared.extend(((png, png_buffer.getvalue()), (dds, dds_buffer.getvalue())))
        target_path = dds.relative_to(ROOT / 'mod').as_posix()
        consumers = []
        for role in ('build', 'outliner'):
            key = f'GFX_artifact_postcrisis_world_former_{stage}_{role}_icon'
            selected.add(key)
            current, = [e.value for e, _ in walk(parse(text))
                        if e.key == 'spriteType' and scalar(e.value, 'name') == key]
            assert scalar(current, 'texturefile') in {'gfx/interface/icons/megastructures/ring_world.dds', target_path}
            pattern = r'(\bname\s*=\s*"' + re.escape(key) + r'"\s+texturefile\s*=\s*)"[^"]+"'
            text, count = re.subn(pattern, lambda m: m[1] + '"' + target_path + '"', text)
            assert count == 1
            consumers.append(key)
        records.append(dict(stage=part, asset_id=f'ASSET-ICON-WORLDFORMER-{stage:02d}',
            source=row['source'], source_model_collection=row['collection'],
            png=png.relative_to(ROOT).as_posix(), target=dds.relative_to(ROOT).as_posix(),
            size=[33, 37], alpha_bounds=list(bounds), fitted_size=list(fitted.size),
            alpha_extrema=list(icon.getchannel('A').getextrema()),
            gfx_consumers=consumers, dds_roundtrip_equal=True,
            art_review_status='draft_integrated_pending_human_review', runtime_status='pending'))

    def normalized(entries):
        return [(e.key, normalized(e.value) if isinstance(e.value, list) else e.value)
                for e in entries if e.key != 'texturefile']
    assert normalized(parse(original)) == normalized(parse(text))
    assert len(selected) == 4
    for path, data in prepared:
        write_new_or_same(path, data)
    text = text.replace('# 造境平台的临时建造/总览图标；复用已核实的原版资源，正式美术另行交付。',
                        '# 造境两阶段本地模型衍生图标，沿用33×37尺寸；具体图标显示仍待验。')
    GFX.write_text(text, encoding='utf-8')
    (OUT/'exports_manifest.json').write_text(json.dumps(dict(
        source='existing_local_platform_geometry_and_materials',
        source_media_uploaded=False, unique_icons=2, gfx_references=4,
        native_canvas=[33, 37], gameplay_changed=False, assets=records), ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('2 world-former icons exported at 33x37; 4 texture references updated; no gameplay changes.')


if __name__ == '__main__':
    main()
