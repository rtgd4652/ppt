# 基础民生工场与神器民生工坊

两级建筑的岗位均生产游戏资源 `consumer_goods`（消费品）。11月28日用户要求以消费品本身表现产出。图中用橙铜色封装方块代表一个资源单元，沿用[公共工坊 v2](../painted_batch04/README.md)的合金舱体与青色工作光。

| 基础民生工场 | 神器民生工坊 |
| --- | --- |
| ![单线封装](exports/building_artifact_basic_civic_factory_128.png) | ![双线量产](exports/building_artifact_civic_goods_manufactory_128.png) |
| 悬臂加工头逐件封装，消费品沿单条导轨送出。 | 两条产线共用上层加工设备，消费品在两处出口成组送出。 |

游戏内的升级和产出分别见建筑定义与民生技工、神器工艺师的 `produces` 字段。两项建筑显示各自的图标，分布式配给仓继续使用原图。两条简中建筑说明均使用资源名“消费品”。

内置 imagegen 以文字生成两张透明母版。128×128 PNG 与运行 DDS 回读逐像素一致，已核对建筑引用和本机 4.6 静态检查。第五批外观待评，游戏内显示待统一验收。两个新增目标使本机累计接入数从 16 增至 18。

[母版及提示词](generation.json) · [导出尺寸与运行路径](exports_manifest.json)

从本机 `sources/` 中的母版重建本批导出：

```powershell
python -B tools/build/icon_generation/export_workshop_building_icons.py --pillow-dir temp/icon-python --batch painted_batch05
```
