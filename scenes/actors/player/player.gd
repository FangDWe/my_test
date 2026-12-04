extends CharacterBody2D
## DeepSeek 玩家角色控制器。
##
## 状态机：IDLE ⇄ WALK，起跳瞬间为 TAKEOFF（一次性），滞空期间为 JUMP，
## 快落地时切 PRE_LAND（循环呼吸），触地瞬间为 LANDING（一次性）。
## 上升和下落共用 jump 帧集——只有一个空中动作，不再区分子状态。
## 新增动作按同构方式扩展 enum State 与 _enter_state()，不要为一个动作写一套 if。
## 约定：节点原点在脚底；朝右为默认朝向，向左时翻转 sprite。

const GRAVITY := 1400.0

## 水平最大速度（像素/秒）与地面加减速（像素/秒²）。
const MAX_SPEED := 280.0
const ACCELERATION := 1800.0
const FRICTION := 2400.0

## 空中操控更弱，避免"空中平移像贴地"。
const AIR_ACCELERATION := 1100.0

## 跳跃手感：起跳速度、土狼时间、跳跃缓冲。
const JUMP_VELOCITY := -850.0
const COYOTE_TIME := 0.10
const JUMP_BUFFER := 0.12

## 角色中心离屏幕左右边缘的最小距离，防止走出画面。
const SCREEN_MARGIN := 80.0

const IDLE_FRAMES_PATH := "res://scenes/actors/player/deepseek_idle_frames.tres"
const WALK_FRAMES_PATH := "res://scenes/actors/player/deepseek_walk_frames.tres"
const JUMP_FRAMES_PATH := "res://scenes/actors/player/deepseek_jump_frames.tres"
const TAKEOFF_FRAMES_PATH := "res://scenes/actors/player/deepseek_takeoff_frames.tres"
const LANDING_FRAMES_PATH := "res://scenes/actors/player/deepseek_landing_frames.tres"
const PRELAND_FRAMES_PATH := "res://scenes/actors/player/deepseek_preland_frames.tres"
const IDLE_ANIM := &"idle"
const WALK_ANIM := &"walk"
const JUMP_ANIM := &"jump"
const TAKEOFF_ANIM := &"takeoff"
const LANDING_ANIM := &"landing"
const PRELAND_ANIM := &"preland"

## 走路动画的基准速度：速度等于它时按 1.0 播放，走快走慢自动变速。
const WALK_REFERENCE_SPEED := 210.0

## 起跳动作时长（= 帧数 / 帧率，8 帧 @24fps），到点后交给 JUMP。
const TAKEOFF_TIME := 8.0 / 24.0

## 落地缓冲时长（= 帧数 / 帧率，16 帧 @24fps），播完才回到 IDLE/WALK。
const LANDING_TIME := 16.0 / 24.0

## 离地多近就切 PRE_LAND（空中呼吸循环，像素）。落地速度约 700px/s，130px 约等于 0.19s 的余量。
const PRE_LAND_DISTANCE := 320.0

## 按"还要多久落地"提前切换：距离 ≤ 下落速度 × 这个秒数时进 PRE_LAND。
## 光靠固定距离，快落地时只剩 0.05s，呼吸循环等于没播；按时间算能保证缓冲段有 0.45s。
const PRE_LAND_LEAD_TIME := 0.25

## 没有专门的空中帧时，定在走路帧的一个迈步姿态上（脚离地，看着像起跳）。
const AIR_FRAME_INDEX := 1

enum State { IDLE, WALK, TAKEOFF, JUMP, PRE_LAND, LANDING }

@onready var sprite: AnimatedSprite2D = $AnimatedSprite2D

var _state: int = State.IDLE
var _idle_frames: SpriteFrames
var _walk_frames: SpriteFrames
var _jump_frames: SpriteFrames
var _takeoff_frames: SpriteFrames
var _landing_frames: SpriteFrames
var _preland_frames: SpriteFrames
var _facing: int = 1
var _view_size := Vector2(1920.0, 1080.0)
var _coyote := 0.0
var _jump_buffer := 0.0
## 起跳动作剩余时间：离地后先播 TAKEOFF，播完才切 JUMP。
var _takeoff_left := 0.0
## 落地缓冲剩余时间：触地后先播 LANDING，播完才回 IDLE/WALK。
var _landing_left := 0.0
## 已经在空中摆出落地姿势（PRE_LAND）：这期间 LANDING 倒计时不走。
var _landing_armed := false
## 上一帧是否在空中：用来识别"刚触地"这一瞬间。
var _was_airborne := false


func _ready() -> void:
	_idle_frames = _load_frames(IDLE_FRAMES_PATH)
	_walk_frames = _load_frames(WALK_FRAMES_PATH)
	_jump_frames = _load_frames(JUMP_FRAMES_PATH)
	_takeoff_frames = _load_frames(TAKEOFF_FRAMES_PATH)
	_landing_frames = _load_frames(LANDING_FRAMES_PATH)
	_preland_frames = _load_frames(PRELAND_FRAMES_PATH)
	if _idle_frames == null and _walk_frames == null:
		push_error("角色帧集全部缺失，检查 %s / %s" % [IDLE_FRAMES_PATH, WALK_FRAMES_PATH])
	if _walk_frames == null:
		push_warning("缺少走路帧集 %s，走路状态暂时复用待机帧" % WALK_FRAMES_PATH)
		_walk_frames = _idle_frames
	if _idle_frames == null:
		_idle_frames = _walk_frames
	if _jump_frames == null:
		push_warning("缺少上升帧集 %s，上升状态降级为走路姿态定格" % JUMP_FRAMES_PATH)
	if _takeoff_frames == null:
		push_warning("缺少起跳帧集 %s，起跳状态降级为走路姿态定格" % TAKEOFF_FRAMES_PATH)
	if _landing_frames == null:
		push_warning("缺少落地帧集 %s，落地缓冲会跳过" % LANDING_FRAMES_PATH)
	if _preland_frames == null:
		push_warning("缺少落地前缓冲帧集 %s，PRE_LAND 降级为 JUMP" % PRELAND_FRAMES_PATH)
	_view_size = get_viewport_rect().size
	_enter_state(State.IDLE)
	_apply_facing()


## 帧集文件还不存在时安静地返回 null（由调用方降级），避免启动时刷一堆资源报错。
func _load_frames(path: String) -> SpriteFrames:
	if not ResourceLoader.exists(path):
		return null
	return load(path) as SpriteFrames



func _physics_process(delta: float) -> void:
	var direction := Input.get_axis(&"move_left", &"move_right")
	_apply_horizontal(direction, delta)
	_apply_jump(delta)

	if not is_on_floor():
		velocity.y += GRAVITY * delta
	move_and_slide()

	_takeoff_left = maxf(_takeoff_left - delta, 0.0)
	# 预置阶段（空中已摆出落地姿势）倒计时不走，否则会在落地前把动作播完。
	if _landing_armed:
		_landing_left = LANDING_TIME
	else:
		_landing_left = maxf(_landing_left - delta, 0.0)

	# 刚触地的那一帧：重置倒计时并解除预置，_update_state 会切进 LANDING 从头播。
	var grounded := is_on_floor()
	if grounded and _was_airborne and _landing_frames != null:
		_landing_left = LANDING_TIME
		_landing_armed = false
	_was_airborne = not grounded

	_clamp_to_view()
	_update_facing(direction)
	_update_state()
	_update_animation_speed()


# --- 移动 ---------------------------------------------------------------

func _apply_horizontal(direction: float, delta: float) -> void:
	var accel := ACCELERATION if is_on_floor() else AIR_ACCELERATION
	if absf(direction) > 0.01:
		velocity.x = move_toward(velocity.x, direction * MAX_SPEED, accel * delta)
	else:
		velocity.x = move_toward(velocity.x, 0.0, FRICTION * delta)


func _apply_jump(delta: float) -> void:
	# 土狼时间：刚离开地面的一小段时间内仍然算"可以起跳"。
	_coyote = COYOTE_TIME if is_on_floor() else maxf(_coyote - delta, 0.0)
	# 跳跃缓冲：落地前一瞬按下的跳跃也会生效。
	if Input.is_action_just_pressed(&"move_jump"):
		_jump_buffer = JUMP_BUFFER
	else:
		_jump_buffer = maxf(_jump_buffer - delta, 0.0)

	if _jump_buffer > 0.0 and _coyote > 0.0:
		velocity.y = JUMP_VELOCITY
		_jump_buffer = 0.0
		_coyote = 0.0
		_takeoff_left = TAKEOFF_TIME
		_landing_armed = false


## 脚底到下方地面的距离（像素）。没有地面时返回一个很大的值。
## 射线长度按"还要多久落地"给足余量：固定 210px 时只在最后约 0.1s 命中，
## PRE_LAND 只剩一两帧，呼吸循环看起来就是定格的。
func _ground_distance() -> float:
	var space := get_world_2d().direct_space_state
	var from := global_position + Vector2(0.0, -4.0)
	var reach := maxf(250.0, maxf(velocity.y, 0.0) * PRE_LAND_LEAD_TIME + 80.0)
	var to := from + Vector2(0.0, reach)
	var query := PhysicsRayQueryParameters2D.create(from, to)
	query.exclude = [get_rid()]
	var hit := space.intersect_ray(query)
	if hit.is_empty():
		return 1.0e9
	return float(hit.position.y) - global_position.y


func _clamp_to_view() -> void:
	var min_x := SCREEN_MARGIN
	var max_x := _view_size.x - SCREEN_MARGIN
	var clamped := clampf(position.x, min_x, max_x)
	if not is_equal_approx(clamped, position.x):
		position.x = clamped
		velocity.x = 0.0


func _update_facing(direction: float) -> void:
	if direction > 0.01:
		_facing = 1
	elif direction < -0.01:
		_facing = -1
	_apply_facing()


func _apply_facing() -> void:
	if sprite:
		sprite.flip_h = _facing < 0


# --- 状态机 -------------------------------------------------------------

func _update_state() -> void:
	if not is_on_floor():
		# 起跳瞬间先播一次性 TAKEOFF，播完再切上升/下落。
		if _takeoff_left > 0.0 and _takeoff_frames != null:
			_next_state(State.TAKEOFF)
			return
		# 下落且离地面足够近：切到 PRE_LAND 的空中呼吸循环，触地后再播 LANDING。
		if velocity.y >= 0.0 and _preland_frames != null \
				and _ground_distance() <= maxf(PRE_LAND_DISTANCE, velocity.y * PRE_LAND_LEAD_TIME):
			_landing_armed = true
			_next_state(State.PRE_LAND)
			return
		_landing_armed = false
		# 上升与下落共用 JUMP：只有一套空中动作。
		_next_state(State.JUMP)
		return
	# 触地缓冲优先于走/站。
	if _landing_left > 0.0 and _landing_frames != null:
		_next_state(State.LANDING)
		return
	var moving := absf(velocity.x) > 4.0
	_next_state(State.WALK if moving else State.IDLE)


func _next_state(next: int) -> void:
	if next == _state:
		return
	_enter_state(next)


func _enter_state(next: int) -> void:
	_state = next
	match _state:
		State.IDLE:
			sprite.sprite_frames = _idle_frames
			sprite.play(IDLE_ANIM)
		State.WALK:
			_play_walk()
		State.TAKEOFF:
			_play_takeoff()
		State.JUMP:
			_play_air(_jump_frames, JUMP_ANIM)
		State.PRE_LAND:
			_play_preland()
		State.LANDING:
			_play_landing()


func _play_walk() -> void:
	if _walk_frames != null and _walk_frames.has_animation(WALK_ANIM):
		sprite.sprite_frames = _walk_frames
		sprite.play(WALK_ANIM)
	else:
		sprite.sprite_frames = _idle_frames
		sprite.play(IDLE_ANIM)


## 起跳：一次性动作，播完即停（循环由 TAKEOFF_TIME 控制，不靠动画结束信号）。
func _play_takeoff() -> void:
	sprite.speed_scale = 1.0
	if _takeoff_frames != null and _takeoff_frames.has_animation(TAKEOFF_ANIM):
		sprite.sprite_frames = _takeoff_frames
		sprite.play(TAKEOFF_ANIM)
		return
	_play_air(_jump_frames, JUMP_ANIM)


## 落地前缓冲：空中呼吸循环，姿态不变、只有轻微起伏，避免"定格一帧"的僵硬感。
func _play_preland() -> void:
	sprite.speed_scale = 1.0
	if _preland_frames != null and _preland_frames.has_animation(PRELAND_ANIM):
		sprite.sprite_frames = _preland_frames
		sprite.play(PRELAND_ANIM)
		return
	_play_air(_jump_frames, JUMP_ANIM)


## 落地：一次性动作，播完由 _landing_left 倒计时交给 IDLE/WALK。
func _play_landing() -> void:
	sprite.speed_scale = 1.0
	if _landing_frames != null and _landing_frames.has_animation(LANDING_ANIM):
		sprite.sprite_frames = _landing_frames
		sprite.play(LANDING_ANIM)
		return
	_play_walk()


## 空中动画：有专属帧集就正常播放（上升/下落各自循环），
## 没有则退回"走路帧定格在一个迈步姿态"，避免在空中原地踏步。
func _play_air(frames: SpriteFrames, anim: StringName) -> void:
	sprite.speed_scale = 1.0
	if frames != null and frames.has_animation(anim):
		sprite.sprite_frames = frames
		sprite.play(anim)
		return
	# 缺专属帧集时先用跳跃帧兜底（同样是腾空姿态，衔接不会突跳），再不行才退回走路定格。
	if _jump_frames != null and _jump_frames.has_animation(JUMP_ANIM):
		sprite.sprite_frames = _jump_frames
		sprite.play(JUMP_ANIM)
		return
	_play_walk()
	var count := sprite.sprite_frames.get_frame_count(sprite.animation)
	sprite.frame = mini(AIR_FRAME_INDEX, count - 1)
	sprite.pause()


func _update_animation_speed() -> void:
	if _state != State.WALK:
		sprite.speed_scale = 1.0
		return
	sprite.speed_scale = clampf(absf(velocity.x) / WALK_REFERENCE_SPEED, 0.5, 1.6)
