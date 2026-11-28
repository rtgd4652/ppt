# 第四批：公共工坊两级建筑图标

2026-11-28继续图标开发。标准件工坊与中央庭神器工坊原先共用同一张占位图，本批按真实升级关系制作两张独立候选。视觉沿用共同线的城市建筑方向，以屋顶和体量区分阶段。

| 目标 | 128像素预览 | 用途与轮廓 |
| --- | --- | --- |
| 标准件工坊 | ![标准件工坊](exports/building_artifact_standard_parts_workshop_128.png) | 低矮双坡厂房、基础加工机台和装卸区，表现可更换构件生产。 |
| 中央庭神器工坊 | ![中央庭神器工坊](exports/building_artifact_relic_workshop_128.png) | 拱顶高厅、U形院落和受控材料加工设备，表现升级后的共鸣材料加工。 |

这两项是依据现有建筑说明绘制的Mod原创视觉解释，不代表原作存在这些具体建筑外观。未改名或添加设定。用途依据：`artifact_public_foundation_l_simp_chinese.yml` 中标准件工坊说明，以及 `simple_leader_edict_l_simp_chinese.yml` 中中央庭神器工坊说明；升级关系来自当前建筑源码。

使用内置 image_gen，分别纯文字生成，无参考图片上传。完整提示词、来源路径与生成状态见 [generation.json](generation.json)。两张1254×1254透明RGBA母版在 [sources](sources/)；仅进行等比尺寸导出和PNG→DDS格式转换，未裁图、补画或改变透明背景。

两处建筑icon分别指向新注册的 `GFX_building_artifact_standard_parts_workshop_painted` 与 `GFX_building_artifact_relic_workshop_painted`，注册文件为 `mod/interface/artifact_workshop_building_icons.gfx`。原 `GFX_building_artifact_relic_workshop` 和旧纹理保留，副产物回收厂、灾后重建工坊等其他消费者继续使用原图，不随本次升级建筑图标改变。

本批完成2个独立建筑图标目标；加上之前14项，本机累计接入16个独立图标目标，其中包含既有模型派生图，不能当成全部重绘母版数量或全项目完成率。

## 核对与边界

- 目视检查母版和实际128像素PNG，两级轮廓可区分。
- 两张128×128未压缩RGBA8 DDS均与PNG逐像素一致，保留透明度。
- 每个新GFX名无重名，反查各有且仅有一个对应建筑消费者。
- 两份建筑脚本去掉icon字段后的语法树与改动前一致；其余对象的icon逐项不变。
- 本机4.6目录静态检查通过，0错误、0警告。此时工作区另有其它工作线的改动，本批只提交上述两处建筑引用及图标相关文件。
- 实机显示 `pending`；正式外观 `draft_integrated_pending_human_review`。遵循现有安排，游戏内显示留到统一验收。

读数见 [exports_manifest.json](exports_manifest.json)。所有母版、PNG和DDS均留在本机，受现有忽略规则保护。源码克隆需要配合本机美术包，完整候选打包继续使用 `--local-art`。

重建本批尺寸与引用：

```powershell
python -B tools/build/icon_generation/export_workshop_building_icons.py --pillow-dir temp/icon-python
```

工具遇到不同的同名输出会停止，保留已有版本。下一批可处理民生工场→神器民生工坊，先核对现有低高级定义及其它共享消费者，再延续公共建筑风格。
