# eggrolls 卡面

`eggrolls-JLPT10k-v3` Anki 笔记类型的卡面重设计：**和纸书页主题**，在日→中词汇卡上加入**随机对调模式**（随机显示假名 / 活用变形题面，从假名倒推原词），并提供开关、频率与变形范围的完整配置。

> 基于 [`5mdld/anki-jlpt-decks`](https://github.com/5mdld/anki-jlpt-decks) 的 `eggrolls-JLPT10k-v3` 模板重设计。本仓库只包含卡面模板、样式、配套插件与预览，**不包含**词典数据、音频和字体文件。

## 预览

| 普通正面 | 普通背面 |
| :---: | :---: |
| ![普通正面](preview/normal-front.png) | ![普通背面](preview/normal-back.png) |
| **随机对调 · 正面** | **随机对调 · 背面** |
| ![对调正面](preview/swap-front.png) | ![对调背面](preview/swap-back.png) |
| **对调 · 夜间主题** | **片假名词对调背面** |
| ![对调夜间](preview/swap-front-dark.png) | ![片假名对调背面](preview/katakana-swap-back.png) |

## 特性

- **和纸书页主题**：暖米色纸面、墨色正文、朱红强调色；自动适配 Anki 夜间模式（`nightMode` / `night_mode` / `data-bs-theme='dark'`）。
- **信息层级**：词头（振假名 + 声调）、例句（目标词高亮）、解析 / 近反义词、Memo、音频按钮与查词链接。
- **随机对调模式**（仅对带 `$swap_demo` 标签的笔记生效）：
  - 每次显示正面时独立随机（默认 50% 概率对调，可在设置中改为 0–100%），**正反面通过 `sessionStorage` / `localStorage` 共享当次决定**，每次翻开都是新随机。
  - 对调时题面显示**假名**：汉字词显示读音；片假名词显示**平假名**写法（视为有效变形）。
  - 若该词有活用，随机抽取一个**变形**并以假名显示（引擎覆盖五段 / 一段 / サ変 / カ変 / イ形 / ナ形，含常见例外）；显示变形时隐藏声调标记。
  - 正面例句中的目标词同步替换为假名并保留橙红高亮。
  - 正面顶部显示「**对调**」标记。
  - 背面恢复正确词形作为答案（汉字 + 振假名 / 片假名）+ 声调；**片假名卡同时显示源语言词汇**（如 `ギター` → `guitar`，无源语言词时不显示）；释义、例句与音频不变。
- **对调可配置**：总开关、出现频率（0–100%）、词典形回退开关、**13 种变形题面逐项开关**。配置写在正面模板的 `CONFIG().settings.swap` 中，随笔记类型同步，桌面端与 AnkiDroid 通用。
- **AnkiDroid 兼容**：模板只使用 HTML + ES5 JS，不依赖桌面端插件；随机对调在手机端同样工作。

## 对调设置

配置位于 `templates/jp-zh/front.html` 开头的 `CONFIG().settings` 中（Anki 里对应「卡片 1（日-中）」的正面模板）。默认值：

```js
      swap: {               // 随机对调模式
        enable: true,       // 总开关: true 开启 | false 关闭（关闭后与普通卡完全一致）
        rate: 50,           // 对调出现频率 0-100（%）：每次翻开正面重新随机
        dictionary: true,   // 无可用变形时显示词典形假名（原形题面）；false 则这类词不对调
        forms: {            // 各变形题面单独开关: true 开启 | false 关闭
          'ます形': true,
          'て形': true,
          'た形': true,
          'ない形': true,
          'ば形': true,
          '可能形': true,
          '受身形': true,
          '使役形': true,
          '意向形': true,
          '否定形': true,
          '過去形': true,
          '副詞形': true,
          '連用形': true,
        },
      },
```

### 可视化设置面板

浏览器直接打开 [`tools/settings.html`](tools/settings.html)（离线、无需联网）：开关对调模式、拖动频率滑杆、逐项勾选变形，右侧实时生成配置片段，点「复制配置」后替换正面模板里的 `swap: { … },` 整段即可。

![对调设置面板](preview/settings-panel.png)

### 选项说明

| 键 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `enable` | `true` / `false` | `true` | 对调模式总开关；`false` 时所有卡片与普通卡完全一致，不显示「对调」标记 |
| `rate` | `0`–`100` | `50` | 每次翻开正面的对调概率（%）；`0` 从不对调，`100` 每次都对调。**每次翻开独立随机**，不是按卡片固定 |
| `dictionary` | `true` / `false` | `true` | 没有可用变形时（名词等）改显示词典形假名（`気分 → きぶん`、`ギター → ぎたー`）；`false` 时这类词跳过对调 |
| `forms` | `{ 标签: bool }` | 全部 `true` | 每种变形题面单独开关；设为 `false` 后抽取时排除该变形。**省略的键视为开启** |

### 变形标签

`forms` 的键与活用引擎的标签一致，共 13 种；同一标签适用于多个词类时也会一并开关（如 `て形` 对动词、イ形、ナ形同时生效）：

| 标签 | 适用词类 | 题面示例（掛かる / 細かい / 静か） |
| --- | --- | --- |
| `ます形` | 动词 | かかります |
| `て形` | 动词 / イ形 / ナ形 | かかって |
| `た形` | 动词 | かかった |
| `ない形` | 动词 | かからない |
| `ば形` | 动词 / イ形 / ナ形 | かかれば |
| `可能形` | 动词 | かかれる |
| `受身形` | 动词 | かかられる |
| `使役形` | 动词 | かからせる |
| `意向形` | 动词 | かかろう |
| `否定形` | イ形 / ナ形 | こまかくない |
| `過去形` | イ形 / ナ形 | こまかかった |
| `副詞形` | イ形 | こまかく |
| `連用形` | ナ形 | しずかに |

### 行为细节

- 对调发生时才抽变形：先从 `0`–`100` 随机掷一次与 `rate` 比较；命中后再从该词**已启用**的变形中均匀抽取（相同假名结果只计一次，例如一段动词的 `可能形` 与 `受身形` 都是 `～られる`）。
- 该词没有已启用变形（例如名词，或你把它的变形全关了）：`dictionary: true` 时显示词典形假名，`false` 时本次直接不对调。
- `dictionary: false` 且 `forms` 全为 `false`：不会再有卡片对调，等价于关闭对调但保留标签。
- 设置只改模板即可生效，**不依赖插件**；桌面端保存模板后同步一次，AnkiDroid 自动跟随。插件 `reverse_unlock` 只负责给已学正向笔记补 `$swap_demo` 标签，与这些开关无关。

## 目录结构

```
templates/
  jp-zh/front.html   # 日→中 正面（含 CONFIG 设置、对调脚本与活用引擎）
  jp-zh/back.html    # 日→中 背面
  zh-jp/front.html   # 中→日 正面
  zh-jp/back.html    # 中→日 背面
styles/
  card.css           # 笔记类型样式（含对调标记与源语言词汇样式）
addon/
  reverse_unlock/    # 桌面端插件：给已学正向笔记自动补 $swap_demo 标签
tools/
  settings.html        # 对调设置面板（离线，生成配置片段）
  export_from_anki.py  # 从 collection.anki2 导出模板与样式
preview/               # 预览截图
```

## 使用

### 1. 安装模板与样式

在 Anki 中打开笔记类型 `eggrolls-JLPT10k-v3`（id `1756866447451`）：

1. 将「卡片 1（日-中）」的正面 / 背面模板分别替换为 `templates/jp-zh/front.html`、`back.html`。
2. （可选）将「卡片 2（中-日）」替换为 `templates/zh-jp/` 下的文件；该卡默认通过 `Alt2` 关闭。
3. 将「样式」替换为 `styles/card.css`。
4. 按需调整对调设置：打开 `tools/settings.html` 生成配置，替换正面模板里 `CONFIG().settings` 中的 `swap: { … },` 整段（或直接编辑该段）。

> 样式引用了原牌组媒体中的 4 个字体：`_KleeOneLXGWMonoGB.ttf`、`_SourceHanSerifCN-Medium.otf`、`_SourceHanSerifJP-Medium.otf`、`_SourceHanSerifTW-Medium.otf`。它们随 eggrolls 牌组媒体提供，不在本仓库中。

### 2. 对调标签插件（桌面端，可选）

把 `addon/reverse_unlock/` 复制到 Anki 插件目录（`addons21/reverse_unlock/`）。

- 打开 Anki（`profile_did_open`）和同步完成（`sync_did_finish`）时，自动给已学正向卡（`ord 0`，`type` 为 1/2/3）的笔记补 `$swap_demo` 标签。
- 新学的词在手机端学完后，同步到桌面端打开一次 Anki 即自动打标，再同步回即可启用对调。
- 插件里的 `NT_ID` 固定为 `1756866447451`（`eggrolls-JLPT10k-v3`），如改用其他笔记类型需同步修改。

### 3. 从现有库重新导出

```bash
python tools/export_from_anki.py --db "<path/to/collection.anki2>"
```

运行前请关闭 Anki。脚本只读取 `notetypes` / `templates` 表，用标准库解析 protobuf，无需安装 Anki 依赖。

## 说明

- 对调与正向卡是**同一张卡**：共用同一个复习状态，不新增卡片，也不会打乱正向学习进度；对调只是改变每次显示时的题面。
- 题目随机性依赖浏览器本地存储保存当次决定；若平台禁用存储，背面读不到决定时会回退为普通显示，不会错乱。
- 修改模板中的设置会随笔记类型同步；`tools/settings.html` 只是生成配置的离线工具，其界面状态仅保存在当前浏览器，不会自动写回模板。
- 本仓库模板与样式基于上游模板修改；上游模板及其词典内容的版权归原作者所有。
