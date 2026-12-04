# 游戏项目开发规范

> 本文件是项目的唯一规范来源。新增目录、命名方式或资产流程前，先更新本文件再执行。

## 1. 项目概况

| 项 | 内容 |
| --- | --- |
| 引擎 | Godot 4.7（Forward Plus） |
| 表现 | 2D 立绘 + 背景图 |
| 物理 | Jolt Physics |
| 图形驱动（Windows） | D3D12 |
| 项目根 | `project.godot` 所在目录（下文记作 `<项目根>/`） |

---

## 2. 目录结构

```text
<项目根>/
├── addons/                    # 第三方插件与资源（便于追踪来源）
├── assets/                    # 原始素材（不直接挂到场景上的源文件）
│   ├── audio/
│   │   ├── music/
│   │   └── sfx/
│   ├── fonts/
│   ├── env/                   # 背景与地面障碍（bk / forword）
│   ├── characters/            # 每个角色一个文件夹
│   │   └── <角色名>/
│   │       ├── <姿态>.png          # 角色姿态原图
│   │       ├── <姿态>_no_bg.png    # 已抠图版本（场景只用这个）
│   │       └── <动作>/              # 动作关键帧
│   │           ├── keyframe_*.jpg   # 原始帧（带背景，可选）
│   │           └── no_bg/           # 抠图结果 keyframe_*.png
│   ├── KeyFrame.py            # 视频抽帧脚本（按画面变化阈值）
│   ├── VideoKeyFrame.py       # 视频等分重抽帧 + 平色抠像脚本
│   ├── pose_to_frames.py      # 姿态图 → 统一规格帧序列（走路这类无母版视频的动作）
│   ├── match_color.py         # 整组帧的颜色对齐（消除视频生成带来的色差）
│   └── rm_bg_batch.py         # 批量抠图脚本
├── scenes/                    # 游戏场景（.tscn）
│   ├── actors/                # 角色、敌人、NPC
│   │   ├── player/            # 场景 + 专属脚本/贴图放在一起
│   │   ├── enemies/
│   │   └── npcs/
│   ├── levels/                # 关卡
│   ├── objects/               # 可交互物件（门、宝箱等）
│   └── ui/                    # 界面（HUD、菜单）
├── scripts/                   # 纯逻辑脚本（不依附于具体场景的通用代码）
│   ├── components/            # 可复用组件（如 HealthComponent）
│   └── utils/                 # 工具函数
└── project.godot
```

### 目录规则

1. **场景只引用 `no_bg` 透明图**；带背景的原始图仅作素材保留，不挂到场景上。
2. **每个角色独占一个文件夹**，不同角色的姿态、动作不得混放。
3. 角色专属的脚本与贴图，跟随角色场景放在 `scenes/actors/<类型>/` 下，不放进通用 `scripts/`。
4. 通用逻辑（与具体场景无关）放 `scripts/`，可复用能力优先做成组件。
5. 脚本产物（抽帧、抠图输出）必须落在对应素材目录内，不得堆在 `assets/` 根目录。

---

## 3. 图片资产生成流程

### 第 1 步：解析需求

从需求中提取：**主体 / 角色设定 / 动作或姿态 / 服装 / 场景 / 风格 / 构图 / 用途**。关键信息缺失时先提问，不要自行臆测角色设定。

### 第 2 步：生成提示词

| 场景 | 提示词数量 | 生成数量 |
| --- | --- | --- |
| 默认 | 3 条 | 每条 3 张，共 9 张 |
| 指令明确只生成 1 张 | 1 条（忠于原意） | 1 张 |

3 条提示词构成：

1. **忠于原意**：完整还原需求描述。
2. **发散 A、发散 B**：分别从不同维度做差异化，例如构图/镜头、光影氛围、服装细节、视角。发散**不得改变角色身份**（发色、瞳色、标志性服饰与配件必须一致）。

提示词建议按此结构书写：

```text
主体与角色设定 + 动作/姿态 + 服装与配件 + 场景与背景 + 画风 + 光照 + 构图/镜头 + 画质要求
```

### 第 3 步：展示并等待确认（仅限生成图片）

人工审核**只针对用提示词生成的图片**；第 5 节的抽帧、抠图产物不进入人工审核。

- 本轮生成的**全部结果**一次性展示，并标注每张对应的提示词类型。
- **必须得到确认后**才能进入下一步（抠图、入库、生成下一批）。
- 被否决时按反馈调整提示词重新生成，不要直接跳过。

---

## 4. 命名与背景剔除规范

### 4.1 命名

- 只使用**小写字母、数字、下划线、连字符**；不使用中文、空格、括号。
- 已有文件（如 `deepseek_L45.png`）保持原名，不批量改名；新增文件遵循本条。

### 4.2 角色姿态

```text
assets/characters/<角色名>/<姿态>.png          # 原图
assets/characters/<角色名>/<姿态>_no_bg.png    # 抠图后
```

- 文件名以 `_no_bg` 结尾，表示**该图已完成抠图**。
- 已带 `_no_bg` 的文件**禁止再次抠图**，直接使用。
- 抠图后放在与姿态原图**同一文件夹**，不另建目录。

### 4.3 动作关键帧

```text
assets/characters/<角色名>/<动作>/keyframe_0001_00-00-00.000.jpg   # 原帧
assets/characters/<角色名>/<动作>/no_bg/keyframe_0001_00-00-00.000.png  # 抠图后
```

- 动作的抠图结果统一放该动作目录下的 `no_bg/`。
- `no_bg/` 存在且已有同名文件，即视为**该动作已处理**，跳过。
- 关键帧**不做人工筛选**，抽帧后直接进入抠图。
- **动作一律由 MiniMax H3 视频生成后再截关键帧**（流程见 5.6、审核见 4.3.1）：
  先用图片编辑把静态立绘改成目标姿态并确认，再拿这张姿态图去生成视频，最后从视频里抽帧。
  不允许用几张静态姿态图直接拼帧当动作（`pose_to_frames.py` 只用于**抽帧后的对齐**，
  或用户明确同意的临时替代方案）。
- 同一角色的所有动作必须**共用一套对齐基准**：角色高度 725px、脚底线 `y=895`、头部质心 `x=564`。
  换动作时人物不横跳、不上下沉；改基准要同时重生成该角色全部动作。
  **缩放基准优先用头部宽度，而不是整体高度**：蜷腿、抬腿、腾空这些姿势的"总高"会随姿势变化，
  按总高对齐会让角色看起来忽大忽小（跳跃动作曾因此小了 16%）。做法是传一张参考帧
  （`--ref`，通常用同朝向的走路首帧）让 `pose_to_frames.py` 按头部宽度换算缩放系数；
  没有参考帧时才退回按总高。
  **全角色统一以 `idle/no_bg` 首帧的头部宽度（386px）为准**，而不是以 `walk` 为准：
  `walk` 自己的头是 363px，拿它当基准会把所有腾空类动作一起缩小。已经入库的动作如果头宽
  明显小于 386（`preland` 曾经只有 353、跳跃只有 382），用
  `pose_to_frames.py --ref assets/characters/deepseek/idle/no_bg/keyframe_0001_00-00-00.000.png --normalize head`
  重跑一遍对齐即可，帧名和 `.tres` 都不用改。
- 动画时长**直接用文件名里的时间戳**：SpriteFrames 每帧 `duration` = 相邻时间戳之差。
  卡顿几乎都来自帧间隔不均（例如 0.1s、0.317s、0.133s 交替），所以要么用 `KeyFrame.py`
  按变化抽帧后接受"定格感"，要么用 `VideoKeyFrame.py` 等分成恒定 `1/fps` 的均匀帧。
- **生成前先判定这个动作是循环还是单次**，它决定提示词、抽帧范围和 `SpriteFrames.loop`：
  - **循环动作**（待机、行走、空中悬浮上升、下落、跑步、飞行、呼吸/漂浮）：首尾必须能接上。
    提示词要显式写循环（`seamless looping animation`、`the pose repeats in a loop`），
    并写死"人物不位移、不缩放、镜头固定"；抽帧要取**完整闭合周期**（首尾帧差 ≈ 单步帧差），
    `SpriteFrames` 建 `loop=true`。上升/下落这类"空中停留"动作按循环做，人物才会持续飘动。
  - **单次动作**（起跳蹬地、落地缓冲、受击、攻击、死亡）：只播一次，抽帧从首帧到尾帧、
    不要求首尾相接；`SpriteFrames` 建 `loop=false`，状态机里播完 `pause()` 定格末帧或直接切下一状态。
  - 判错的代价：循环动作按单次做 → 在空中定格、动作"顿住"；单次动作按循环做 → 首尾硬切。

#### 4.3.1 动作审核清单

每个动作按阶段走完，**每一阶段都要停下等确认**，不通过就按反馈重做该阶段，不许跳步换路子。

| 阶段 | 产物 | 数量要求 | 审核点 |
| --- | --- | --- | --- |
| 1 动作姿态图 | 图片编辑出的静态姿态（绿幕底） | 3 条提示词 × 3 张 = 9 张，选 1 张 | 头身比与 idle 一致（**腿短、不被拉长**）、步幅看得出、发色/瞳色/服饰/尾巴不变、画面里没有多出来的地面线或阴影 |
| 2 视频提示词 | 3 条待生成的视频提示词（纯文本，**不出视频**） | 3 条，选 1 条 | 动作描述是否就是要的动作、循环/单次是否写对、视角朝向是否与姿态图一致、有没有踩"ground line"这类会让模型乱画的内容。**审完才准拿去生成** |
| 3 动作视频 | MiniMax H3 生成的视频（用通过的提示词） | 通过的那 1 条提示词，跑 2~3 个 seed | 动作是"迈步/飘动"而非"站着晃"、人物不出画不缩放、背景仍是纯色；循环动作首尾要接得上 |
| 4 关键帧 | 等分抽帧的 PNG 序列 | 10~12 帧 @12fps（循环动作取完整闭合周期） | 帧间隔恒定、帧数 = 时长 × 帧率、循环动作首尾帧差 ≈ 单步帧差（能无缝循环）、单次动作覆盖全过程 |
| 5 对齐入库 | `no_bg/keyframe_*.png` | 与第 4 阶段同帧数 | 角色高度 725、脚底 y=895、头部质心 x=564；与 idle 互换时尺寸不跳、位置不横跳 |
| 6 游戏内 | 状态机接入 | — | 起停无残留位移、朝向随输入翻转、切状态时没有"变大/下沉" |

视频生成一段要 3–10 分钟，**所以审提示词而不是审视频**：第 2 阶段先把 3 条提示词摆出来给用户挑，
通过之后再拿去生成，生成完只在通过的那条上挑 seed，不再整批重来。

中途发现某阶段不可行（例如视频模型只晃身体、腿不迈），**必须停下来**把已经产出的结果展示出来、
说明失败原因和下一步备选方案，等用户选择后再继续；不要自行换另一条路继续做。

### 4.4 环境图

```text
assets/env/<名称>_<层>_no_bg.png
```

| 层标记 | 含义 | 用法 |
| --- | --- | --- |
| `bk` | 远景背景 | 场景最底层，位于角色之后 |
| `forword` | 前景地面障碍物 | 与角色**同级**，按 y 排序参与遮挡 |

- 示例：`cyberpunk_bk_no_bg.png`、`tech_style_forword_no_bg.png`。
- `forword` 是现有文件沿用的拼写，**不要改成 `forward`**，否则已有引用会失效。
- 环境图同样以 `_no_bg` 结尾表示已抠图，禁止重复抠图。

---

## 5. 资产处理脚本

### 5.1 关键帧提取：`assets/KeyFrame.py`

依赖：`pip install opencv-python numpy`

```bash
# 输出到视频同目录下的同名文件夹
python KeyFrame.py video.mp4

# 指定输出目录（位置参数或 -o 二选一，-o 优先）
python KeyFrame.py video.mp4 "D:/frames/output"
python KeyFrame.py video.mp4 -o "D:/frames/output"

# 重新生成（会先删除目录内旧的 keyframe_*）
python KeyFrame.py video.mp4 -o "D:/frames/output" --force
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `video` | 必填 | 视频路径，可省略扩展名 |
| `output` | 视频同名目录 | 输出文件夹 |
| `-o, --output-dir` | — | 输出文件夹，优先于位置参数 |
| `-t, --threshold` | `0.35` | 变化阈值（0~1），越小抽得越多 |
| `-i, --min-interval` | `0.5` | 相邻关键帧最小间隔（秒） |
| `-f, --format` | `jpg` | 输出格式 `jpg` / `png` |
| `-q, --quality` | `95` | JPG 质量（1~100） |
| `--analyze-width` | `320` | 分析缩放宽度，越小越快 |
| `--force` | 否 | 清理旧关键帧后重新生成 |
| `-v, --verbose` | 否 | 打印每帧时间点与得分 |

输出命名：`keyframe_0001_00-00-00.000.jpg`（序号 + 时-分-秒.毫秒）。

### 5.2 等分重抽帧：`assets/VideoKeyFrame.py`

用途：母版视频帧率很高（如 60fps）但内容本身是定格/抽帧动画时，按固定帧率**等分**取帧，
并直接用平色背景（绿幕）抠图，得到帧间隔恒定、可无缝循环的透明 PNG 序列。**不需要 ComfyUI。**

依赖：`pip install opencv-python numpy`

```bash
# 默认 12fps，输出到 assets/characters/deepseek/idle/no_bg
python VideoKeyFrame.py -i F:/Project/asset_product/202611250215.mp4

# 指定帧率与输出目录
python VideoKeyFrame.py -i video.mp4 -f 12 -o assets/characters/<角色>/<动作>/no_bg
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `-i, --input` | 必填 | 母版视频路径 |
| `-o, --output` | `assets/characters/deepseek/idle/no_bg` | 输出文件夹 |
| `-f, --fps` | `12` | 目标帧率 |
| `--bg` | `63.9,77.9,26.6` | 背景色 `B,G,R`，也接受 `#RRGGBB` |
| `-t, --threshold` | `10,38` | 色距到 Alpha 的斜坡 `T0,T1` |
| `--alpha-cut` | `0.06` | 低于此 Alpha 判为背景（压掉底板噪声） |
| `--border` | `2` | 清零的最外圈像素数（视频边缘常有 1px 复制） |

行为约定：

- 帧数 = `round(总时长 × fps)`，按 `总帧数 / 帧数` 等分取帧，**首尾正好差一步，可无缝循环**；
- 背景是纯色时直接按色距抠图并去溢色，与 RMBG 抠图相比 IoU ≈ 0.99，**不必再过 `rm_bg_batch.py`**；
- 输出 `keyframe_XXXX_00-00-SS.mmm.png`，时间戳恒为 `i / fps`，直接落在 `no_bg/`。

### 5.3 姿态图整帧：`assets/pose_to_frames.py`

用途：把**一组姿态图或已抽出的视频帧**抠像、统一缩放、逐帧对齐，写成与 idle 同规格的
1080×1080 帧序列直接落进 `no_bg/`。它是动作流程里的**最后一步对齐**（见 5.6），
不负责"想动作"——动作本身必须来自 5.6 的视频。

依赖：`pip install opencv-python numpy`

```bash
# 6 张走路姿态 -> 10fps 的行走帧
python assets/pose_to_frames.py -o assets/characters/deepseek/walk/no_bg \
    pose1.png pose2.png pose3.png pose4.png pose5.png pose6.png -f 10
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `images` | 必填 | 按播放顺序排列的姿态图 |
| `-o, --output` | 必填 | 输出目录，通常为 `<动作>/no_bg` |
| `-f, --fps` | `10` | 帧率，决定时间戳 |
| `--target-h` | `725` | 角色高度目标（px） |
| `--feet-y` | `895` | 脚底线 y |
| `--head-x` | `564` | 头部质心 x |
| `--bg` | `63.9,77.9,26.6` | 背景色 `B,G,R`，也接受 `#RRGGBB` |
| `-t, --threshold` | `10,38` | 色距到 Alpha 的斜坡 `T0,T1` |
| `--alpha-cut` | `0.06` | 低于此 Alpha 判为背景 |

行为约定：

- 全组用**同一个**缩放系数（角色高度中位数对齐 `--target-h`），姿态之间的起伏保留；
- 逐帧对齐：头部（顶部 30% alpha 带）质心落到 `--head-x`、最低点落到 `--feet-y`，
  idle / walk 互换时人物不会横跳或下沉；
- 重采样振铃产生的游离像素会被最大连通域过滤掉，不会把包围盒撑大；
- 输出清空目标目录里的旧 `*.png` 后重写，命名与时间戳规则同 5.2。

### 5.4 批量抠图：`assets/rm_bg_batch.py`

前提：

- 本机 ComfyUI 已启动（默认 `http://127.0.0.1:8188`）；
- 已安装 RMBG 节点，模型 `RMBG-2.0`；
- 脚本仅用标准库，无需安装 Python 依赖。

```bash
# 默认输出到 <输入文件夹>/no_bg
python rm_bg_batch.py "F:/Project/asset_product/202611250215"

# 指定输出目录
python rm_bg_batch.py "输入文件夹" -o "输出文件夹"
python rm_bg_batch.py "输入文件夹" "输出文件夹"

# 处理其它命名规则 / 分批处理
python rm_bg_batch.py frames --pattern "*.jpg"
python rm_bg_batch.py frames --start 1 --limit 10
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `input_dir` | 必填 | 输入图片文件夹 |
| `output_dir` | `<输入文件夹>/no_bg` | 输出文件夹 |
| `-o, --output-dir` | — | 输出文件夹，优先于位置参数 |
| `--pattern` | `keyframe_*` | 输入文件名匹配模式 |
| `--base-url` | `http://127.0.0.1:8188` | ComfyUI 地址 |
| `--start` | `1` | 从第 N 张开始（分批） |
| `--limit` | `0` | 最多处理 N 张，0 为全部 |
| `--timeout` | `600` | 单张等待超时（秒） |

行为约定：

- 输出为**带 Alpha 通道的同名 PNG**；
- 输出文件已存在且非空时**自动跳过**，可中断后续跑；
- 有失败项时进程返回码为 `1`，末尾会列出失败文件与原因；
- 输出目录不得与输入目录相同。

### 5.5 标准流水线

```text
动作（走路、跑步、攻击……一律走这条路）
 ├─ ① 图片编辑    把静态立绘改成目标姿态（绿幕底）——3 条提示词 × 3 张，确认 1 张
 ├─ ② MiniMax H3  用确认后的姿态图生成 5s 视频——3 个 seed，确认 1 段
 ├─ ③ VideoKeyFrame.py  按固定帧率等分抽帧（时间戳恒定 → 播放平顺）
 ├─ ④ pose_to_frames.py 抠像 + 统一缩放 + 逐帧对齐（725 / y=895 / x=564）
 └─ ⑤ 入库 + 状态机     放进 <动作>/no_bg/，接进 player.gd
```

```text
已有母版视频（素材是别人给的）
 ├─ KeyFrame.py        按画面变化抽帧（jpg，帧间隔不均 → 定格感）
 │   └─ rm_bg_batch.py  抠图为透明 PNG（自动，同名非空即跳过）
 └─ VideoKeyFrame.py   按固定帧率等分抽帧（png，帧间隔恒定 → 播放平顺）
     └─ 入库            按第 4 节命名放入对应目录
          └─ 场景引用   只引用 no_bg 文件
```

要"动作平顺、循环不跳"优先用等分抽帧 + 平色抠像；母版没有纯色背景、或需要按画面变化保留细节时
用按变化抽帧那条。抽帧与抠图产物**不设人工审核**，脚本结束时若列出失败文件，处理原因后重跑即可，
已成功的会自动跳过；**动作姿态图与视频这两步必须人工确认**（见 4.3.1）。

### 5.6 动作视频生成：MiniMax H3

工作流：ComfyUI 里的 `video_minimax_h3`（MiniMax H3 图生视频，fl2v）。关键节点：

| 节点 | 作用 |
| --- | --- |
| `114 LoadImage` | 输入图 = 第 ① 步确认下来的姿态图 |
| `105:104 MiniMaxH3ImageToVideo` | 提示词，描述动作本身 |
| `105:111` | 时长（秒），默认 5s |
| `105:126` | 是否启用 Lightning 8 步（开着快，约 3 分钟） |
| `105:91 CreateVideo` | 合成 mp4 |
| `105:23 / 105:24` | 音轨（音频 VAE）。**本机缺 `minimax_h3_audio_vae_fp32.safetensors`，必须删掉这两个节点并断开 `CreateVideo.audio`**，否则报 `Value not in list vae_name` |

用法：把工作流复制成工作区内的一份 JSON（如 `_walk_wf.json`），删掉音轨节点、改输入图与提示词，
用 `workflow: {path: ...}` 提交。**不要**直接改 `~/.dsh-comfyui-workbench/workflows` 里的模板。

提示词要求（走路为例，其它动作同理）：

- 明确"在原地做这个动作"：`walking forward in place`，避免人物走出画面或整体缩放；
- 明确视角与朝向：`side view facing right`，与第 ① 步的姿态图一致；
- 明确循环性（先按 4.3 的判定）：循环动作写 `seamless looping animation`、
  `the pose repeats in a loop`、`first and last frame identical`；单次动作写
  `one-shot motion from start to end pose`，不要写循环；
- 明确保住底色与比例：`flat green background`、`same size, same design`；
- **不要**写 "ground line" 之类的字样，模型会真的画一条黑线。

提示词先按 4.3.1 第 2 阶段单独过审（3 条挑 1 条），通过的提示词再拿去生成 2~3 个 seed，
人工看一遍挑 1 段，然后抽帧：

```bash
python assets/VideoKeyFrame.py -i comfyui-output/deepseek_walk_00001_.mp4 \
    -o _walk_raw -f 12
python assets/pose_to_frames.py -o assets/characters/deepseek/walk/no_bg \
    _walk_raw/keyframe_*.png
```

实测经验（走路，2026-12）：

- 这个模型对**二维立绘**的动作幅度很小：同一张迈步姿态图跑 5 段（3 个 seed + 开关 Lightning），
  逐帧 alpha 差只有 0.58%–0.90%，腿基本不交替，画面接近静帧。想要真正迈开腿，**先确认视频里
  的腿动了**再往下走；只追求"呼吸/摆动"的待机类动作它够用。
- Lightning 8 步（`105:126=true`）约 3 分钟一段，关掉走完整步数约 10 分钟，动作幅度没有明显差别。
- 从 5s 视频里抽 10 帧做循环时，用 `VideoKeyFrame.py -f 12` 先等分出 62 帧，再等间隔挑 10 张
  交给 `pose_to_frames.py` 对齐；直接用 62 帧也可以，循环变长到 5.17s。

#### 5.6.1 首尾帧模式：做"过渡动作"

`MiniMaxH3ImageToVideo` 除了 `first_frame` 还有可选输入 **`last_frame`**，能让模型补全"从 A 到 B"的中间动作，
这是做起跳/落地这类**衔接动作**的正确工具（`takeoff` 就是这么来的）：

1. 起点图与终点图各出一张：起点 = 站姿（可直接拿走路首帧），终点 = 目标状态的循环首帧（如 `jump` 第 1 帧）。
   两张都合成成 640×640 绿幕图（`flat green background`），人物占高一致、脚底位置一致；
2. 复制工作流 JSON，删音轨，**新增一个 `LoadImage` 节点**放终点图（如 `"130"`），
   再给 `105:104` 的 `last_frame` 接上：`["130", 0]`；
3. 时长给 1–2s（衔接动作要短），提示词写 `from standing pose to airborne pose`、
   `quick transition`、`barely crouches — only a slight knee bend for a single instant`；
4. 验收看**末帧与终点图的 alpha 差**：这次实测 0.34%，几乎完全对得上，接 `jump` 不会跳。

坑：`LoadImage.image` 必须写**绝对路径**（`F:/Project/.../takeoff_end.png`），写文件名会报
`Invalid image file`；`105:104` 加载时显存吃满会报 `CUDA error: unknown error`，可以先
`curl -X POST http://127.0.0.1:8188/free -d '{"unload_models":true,"free_memory":true}'`
把已用显存降下来（本机 8 GB 卡，两条 640² 视频同时占位就会 OOM）。

### 5.7 颜色统一：`assets/match_color.py`

视频生成 + 编码会把立绘"洗淡"一点：实测源姿态图 → 视频 → 入库帧，蓝色系像素的
饱和 S 掉了约 5%（120 → 114.5）、明度 V 掉约 6%（137 → 129），和待机/走路放在一起就能看出色差。
**每个动作抽帧入库之后都要过一遍这个脚本**，否则不同动作之间会"不是一个颜色"。

依赖：`pip install opencv-python numpy`

```bash
# 以已验收的走路首帧为目标色，逐帧对齐
python assets/match_color.py assets/characters/deepseek/jump/no_bg/keyframe_*.png \\
    -o _out --ref assets/characters/deepseek/walk/no_bg/keyframe_0001_00-00-00.000.png --per-frame
```

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `frames` | 必填 | 待校正的 RGBA 帧（写在参数最前面） |
| `-o, --output` | 必填 | 输出目录，不要直接覆盖 `no_bg/`（编辑器占用） |
| `--ref` | 必填 | 参考帧，可给多张取加权平均；通常用 `walk/no_bg` 首帧 |
| `--per-frame` | 关 | 逐帧各自匹配（整组颜色最统一，推荐）；不开则整组共用一个增益 |
| `--dry-run` | 关 | 只打印 `dH / kS / kV` 不写文件 |

行为约定：

- 只统计**蓝色系像素**（H∈95–140、S>40）来估颜色，白裙/肤色不会把统计带偏；
- 只改不透明区域，透明区的颜色保持原样，避免出现描边色晕；
- 建议跑两轮：第一轮把整组拉到目标，第二轮消除残余（本机实测两轮后
  剩 `H −1.0 / S +0.5`，肉眼已看不出）；
- 校正完再用 `game_eval` 的 `DirAccess.copy_absolute` 覆盖入库 + `filesystem_manage(reimport)`。

---

## 6. Godot 资源约定

1. Godot 自动生成的 `.import`、`.godot/` 目录**不要手改**，由编辑器维护。
2. 新增或替换素材后，回到编辑器让其重新导入，确认无缺失资源（无红色警告）再提交。
3. 场景、脚本的文件名使用 `snake_case`；节点名使用 `PascalCase`。

### 6.1 场景组织

已落地的第一个场景组合：

| 文件 | 作用 |
| --- | --- |
| `scenes/levels/cyberpunk_street.tscn` | 关卡；`project.godot` 的 `run/main_scene` 指向它 |
| `scenes/actors/player/deepseek_player.tscn` | 角色场景：`CharacterBody2D` + 脚部碰撞 + `AnimatedSprite2D` |
| `scenes/actors/player/deepseek_idle_frames.tres` | 待机 `SpriteFrames`：62 帧 @12fps，整段 5.17s 循环 |
| `scenes/actors/player/deepseek_walk_frames.tres` | 行走 `SpriteFrames`：12 帧 @24fps，0.5s 一个完整步态循环（源自 `deepseek_walk3` 视频；左右朝向由 `flip_h` 处理） |
| `scenes/actors/player/deepseek_jump_frames.tres` | 空中 `SpriteFrames`：12 帧 @24fps，0.5s 循环（源自 `jump118b_b_00001_.mp4` 视频，输入姿态图 `Qwen_Image_2509_00118`；悬浮飘动，头发与裙摆持续上飘；**上升与下落共用这一套**） |
| `scenes/actors/player/deepseek_takeoff_frames.tres` | 起跳过渡 `SpriteFrames`：8 帧 @24fps，0.333s **单次**（`loop = false`；源自 `takeoff2_c` 的首尾帧视频，起点=地面站立、终点=跳跃循环首帧；末帧**直接复用** `jump` 第 1 帧的 PNG，保证 0 跳变） |
| `scenes/actors/player/deepseek_landing_frames.tres` | 落地缓冲 `SpriteFrames`：16 帧 @24fps，0.667s **单次**（`loop = false`；源自 `landing3_c` 视频，抽 `[9,11,…,37,38]`，第 1 帧=空中落地姿势、末帧=站直；`--normalize axis` 对齐） |
| `scenes/actors/player/deepseek_preland_frames.tres` | 落地前缓冲 `SpriteFrames`：4 帧 @24fps **循环**（`loop = true`；素材是 `comfyui-output/preload/1..4.png` 四张绿幕静帧，`--normalize height --target-h 745` 对齐、脚底 895；姿势不变、只有呼吸与头发微动） |
| `scenes/actors/player/player.gd` | 角色脚本：重力、左右移动、`IDLE`/`WALK`/`TAKEOFF`/`JUMP`/`PRE_LAND`/`LANDING` 状态机 |

关卡的固定层级：

```text
CyberpunkStreet (Node2D)
├── Background   # Sprite2D，z_index = -10，只放 _bk 背景
├── World        # Node2D，y_sort_enabled = true
│   ├── Foreground  # Sprite2D，_forword 环境图
│   └── Player      # 角色实例
└── Ground       # StaticBody2D + 矩形碰撞，顶面即角色脚底所在的 y
```

- **角色原点在脚底**：`AnimatedSprite2D` 用 `offset` 把脚底对齐到节点原点，缩放只改 `scale`，脚部碰撞体始终贴地，换动作帧也不会浮空或陷地。
- **前景与角色同级排序**：`_forword` 环境图与角色放在同一个 `y_sort_enabled` 节点下，靠 y 值决定前后遮挡（对应 4.4 的“同级”规则），不要靠手调 `z_index` 堆层。
- **地面是一条水平线**：2D 图没有真实地形，`Ground` 的矩形顶面就是可行走地面；调整角色站位 = 改 `Ground` 的 y，而不是改角色的 y。
- 关卡视口按素材原始比例 1920×1080 设置，窗口默认 1280×720 缩放显示（`canvas_items` 拉伸）。

### 6.2 角色动作状态机

`player.gd` 的骨架（新增动作按同一形状扩展，不要为一个动作写一套 `if`）：

```gdscript
enum State { IDLE, WALK, TAKEOFF, JUMP, LANDING }

func _physics_process(delta: float) -> void:
    _apply_horizontal(delta)   # 读输入 -> 加速度/摩擦（地面/空中加速度不同）
    _apply_jump(delta)         # 土狼时间 + 跳跃缓冲
    _update_state()            # 由 velocity / is_on_floor 决定该进哪个状态
    _update_animation_speed()  # 动画速度跟随实际速度
```

约定：

- **状态由速度驱动**：地面 `|velocity.x| > 4` → `WALK`，否则 `IDLE`；离地时统一进 `JUMP`（上升与下落
  共用 `jump` 帧集）。不要直接读按键，这样加速/减速、被击退、动画过渡都会自然衔接。
- **一个状态 = 一套帧集 + 一个动画名**（`deepseek_idle_frames.tres` / `deepseek_walk_frames.tres` /
  `deepseek_jump_frames.tres`），在 `_enter_state()` 里统一切换，切换时只改 `sprite_frames` 与 `play()`；
  状态没变时不重进，避免动画每帧被重置。
- **地面到空中要有过渡**：按跳跃后先走 `TAKEOFF` 播 `deepseek_takeoff_frames.tres` 的 `takeoff`
  （单次 0.333s，`_takeoff_left` 倒计时，播完才切 `JUMP`）。没有这一步，站立姿势会直接硬切到蜷腿悬浮姿势，
  看起来是"啪"一下变过去；过渡帧的**末帧必须等于 `jump` 的首帧**，否则切状态时还会再跳一次。
  过渡帧要短：`takeoff2_c` 原始 39 帧里 1–6 帧是屈膝，只留 1 帧浅蹲（`[0,2,8,9,11,13,16]` + 末帧用
   `jump` 第 1 帧），留多了会变成"蹲半天才起跳"，留到最深那帧还会读成"趴下去"。
  末帧直接拷贝 `jump` 首帧的 PNG 文件（而不是靠生成视频去逼近），切换时像素级对齐、绝不跳。
- **落地前缓冲：空中呼吸循环**：下落中量一条向下的射线（`_ground_distance()`，`PhysicsRayQueryParameters2D` +
  `exclude = [get_rid()]`），满足 `距离 <= max(PRE_LAND_DISTANCE, 下落速度 * PRE_LAND_LEAD_TIME)`
  （320px / 0.25s）时切到 `PRE_LAND`，循环播 `deepseek_preland_frames.tres` 的 `preland`
  （4 帧、@24fps、循环：姿势不动、只有呼吸与头发微动；素材是四张绿幕静帧，直接对齐入库，不需要跑视频模型），
  触地那一帧再切 `LANDING` 从第 1 帧播完整段。
  **射线长度必须跟着速度走**：`reach = max(600, velocity.y * PRE_LAND_LEAD_TIME + 80)`。
  写死成 `PRE_LAND_DISTANCE + 80`（≈210px）时会只在最后 0.1s 命中，`PRE_LAND` 只播 1~2 帧，
  看起来就是"定格一帧"——这是实际踩过的坑（用户反馈"只看到缓冲帧没看到缓冲动画"）。
  另外 `PRE_LAND_DISTANCE` 太小同样会只剩零点几秒：要按"想让它显示多久"倒推距离
  （下落 320px ≈ 0.42s ≈ 12fps 下 5 帧），并且跳跃要不低于 300px 才有足够下落时间。
- **落地也要有过渡**：`JUMP`/`PRE_LAND`（下降中）→ 触地那一帧先用 `_landing_left` 记一个 16/24 秒的倒计时，播
  `deepseek_landing_frames.tres` 的 `landing`（单次 16 帧：落地姿势 → 屈膝吸震 → 站直），倒计时归零才回
  `IDLE`/`WALK`。识别"刚触地"用 `_was_airborne`（上一帧是否在空中），不要用 `is_on_floor()` 的边沿信号，
  否则站在地上时每帧都会有边沿。落地帧的**末帧要等于站立姿态**，否则回 IDLE 会再弹一下。
- **空中只保留一个动作 + 一个缓冲状态**：`JUMP` 贯穿上升与大部分下落（循环，悬浮 + 头发裙摆持续飘动），
  临近地面切 `PRE_LAND` 呼吸循环，触地切 `LANDING`。早先按方向拆 `FALL`、用"腿伸直预备落地"当预置，
  在游戏里会读成姿势突变——**空中不要再加别的子状态**，姿态过渡只放在 `PRE_LAND` 与 `LANDING` 里，
  且 `PRE_LAND` 必须是**循环**而不是定格，否则依然僵。
  真缺帧集时 `_play_air()` 会退回走路帧定格（`AIR_FRAME_INDEX`），不会报错。
- **帧集缺失要能降级**：`ResourceLoader.exists()` + `load()` 双检查，文件不存在时 `push_warning`
  并回退 `idle`/走路帧定格，不允许让游戏因为少一个 `.tres` 直接崩。
- **朝向用 `flip_h`**：走路只做朝右的一套帧，向左时翻转精灵；不要镜像再存一份素材。
- **动画速度跟随移动速度**：`speed_scale = clamp(|velocity.x| / WALK_REFERENCE_SPEED, 0.5, 1.6)`，
  否则慢速平移时会出现"滑步"。
- **水平夹在视口内**：`SCREEN_MARGIN = 80`，避免走出背景图边缘。

输入动作（写在 `project.godot`，用 `input_map_manage` 或手写 `[input]` 段都可）：

| 动作 | 按键 |
| --- | --- |
| `move_left` | `A`、`←` |
| `move_right` | `D`、`→` |
| `move_jump` | `Space`、`W`、`↑` |

---

## 7. 提交前检查清单

- [ ] 新目录、命名符合第 2、4 节
- [ ] 提示词生成的图片已展示并确认（抽帧、抠图产物无需人工审核）
- [ ] 动作走完 4.3.1 的六个阶段，姿态图与视频提示词都经人工确认，未用静态姿态图直接拼帧
- [ ] 动作帧保持原头身比（腿短、未被拉长），步幅在游戏缩放下看得见
- [ ] 场景中未引用带背景的原图，只引用 `no_bg` 版本
- [ ] 环境图按 `_bk` / `_forword` 分层，未误改 `forword` 拼写
- [ ] 没有对 `_no_bg` 文件重复抠图
- [ ] 抠图结果位于正确位置（姿态同目录 / 动作的 `no_bg/`）
- [ ] 脚本产物未散落在 `assets/` 根目录
- [ ] 同一角色的所有动作共用同一套对齐基准（高度 725 / 脚底 y=895 / 头部质心 x=564）
- [ ] 新增动作已接入状态机，并确认切状态时没有尺寸跳动或位置横跳
- [ ] 未手改 `.import` 文件
- [ ] 新增规范已回写本文件
