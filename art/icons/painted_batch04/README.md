# 第四批：公共工坊两级建筑图标

2026-11-28继续图标开发。标准件工坊与中央庭神器工坊原先共用同一张占位图，本批按真实升级关系制作两张独立候选。用户反馈首版“有点接近现代了，没有星空科幻风格”，当前运行候选已改为 **v2星际工业版**：合金模块舱体、磁悬加工与成对场约束结构。v1现代厂房稿被退回，仅保留作历史，不作为后续建筑风格基准。

| 目标 | 128像素预览 | 用途与轮廓 |
| --- | --- | --- |
| 标准件工坊 | ![标准件工坊v2](exports/building_artifact_standard_parts_workshop_v2_128.png) | 低矮模块化舱体、横向磁悬构件及集成加工臂，表现基础构件生产。 |
| 中央庭神器工坊 | ![中央庭神器工坊v2](exports/building_artifact_relic_workshop_v2_128.png) | 高位分离式约束臂、竖向加工空腔与悬浮材料，表现共鸣材料加工。 |

这两项是依据现有建筑说明绘制的Mod原创视觉解释，不代表原作存在这些具体建筑外观。未改名或添加设定。用途依据：`artifact_public_foundation_l_simp_chinese.yml` 中标准件工坊说明，以及 `simple_leader_edict_l_simp_chinese.yml` 中中央庭神器工坊说明；升级关系来自当前建筑源码。

v2使用内置 image_gen，分别以对应v1母版为编辑目标，重做建筑结构与材料；没有上传外部参考图。完整提示词、编辑输入和工具输出路径见 [generation_v2.json](generation_v2.json)。新版透明RGBA母版在 [sources](sources/)，文件以 `_v2.png` 结尾。随后仅进行等比尺寸导出和PNG→DDS格式转换。v1的纯文字提示词保留在 [generation.json](generation.json)，原图、导出图及DDS均未覆盖。

两处建筑icon分别指向新注册的 `GFX_building_artifact_standard_parts_workshop_painted` 与 `GFX_building_artifact_relic_workshop_painted`，注册文件为 `mod/interface/artifact_workshop_building_icons.gfx`。原 `GFX_building_artifact_relic_workshop` 和旧纹理保留，副产物回收厂、灾后重建工坊等其他消费者继续使用原图，不随本次升级建筑图标改变。

本批仍为2个独立建筑图标目标，版本修订不重复计数；加上之前14项，本机累计接入16个独立图标目标，其中包含既有模型派生图，不能当成全部重绘母版数量或全项目完成率。

## 核对与边界

- 目视检查母版和实际128像素PNG，两级轮廓可区分。
- 两张128×128未压缩RGBA8 DDS均与PNG逐像素一致，保留透明度。
- 每个新GFX名无重名，反查各有且仅有一个对应建筑消费者。
- v1首次接入时两份建筑脚本仅修改icon字段；v2保持这两处接线，只切换GFX纹理路径。玩法与其它共享消费者保持不变。
- v2本机4.6目录静态检查通过，0错误、0警告。其它工作线改动不纳入本次图标提交。
- 实机显示 `pending`；正式外观 `draft_integrated_pending_human_review`。遵循现有安排，游戏内显示留到统一验收。

当前读数见 [exports_manifest_v2.json](exports_manifest_v2.json)，[v1读数](exports_manifest.json)作为历史保留。所有母版、PNG和DDS均留在本机，受现有忽略规则保护。源码克隆需要配合本机美术包，完整候选打包继续使用 `--local-art`。

重建本批尺寸与引用：

```powershell
python -B tools/build/icon_generation/export_workshop_building_icons.py --pillow-dir temp/icon-python --revision v2
```

工具默认v2，遇到不同的同名图片输出会停止；已知v1/v2可以切换GFX引用，原图均保留。下一批可处理民生工场→神器民生工坊；先核对现有低高级定义及其它共享消费者，按用户要求延续星际科幻工业方向。v2具体外观仍待反馈，不宣称用户已批准。
