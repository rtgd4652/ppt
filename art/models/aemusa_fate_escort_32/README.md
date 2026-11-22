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
