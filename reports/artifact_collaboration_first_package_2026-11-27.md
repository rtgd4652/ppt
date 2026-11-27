# 人物自由协作首包：在途工坊协作者调整

2026-11-27，用户恢复人物组合开发后实现。范围沿用已落实的丽／安首都工坊，不创建或认定原著固定搭档，不修改开局或主线。

## 原有范围与资产

[成长与组合提案](../docs/design/artifact_civilization_growth_and_combinations_v0.1.md)记录此前“自由组合为主、少量固定搭档”的方向，具体固定搭档尚未定稿；10月暂停由本轮恢复指示解除。丽／安工坊的单人、双人及主导选择此前已经存在，有[A批实机记录](artifact_engineering_batch_a_2026-10-09.md)，本包不把它们重新报作新增。

角色职责沿用[安](../docs/mechanics/characters/an_mechanic_responsibility_card_v1.0.md)与[丽](../docs/mechanics/characters/li_mechanic_responsibility_card_v1.0.md)责任卡。复用现有白夜馆背景 `GFX_evt_aemusa_white_night_pavilion`；不生成、上传或改动人物图片。

## 新的可玩操作

本页记录首包边界；同日后续已补[失效主导的交接](artifact_collaboration_handover_2026-11-27.md)，可由合格的原协作者接替无法履职的主导。

从白夜馆进入首都工坊。有效在途项目出现“调整协作安排”，可在既有两人中邀请或撤回协作者：丽主导时调整安，安主导时调整丽。主导者保持开工时人选，原目标、已付费用及工作进度不变。

加入须满足原个人资格、记录与空闲条件，主导及现场须可作业。已被工坊占用的角色仍不能新开个人核心任务；退出解除该占用。协作者失职、缺席或现场被占领时仍可退出，原主导符合条件后按单人规则继续。原殖民地失去所有权时禁止调整，交给既有中止清理。

调整只重算后续月度工作，使用原20基础及现有成长／协作／文明系数；不清月检锁、不即时追加工作、不调用完成结算。反复点击与旧窗口不能再次扣费、发放经验或改动已完成项目。完成时仍在项目中的角色按原规则获得经验；退出者不参与该次最终经验结算。

此包只适用于尚未完成的首都工坊。已完成的一次性工坊保留原记录，不为展示组合而重置。更多人物、可重复协作项目和正式固定搭档尚未实现。

## 文件与验证

- `mod/common/scripted_triggers/artifact_engineering_triggers.txt`：在途编辑及两人加入／退出守卫。
- `mod/common/scripted_effects/artifact_engineering_effects.txt`：复核后只变更既有参与旗并刷新未来效率。
- `mod/events/artifact_engineering_events.txt`：原进度页入口及新增协作安排页 `.40`。
- `mod/localisation/simp_chinese/artifact_engineering_l_simp_chinese.yml`：显示当前主导／协作和操作边界，修正暂停提示。
- `tools/validation/tests/test_artifact_collaboration_state.py`：4项相关检查，包含双向切换、月检锁、原账本保持、个人任务互斥、缺席撤回、禁止撤主导和旧窗口。

4项定向检查通过；本机静态通过。未增加新持久状态、月度订阅或数值。没有运行游戏；窗口、自然月份与存档语义留待统一实机验收。未修改共享交接、未提交或推送。
