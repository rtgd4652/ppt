#!/usr/bin/env python3
"""基于指定完整本机包生成择途级旧构型的独立外观候选。"""

import argparse
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from package_local_mod import ASSET_REPORT, MOD_PATH, ROOT, check_asset_dependencies, parse, scalar


OUTPUT = ROOT / 'temp/local_mod_candidates'
ASSET_PATH = 'gfx/models/p03_candidate'
# 已有本地成品保全到稳定美术目录，打包不再依赖旧试玩profile附近的临时路径。
ASSETS = ROOT / 'art/models/aemusa_fate_escort_candidate_v01/export'
SECTION_PATH = f'{MOD_PATH}/common/section_templates/aemusa_fate_escort_sections.txt'
VISUALS = {
    'BOW': ('bow_standard', 'bow'),
    'SPINAL_BOW': ('bow_spinal', 'spinal'),
    'MID': ('mid_artillery', 'middle'),
    'STERN': ('stern', 'stern'),
}


def sections(text):
    rows = [(scalar(entry.value, 'key'), entry.value)
            for entry in parse(text) if entry.key == 'ship_section_template']
    if len({key for key, _ in rows}) != len(rows):
        raise ValueError('候选区段键重复，拒绝用覆盖隐藏冲突')
    return dict(rows)


def entities(text):
    return {key: scalar(body, 'entity') for key, body in sections(text).items()}


def gameplay(entries):
    # 图形实体是本工具唯一可改字段；科技、槽名、价格、条件和其他区段均保留。
    return [(entry.key, gameplay(entry.value) if isinstance(entry.value, list) else entry.value)
            for entry in entries if entry.key != 'entity']


def replace_legacy_entities(text):
    original = text
    before = entities(text)
    required = {f'AEMUSA_FATE_ESCORT_{part}' for part in VISUALS}
    required.update(f'AEMUSA_FATE_ESCORT_ARRAY_{part}' for part in ('BOW','MID','STERN'))
    if not required.issubset(before):
        raise ValueError('基础包缺少旧6L/X或阵列三段，不能生成完整混装候选')
    expected = dict(before)
    for section, (public, visual) in VISUALS.items():
        key = f'AEMUSA_FATE_ESCORT_{section}'
        previous = f'ccv04_runtime_{public}_entity'
        replacement = f'p03study_{visual}_entity'
        if before.get(key) != previous:
            raise ValueError(f'{key} 的实体已更改，请先核对该版本的兼容性')
        pattern = rf'(?m)^(\s*entity\s*=\s*)"{re.escape(previous)}"(?=\s*$)'
        text, count = re.subn(pattern, lambda match: match[1] + f'"{replacement}"', text)
        if count != 1:
            raise ValueError(f'{key} 需要唯一的旧实体引用')
        expected[key] = replacement
    if entities(text) != expected:
        raise ValueError('旧区段实体替换结果与预期不一致')
    if gameplay(parse(text)) != gameplay(parse(original)):
        raise ValueError('外观替换改变了非图形字段，拒绝生成候选')
    return text


def package(candidate, game_dir, assets_dir=ASSETS, output_dir=OUTPUT):
    if not candidate.name.endswith('-local-art.zip'):
        raise ValueError('请选择一个明确版本的完整 -local-art.zip 本机包')

    # 只引入经旧试装使用的四段网格、三张贴图及两份注册文件。
    assets = [f'p03study_{visual}.mesh' for _, visual in VISUALS.values()]
    assets += ['p03study.asset', 'p03study.gfx',
               'p03_hull_diffuse.dds', 'p03_hull_normal.dds', 'p03_hull_properties.dds']
    asset_members = {f'{MOD_PATH}/{ASSET_PATH}/{name}': assets_dir / name for name in assets}
    missing = [str(path) for path in asset_members.values() if not path.is_file()]
    if missing:
        raise ValueError('缺少本地旧型资产，请先保全既有成品或指定 --assets-dir：' + ', '.join(missing))
    guide_member = '安装与存档说明.md'
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / (candidate.stem + '-legacy-visual.zip')
    with ZipFile(candidate) as source, TemporaryDirectory(prefix='.p03-visual-', dir=output_dir) as scratch:
        members = set(source.namelist())
        base_report = json.loads(source.read(ASSET_REPORT))
        if base_report.get('mode') != 'local_art' or base_report.get('local_assets_complete') is not True:
            raise ValueError('基础包没有完整的本机资产检查')
        if members & asset_members.keys():
            raise ValueError('基础包已包含旧构型试装资源')
        section_text = replace_legacy_entities(source.read(SECTION_PATH).decode('utf-8'))
        guide = source.read(guide_member).decode('utf-8')
        temporary = Path(scratch) / 'candidate.zip'
        replaced = {SECTION_PATH, guide_member, ASSET_REPORT}
        with ZipFile(temporary, 'w', compression=ZIP_DEFLATED) as archive:
            for info in source.infolist():
                if not info.is_dir() and info.filename not in replaced:
                    archive.writestr(info, source.read(info))
            archive.writestr(SECTION_PATH, section_text)
            for name, path in asset_members.items():
                archive.write(path, name)
            archive.writestr(guide_member,
                             '本机旧构型外观试装候选。安装时只使用这一份完整包。'
                             '四个6L／X区段使用独立外观，32槽阵列采用原候选资源。'
                             '本包保留全部七区段，允许十二种首／中／尾组合；外观仍待评审，'
                             '混装结构核对不等于游戏实显或平衡验收。\n\n' + guide)

        with ZipFile(temporary) as archive:
            closure = check_asset_dependencies(archive, set(archive.namelist()), game_dir)
            if closure['missing_local_assets'] or closure['missing_game_assets']:
                raise ValueError('候选存在缺失资源，旧成品保留')

        closure.update(revision=base_report['revision'], mode='legacy_visual',
                       base_package=candidate.name, legacy_entities_replaced=4,
                       legacy_visual_status='pending_human_review', gameplay_fields_unchanged=True,
                       required_sections_preserved=7, mixed_configurations=12,
                       local_asset_source=str(assets_dir))
        with ZipFile(temporary, 'a', compression=ZIP_DEFLATED) as archive:
            archive.writestr(ASSET_REPORT, json.dumps(closure, ensure_ascii=False, indent=2) + '\n')
        temporary.replace(destination)

    return destination


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=Path, help='指定版本的完整 -local-art.zip')
    parser.add_argument('--game-dir', type=Path, help='可选原版安装目录，用于核对明确引用的资源')
    parser.add_argument('--assets-dir', type=Path, default=ASSETS, help='已有四网格三贴图及注册文件的本机目录')
    parser.add_argument('--output-dir', type=Path, default=OUTPUT, help='候选输出目录；默认本机候选区')
    args = parser.parse_args()
    try:
        print(package(args.candidate, args.game_dir, args.assets_dir, args.output_dir))
    except (OSError, KeyError, ValueError, BadZipFile) as error:
        parser.exit(1, f'试装包未生成：{error}\n')
