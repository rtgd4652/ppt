# 本机模型派生科技图标：P03与F08

2026-11-28。本包处理两项明确的图标误复用，使用既有透明模型预览制作128像素图标，不生成新模型、绘画母版或上传任何媒介。

| 科技 | 原公用图标 | 当前模型派生图标 |
| --- | --- | --- |
| 命运舰体接口 | ![原舰船冠标](../../../mod/gfx/interface/icons/technologies/tech_artifact_destiny_lord.png) | ![择途级舰体图标](exports/amt01_fate_hull_diagonal_128.png) |
| 传承造境工程 | ![原共鸣制造图](../../../mod/gfx/interface/icons/technologies/tech_artifact_resonance_manufacturing.png) | ![运行态造境平台图标](exports/amt01_world_former_128.png) |

P03来自 `art/models/aemusa_fate_escort_32/previews/hero.png`，保留整艘择途级的尖艏、舰桥与尾部结构。为充分利用方形卡面，裁去透明边距后将画面旋转25°再等比缩小；初次未旋转的小样仍保存在 `exports/amt01_fate_hull_128.png`，未覆盖。F08来自上一批造境图标已保存的运行态512像素透明渲染，保持双立柱与U形平台。两张原图均原样复制进 `sources/`，后续模型预览变化不会悄悄覆盖本批源。

新运行DDS位于 `mod/gfx/interface/icons/aemusa_model_technology/`，两项独立注册在 `mod/interface/artifact_model_technology_icons.gfx`。科技脚本仅修改各自icon字段，F08原占位注释同步更新；费用、前置、领域、阶级、权重、资格和解锁效果均不变。旧公用纹理与其余消费者保持原样。

[完整来源、尺寸与接入读数](exports_manifest.json)。RGBA8 DDS回读与128×128 PNG逐像素一致，透明范围含0～255；两科技去掉icon字段后的AST与修改前一致。具体外观与实机显示仍为pending，不宣称完成发布或统一验收。本包为2个科技目标的本地派生接入，新增绘画母版数为0。

所有源PNG、导出PNG与DDS受Git忽略规则保护，只保存在本机。复现入口：

```powershell
python -B tools/build/icon_generation/export_model_technology_icons.py --pillow-dir temp/icon-python
```

该工具只做透明边距、等比排版与格式转换，读取源已变化或遇到不同的同名目标时会停止，要求另建版本。
