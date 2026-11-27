"""在独立后台Blender中读取既有平台模型，只输出两张透明图标母版。"""
import json
from pathlib import Path
import sys

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'art/models/central_court_readability_v05'
OUTPUT = ROOT / 'art/icons/world_former_batch01'
RUNTIME = ROOT / 'mod/gfx/models/central_court_v04'

if not bpy.app.background or bpy.data.filepath:
    raise RuntimeError('只允许独立后台factory-startup；禁止读取或改动用户交互场景。')
if any((OUTPUT / 'sources' / f'world_former_{part}_v01.png').exists() for part in ('base', 'active')):
    raise FileExistsError('本批母版已存在，停止重绘；调整构图时另建版本，保留既有候选。')

# 当前模型必须仍对应此作者源的已验证导出，避免悄悄拿旧模型制作新图标。
inputs = ['ccv04_runtime_worldformer_base.mesh', 'ccv04_runtime_worldformer_active.mesh']
inputs += [f'cc_surface_v05_{suffix}.dds' for suffix in ('diffuse', 'normal', 'properties')]
for name in inputs:
    assert (SOURCE / 'export' / name).read_bytes() == (RUNTIME / name).read_bytes(), name

bpy.ops.wm.open_mainfile(filepath=str(SOURCE / 'central_court_readability_v05.blend'))
for collection in bpy.data.collections:
    collection.hide_viewport = False
bpy.context.view_layer.update()

scene = bpy.data.scenes.new('造境平台图标_离线输出')
bpy.context.window.scene = scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 20
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 4
scene.render.threads_mode = 'FIXED'
scene.render.threads = 3
scene.render.resolution_x = scene.render.resolution_y = 512
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.view_settings.view_transform = 'AgX'
scene.view_settings.exposure = 1.0
scene.world = bpy.data.worlds.new('图标柔光')
scene.world.use_nodes = True
scene.world.node_tree.nodes['Background'].inputs[0].default_value = (.32, .38, .48, 1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value = .55

for i, (position, energy, size) in enumerate((((-25, 10, 48), 58000, 30), ((30, -25, 25), 40000, 25), ((8, 35, 12), 28000, 18))):
    data = bpy.data.lights.new(f'图标柔光{i}', 'AREA')
    data.energy, data.size = energy, size
    light = bpy.data.objects.new(data.name, data)
    scene.collection.objects.link(light)
    light.location = position
    light.rotation_euler = (-light.location).to_track_quat('-Z', 'Y').to_euler()
camera_data = bpy.data.cameras.new('图标正交镜头')
camera_data.type = 'ORTHO'
camera = bpy.data.objects.new(camera_data.name, camera_data)
scene.collection.objects.link(camera)
scene.camera = camera
scene_groups = {}
for part in ('base', 'active'):
    collection = bpy.data.collections.new('icon_worldformer_' + part)
    scene.collection.children.link(collection)
    for original in bpy.data.collections['ccv03_worldformer_' + part].objects:
        if original.type != 'MESH':
            continue
        copied = original.copy()
        copied.data = original.data.copy()
        collection.objects.link(copied)
        copied.matrix_world = original.matrix_world.copy()
        copied.hide_render = False
    scene_groups[part] = collection

OUTPUT.joinpath('sources').mkdir(parents=True, exist_ok=True)
records = []
for part, shown in scene_groups.items():
    for key, collection in scene_groups.items():
        collection.hide_render = key != part
    bpy.context.view_layer.update()
    points = [obj.matrix_world @ Vector(corner) for obj in shown.objects for corner in obj.bound_box]
    low = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    high = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    center = (low + high) / 2
    # 两阶段使用相同方位，分别适配投影边界；不把演示星球混入图标。
    camera.location = center + Vector((44, -50, 38))
    camera.rotation_euler = (center-camera.location).to_track_quat('-Z', 'Y').to_euler()
    inverse = camera.rotation_euler.to_matrix().transposed()
    projected = [inverse @ (p-center) for p in points]
    width = max(p.x for p in projected)-min(p.x for p in projected)
    height = max(p.y for p in projected)-min(p.y for p in projected)
    camera_data.ortho_scale = max(width, height)*1.12
    path = OUTPUT / 'sources' / f'world_former_{part}_v01.png'
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    records.append(dict(stage=part, collection='ccv03_worldformer_'+part,
                        source=path.relative_to(ROOT).as_posix(), source_size=[512, 512],
                        camera_offset=[44, -50, 38], ortho_scale=camera_data.ortho_scale,
                        object_count=len(shown.objects),
                        triangles=sum(len(obj.data.polygons) for obj in shown.objects)))

report = dict(source_blend=(SOURCE/'central_court_readability_v05.blend').relative_to(ROOT).as_posix(),
              runtime_input_bytes_match_v05_export=True, existing_geometry_and_materials=True,
              original_model_written=False, background_only=True, source_media_uploaded=False,
              renderer=bpy.app.version_string, render_engine='CYCLES', exposure=1.0,
              note='仅图标离线渲染；不以Blender材质代理证明实体游戏曝光。', assets=records)
(OUTPUT/'render_manifest.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
print('WORLD_FORMER_ICONS_RENDERED: 2 local transparent sources; original assets unchanged.', flush=True)
