"""后台生成择途级32槽本地模型。继承11月21日造型，炮位分布于舰背、舰腹和两舷。"""
import json
import math
import sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / 'art/models/aemusa_fate_escort_32'
HERE.mkdir(parents=True, exist_ok=True)
ASSETS = ROOT / 'mod/gfx/models/aemusa_fate_escort_32'
ASSETS.mkdir(parents=True, exist_ok=True)
import shutil
for suffix in ('diffuse', 'normal', 'properties'):
    source = ROOT / 'art/models/aemusa_fate_escort_candidate_v01/textures' / f'p03_hull_{suffix}.dds'
    shutil.copy2(source, ASSETS / f'afe32_hull_{suffix}.dds')
ORIGINAL = ROOT / 'mod/gfx/models/central_court_v04'
ADDON = Path.home() / 'AppData/Roaming/Blender Foundation/Blender/5.1/extensions/user_default'
sys.path[:0] = [str(ROOT/'tools/art'), str(ADDON)]
import bpy
import bmesh
from mathutils import Vector, Matrix, Euler, Quaternion
from mathutils.bvhtree import BVHTree
import build_milestone4_surface as pipeline
import build_milestone4_graybox as geometry
from build_endgame_runtime_v03 import runtime_material
from io_pdx_mesh.pdx_blender.blender_import_export import export_meshfile
from io_pdx_mesh.pdx_data import read_meshfile

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
pipeline.ROOT, pipeline.EXPORT = ROOT, ASSETS
pipeline.STYLES = ('graphite','slate','pearl','shadow','glass','warm','violet','void')
surface = runtime_material('afe32_hull', ASSETS)
collections = {}
for section in ('bow','mid','stern'):
    c = bpy.data.collections.new('afe32_'+section)
    collections[section] = c
    scene.collection.children.link(c)

def solid(section, name, xyz, faces, role):
    """封闭平面和脊线均来自真实网格，轮廓能用于三视图及原生导出。"""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(xyz, [], faces)
    mesh.update()
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collections[section].objects.link(obj)
    pipeline.map_style(obj,role,surface)
    return obj

# 站位向舰首递增，原生舰首指向 PDX -Z，对应 Blender -Y。
def hull(section, name, rows, role):
    ring = [(-.67,-1),(.67,-1),(1,-.42),(1,.27),(.78,.78),(.36,1),
            (-.36,1),(-.78,.78),(-1,.27),(-1,-.42)]
    verts = [(cx + x*w,-s,zc+z*h) for s,cx,w,zc,h in rows for x,z in ring]
    n = len(ring)
    faces = [tuple(range(n)),tuple(range(len(verts)-n,len(verts)))]
    for j in range(len(rows)-1):
        for k in range(n):
            u = j*n+k
            v = j*n+(k+1)%n
            faces.append((u,v,v+n,u+n))
    return solid(section,name,verts,faces,role)

def centered(section,name,rows,role):
    return hull(section,name,[(s,0,w,z,h) for s,w,z,h in rows],role)

def pair(section,name,rows,role):
    for sign in (-1,1):
        hull(section,name,[(s,x*sign,w,z,h) for s,x,w,z,h in rows],role)

def plaque(section,name,outline,bottom,top,role):
    n = len(outline)
    verts = [(x,-s,z) for z in (bottom,top) for x,s in outline]
    faces = [tuple(range(n)),tuple(range(n,2*n))]
    faces += [(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    return solid(section,name,verts,faces,role)

def bearing(section,x,s,z):
    # 只建承载环；实装炮塔来自游戏组件。
    hull(section,'承重楔座',[(s-1.64,x,.58,z-.78,.17),(s-.85,x,1.12,z-.53,.27),
                            (s+.50,x,1.15,z-.53,.27),(s+1.53,x,.60,z-.74,.19)],'graphite')
    for radius,z0,z1,role in ((1.12,z-.28,z-.13,'shadow'),(.98,z-.13,z-.065,'pearl'),
                              (.80,z-.065,z-.02,'void'),(.49,z-.022,z-.006,'slate')):
        points=[(x+radius*math.cos(2*math.pi*i/16),s+radius*math.sin(2*math.pi*i/16)) for i in range(16)]
        plaque(section,'炮座承载环',points,z0,z1,role)

def spandrel(section,side,knots,role):
    # 舷侧层压饰带。顶边沿脊背改变高度，侧向可见。
    verts=[]
    for s,x,z,w,h in knots:
        verts += [(side*(x+dx*w),-s,z+dz*h) for dx,dz in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    faces=[(0,1,2,3),tuple(range(len(verts)-4,len(verts)))]
    for j in range(len(knots)-1):
        for k in range(4): faces.append((j*4+k,j*4+(k+1)%4,(j+1)*4+(k+1)%4,(j+1)*4+k))
    solid(section,'舷侧饰带',verts,faces,role)

def lights(section,stations,x,z):
    for side in (-1,1):
        for i,s in enumerate(stations):
            w = .22 if i%3 != 0 else .43
            spandrel(section,side,[(s-w,x,z,.045,.055),(s+w,x,z,.045,.055)],'warm')

def nose(section,spinal):
    # 银色肩甲贯穿接口；两侧前缘向船头合拢，保持量产舰的连体骨架。
    centered(section,'舰首接榫',[(5.92,2.35,-.22,.83),(8.5,3.4,-.2,1.13),
                                 (12.4,2.1,-.28,.93)],'graphite')
    if not spinal:
        centered(section,'前舱龙骨',[(8.2,3.25,-.16,1.14),(12,4.1,-.12,1.23),
                                     (17.4,3.25,-.07,1.02),(22.4,1.85,.09,.81),
                                     (28.8,.52,.26,.42),(33.7,.075,.30,.075)],'slate')
        centered(section,'长艏顶甲',[(9,1.31,1.03,.18),(15,2.0,1.12,.28),
                                    (18.4,1.95,1.01,.25),(23.4,1.34,.91,.20),
                                    (32.9,.06,.36,.06)],'pearl')
        centered(section,'航向嵌线',[(12,.07,1.34,.035),(17,.22,1.35,.035),
                                   (22,.14,1.14,.03),(29.8,.03,.56,.025)],'slate')
        for sign in (-1,1):
            spandrel(section,sign,[(10.8,1.10,1.28,.025,.03),(14.18,1.14,1.38,.08,.031),
                                  (16.85,1.30,1.39,.045,.03),(19.4,1.17,1.22,.01,.02)],'glass')
            for s in (10.0,10.65,11.30,11.95):
                plaque(section,'前舱维护阶',[(sign*2.20,s),(sign*2.58,s+.20),
                                         (sign*2.58,s+.38),(sign*2.20,s+.18)],1.02,1.15,'shadow')
        pair(section,'舰首炮座舷台',[(7.0,2.3,.96,-.15,.80),(10.8,3.8,1.65,.03,1.0),
                                    (14.8,4.32,1.65,.18,1.07),(17.0,4.12,1.35,.2,.94),
                                    (23,2.45,.25,.40,.35)],'slate')
        pair(section,'前舷尖瓣',[(6.65,2.64,.69,.62,.27),(11.0,4.4,.8,.86,.36),
                               (14.3,5.3,.6,.94,.27),(18,4.24,.48,.81,.19),
                               (23.8,2.29,.09,.54,.08)],'pearl')
        for sign in (-1,1):
            spandrel(section,sign,[(9.1,3.78,.52,.09,.08),(13.8,5.88,.45,.12,.095),
                                  (15.7,5.81,.42,.14,.085),(22.1,3.0,.35,.04,.04)],'violet')
    else:
        # 双颚斜削、内侧磁轨和深槽形成固定主炮读形；只在最后一段留出真实炮口。
        centered(section,'主炮封闭后膛',[(6.0,2.4,-.15,.80),(9.3,3.9,-.13,1.21),
                                       (12.1,2.25,-.48,.45),(15.6,1.45,-.76,.24)],'slate')
        pair(section,'长脊侧颚',[(8.1,2.4,1.5,-.05,1),(11.3,3.12,1.9,-.06,1.27),
                               (15.4,3.53,1.77,-.08,1.14),(21.5,2.86,1.24,-.12,.94),
                               (27.3,1.76,.69,-.03,.61),(30.4,1.53,.11,-.04,.12)],'slate')
        pair(section,'磁轨护鞘',[(9.3,2.6,.92,.88,.27),(13.8,3.37,1.22,1.08,.34),
                               (19.7,3.01,1.02,.83,.29),(26.1,1.98,.53,.56,.19),
                               (29.9,1.54,.08,.08,.055)],'pearl')
        pair(section,'内侧磁轨',[(11.8,1.23,.21,.14,.22),(17,1.47,.19,.10,.20),
                               (21,1.31,.16,.06,.18),(27.8,1.04,.12,-.02,.12)],'violet')
        for sign in (-1,1):
            spandrel(section,sign,[(10.5,2.55,1.22,.03,.04),(13.7,3.32,1.44,.12,.035),
                                  (17,3.12,1.32,.11,.04),(24,2.27,.91,.04,.03)],'glass')
        for s in (12.8,16.6,20.4,24.2):
            for sign in (-1,1):
                spandrel(section,sign,[(s-.15,1.22,.04,.23,.09),(s+.15,1.22,.04,.23,.09)],'warm')
        centered(section,'固定炮管内芯',[(10.5,.76,-.37,.39),(21.5,.58,-.25,.29),
                                         (27.9,.38,-.15,.22),(28.22,.31,-.14,.15)],'void')

def middle():
    p='mid'
    centered(p,'装甲住舱', [(-10.5,2.45,-.26,.98),(-8.3,3.39,-.2,1.24),
                            (-3.8,4.05,-.16,1.37),(2,4.12,-.19,1.30),(6.58,2.6,-.21,.95)],'graphite')
    pair(p,'舷台', [(-10.3,2.8,1.02,-.2,.76),(-7.8,4.32,1.65,-.12,.98),
                    (-3.4,5.20,1.66,-.04,1.16),(.65,4.91,1.81,.09,1.25),
                    (3.0,4.5,1.58,.12,1.09),(6.54,2.65,1.08,-.07,.82)],'slate')
    pair(p,'舷侧长羽护板',[(-10.15,3.19,.44,.68,.17),(-7.5,4.55,.77,.96,.23),
                          (-3.4,5.79,.85,1.17,.24),(1.3,6.11,.72,1.16,.21),
                          (4.5,4.59,.53,.94,.17),(6.24,3.15,.21,.70,.12)],'pearl')
    for sign in (-1,1):
        spandrel(p,sign,[(-8.2,5.9,.06,.09,.1),(-3.3,6.91,.17,.12,.10),
                         (1.1,6.86,.19,.12,.1),(5.2,4.4,.30,.06,.05)],'violet')
    # 舰桥自前向后层层升起；深色连续舷窗，暖色单元沿边缘分隔。
    centered(p,'舰桥下层',[(-8.7,1.4,1.25,.37),(-7.0,2.28,1.38,.60),
                           (-3.2,2.18,1.42,.67),(-.6,1.02,1.3,.38)],'shadow')
    centered(p,'主观察廊',[(-7.9,1.22,2.02,.23),(-6.4,1.88,2.18,.34),
                           (-3.6,1.74,2.21,.32),(-1.33,.72,1.91,.19)],'glass')
    centered(p,'舰桥顶盖',[(-8.1,1.02,2.35,.13),(-6.37,1.91,2.53,.17),
                           (-3.98,1.73,2.58,.14),(-1.56,.80,2.15,.12)],'pearl')
    centered(p,'指挥脊',[(-7.53,.26,2.67,.10),(-6.1,.46,3.05,.33),
                         (-4.8,.30,2.85,.22),(-3.3,.09,2.68,.05)],'slate')
    lights(p,[-6.35,-5.69,-5.04,-4.40],1.84,2.21)
    for sign in (-1,1):
        spandrel(p,sign,[(-7.17,1.55,2.32,.09,.035),(-5.55,1.89,2.38,.07,.035),
                         (-2.5,1.29,2.16,.05,.03)],'violet')
        for s in (-7.80,-6.96,-6.11,-5.26,-4.41):
            x=3.20*sign
            plaque(p,'服务间通风盖',[(x-.30,s),(x+.30,s+.13),(x+.30,s+.43),(x-.30,s+.29)],1.03,1.12,'void')
    # 一对沿舷弯回舰桥的紫色护板，以侧翼硬点之间的实板呈现择途的双线纹样。
    pair(p,'内舷楔形边框',[(-9.2,2.32,.12,.97,.09),(-6.7,3.02,.43,1.16,.14),
                        (-3.2,3.42,.51,1.30,.15),(-.1,3.15,.47,1.28,.14),
                        (2.28,2.21,.29,1.20,.15),(4.82,1.31,.065,1.04,.09)],'shadow')
    pair(p,'内舷釉紫嵌片',[(-8.8,2.4,.05,1.08,.04),(-6.65,3.02,.28,1.30,.05),
                        (-3.2,3.42,.34,1.45,.055),(-.1,3.15,.30,1.42,.05),
                        (2.28,2.21,.19,1.35,.05),(4.50,1.45,.035,1.19,.03)],'glass')
    for sign in (-1,1):
        for s,x,z in [(-4.85,3.23,1.46),(-4.43,3.29,1.48),(-4.01,3.33,1.49)]:
            spandrel(p,sign,[(s-.11,x,z,.15,.018),(s+.09,x,z,.15,.018)],'warm')
        for s,x,z in [(-3.8,6.89,.50),(-3.2,6.89,.51),(-2.6,6.87,.53),(-2.0,6.85,.54),(-1.4,6.82,.56)]:
            spandrel(p,sign,[(s-.12,x,z,.08,.08),(s+.12,x,z,.08,.08)],'warm')

def stern():
    p='stern'
    centered(p,'工程舱主梁',[(-29.0,.82,-.53,.42),(-25.7,1.5,-.48,.65),(-19.3,2.25,-.34,.93),
                            (-13.8,3.10,-.19,1.12),(-10.15,2.61,-.25,.99)],'graphite')
    centered(p,'机务脊背',[(-25.8,.48,.24,.20),(-22.7,1.07,.49,.34),
                           (-17.03,1.53,.73,.38),(-11.0,1.59,.87,.34)],'shadow')
    for sign in (-1,1):
        # 扫向后方的驱动梁与外侧机舱结构相连。
        hull(p,'推进舱承力梁',[(s,sign*x,w,z,h) for s,x,w,z,h in
            [(-29,5.82,.68,-.17,.52),(-23.7,4.64,1.23,-.05,.69),(-18.5,3.58,1.57,.0,.86),
             (-12.8,2.98,1.43,-.02,.94),(-10.2,2.85,.91,-.10,.78)]],'slate')
        hull(p,'发动机整流罩',[(s,sign*x,w,z,h) for s,x,w,z,h in
            [(-31.1,6.30,1.29,-.2,.85),(-29.6,6.19,1.41,-.13,.97),(-24.8,5.88,1.19,-.03,.93),
             (-20.1,5.18,.88,.12,.73),(-16.7,4.22,.20,.22,.23)]],'slate')
        hull(p,'机舱银甲',[(s,sign*x,w,z,h) for s,x,w,z,h in
            [(-30.9,6.20,.97,.48,.28),(-28.4,6.09,1.13,.74,.31),(-24.4,5.76,.91,.71,.26),
             (-19.5,4.98,.55,.64,.22),(-16.4,4.08,.08,.31,.06)]],'pearl')
        for s,x in [(-28.1,6.09),(-27.2,6.04),(-26.3,5.98),(-25.4,5.90)]:
            plaque(p,'散热片',[(sign*x-.44,s),(sign*x+.45,s+.10),(sign*x+.44,s+.34),(sign*x-.44,s+.23)],.96,1.09,'slate')
        spandrel(p,sign,[(-25.02,5.82,1.02,.04,.03),(-23.4,5.64,1.0,.16,.04),
                         (-21.25,5.32,.92,.12,.03),(-18.6,4.66,.78,.03,.02)],'glass')
        hull(p,'尾段桁架端梁',[(-24.2,sign*4.15,.08,-.49,.12),(-22.1,sign*3.60,.86,-.51,.24),
                              (-19.7,sign*2.76,1.03,-.44,.34),(-18.5,sign*2.9,.75,-.35,.36)],'shadow')
        for i,role in enumerate(('void','violet','glass')):
            scale=(1,.74,.54)[i]
            hull(p,'主引擎矩形内膛',[(s,sign*6.30,scale*1.20,-.20,scale*.70) for s in (-31.19-i*.039,-31.04-i*.039)],role)
        spandrel(p,sign,[(-29.82,7.63,-.06,.08,.07),(-27,7.42,.04,.11,.08),
                         (-22.2,6.49,.13,.11,.08),(-19,5.61,.20,.05,.05)],'violet')
    for s in [-21.1,-20.15,-19.2,-18.25,-17.3,-16.35]:
        plaque(p,'中央机务沟槽',[(-.65,s),(.65,s),(.72,s+.27),(-.72,s+.27)],.96,1.05,'void')
    # 人员舱门与工程接驳标识集中在实体舱段。
    for sign in (-1,1):
        plaque(p,'检修舱口',[(sign*.9,-14.8),(sign*1.56,-14.36),(sign*.94,-13.98),(sign*.52,-14.38)],1.06,1.18,'warm')


nose('bow',False)
middle()
stern()
# 作者空间：x为左右，-Y为前向，+Z为舰背；导出PDX坐标为(x,z,y)。
# 所有旋转只绕舰体纵轴滚转，腹部和侧舷炮座的法线朝外，T炮仍向舰首。
def hull_bvh(objects):
    vertices, polygons = [], []
    for obj in objects:
        if obj.type != 'MESH':
            continue
        offset = len(vertices)
        vertices.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
        polygons.extend(tuple(offset+i for i in p.vertices) for p in obj.data.polygons)
    return BVHTree.FromPolygons(vertices, polygons, all_triangles=False)

base_hull = {part:hull_bvh(list(c.objects)) for part,c in collections.items()}
layout = {part: [] for part in collections}
roll = {'dorsal':0, 'ventral':math.pi, 'port':-math.pi/2, 'starboard':math.pi/2}

def mount(part, kind, face, station, lateral=0):
    rotation = Euler((0,roll[face],0), 'XYZ')
    normal = rotation.to_matrix() @ Vector((0,0,1))
    origin = Vector((lateral,-station,0))
    hit, _, _, _ = base_hull[part].ray_cast(origin+normal*50, -normal, 100)
    assert hit is not None, (part,kind,face,station,lateral,'无承力表面')
    position = hit+normal*.25
    index = sum(row['kind']==kind for row in layout[part])+1
    prefix={'T':'t_gun','L':'large_gun','M':'medium_gun','P':'point_defence'}[kind]
    row=dict(kind=kind,name=f'{prefix}_{index:02d}',surface=face,
             position=list(position),rotation_euler=list(rotation),normal=list(normal),
             forward=list(rotation.to_matrix() @ Vector((0,-1,0))),surface_anchor=list(hit))
    layout[part].append(row)
    return row

# T炮后膛在实体前舱落座，长炮道伸向舰首；上下两组纵向错开。
for face,station,lateral in [('dorsal',20.5,.85),('ventral',18.5,1.35)]:
    for sign in (-1,1):
        row=mount('bow','T',face,station,sign*lateral)
        row['position'][1]-=9.12
        row['position'][2]+=row['normal'][2]*.40
        row['muzzle_offset_from_casing']=.12
# L炮背6/腹6；每组上下纵向错开，避免全部投影到同一条甲板线。
for sign in (-1,1):
    mount('bow','L','dorsal',10.2,sign*3.8)
for sign in (-1,1):
    mount('bow','L','ventral',16.4,sign*4.0)
mount('mid','L','dorsal',4.0,0)
for sign in (-1,1):
    mount('mid','L','dorsal',-3.5,sign*5.2)
mount('mid','L','ventral',-7.0,0)
for sign in (-1,1):
    mount('mid','L','ventral',1.5,sign*4.7)
mount('stern','L','dorsal',-13.3,0)
mount('stern','L','ventral',-17.7,0)
# M炮沿左右侧舷布置，端面竖直；P炮分散覆盖背、腹和两舷。
for part,stations in [('mid',(2.5,-4.0)),('stern',(-19.3,-24.6))]:
    for station in stations:
        for face in ('port','starboard'):
            mount(part,'M',face,station)
for part,upper,lower,side in [('mid',-9.5,4.8,-8.5),('stern',-23.8,-27.5,-29.2)]:
    mount(part,'P','dorsal',upper)
    mount(part,'P','ventral',lower)
    for face in ('port','starboard'):
        mount(part,'P',face,side)

# 统一用炮座局部坐标造型，之后和定位器使用同一个刚体旋转与平移。
for part,rows in layout.items():
    for row in rows:
        position=Vector(row['position']); rotation=Euler(row['rotation_euler'],'XYZ')
        geometry.locator(collections[part],row['name'],position,rotation)
        previous=set(collections[part].objects)
        kind=row['kind']
        if kind=='T':
            hull(part,'T炮道护鞘',[(-9,0,.52,-.33,.32),(-2,0,.43,-.18,.22),
                                  (0,0,.31,-.10,.15)],'pearl')
            hull(part,'T炮道内芯',[(-8,0,.18,-.01,.05),(.04,0,.18,-.01,.05)],'violet')
            # 后膛承力榫与本段实体舰壳重叠连接；炮口比护鞘最前缘伸出0.08。
            hull(part,'T后膛承力榫',[(-9,0,.48,-.66,.26),(-7.6,0,.43,-.60,.22)],'slate')
            position += Vector((0,.12,0))
        else:
            radius={'L':1.05,'M':.65,'P':.42}[kind]
            hull(part,'炮台承力座',[(-radius*1.3,0,radius*.6,-.42,.2),
                                   (0,0,radius,-.25,.16),
                                   (radius*1.3,0,radius*.6,-.42,.2)],'slate')
            for factor,dz,role in [(1,-.12,'shadow'),(.88,-.06,'pearl'),(.65,-.015,'void')]:
                points=[(radius*factor*math.cos(i*math.tau/16),radius*factor*math.sin(i*math.tau/16)) for i in range(16)]
                plaque(part,'炮位承载环',points,dz-.05,dz,role)
        transform=Matrix.Translation(position) @ rotation.to_matrix().to_4x4()
        for obj in set(collections[part].objects)-previous:
            obj.data.transform(transform)
            obj.data.update()
for i,x in enumerate((-6.30,6.30),1):
    geometry.locator(collections['stern'],f'engine_large_{i:02d}',(x,31.22,-.2),(0,0,math.pi))

# 只核对模型几何：T炮口前向与其余炮座法线方向离开本舰，没有宣称实机射界通过。
whole_hull=hull_bvh([obj for c in collections.values() for obj in c.objects])
for part,rows in layout.items():
    for row in rows:
        direction=Vector(row['forward'] if row['kind']=='T' else row['normal'])
        start=Vector(row['position'])+direction*.01
        hit,_,_,distance=whole_hull.ray_cast(start,direction,250)
        row['outward_clearance']='clear' if hit is None else distance
        assert hit is None, (part,row['name'],'出射方向被本舰模型遮挡',distance)
records=[]
for part,c in collections.items():
    record=pipeline.export_group(c,export_meshfile,read_meshfile)
    tree=read_meshfile(str(ASSETS/(c.name+'.mesh')))
    actual={n.tag:n.attrib for n in tree.findall('./locator/*')}
    for row in layout[part]:
        x,y,z=row['position']; p=actual[row['name']]['p']; q=actual[row['name']]['q']
        assert max(abs(a-b) for a,b in zip(p,(x,z,y)))<1e-4
        native_q=Quaternion((q[3],q[0],q[1],q[2]))
        native_normal=native_q @ Vector((0,1,0))
        nx,ny,nz=row['normal']
        assert (native_normal-Vector((nx,nz,ny))).length<1e-4
        assert (native_q @ Vector((0,0,-1))-Vector((0,0,-1))).length<1e-4
        row['pdx_position']=p
        row['pdx_quaternion_xyzw']=q
    records.append(record)
gfx=['# 择途级32槽独立网格；二进制资源只留本地。','objectTypes = {']
entities=['# 新三段与公共装配根对齐；不覆盖旧6L和X区段。']
for row in records:
    name=row['part']; shape,=row['shape_names']
    gfx += ['  pdxmesh = {',f'    name = "{name}_mesh"',f'    file = "gfx/models/aemusa_fate_escort_32/{name}.mesh"',
            '    scale = 1.0','    meshsettings = {',f'      name = "{shape}"','      index = 0',
            '      texture_diffuse = "afe32_hull_diffuse.dds"','      texture_normal = "afe32_hull_normal.dds"',
            '      texture_specular = "afe32_hull_properties.dds"','      shader = "PdxMeshShip"','    }','  }']
    entities += ['entity = {',f'  name = "{name}_entity"',f'  pdxmesh = "{name}_mesh"','  default_state = "idle"']
    for state,particle in [('idle','generic_big_2_5_exhaust_circle_idle'),('moving','generic_big_3_exhaust_circle_moving')]:
        entities.append(f'  state = {{ name = "{state}" state_time = 5')
        if name.endswith('stern'):
            for i in (1,2):
                entities.append(f'    event = {{ time = 0 node = "engine_large_0{i}" particle = "{particle}" keep_particle = yes trigger_once = yes }}')
        entities.append('  }')
    entities += ['  state = { name = "death" state_time = 5 looping = no }','}']
(ASSETS/'afe32.gfx').write_text('\n'.join(gfx+['}'])+'\n',encoding='utf-8')
(ASSETS/'afe32.asset').write_text('\n'.join(entities)+'\n',encoding='utf-8')
(HERE/'meshes.json').write_text(json.dumps(dict(schema_version=2,updated='2026-11-22',author_space='X左右 Y舰尾 Z舰背',pdx_space='X左右 Y舰背 Z舰尾',meshes=records,layout=layout),indent=2,ensure_ascii=False)+'\n',encoding='utf-8')

def camera_view(offset,scale):
    scene.camera.location=Vector(offset)
    scene.camera.rotation_euler=(-scene.camera.location).to_track_quat('-Z','Y').to_euler()
    scene.camera.data.ortho_scale=scale

def area(name,pos,energy,size,color):
    light=bpy.data.lights.new(name,'AREA')
    light.energy=energy
    light.shape='DISK'
    light.size=size
    light.color=color
    obj=bpy.data.objects.new(name,light)
    scene.collection.objects.link(obj)
    obj.location=pos
    obj.rotation_euler=(-obj.location).to_track_quat('-Z','Y').to_euler()

world=bpy.data.worlds.new('Studio')
scene.world=world
world.use_nodes=True
world.node_tree.nodes['Background'].inputs['Color'].default_value=(.29,.32,.44,1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value=.38
area('左上柔光',(-30,-26,46),43000,38,(.91,.94,1))
area('暖侧补光',(22,15,34),29000,30,(1,.94,.92))
area('后方轮廓',(-20,44,21),30000,26,(.60,.67,1))
area('舰腹柔光',(-28,-24,-40),42000,38,(.91,.94,1))
area('舰腹侧补',(26,25,-28),26000,30,(.84,.87,1))
cam=bpy.data.cameras.new('预览正交')
scene.camera=bpy.data.objects.new(cam.name,cam)
scene.collection.objects.link(scene.camera)
cam.type='ORTHO'
scene.render.engine='CYCLES'
scene.cycles.device='CPU'
scene.cycles.samples=12
scene.cycles.use_denoising=True
scene.render.threads_mode='FIXED'
scene.render.threads=3
scene.render.film_transparent=True
scene.render.resolution_x=1280
scene.render.resolution_y=630
scene.render.resolution_percentage=100
scene.view_settings.view_transform='AgX'
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGBA'
scene.render.image_settings.color_depth='8'
camera_view((54,-35,34),69)
for image in bpy.data.images:
    if image.filepath.endswith('.dds'):image.pack()
bpy.context.preferences.filepaths.save_version=0

out=HERE/'previews'
out.mkdir(exist_ok=True)
camera_view((54,-32,42),73)
bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'择途级_32槽.blend'))
for view,offset,scale in [('hero',(54,-32,42),73),('ventral',(54,-32,-42),73),
                          ('starboard',(75,0,0),74),('plan',(0,0,75),75)]:
    camera_view(offset,scale)
    if view=='plan':
        scene.camera.rotation_euler=(0,0,math.pi/2)
    scene.render.filepath=str(out/(view+'.png'))
    bpy.ops.render.render(write_still=True)
print('AFE32: 32 distributed locators; surface anchors, outward paths and PDX rotations checked.',flush=True)
