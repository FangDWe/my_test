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
│   │           ├── keyframe_*.jpg   # 原始帧（带背景）
│   │           └── no_bg/           # 抠图结果 keyframe_*.png
│   ├── KeyFrame.py            # 视频抽帧脚本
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

### 5.2 批量抠图：`assets/rm_bg_batch.py`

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

### 5.3 标准流水线

```text
视频
 └─ KeyFrame.py        抽取关键帧（jpg，自动，无需人工筛选）
     └─ rm_bg_batch.py  抠图为透明 PNG（自动，同名非空即跳过）
         └─ 入库        按第 4 节命名放入对应目录
             └─ 场景引用  只引用 no_bg 文件
```

整条流水线**不设人工审核**：抽帧与抠图都直接产出可用素材。脚本结束时若列出失败文件，处理原因后重跑即可，已成功的会自动跳过。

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
| `scenes/actors/player/deepseek_idle_frames.tres` | 待机 `SpriteFrames`：38 帧，按关键帧时间戳逐帧设置 `duration`，整段 5.27s 循环 |
| `scenes/actors/player/player.gd` | 角色脚本：重力 + 播放 `idle`，不含输入与战斗 |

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

---

## 7. 提交前检查清单

- [ ] 新目录、命名符合第 2、4 节
- [ ] 提示词生成的图片已展示并确认（抽帧、抠图产物无需人工审核）
- [ ] 场景中未引用带背景的原图，只引用 `no_bg` 版本
- [ ] 环境图按 `_bk` / `_forword` 分层，未误改 `forword` 拼写
- [ ] 没有对 `_no_bg` 文件重复抠图
- [ ] 抠图结果位于正确位置（姿态同目录 / 动作的 `no_bg/`）
- [ ] 脚本产物未散落在 `assets/` 根目录
- [ ] 未手改 `.import` 文件
- [ ] 新增规范已回写本文件
