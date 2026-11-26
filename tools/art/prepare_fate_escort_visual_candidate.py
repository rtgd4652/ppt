"""保全既有择途级旧型素材并核对混装接线；不修改生产脚本，不运行Blender或游戏。"""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
ART = ROOT/'art/models/aemusa_fate_escort_candidate_v01'
ASSETS = ART/'export'
SOURCE = ROOT/'temp/p03_art_20261121/p03_visual/gfx/models/p03_candidate'
ADDON = Path.home()/'AppData/Roaming/Blender Foundation/Blender/5.1/extensions/user_default/io_pdx_mesh'
sys.path[:0] = [str(ROOT/'tools/art'), str(ROOT/'tools/build')]
from check_fate_escort_layout import read_pdx
from package_p03_legacy_visual import replace_legacy_entities, sections, entities, VISUALS, parse, scalar

FILES = [*(f'p03study_{name}.mesh' for _,name in VISUALS.values()),
         'p03study.asset','p03study.gfx',
         *(f'p03_hull_{channel}.dds' for channel in ('diffuse','normal','properties'))]
KINDS = {'invisible_titanic_fixed':'T','invisible_extra_large_fixed':'X',
         'large_turret':'L','medium_turret':'M','point_defence_turret':'P'}


def children(entries, key):
    return [entry.value for entry in entries if entry.key==key]


def vertices(shape):
    return {tuple(point) for mesh in shape.findall('mesh') for point in zip(*[iter(mesh.get('p'))]*3)}


def main(source, addon):
    ASSETS.mkdir(exist_ok=True)
    source = source or (ASSETS if all((ASSETS/name).is_file() for name in FILES) else SOURCE)
    for name in FILES:
        original, target = source/name, ASSETS/name
        if not original.is_file():
            raise ValueError(f'缺少已有素材：{original}')
        if target.exists() and target.read_bytes()!=original.read_bytes():
            raise ValueError(f'稳定目录已有不同素材，保留原文件等待核对：{target}')
        if not target.exists():
            shutil.copy2(original,target)
        assert target.read_bytes()==original.read_bytes()
    section_path=ROOT/'mod/common/section_templates/aemusa_fate_escort_sections.txt'
    production=section_path.read_bytes()
    proposed=replace_legacy_entities(production.decode('utf-8'))
    definitions=sections(proposed)
    # 可选接线完整保留七段；不会把11月21日仅含旧四段的试装脚本覆盖到新版。
    roots=parse((ROOT/'mod/gfx/models/central_court_v04/_central_court_v04_entities.asset').read_text(encoding='utf-8'))
    root=next(e.value for e in roots if e.key=='entity' and scalar(e.value,'name')=='ccv04_strategic_cruiser_entity')
    markers={scalar(loc,'name'):next(e.value for e in loc if e.key=='position') for loc in children(root,'locator')}
    for name in ('part1','part2','part3'):
        assert [float(e.value) for e in markers[name]]==[0,0,0]
    binding={}
    meshfiles={}
    for directory,asset,gfx in [(ASSETS,'p03study.asset','p03study.gfx'),
                                (ROOT/'mod/gfx/models/aemusa_fate_escort_32','afe32.asset','afe32.gfx')]:
        binding.update({scalar(e.value,'name'):scalar(e.value,'pdxmesh')
                        for e in parse((directory/asset).read_text(encoding='utf-8')) if e.key=='entity'})
        for e in parse((directory/gfx).read_text(encoding='utf-8'))[0].value:
            if e.key=='pdxmesh':
                assert scalar(e.value,'scale')=='1.0'
                meshfiles[scalar(e.value,'name')]=(directory/Path(scalar(e.value,'file')).name,e.value)
    read=read_pdx(addon)
    report=[];trees={}
    for key,body in definitions.items():
        entity=scalar(body,'entity');mesh= binding[entity];path,gfx=meshfiles[mesh]
        tree=read(str(path));trees[key]=tree
        locs={loc.tag:loc.attrib for loc in tree.findall('./locator/*')}
        slots=children(body,'component_slot')
        expected={scalar(slot,'locatorname') for slot in slots}
        assert expected<=locs.keys() and len(expected)==len(slots)
        shapes=list(tree.find('object')); high=next(s for s in shapes if s.get('lod',[0])==[0])
        registered={scalar(row,'name') for row in children(gfx,'meshsettings')}
        assert {s.tag for s in shapes}==registered
        for shape in shapes:
            for material in shape.findall('mesh/material'):
                assert material.get('shader')==['PdxMeshShip']
                for channel in ('diff','n','spec'):
                    filename,=material.get(channel);assert (path.parent/filename).is_file()
        if scalar(body,'fits_on_slot')=='stern':
            assert {'engine_large_01','engine_large_02'}<=locs.keys()
        report.append(dict(section=key,slot=scalar(body,'fits_on_slot'),entity=entity,
                           mesh=path.relative_to(ROOT).as_posix(),levels=len(shapes),
                           near_triangles=sum(len(m.get('tri'))//3 for m in high.findall('mesh')),
                           weapons=dict(Counter(KINDS[scalar(slot,'template')] for slot in slots)),
                           weapon_locator_count=len(expected),all_locator_count=len(locs)))
    # 两套造型来自同一三段坐标系；比较已有承力接榫的截面，而不声称遍历炮塔包络。
    joints=[]
    for legacy,array,planes in [('BOW','BOW',[-5.92]),('SPINAL_BOW','BOW',[-5.92]),
                                ('MID','MID',[-6.58,10.5]),('STERN','STERN',[10.15])]:
        a=vertices(trees['AEMUSA_FATE_ESCORT_'+legacy].find('object')[0])
        b=vertices(trees['AEMUSA_FATE_ESCORT_ARRAY_'+array].find('object')[0])
        for plane in planes:
            ring_a={v for v in a if abs(v[2]-plane)<1e-4}
            ring_b={v for v in b if abs(v[2]-plane)<1e-4}
            assert ring_a and ring_a==ring_b
            joints.append(dict(legacy=legacy,array=array,pdx_z=plane,
                               unique_points=len(ring_a),exact_positions_match=True))
    palettes=[]
    for channel in ('diffuse','normal','properties'):
        a=ASSETS/f'p03_hull_{channel}.dds'
        b=ROOT/'mod/gfx/models/aemusa_fate_escort_32'/f'afe32_hull_{channel}.dds'
        assert a.read_bytes()==b.read_bytes()
        palettes.append(dict(channel=channel,byte_identical=True))
    variants={slot:[row for row in report if row['slot']==slot] for slot in ('bow','mid','stern')}
    mixes=[]
    for selected in product(variants['bow'],variants['mid'],variants['stern']):
        weapons=Counter()
        for row in selected:weapons.update(row['weapons'])
        mixes.append(dict(sections=[row['section'] for row in selected],weapons=dict(weapons),
                          weapon_slots=sum(weapons.values()),
                          near_triangles=sum(row['near_triangles'] for row in selected)))
    assert len(mixes)==12 and section_path.read_bytes()==production
    result=dict(date='2026-11-26',source_revision=subprocess.check_output(['git','rev-parse','--short','HEAD'],cwd=ROOT,text=True).strip(),
                visual_review_status='pending_human_review',production_sections_changed=False,
                source_assets_preserved=True,root_scale=scalar(root,'scale'),
                section_attachments='part1/part2/part3 all at origin; individual mesh scale1',
                sections=report,seam_cross_sections=joints,shared_palette=palettes,
                mixed_configurations=mixes,checks='section references/locators/materials/seams only',
                runtime='pending_mixed_visual_observation',full_turret_envelope='not_checked',
                media='local_only')
    (ART/'visual_readiness.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('择途级可选接线已准备：7区段、12种组合；原生产脚本未改，外观待评审。')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-assets',type=Path,help='可选指定已有四网格三贴图与注册的来源目录')
    parser.add_argument('--addon-root',type=Path,default=ADDON,help='仅用于纯数据回读，不启动Blender')
    args=parser.parse_args()
    main(args.source_assets,args.addon_root)
