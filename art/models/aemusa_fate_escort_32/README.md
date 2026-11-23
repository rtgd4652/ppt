# 择途级32槽本地模型

2026-11-22：保持4T＋12L＋8M＋8P和三段槽名，改为舰背、舰腹与左右舷的立体炮位。原稿已保存在本机 `temp/p03_32_dorsal_backup_20261122/`。

| 武器 | 立体分布 |
| --- | --- |
| 4T | 舰首背2／腹2，上下错开，全部前向 |
| 12L | 舰背6／舰腹6，纵向错开 |
| 8M | 左舷4／右舷4，炮座法线朝舷外 |
| 8P | 舰背2／舰腹2／左舷2／右舷2，前后分散 |

三段武器数量仍为8／14／10，另有8L防护和2A辅助；旧6L与X区段不变。侧舷与腹部炮台从原舰体表面取得承力锚点，整组承载座与定位器作相同滚转。四条T炮道各自从实体前舱固定，实际发射点位于炮道前端外侧。

独立源为 `择途级_32槽.blend`，游戏资源在 `mod/gfx/models/aemusa_fate_escort_32/`。模型、DDS和预览仅保存在本机，文本注册文件随源码保存。

[舰背斜视](previews/hero.png) · [舰腹斜视](previews/ventral.png) · [右舷侧视](previews/starboard.png) · [俯视](previews/plan.png)

## 重建

```powershell
& 'G:\blender\blender.exe' --background --factory-startup --python-exit-code 1 --python tools/art/build_fate_escort_32.py
```

从仓库根运行。需本机 Blender 5.1、已安装的 `io_pdx_mesh`，以及 `art/models/aemusa_fate_escort_candidate_v01/textures/` 中保全的三张 `p03_hull_*.dds`。构建重写本目录输出及对应Mod资源，保持旧候选、旧区段和用户交互场景。

## 简短离线核对

`meshes.json` 保留各定位器的作者空间坐标、滚转、外法线、前向、舰壳承力锚点和实际PDX坐标／四元数。作者坐标为X左右、Y舰尾、Z舰背；原生PDX为X左右、Y舰背、Z舰尾，前向为-Z。

已核对32个武器定位器的PDX坐标与旋转，以及32条中心出射路径（T向前，其余沿炮台外法线）没有被本舰模型遮挡。此检查不覆盖整个可转动炮塔／炮管包络，不等于原生射界、真实开火或游戏实显通过。武器模板及总控脚本检查见本轮交接；没有更改游戏的射界数值。

## 2026-11-23 三档自动LOD

已沿用原版 `meteor.mesh` 和现有旗舰的 `object.loddist`／`shape.lod` 接线，三段分别注册一个含近／中／远几何的 `afe32_*_lods.mesh`。每档显式注册同一套漫反射、法线与材质属性三通道，32个武器及2个尾焰定位器仍由原始定位器树原样提供。

| 区段 | 近景 | 中景 | 远景 |
| --- | ---: | ---: | ---: |
| bow | 2392 | 1196 | 526 |
| mid | 5136 | 2568 | 1128 |
| stern | 3780 | 1890 | 830 |
| 整舰 | 11308 | 5654 | 2484 |

仅新增中远景副本；原三份主网格、作者 `.blend`、三张DDS、实体定义、原挂点清单和四张预览保持原字节。复合文件内LOD0的完整形状数据及共享定位器树与原文件一致。减面比率0.50／0.22，UV限制在各自图集分区，减面后各轴包围盒偏差小于3%。这只表示几何回读通过，不代替所有轮廓细节的主观审核。

注册阈值沿用项目已接模式的0／220／560模型单位；本轮没有启动游戏，实际画面距离、切换平滑度和性能增益尚未测量。[一次关键离线回读](lod/verification.json)

单独重建LOD（不写主模型）：

```powershell
& 'G:\blender\blender.exe' --background --factory-startup --python-exit-code 1 --python tools/art/build_fate_escort_lods.py
```

依赖当前本机原 `.blend`、三个原 `.mesh`、三张DDS及已安装导出器；原主模型重建后，再执行本LOD入口恢复复合文件注册。文本接线保存在Git，全部模型、贴图及预览继续只留本地。
