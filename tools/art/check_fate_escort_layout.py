"""只读核对择途级实际PDX挂点；不加载游戏，不把方向核对记为射界验收。"""

import argparse
from collections import Counter, defaultdict
import importlib
import json
import math
from pathlib import Path
import subprocess
import sys
import types

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/validation'))
from check_mod import parse, scalar

ASSETS = ROOT / 'mod/gfx/models/aemusa_fate_escort_32'
SECTION_PATH = 'mod/common/section_templates/aemusa_fate_escort_sections.txt'
NORMALS = {'dorsal': (0, 1, 0), 'ventral': (0, -1, 0),
           'port': (-1, 0, 0), 'starboard': (1, 0, 0)}
EXPECTED = {'T': {'dorsal': 2, 'ventral': 2},
            'L': {'dorsal': 6, 'ventral': 6},
            'M': {'port': 4, 'starboard': 4},
            'P': {'dorsal': 2, 'ventral': 2, 'port': 2, 'starboard': 2}}
KINDS = {'invisible_titanic_fixed': 'T', 'large_turret': 'L',
         'medium_turret': 'M', 'point_defence_turret': 'P'}


def read_pdx(addon):
    # 只加载现有插件的纯数据模块，避免导入其Blender界面与用户场景。
    package = types.ModuleType('_afe32_readonly_pdx')
    package.__path__ = [str(addon)]
    sys.modules[package.__name__] = package
    return importlib.import_module(package.__name__ + '.pdx_data').read_meshfile


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def sub(a, b):
    return tuple(x-y for x, y in zip(a, b))


def rotate(q, v):
    # PDX文件保存xyzw；沿用原生挂点的+Y法线、-Z前向。
    xyz, w = q[:3], q[3]
    t = tuple(2*x for x in cross(xyz, v))
    return tuple(a+w*b+c for a, b, c in zip(v, t, cross(xyz, t)))


def normalized(entries):
    return [(e.key, normalized(e.value) if isinstance(e.value, list) else e.value) for e in entries]


def sections(text):
    return {scalar(e.value, 'key'): e.value for e in parse(text)}


def triangles(tree):
    for mesh in tree.findall('./object/*/mesh'):
        points = list(zip(*[iter(mesh.attrib['p'])]*3))
        for a, b, c in zip(*[iter(mesh.attrib['tri'])]*3):
            yield points[a], points[b], points[c]


def nearest_hit(origin, direction, geometry):
    """只查定位点沿外法线/炮口前向的中心射线，不模拟炮塔完整包络或转动。"""
    nearest = None
    for a, b, c in geometry:
        edge1, edge2 = sub(b, a), sub(c, a)
        h = cross(direction, edge2)
        determinant = dot(edge1, h)
        if abs(determinant) < 1e-9:
            continue
        inverse = 1 / determinant
        offset = sub(origin, a)
        u = inverse * dot(offset, h)
        if u < -1e-7 or u > 1+1e-7:
            continue
        q = cross(offset, edge1)
        v = inverse * dot(direction, q)
        if v < -1e-7 or u+v > 1+1e-7:
            continue
        distance = inverse * dot(edge2, q)
        # 排除与定位点接触的几何面，仅容忍导出浮点误差。
        if distance > 1e-4 and (nearest is None or distance < nearest):
            nearest = distance
    return nearest


def check(addon, base_commit):
    reader = read_pdx(addon)
    current = sections((ROOT / SECTION_PATH).read_text(encoding='utf-8'))
    baseline = sections(subprocess.check_output(
        ['git', 'show', base_commit + ':' + SECTION_PATH], cwd=ROOT).decode('utf-8'))
    # 本轮只调整表现，连现有阵列区段的槽位键也不应改写。
    assert normalized(parse((ROOT / SECTION_PATH).read_text(encoding='utf-8'))) == normalized(
        parse(subprocess.check_output(['git', 'show', base_commit + ':' + SECTION_PATH], cwd=ROOT).decode('utf-8')))
    assert set(current) == set(baseline)
    manifest = json.loads((ROOT / 'art/models/aemusa_fate_escort_32/meshes.json').read_text(encoding='utf-8'))
    entities = {scalar(e.value, 'name'): scalar(e.value, 'pdxmesh')
                for e in parse((ASSETS / 'afe32.asset').read_text(encoding='utf-8')) if e.key == 'entity'}
    types_block = parse((ASSETS / 'afe32.gfx').read_text(encoding='utf-8'))[0].value
    meshes = {scalar(e.value, 'name'): scalar(e.value, 'file') for e in types_block if e.key == 'pdxmesh'}
    trees, geometry = {}, []
    for part in ('bow', 'mid', 'stern'):
        section = current['AEMUSA_FATE_ESCORT_ARRAY_' + part.upper()]
        mesh_name = entities[scalar(section, 'entity')]
        trees[part] = reader(str(ROOT / 'mod' / meshes[mesh_name]))
        geometry.extend(triangles(trees[part]))
    counts = defaultdict(Counter)
    positions, rows, blocked = [], [], []
    for part, tree in trees.items():
        locators = {n.tag: n.attrib for n in tree.findall('./locator/*')}
        section = current['AEMUSA_FATE_ESCORT_ARRAY_' + part.upper()]
        model_rows = {m['name']: m for m in manifest['layout'][part]}
        slots = [e.value for e in section if e.key == 'component_slot']
        assert len(model_rows) == len(slots)
        for slot in slots:
            name, kind = scalar(slot, 'locatorname'), KINDS[scalar(slot, 'template')]
            actual, author = locators[name], model_rows[name]
            p, q = actual['p'], actual['q']
            assert math.isclose(dot(q, q), 1, abs_tol=1e-5), name
            normal, forward = rotate(q, (0, 1, 0)), rotate(q, (0, 0, -1))
            surface = max(NORMALS, key=lambda label: dot(normal, NORMALS[label]))
            assert dot(normal, NORMALS[surface]) > .9999, (name, normal)
            assert dot(p, NORMALS[surface]) > 0, (name, p, surface)
            assert dot(forward, (0, 0, -1)) > .9999, (name, forward)
            x, y, z = author['position']
            assert max(abs(a-b) for a, b in zip(p, (x, z, y))) < 1e-4, name
            assert author['surface'] == surface, name
            assert author['kind'] == kind, name
            positions.append(tuple(round(v, 4) for v in p))
            counts[kind][surface] += 1
            direction = forward if kind == 'T' else normal
            hit = nearest_hit(p, direction, geometry)
            if hit is not None:
                blocked.append(dict(part=part, locator=name, distance=round(hit, 6)))
            rows.append(dict(part=part, locator=name, kind=kind, surface=surface))
    actual_counts = {kind: dict(c) for kind, c in counts.items()}
    assert actual_counts == EXPECTED, actual_counts
    assert len(positions) == len(set(positions)) == 32
    assert not blocked, ('挂点向外或T炮口前方存在几何面', blocked)
    return dict(status='pass', base_commit=base_commit, section_ast_unchanged=True,
                source='actual_pdx_mesh_binary', unique_weapon_positions=32,
                weapon_surface_counts=actual_counts, normalized_quaternions=True,
                normal_matches_surface_and_position=True, all_locators_forward_minus_z=True,
                section_entity_mesh_links='pass', author_positions_match_export=True,
                clearance_rays=dict(count=32, blocked=blocked, scope='T forward; L/M/P outward normal'),
                triangles=len(geometry), runtime='pending',
                limits=['仅检查炮口或挂点中心射线，未模拟真实炮塔包络或转动',
                        '未启动游戏；实际显示、射界、配装及开火仍待验'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--addon', type=Path, default=Path.home() / 'AppData/Roaming/Blender Foundation/Blender/5.1/extensions/user_default/io_pdx_mesh')
    parser.add_argument('--base-commit', default='30e9864')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = check(args.addon, args.base_commit)
    if args.output:
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('AFE32 spatial: PASS | 32 locators | surface counts/orientation/links/legacy AST | runtime pending')
