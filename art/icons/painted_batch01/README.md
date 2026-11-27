# 绘画图标首批开发接入

2026-11-27，用户恢复批量图标制作。本批直接使用已有六张绘画候选，原样复制现成DDS，不重新生成或编辑图像。旧母版、旧导出和旧运行纹理均保留。

| 图标 | 来源 | 尺寸 |
| --- | --- | --- |
| 七日调度中枢 | milestone4_v02 | 128×128 |
| 七日后勤网络 | milestone4_v02 | 128×128 |
| 神器共鸣之路 | milestone4_v02 | 64×64 |
| 黑门观测站 | milestone4_batch02 | 128×128 |
| 黑门观测体系 | milestone4_batch02 | 128×128 |
| 神器终解之路 | milestone4_batch02 | 64×64 |

本地运行文件位于 `mod/gfx/interface/icons/aemusa_painted_batch01/`。修改 `aemusa_generated_icons.gfx` 的4个注册和 `aemusa_progression_icons.gfx` 的2个注册，仅替换其 `texturefile`，其余字段保持。旧引用所覆盖的其他对象继续共用这些图标，不能将复用次数计为更多独立图标成果。

[打开本地旧图／候选图对照页](review.html) · [实际使用对象清单](consumer_map.json) · [六项路径及来源](installation.json) · [10月14日历史绘画对照板](../milestone4_batch02/review_board.png)

对照页直接读取12张已有本地PNG，没有内嵌图片、外链或网络请求；六张旧PNG与旧DDS、六张候选PNG与当前运行DDS逐像素对应。默认显示原生128／64像素，可切换类别、浅色背景及两倍放大。展开每张卡片可看到当前使用对象。

本轮源码映射为28处引用：七日调度中枢1、七日后勤网络7、神器共鸣之路1、黑门观测站7、黑门观测体系11、神器终解之路1。其中26处为显式 `icon` 字段，2处为飞升默认键匹配；默认匹配是源码关系，实机显示仍待验。复用数不计入独立图标产量。

更新对照与消费者清单：

```powershell
python -B tools/build/icon_generation/build_icon_review.py --pillow-dir temp/icon-python
```

该入口只写本目录的 `review.html`、`consumer_map.json`，不改任何图片或游戏注册。

校验：6张DDS与原导出PNG像素一致，RGBA透明范围0～255，128／64尺寸正确；新文件与源DDS字节一致，GFX仅六处纹理路径变化。新DDS受Git忽略规则保护，未提交或上传。离线校验不等于游戏显示通过。

来源沿原生成记录和资产登记：前批已有方向正向反馈，后批黑门晶片／碎片感仍保留待收敛意见。当前统一标记 `draft_integrated_pending_human_review`，再分发审核仍为pending，没有宣称正式美术或发布验收完成。

从仓库根目录重新接入：

```powershell
python -B tools/build/icon_generation/install_existing_icon_batch.py --pillow-dir temp/icon-python
```

脚本只读已有PNG/DDS进行校验，目标不同会停止而不覆盖；已接入且内容一致时可重复运行。来源目录和Pillow依赖是本机材料，Git克隆不包含它们。完整本机候选包使用 `package_local_mod.py --local-art`，运行注册所需DDS缺失会被打包闭包检查拦截。
