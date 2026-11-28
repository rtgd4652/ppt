# 建筑图标补齐

本批用内置 imagegen 生成 34 张母版，覆盖 33 个行星建筑与轨道观测接口。逐项提示词见[生成清单](generation.json)，游戏引用与导出结果见[导出清单](exports_manifest.json)。128×128 纹理回读与本机 4.6 静态检查通过。

[全部 45 张建筑图标审阅页](../building_review/index.html)使用实际游戏纹理生成，可按编号或建筑名提出修改。新图为待评候选，游戏内显示待验。

母版、DDS 和审阅缩略图保存在本机。审阅页可用 `python -B tools/build/icon_generation/build_building_icon_review.py --pillow-dir temp/icon-python` 重建。
