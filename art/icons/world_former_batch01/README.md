# 造境平台两阶段图标

2026-11-27。本批直接从本机 `central_court_readability_v05.blend` 的基址和运行态模型渲染透明母版，没有上传任何已有模型或图片，没有新增几何或改变材质。

| 阶段 | 原生33×37图标 | 离线渲染母版 | 对应界面 |
| --- | --- | --- | --- |
| 基址 | ![基址图标](exports/apw01_base_33x37.png) | [512像素透明母版](sources/world_former_base_v01.png) | _0建造菜单／总览 |
| 运行态 | ![运行态图标](exports/apw01_active_33x37.png) | [512像素透明母版](sources/world_former_active_v01.png) | _1建造菜单／总览 |

原四个注册都指向原版 `ring_world.dds`。该原生文件实际尺寸为33×37，本批保持画布尺寸，只将四处 `texturefile` 指向两张独立DDS。两阶段分别保留真实低矮U形基址与双立柱设备的剪影；没有把演示星球混进图标。一次造境使用后的平台仍沿用运行态图标，与原模型和机制一致。

源是现有v05作者文件中的 `ccv03_worldformer_base` / `ccv03_worldformer_active` 集合。渲染前确认当前运行的两份mesh和三张DDS与该作者批次的export副本字节一致；独立后台进程复制对象到新的渲染场景，采用透明背景和适合小图的曝光，未保存或覆盖源Blend。离线光照只是图标制作条件，不是游戏内实体曝光验证。[渲染记录](render_manifest.json)

母版仅裁去透明余白后等比缩放到33×37画布，四周保留间隙；RGBA8 DDS与PNG逐像素一致。图标透明度含0与255，基址／运行态使用不同文件。注册外的巨构定义、研究、费用、工期、气候及玩家入口均未修改。[导出记录](exports_manifest.json)

当前为开发候选已接入，具体图标显示、外观与发布仍待确认。母版、PNG和DDS仅在本机，Git只记录脚本与文字。运行DDS位于 `mod/gfx/interface/icons/aemusa_world_former/`；新注册直接路径会纳入本机候选包的依赖检查。

渲染入口（只允许独立后台，已存在v01母版时会停止，调整须另存版本）：

```powershell
& 'G:\blender\blender.exe' --background --factory-startup --python-exit-code 1 --python tools/build/icon_generation/render_world_former_icons.py
```

目标尺寸导出与接入入口（相同内容可重复执行，目标已有不同内容时停止）：

```powershell
python -B tools/build/icon_generation/export_world_former_icons.py --pillow-dir temp/icon-python
```
