# 主题采纳合同（theme-adoption）

> 来源：auto-os/PLAN-058（2026-11-04 work 候选 T-03）。宿主主合同：
> auto-os `docs/specs/shell/host-theme-policy-and-delivery.md`；
> 本批登记页：auto-os `docs/specs/apps/product-theme-batch-058.md`。

## 消费形态

- **固定快照**：`vendor/themes` = UI 管理渠道发布的官方主题包快照
  （`themes` 0.2.0，内容 digest
  `9fa07742dc68aa5377ae06cb2d966386002063f184c515b6c5dddf8a6bef838e`，
  per-file sha256 与源包校验同律：pac.at `2e66212b…`、themes.at
  `329c2d56…`）。快照不可二次编辑、非第二权威源；升级 = UI 发新快照
  替换 + 本仓重验。
- **pac 声明**：`dep themes { path: "vendor/themes" }`；本产品 pac 历来
  无显式 theme 键 = **follow 宿主**（宿主策略完整快照 > 本 design 默认 >
  legacy 回退），保持不声明。
- **源内导入**：`use themes.themes: Auto`（031/C-11 注册链）。
- **design 默认**：`theme: "Auto"` + dark_mode 位派生 mode（默认 true=
  暗色，与原无 theme 键时的独立默认一致）；`ToggleDark`/`SetAccent`
  翻转链原样（Plan 458 契约变量名勿改）；env/宿主链沿 Plan 458/615
  播种机制。

## 豁免与不变量

- 内容域豁免：照片内容像素（缩略图/原图）、媒体身份不随主题被重染；
  沉浸式查看器的玻璃胶囊面（white/10 overlay）为图片域视觉豁免。
- 诚实态不变量：`load_error`/`root_missing`（后端根目录缺席）语义保持；
  非递归浏览模型（当前目录直属图片 + 子目录相册导航）保持。
- 收藏持久化（app Storage `photo-gallery.favs`）与主题无关，原样。

## 验证与测试设施（os-058 冻结工具链：auto-man 2bbd954 / auto-lang 2f558fc93 组树，AUTO_LANG_ROOT 钉定）

- `tests/test_058_theme.py`（**本产品首个永久回归门**——本仓此前无
  tests 根，PLAN-058 §4 裁定 T-01 补最小真实回归；两腿×单 boot 序）：
  - **真实 scan 哨兵**（两腿）：受管 `AUTO_PHOTO_ROOT` 夹具 →
    `load_error` 空、`root_missing` false、根级照片（aurora-amber/
    aurora-teal）与相册段（album-a/album-b）全部可见。
  - **真实 full 链**（腿 A）：按卡片（autoui_inspect 定位 OpenPhoto
    handler 祖先）→ `mode: "view"` + `cur_full` 指向实际
    `/api/photos/full/:id` → 返回网格 `mode: "grid"` 恢复。
  - **腿 A 显式覆盖轨**：`AUTO_UI_THEME=dark` → 画布右下角像素逐位
    `#09090b`（Auto dark background 官方 token）、dark_mode true。
  - **腿 B OS 跟随轨**：env 未设 → OS 系统主题播种（本机浅色）→
    像素 `#ffffff`（Auto light token）。
  - 证据目录 `plan-artifacts/plan-058/auto-os/photos/`。
- 后端 photo_service 能力臂（PLAN-043）实跑正常：scan/thumb/full 在
  17833 真实服务（本批 boot 实证）。

## 运行 env

- `AUTO_BIN`=组树 auto.exe、`AUTO_LANG_ROOT`=os-058 冻结 lang 组树
  （links 冲突规避）、`AUTOUI_MCP_PORT` 钉定；受管照片根
  `AUTO_PHOTO_ROOT`=plan-artifacts 夹具（不触用户真实图片库）。
