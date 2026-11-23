"""仅从已保存择途级作者源补中/远景；原主网格、源文件和预览保持字节不变。"""
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
ART = ROOT / 'art/models/aemusa_fate_escort_32'
ASSETS = ROOT / 'mod/gfx/models/aemusa_fate_escort_32'
BLEND = ART / '择途级_32槽.blend'
OUT = ART / 'lod'
PARTS = ('bow', 'mid', 'stern')
RATIOS = (.50, .22)
# 沿用已接旗舰的原生模式；数值为模型单位阈值，不声称已实测画面切换距离。
DISTANCES = (0.0, 220.0, 560.0)
ADDON = Path.home() / 'AppData/Roaming/Blender Foundation/Blender/5.1/extensions/user_default'
sys.path.insert(0, str(ADDON))
from io_pdx_mesh import pdx_data
from io_pdx_mesh.pdx_blender.blender_import_export import export_meshfile


def tree_value(node, ignore_lod=False):
    """比较实际PDX数据，而非只比顶点或名字。"""
    return (node.tag, {k:v for k,v in node.attrib.items() if not(ignore_lod and k=='lod')},
            [tree_value(child, ignore_lod) for child in node])


def triangle_count(shape):
    return sum(len(mesh.get('tri'))//3 for mesh in shape.findall('mesh'))


def bounds(shape):
    coords = [xyz for mesh in shape.findall('mesh')
              for xyz in zip(*[iter(mesh.get('p'))]*3)]
    return [[min(v[axis] for v in coords) for axis in range(3)],
            [max(v[axis] for v in coords) for axis in range(3)]]


def atlas_tiles(mesh):
    # 与旗舰减面流程一致：面属性保留材料格身份，防止UV外推进入邻格。
    attr = mesh.attributes.new('afe32_lod_atlas_tile', 'INT', 'FACE')
    layer = mesh.uv_layers.active.data
    limits = {}
    for face in mesh.polygons:
        points = [layer[i].uv.copy() for i in face.loop_indices]
        u,v = points[0]
        tile = min(3,int(u*4)) + 4*min(1,int(v*2))
        attr.data[face.index].value = tile
        box = limits.setdefault(tile,[1.0,0.0,1.0,0.0])
        for u,v in points:
            box[:] = min(u,box[0]),max(u,box[1]),min(v,box[2]),max(v,box[3])
    return limits


def simplify(obj, level, ratio, scratch):
    # 只处理内存副本。作者源中已完成三角化的实际舰壳不重建、不保存。
    duplicate = obj.copy()
    duplicate.data = obj.data.copy()
    name = obj.data.name+'_lod'+str(level)
    duplicate.data.name = name
    bpy.context.scene.collection.objects.link(duplicate)
    try:
        bpy.ops.object.select_all(action='DESELECT')
        duplicate.select_set(True)
        bpy.context.view_layer.objects.active = duplicate
        limits = atlas_tiles(duplicate.data)
        decimator = duplicate.modifiers.new('择途中远景减面', 'DECIMATE')
        decimator.ratio = ratio
        decimator.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=decimator.name)
        tiles = duplicate.data.attributes['afe32_lod_atlas_tile']
        layer = duplicate.data.uv_layers.active.data
        for face in duplicate.data.polygons:
            u0,u1,v0,v1 = limits[tiles.data[face.index].value]
            for index in face.loop_indices:
                u,v = layer[index].uv
                layer[index].uv = max(u0,min(u,u1)),max(v0,min(v,v1))
        path = scratch/(name+'.mesh')
        export_meshfile(str(path),exp_mesh=True,exp_skel=False,exp_locs=False,exp_selected=True)
        shape, = pdx_data.read_meshfile(str(path)).find('object')
        assert shape.tag==name and shape.get('lod')==[level]
        return shape
    finally:
        mesh = duplicate.data
        bpy.data.objects.remove(duplicate,do_unlink=True)
        bpy.data.meshes.remove(mesh)


def write_native_lods(path, tree):
    # 原版meteor.mesh与已接旗舰共同采用object.loddist和shape.lod。
    # 当前io_pdx_mesh写出器不保留object属性，按项目既有方法补回属性字节。
    obj = tree.find('object')
    obj.set('loddist',list(DISTANCES))
    pdx_data.write_meshfile(str(path),tree)
    if pdx_data.read_meshfile(str(path)).find('object').get('loddist') is None:
        prefix=b'@@b@'+pdx_data.writeProperty('pdxasset',tree.get('pdxasset'))+pdx_data.writeObject(obj,1)
        raw=path.read_bytes()
        assert raw.startswith(prefix)
        path.write_bytes(prefix+pdx_data.writeProperty('loddist',list(DISTANCES))+raw[len(prefix):])


def gfx_text():
    lines=['# 择途级三档原生LOD；原单档主网格保留，复合文件继承近景几何与全部定位器。','objectTypes = {']
    for part in PARTS:
        key='afe32_'+part
        lines += ['  pdxmesh = {',f'    name = "{key}_mesh"',
                  f'    file = "gfx/models/aemusa_fate_escort_32/{key}_lods.mesh"','    scale = 1.0']
        for suffix in ('','_lod1','_lod2'):
            lines += ['    meshsettings = {',f'      name = "{key}{suffix}"','      index = 0',
                      '      texture_diffuse = "afe32_hull_diffuse.dds"',
                      '      texture_normal = "afe32_hull_normal.dds"',
                      '      texture_specular = "afe32_hull_properties.dds"',
                      '      shader = "PdxMeshShip"','    }']
        lines += ['  }']
    return '\n'.join(lines+['}'])+'\n'


def main():
    if not bpy.app.background or bpy.data.filepath:
        raise RuntimeError('请用独立 --background --factory-startup 进程运行。')
    OUT.mkdir(exist_ok=True)
    protected_paths=[BLEND,ART/'meshes.json',ASSETS/'afe32.asset',
                     *(ASSETS/f'afe32_{part}.mesh' for part in PARTS),
                     *ASSETS.glob('*.dds'),*(p for p in (ART/'previews').rglob('*') if p.is_file())]
    protected={p:p.read_bytes() for p in protected_paths}
    # 只读本机真实原生参考，不从文件名猜LOD格式。
    reference=Path('F:/steam/steamapps/common/Stellaris/gfx/models/planets/meteor.mesh')
    reference_tree=pdx_data.read_meshfile(str(reference))
    reference_obj=reference_tree.find('object')
    assert reference_obj.get('loddist') and all(s.get('lod') is not None for s in reference_obj)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    records=[]
    with TemporaryDirectory(prefix='afe32_lods_',dir=OUT) as directory:
        scratch=Path(directory)
        for part in PARTS:
            key='afe32_'+part
            original=pdx_data.read_meshfile(str(ASSETS/(key+'.mesh')))
            tree=deepcopy(original)
            objects=tree.find('object')
            high, = objects
            high.set('lod',[0])
            source=bpy.data.objects[key]
            assert source.type=='MESH' and source.data.uv_layers.active is not None
            source.data.calc_loop_triangles()
            assert len(source.data.loop_triangles)==triangle_count(high)
            for level,ratio in enumerate(RATIOS,1):
                objects.append(simplify(source,level,ratio,scratch))
            combined=scratch/(key+'_lods.mesh')
            write_native_lods(combined,tree)
            # 关键回读仅在候选文件完成后做一次，全部通过才接入生产注册。
            actual=pdx_data.read_meshfile(str(combined)); variants=list(actual.find('object'))
            assert actual.find('object').get('loddist')==list(DISTANCES)
            assert [s.get('lod') for s in variants]==[[0],[1],[2]]
            assert tree_value(variants[0],ignore_lod=True)==tree_value(original.find('object')[0],ignore_lod=True)
            assert tree_value(actual.find('locator'))==tree_value(original.find('locator'))
            high_bounds=bounds(variants[0]); levels=[]
            for level,shape in enumerate(variants):
                materials=[m.find('material') for m in shape.findall('mesh')]
                assert len(materials)==1
                for material in materials:
                    assert material.get('shader')==['PdxMeshShip']
                    for channel,filename in [('diff','afe32_hull_diffuse.dds'),('n','afe32_hull_normal.dds'),('spec','afe32_hull_properties.dds')]:
                        assert material.get(channel)==[filename] and (ASSETS/filename).is_file()
                box=bounds(shape)
                relative_deviation=max(abs(box[end][axis]-high_bounds[end][axis]) /
                                       max(high_bounds[1][axis]-high_bounds[0][axis],.001)
                                       for end in (0,1) for axis in range(3))
                assert relative_deviation<.03, (part,level,'轮廓包围盒偏差超过3%',relative_deviation)
                levels.append(dict(level=level,triangles=triangle_count(shape),bounds=box,
                                   bounding_box_relative_deviation=relative_deviation,
                                   material_channels=['diff','n','spec']))
            records.append(dict(part=part,file=combined.name,levels=levels,
                                locators=len(list(actual.find('locator'))),
                                high_shape_data_unchanged=True,locator_tree_unchanged=True))
        assert all(p.read_bytes()==data for p,data in protected.items())
        for record in records:
            shutil_source=scratch/record['file']
            shutil_source.replace(ASSETS/record['file'])
        (ASSETS/'afe32.gfx').write_text(gfx_text(),encoding='utf-8')
    assert all(p.read_bytes()==data for p,data in protected.items())
    result=dict(date='2026-11-23',mode='native_loddist_per_shape_lod',
                reference=str(reference),reference_distances=reference_obj.get('loddist'),
                distances=list(DISTANCES),ratios=list(RATIOS),parts=records,
                total_triangles=[sum(r['levels'][i]['triangles'] for r in records) for i in range(3)],
                protected_files_byte_unchanged=[p.relative_to(ROOT).as_posix() for p in protected],
                weapon_locators=32,engine_locators=2,source_blend_saved=False,
                runtime_lod_distance_status='pending',media='local_only')
    (OUT/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('AFE32_LOD_COMPLETE '+json.dumps(result['total_triangles']),flush=True)


if __name__=='__main__':
    main()
