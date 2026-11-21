# 择途级32槽本地模型

配置为4T＋12L＋8M＋8P；三段武器数量8／14／10，另有8L防护和2A辅助。独立源为 `择途级_32槽.blend`，预览位于 `previews/`，实际导出及挂点读数在 `meshes.json`。游戏资源在 `mod/gfx/models/aemusa_fate_escort_32/`。这些二进制资产仅保存在本机，文本注册文件随源码保存。

后台重建入口：

```powershell
& 'G:\blender\blender.exe' --background --factory-startup --python-exit-code 1 --python tools/art/build_fate_escort_32.py
```

从仓库根运行。需本机 Blender 5.1、已安装的 `io_pdx_mesh`，以及 `art/models/aemusa_fate_escort_candidate_v01/textures/` 中保全的三张 `p03_hull_*.dds`。构建会重建本目录输出及对应Mod资源，不更改旧候选、旧区段或用户正在编辑的Blender场景。原生朝向核对读取已存在的公共舰首网格。

武器插槽由 `aemusa_fate_escort_sections.txt` 定义。完整32槽须选择三个“阵列”区段，旧构型仍可选用。源码和离线导出通过，未验证游戏实显及实弹；不将本地预览当作游戏截图。
