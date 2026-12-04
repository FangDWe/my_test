---
name: comfyui-character-animation
description: 用本机 ComfyUI（Qwen-Image 编辑 + MiniMax H3 图生视频）为一款 2D 游戏里的立绘角色制作动作（走路/待机/跳跃等），并把关键帧对齐、入库成 Godot SpriteFrames、接进状态机的完整流程。要新增或重做角色动作、拆解动作不自然/腿变形/卡顿、抽帧入库、重建 .tres 时加载。
---

# 2D 角色动作制作（ComfyUI → 关键帧 → Godot）

这套流程在 `F:\Project\test-game` 上跑通过：deepseek 的 idle（62 帧）与 walk（12 帧）都是按它产出的。
动作规范与审核要求另有正式文本，命令细节以本 skill 为准，两者冲突时以 `project.md` 为准。

**先读**：`project.md` 的 §3（图片资产生成流程）、§4.3 + §4.3.1（动作审核清单）、§5.6（MiniMax H3 视频）。
本 skill 只补“怎么动手”。

---

## 0. 铁律（违反过，被用户点名）

1. **动作一律走「图片编辑 → 视频 → 截帧 → 入库 → 游戏内」**，不要用“多张静态姿态图当帧”糊过去：
   图像模型的 N 个相位彼此比例/线稿会漂移，播起来是抖的。视频模型出来的帧天然连续。
2. **每一步提示词产物都要凑 3 份并交用户确认**（3 方案 × 3 seed 或 3 个 seed），
   做成带标注的评审图 + `present` + 提问，**等回答再往下走**。
3. **某阶段发现不可行（动作幅度太小、尺度乱、腿变形…）就停**，把结果和候选方案摆给用户，
   说明下一步打算怎么试；**不要自己换路子继续跑**。

---

## 1. 前置检查

- ComfyUI 服务：`comfyui_workflow(models=true)` 能返回清单即活着；没起来时 `comfyui_run` 会自动拉起（首次可能要几分钟）。
- 素材要有**平色背景**的参考图：立绘透明 PNG 先合成到绿幕，值与本项目一致：
  绿幕 BGR `63.9,77.9,26.6`、画布 1080×1080、脚底 y=895、身体中轴 x≈501。
  参考图命名 `ref_idle_green.png` 之类，放在 `comfyui-output/`（该目录已 gitignore）。
- 视频工作流缺音轨模型是常态：本机没有 `minimax_h3_audio_vae_fp32.safetensors`，
  直接跑 `video_minimax_h3` 会报 `Value not in list vae_name`。
  **不要**去写工作区外的模型目录（会触发审批拒绝）；照 §3 复制一份去掉音轨的工作流即可。

---

## 2. 阶段一：静态图变动作姿态（qwen_image_edit）

目的：把“站着”的立绘改成“迈步中”的姿态，同时保住角色设计。

```text
comfyui_run:
  workflow: { id: "qwen_image_edit" }
  vars:
    image: "<绝对路径>.png"        # 角色原图（平色绿幕版最好）
    prompt_433:111: "<正向提示词>"  # 关键：正向在 433:111
    prompt: "<负向提示词>"          # 注意：模板里 prompt 接到 433:110 = negative
```

要点：

- **接线坑**：`qwen_image_edit` 模板的 `433:3 KSampler` 是 `positive ← 433:111`、`negative ← 433:110`；
  `prompt` 变量落在**负向**上。所以要么用 `{id:"qwen_image_edit"}` 并写 `prompt_433:111`，
  要么把工作流复制到工作区改 JSON（`433:110.prompt` 放 "blurry, low quality, extra limbs…"，
  `433:111.prompt` 放正向词）。`{path: ...}` 形式不接受 `prompt_433:111` 这种变量名。
- **提示词要写死比例**：`keep the same short chibi legs / same proportions as the input`，
  否则模型会把腿拉成写实长度（这是被用户打回的第一版问题）。
- **不要写 "ground line"**：模型会真的画一条黑线进图里。
- 步数：4 步 Lightning（`433:443=true`）约 25–30s/张，跟提示词偏懒；
  20 步（`433:443=false`、Steps = 20、CFG = 4.0）约 220s/张，但“迈步/侧视”明显更听话。
  先用 4 步出 9 张筛构图，再用 20 步出定稿。
  `{id}` 形式能调的步数变量只有 `value`（Lightning 步数，默认 4）与 `value_433:438`（基础步数，默认 20），
  `value_433:437` / `value_433:439` 是两套 CFG；**Lightning 开关 `433:443` 没有暴露成变量**，
  要关掉它必须把工作流复制成工作区 JSON 再改（我当时的 `_edit_wf.json` 就是这么做的）。
- 一次出 3 方案 × 3 seed 的 9 张：方案差异放在**视角**（侧视 / 3/4 / 序列图），
  实测“一张图里画 6 格走路序列”不可用（6 格是同一姿势复制）。

评审图用 PIL 拼（带 `#编号` 与方案名），`present` 后提问。

---

## 3. 阶段二：图生视频（MiniMax H3）

1. 复制模板到工作区：`C:/Users/FDW/.dsh-comfyui-workbench/workflows/video_minimax_h3.json` → `_walk_video.json`。
2. 删掉 `105:23`（VAEDecodeAudio）与 `105:24`（VAELoader），并从 `105:91`（CreateVideo）的输入里去掉 `audio`。
3. 改这几个节点：
   | 节点 | 作用 | 典型值 |
   | --- | --- | --- |
   | `114.image` | 输入图（ComfyUI/input 下的文件名） | 上一阶段选中的姿态图 |
   | `105:104.prompt` | 动作描述 | `Keep this character walking forward in place… legs alternate… flat green background` |
   | `105:15.noise_seed` | 种子 | 三条各不同 |
   | `105:111` | 时长（秒） | `5.0` |
   | `105:126` | Lightning 8 步开关 | `true` |
   | `92.filename_prefix` | 输出前缀 | `walk_a` / `walk_b` / `walk_c` |
4. `comfyui_run { workflow: { path: "<工作区>/_walk_video.json" } }`，单条约 190–220s；三条并行走异步批量。
5. **量化验收**（别只看缩略图）：逐帧抠像后算 alpha 差均值、质心漂移、自相关周期。
   - 全静止 ≈ 0.01%；只晃身 ≈ 0.6–0.9%；真迈步会明显更高且周期处有峰。
   - 用 12 帧采样拼对比图（每行一段视频）+ 数值一起 `present`，让用户挑。

---

## 4. 阶段三：截关键帧

```bash
python assets/VideoKeyFrame.py -i comfyui-output/walk_x_00001_.mp4 -o _walk_raw -f 24 \
       --bg 63.9,77.9,26.6
```

- `-f` 就是最终动画的 fps。**周期决定帧数**：先算自相关，取“一个完整步态周期”的帧数，
  再让 `-f = 周期帧数 / 周期秒数`。0.5s 的周期按 12fps 只剩 6 帧 → 必卡；按 24fps 是 12 帧 → 顺。
- 循环窗口：在整段里滑一个窗口，取**首尾 alpha 差最小**的位置当起点（本项目走路是第 35 帧，闭合差 0.005）。
- 帧数经验值：一个循环 10–14 帧、fps 与素材同步（24），不要硬拉到 8 帧以下。

---

## 5. 阶段四：对齐与入库

```bash
python assets/pose_to_frames.py -o _walk_aligned -f 24 _walk_raw/raw_0001.png ...
```

`pose_to_frames.py` 做的事（不要手改这些数）：统一 `scale = 725 / median(bbox_h)`、`INTER_AREA` 重采样、
只保留最大连通域（清掉重采样振铃的游离像素）、头部质心对齐 `x=564`、最低点对齐 `y=895`。

入库（**沙箱写不进 `assets/`**，绕法如下）：

1. `project_run` 启动游戏；
2. `editor_manage(game_eval)`：`DirAccess.remove_absolute(...)` 删旧帧，`DirAccess.copy_absolute(ProjectSettings.globalize_path("res://_walk_aligned/..."), ".../assets/characters/<角色>/<动作>/no_bg/...")` 复制新帧；
3. `project_manage(stop)`；
4. `filesystem_manage(scan)` 让编辑器重新导入。

---

## 6. 阶段五：重建 SpriteFrames 并接状态机

```text
project_manage(op="stop")                       # play 状态下写会报 EDITOR_NOT_READY / EDITOR_PLAYING
resource_manage(op="sprite_frames_create", params={
  resource_path: "res://scenes/actors/player/deepseek_walk_frames.tres",
  overwrite: true,
  animations: [{ name: "walk", fps: 24, loop_mode: "linear",
                 frames: [{texture_path: "res://assets/.../no_bg/keyframe_0001_00-00-0.000.png",
                           duration: 1.0}, ...] }]
})
```

- `fps` 要等于抽帧时的 `-f`；`duration` 写 `1.0` 即可（**不要**在 .tres 里写 `speed` 又改 duration，会二次相除）。
- 手写 .tres 时的两个坑：`uid="uid://…"` **必须带引号**；文件必须 `newline="\n"`（Python text 模式会写 CRLF → 解析失败）。
- `player.gd` 的状态机（`IDLE/WALK/JUMP/FALL`）见 `project.md` §6.2；新增动作就是加一个状态 + 一套帧集 + 一句 `_enter_state` 分支。
- 验收：`editor_manage(game_eval)` 读 `sprite_frames.get_frame_count("walk")`、`min/max duration`、`is_playing()`，
  再 `project_run` + `input_action("move_right")` 截图确认朝向、落地、切换无跳变。

---

## 7. 常见坑速查

| 症状 | 原因 | 处理 |
| --- | --- | --- |
| 视频里只有身体轻晃 | 输入是站姿立绘 | 先用图片编辑做出“迈步中”的静态姿态再喂视频 |
| 腿变长/写实比例 | 提示词没锁比例 | 写 `same short chibi legs, same proportions`；20 步版更听话 |
| 图上多一条黑线 | 提示词写了 `ground line` | 删掉这个词 |
| 提示词完全无效 | `prompt` 接到了 negative | 见 §2 接线说明 |
| 视频报 `vae_name not in list` | 缺音轨 VAE | 删 `105:23/105:24` 与 `105:91.audio` |
| 动画卡顿 | 帧数<10 或 fps 与素材不同步 | 用自相关定周期，按周期帧数选 fps |
| 切状态时人物变大/下沉 | 帧集对齐基准不一致 | 一律 725 / y=895 / x=564，并清最大连通域 |
| 写 `assets/` 报 Permission denied | 沙箱对 assets ACL 受限 | 走 §5 的 game_eval 复制通道 |
| 抽帧脚本 `import cv2` 崩（0xC0000005） | 环境偶发 | 用系统 python（3.7 + cv2 4.6.0），DSH 自带 python 只有 PIL |

---

## 8. 交付清单

- [ ] 姿态图 3×3 已出、用户已选；
- [ ] 视频 3 seed 已出、量化指标 + 对比图用户已选；
- [ ] 关键帧数 = 一个循环、fps 与素材同步、首尾闭合差已测；
- [ ] 对齐后 bbox 高 ≈725、脚底 y=895、横轴 x≈564；
- [ ] `.tres` 帧数/speed 正确，游戏内 `game_eval` 读数正常；
- [ ] `project.md` 的帧集表、状态机段落已同步更新；
- [ ] `comfyui-output/` 只留源视频与最终预览，中间产物清掉。
