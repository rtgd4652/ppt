# 第二批：择途级结局军备专属图标

2026-11-27继续图标制作。两项已有科技原来复用与功能不符的图案：主炮适配使用塔罗计算图，阵列供能使用舰船图。本批各制作一张独立图标，延续首批的米白、冷蓝灰与少量青光，用四炮道和圆环供能核心区分。

| 科技 | 旧占位 | 当前128像素候选 |
| --- | --- | --- |
| 择途主炮适配 | ![旧塔罗计算图](../../../mod/gfx/interface/icons/technologies/tech_artifact_tarot_calculation.png) | ![四炮道候选](exports/aep02_fate_escort_weapons_128.png) |
| 择途阵列供能 | ![旧舰船图](../../../mod/gfx/interface/icons/technologies/tech_artifact_destiny_lord.png) | ![供能核心候选](exports/aep02_fate_escort_power_128.png) |

母版由内置image_gen纯文字生成，未传入本地或外部图片。完整中文提示词、工具返回的本机路径及副本位置见 [generation.json](generation.json)。构图是本Mod原创的器件科技概念，不是原作已有设备，不替代现有舰船模型。

接入文件为 `mod/interface/aemusa_fate_equipment_icons.gfx`，两项科技各有唯一的 `GFX_tech_aemusa_fate_escort_*`。`aemusa_fate_escort_technology.txt` 仅修改两处icon字段，领域、费用、阶级、权重、前置与结局资格保持；未改变P05/P06实际组件能力，也未修改首批六项。

[导出与接入读数](exports_manifest.json)。两张母版为RGBA，导出128×128透明PNG与未压缩RGBA8 DDS，DDS回读逐像素一致；去掉icon字段后科技AST与修改前完全一致。只做相关离线核对，实机显示待后续统一测试。外观状态为 `draft_integrated_pending_human_review`，没有将制作授权升级为正式美术或发布批准。

母版在 `sources/`，运行DDS在 `mod/gfx/interface/icons/aemusa_painted_batch02/`，所有图片均为本机忽略文件，不上传或纳入Git。旧公用图标仍留在原路径，其他消费者不会因本次科技改指向而改变。

重建目标尺寸与接入：

```powershell
python -B tools/build/icon_generation/export_fate_equipment_icons.py --pillow-dir temp/icon-python
```

该工具只对已有母版做等比尺寸导出和格式转换，不重新绘画；遇到不同的同名目标会停止，须另建素材版本。完整候选包仍使用 `--local-art`，资源闭包随新GFX直接引用检查。
