"""接入六张已有绘画候选；原样复制DDS，仅更新对应GFX路径，不重绘、不改玩法。"""
import argparse
import json
from pathlib import Path
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[3]
TARGET = ROOT / 'mod/gfx/interface/icons/aemusa_painted_batch01'
OUTPUT = ROOT / 'art/icons/painted_batch01'
BATCHES = ('milestone4_v02', 'milestone4_batch02')
SPECS = {
    'GFX_building_artifact_seven_day_command': ('aep01_building_seven_day_command.dds', 'ASSET-M4-ICON-SAMPLE-004', '七日调度中枢'),
    'GFX_tech_artifact_seven_day_logistics': ('aep01_tech_seven_day_logistics.dds', 'ASSET-M4-ICON-SAMPLE-005', '七日后勤网络'),
    'GFX_ap_artifact_user_resonance_path': ('aep01_ap_resonance_path.dds', 'ASSET-M4-ICON-SAMPLE-006', '神器共鸣之路'),
    'GFX_building_artifact_black_gate_observatory': ('aep01_building_black_gate_observatory.dds', 'ASSET-M4-ICON-SAMPLE-007', '黑门观测站'),
    'GFX_tech_artifact_black_gate_observation': ('aep01_tech_black_gate_observation.dds', 'ASSET-M4-ICON-SAMPLE-008', '黑门观测体系'),
    'GFX_ap_artifact_user_apotheosis_path': ('aep01_ap_apotheosis_path.dds', 'ASSET-M4-ICON-SAMPLE-009', '神器终解之路'),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pillow-dir', type=Path, help='可选：已有本地Pillow目录，只用于读取校验')
    args = parser.parse_args()
    if args.pillow_dir:
        sys.path.insert(0, str(args.pillow_dir.resolve()))
    from PIL import Image

    sys.path.insert(0, str(ROOT / 'tools/validation'))
    from check_mod import parse, scalar, walk
    # 只改已有六个注册项；其余sprite字段在提交前做结构对照。
    definitions = {ROOT / ('mod/interface/' + name): (ROOT / ('mod/interface/' + name)).read_text(encoding='utf-8')
                   for name in ('aemusa_generated_icons.gfx', 'aemusa_progression_icons.gfx')}
    original_definitions = dict(definitions)
    prepared = []
    for batch in BATCHES:
        directory = ROOT / 'art/icons' / batch
        for record in json.loads((directory / 'exports_manifest.json').read_text(encoding='utf-8')):
            key = record['target_gfx']
            name, asset_id, title = SPECS[key]
            source = directory / record['dds'].replace('\\', '/')
            png = directory / record['png'].replace('\\', '/')
            # 只读解码证明现成导出仍有效，绝不重新保存或处理母版。
            with Image.open(source) as dds, Image.open(png) as preview:
                assert dds.format == 'DDS'
                rgba = dds.convert('RGBA')
                assert list(rgba.size) == record['target_size']
                assert rgba.tobytes() == preview.convert('RGBA').tobytes()
                alpha = rgba.getchannel('A').getextrema()
                assert alpha == (0, 255)
            destination = TARGET / name
            if destination.exists() and destination.read_bytes() != source.read_bytes():
                raise ValueError(f'已有本地目标不同，请另建版本，不覆盖：{destination}')
            matches = [(path, e.value) for path, text in definitions.items() for e, _ in walk(parse(text))
                       if e.key == 'spriteType' and scalar(e.value, 'name') == key]
            assert len(matches) == 1, key
            definition, sprite = matches[0]
            previous = scalar(sprite, 'texturefile')
            target_path = destination.relative_to(ROOT / 'mod').as_posix()
            category = 'ascension_perks' if key.startswith('GFX_ap_') else 'buildings' if key.startswith('GFX_building_') else 'technologies'
            legacy_path = f'gfx/interface/icons/{category}/{key[4:]}.dds'
            if previous not in {legacy_path, target_path}:
                raise ValueError(f'注册已被其他修改接管，停止覆盖：{key} → {previous}')
            pattern = r'(\bname\s*=\s*"' + re.escape(key) + r'"\s+texturefile\s*=\s*)"[^"]+"'
            definitions[definition], count = re.subn(pattern, lambda m: m[1] + '"' + target_path + '"', definitions[definition])
            assert count == 1, key
            prepared.append((source, destination, dict(
                asset_id=asset_id, title=title, target_gfx=key,
                source=source.relative_to(ROOT).as_posix(),
                source_png=png.relative_to(ROOT).as_posix(),
                target=destination.relative_to(ROOT).as_posix(),
                preserved_legacy_texture='mod/' + legacy_path,
                registration=definition.relative_to(ROOT).as_posix(),
                size=record['target_size'], alpha_extrema=list(alpha),
                source_dds_png_roundtrip_equal=True, local_copy_exact=True,
                art_review_status='draft_integrated_pending_human_review', runtime_status='pending')))

    assert len(prepared) == len(SPECS) == 6
    def canonical(entries):
        return [(e.key, canonical(e.value) if isinstance(e.value, list) else e.value) for e in entries]
    for path, current in definitions.items():
        before = parse(original_definitions[path])
        after = parse(current)
        for tree in (before, after):
            for entry, _ in walk(tree):
                if entry.key == 'spriteType' and scalar(entry.value, 'name') in SPECS:
                    next(e for e in entry.value if e.key == 'texturefile').value = '<selected-icon>'
        assert canonical(before) == canonical(after), path

    TARGET.mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for source, destination, _ in prepared:
        if not destination.exists():
            shutil.copy2(source, destination)
        assert destination.read_bytes() == source.read_bytes()
    for path, text in definitions.items():
        if text != original_definitions[path]:
            path.write_text(text, encoding='utf-8')
    result = dict(batch='painted_batch01', source_policy='existing_candidates_copied_without_image_editing',
                  media_storage='local_only', registration_only_change=True,
                  runtime_status='pending', assets=[r for _, _, r in prepared])
    (OUTPUT / 'installation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('6 existing DDS icons installed locally; only selected texturefile values changed; runtime pending.')


if __name__ == '__main__':
    main()
