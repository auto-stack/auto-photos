# auto-photos

图库与图片查看器，使用 AutoLang / AutoUI 开发的独立应用。

本仓是首批产品源码基线；当前能力以导入版本为准，仓库描述中的产品方向不表示全部已实现。

## 运行

安装对应版本的 `auto` CLI 后，从本仓根执行：

```sh
auto run
auto run -r vm
```

前端端口：`17832`。后端端口：`17833`。

共享 StyleKit 已固定在 `vendor/stylekit`，无需相邻 auto-lang 示例目录。

配置 `AUTO_PHOTO_ROOT` 指向自己的图片目录。图库为默认入口；原图片查看器保留在 `references/031-image-viewer`，统一功能整合尚未完成。

## 来源与组合

来源提交、路径与文件 hash 见 `SOURCE-IMPORT.json`。首次导入提交保留在 `source-sync` 分支；完整 v0.5 恢复后从该基线导入差异，再与产品开发线合并。

AutoOS 通过 [`apps/029-photo-gallery`](https://github.com/auto-stack/auto-os/tree/v0.6-dev/apps/029-photo-gallery) submodule 固定本仓版本；教学 Demo 保留在来源仓。

已有测试随源导入；端口与平台相关测试需要按本仓配置准备运行环境。安装/启动与双端完整功能验收是不同检查项。

## 主题采纳（auto-os/PLAN-058）

- `vendor/themes` 为 UI 管理渠道发布的固定版本快照（`themes` 0.2.0，内容
  digest `9fa07742dc68aa5377ae06cb2d966386002063f184c515b6c5dddf8a6bef838e`），
  经 `pac.at` `dep themes` 消费；快照不可二次编辑、非第二权威源。
- 主合同（宿主策略/跟随/拒绝语义）在 **auto-os/PLAN-058**
  （`auto-os` 仓 `docs/plans/058-media-products-theme-adoption.md`
  与其 canonical specs）：本产品 pac 无显式 `theme` 键 = **follow 宿主**；
  `src/front/app.at` `design { theme: "Auto", mode: dark_mode 派生 }`
  为独立默认腿（`ToggleDark` 翻转链原样，Plan 458/615 播种机制）。
  合同细则见 `docs/specs/theme-adoption.md`（含本仓首个永久回归门
  `tests/test_058_theme.py`）。
- 照片内容像素与媒体身份不随主题重染；收藏持久化与主题无关。

## ACE 验收（PLAN-064 B-A22）

`src/front/app.at` 已对齐受检存储服务小写标识符 `storage.get` / `storage.set`（并增加冷启空串保护）。`tests/ace_acceptance.py` 通过 `auto-ui-tool.exe --internal-vm-exec-ace` 在受检包车道（`engine == "package"`）验证目录扫描、坏图恢复、搜索/排序、查看器上下张、收藏与子目录导航、主题切换、空/缺席目录恢复、双实例隔离及 `AUTO_UI_ENGINE=vm` 拒绝反例：

```powershell
$env:AUTO_UI_TOOL_BIN = "D:/autostack/plan-artifacts/plan-064/auto-os/build/debug/auto-ui-tool.exe"
python -m unittest discover -s D:/autostack/auto-photos/tests -p ace_acceptance.py -v
```
