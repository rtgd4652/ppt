"""导出公共工坊两级图标；只替换指定建筑的 icon，不改其他共用旧图的对象。"""
import argparse
from io import BytesIO
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
BATCH = ROOT / 'art/icons/painted_batch04'
TARGET = ROOT / 'mod/gfx/interface/icons/aemusa_painted_batch04'
GFX = ROOT / 'mod/interface/artifact_workshop_building_icons.gfx'
sys.path.insert(0, str(ROOT / 'tools/validation'))
from check_mod import parse, scalar, walk


def validate_output(path, data):
    # 相同输出可重建；不同的已存素材必须另立版本，不覆盖评审稿。
    if not path.exists():
        return
    # Git在Windows检出时可能转换GFX换行；文本只比较内容，图片仍逐字节核对。
    existing = path.read_text(encoding='utf-8').encode('utf-8') if path.suffix == '.gfx' else path.read_bytes()
    if existing != data:
        raise ValueError(f'输出已有不同版本，请另存：{path}')


def gameplay(entries):
    return [(e.key, gameplay(e.value) if isinstance(e.value, list) else e.value)
            for e in entries if e.key != 'icon']


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pillow-dir', type=Path)
    parser.add_argument('--revision', choices=('v1', 'v2'), default='v2', help='默认接入星际科幻修订v2；v1只供历史重建')
    args = parser.parse_args()
    if args.pillow_dir:
        sys.path.insert(0, str(args.pillow_dir.resolve()))
    from PIL import Image

    suffix = '' if args.revision == 'v1' else '_v2'
    generation = json.loads((BATCH / f'generation{suffix}.json').read_text(encoding='utf-8'))
    outputs, edits, results, sprites = [], {}, [], []
    for record in generation['assets']:
        key, icon = record['key'], record['target_icon']
        definition = ROOT / record['definition']
        original = definition.read_text(encoding='utf-8')
        definitions = {e.key: e.value for e in parse(original)}
        assert scalar(definitions[key], 'icon') in {record['legacy_icon'], icon}, key
        source = BATCH / record['source']
        with Image.open(source) as source_image:
            assert source_image.mode == 'RGBA' and source_image.width == source_image.height
            assert source_image.getchannel('A').getextrema() == (0, 255)
            source_size = list(source_image.size)
            # 保留母版完整构图与透明度，仅缩放和格式转换。
            small = source_image.resize((128, 128), Image.Resampling.LANCZOS)
        png_bytes, dds_bytes = BytesIO(), BytesIO()
        small.save(png_bytes, format='PNG')
        small.save(dds_bytes, format='DDS')
        with Image.open(BytesIO(dds_bytes.getvalue())) as readback:
            assert readback.size == (128, 128)
            assert readback.convert('RGBA').tobytes() == small.tobytes()
        png = BATCH / 'exports' / f'{key}{suffix}_128.png'
        dds = TARGET / f'{key}_{args.revision}.dds'
        outputs.extend(((png, png_bytes.getvalue()), (dds, dds_bytes.getvalue())))

        # 在已经存在的目标定义内只替换首个 icon；逐对象核对字段防止误改共享引用。
        pattern = (r'(^' + re.escape(key) + r'\s*=\s*\{.*?\bicon\s*=\s*)'
                   r'(?P<value>"[^"\n]+"|[^\s#{}]+)')
        current, count = re.subn(pattern, lambda m: m[1] + '"' + icon + '"',
                                 original, count=1, flags=re.M | re.S)
        assert count == 1 and gameplay(parse(original)) == gameplay(parse(current))
        after = {e.key: e.value for e in parse(current)}
        for object_key in definitions:
            assert scalar(after[object_key], 'icon') == (
                icon if object_key == key else scalar(definitions[object_key], 'icon'))
        edits[definition] = current
        texture = dds.relative_to(ROOT / 'mod').as_posix()
        sprites.extend(('\tspriteType = {', f'\t\tname = "GFX_{icon}"',
                        f'\t\ttexturefile = "{texture}"', '\t\talwaystransparent = yes', '\t}'))
        results.append(dict(key=key, title=record['title'], target_gfx='GFX_' + icon,
            definition=record['definition'], previous_icon=record['legacy_icon'],
            source=source.relative_to(ROOT).as_posix(), source_size=source_size,
            source_png=png.relative_to(ROOT).as_posix(), target=dds.relative_to(ROOT).as_posix(),
            size=[128, 128], alpha_extrema=list(small.getchannel('A').getextrema()),
            dds_png_roundtrip_equal=True, runtime_status='pending',
            art_review_status='draft_integrated_pending_human_review'))

    names = {row['target_gfx'] for row in results}
    for path in (ROOT / 'mod/interface').glob('*.gfx'):
        if path != GFX:
            assert not any(e.key == 'name' and e.value in names
                           for e, _ in walk(parse(path.read_text(encoding='utf-8-sig')))), path
    # 全部预检完成后才写出，避免某一素材冲突时已改了一半接线。
    gfx_text = ('# 公共工坊两级独立图标；母版与纹理仅留本地，外观及实机显示待验。\n'
                'spriteTypes = {\n' + '\n'.join(sprites) + '\n}\n')
    if GFX.exists():
        # 仅允许切换这两项已知版本；有外部接线变更则停止，图片仍禁止覆盖。
        existing_sprites = [e.value for e, _ in walk(parse(GFX.read_text(encoding='utf-8')))
                            if e.key == 'spriteType']
        assert len(existing_sprites) == len(results)
        assert {scalar(s, 'name') for s in existing_sprites} == names
        for sprite in existing_sprites:
            row = next(r for r in results if r['target_gfx'] == scalar(sprite, 'name'))
            allowed = {(TARGET / f'{row["key"]}_{version}.dds').relative_to(ROOT / 'mod').as_posix()
                       for version in ('v1', 'v2')}
            assert scalar(sprite, 'texturefile') in allowed
    for path, data in outputs:
        validate_output(path, data)
    for path, data in outputs:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_bytes(data)
    if not GFX.exists() or GFX.read_text(encoding='utf-8') != gfx_text:
        GFX.write_text(gfx_text, encoding='utf-8')
    for path, content in edits.items():
        if path.read_text(encoding='utf-8') != content:
            path.write_text(content, encoding='utf-8')

    # 从实际接线反查唯一消费者，旧回收／重建工坊继续使用原图。
    for result in results:
        consumers = []
        for path in (ROOT / 'mod/common/buildings').glob('*.txt'):
            for definition in parse(path.read_text(encoding='utf-8-sig')):
                if isinstance(definition.value, list) and scalar(definition.value, 'icon') == result['target_gfx'][4:]:
                    consumers.append(definition.key)
        assert consumers == [result['key']], consumers
        result['consumers'] = consumers
    (BATCH / f'exports_manifest{suffix}.json').write_text(json.dumps(dict(
        batch='painted_batch04', revision=args.revision, gameplay_unchanged=True, unrelated_icons_unchanged=True,
        format='DDS uncompressed RGBA8', runtime_status='pending', assets=results),
        ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('工坊两级：2张128像素RGBA图标；DDS回读一致；两处专属引用；玩法AST保持。')


if __name__ == '__main__':
    main()
