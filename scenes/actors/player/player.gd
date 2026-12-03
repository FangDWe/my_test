extends CharacterBody2D
## DeepSeek 玩家角色控制器。
##
## 状态机：IDLE ⇄ WALK，空中为 JUMP（上升）/ FALL（下落）。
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
const JUMP_VELOCITY := -560.0
const COYOTE_TIME := 0.10
const JUMP_BUFFER := 0.12

## 角色中心离屏幕左右边缘的最小距离，防止走出画面。
const SCREEN_MARGIN := 80.0

const IDLE_FRAMES_PATH := "res://scenes/actors/player/deepseek_idle_frames.tres"
const WALK_FRAMES_PATH := "res://scenes/actors/player/deepseek_walk_frames.tres"
const IDLE_ANIM := &"idle"
const WALK_ANIM := &"walk"

## 走路动画的基准速度：速度等于它时按 1.0 播放，走快走慢自动变速。
const WALK_REFERENCE_SPEED := 210.0

## 空中没有专门的跳跃帧，定在走路帧的一个迈步姿态上（脚离地，看着像起跳）。
const AIR_FRAME_INDEX := 1

enum State { IDLE, WALK, JUMP, FALL }

@onready var sprite: AnimatedSprite2D = $AnimatedSprite2D

var _state: int = State.IDLE
var _idle_frames: SpriteFrames
var _walk_frames: SpriteFrames
var _facing: int = 1
var _view_size := Vector2(1920.0, 1080.0)
var _coyote := 0.0
var _jump_buffer := 0.0


func _ready() -> void:
	_idle_frames = load(IDLE_FRAMES_PATH) as SpriteFrames
	_walk_frames = load(WALK_FRAMES_PATH) as SpriteFrames
	if _idle_frames == null and _walk_frames == null:
		push_error("角色帧集全部缺失，检查 %s / %s" % [IDLE_FRAMES_PATH, WALK_FRAMES_PATH])
	if _walk_frames == null:
		push_warning("缺少走路帧集 %s，走路状态暂时复用待机帧" % WALK_FRAMES_PATH)
		_walk_frames = _idle_frames
	if _idle_frames == null:
		_idle_frames = _walk_frames
	_view_size = get_viewport_rect().size
	_enter_state(State.IDLE)
	_apply_facing()


func _physics_process(delta: float) -> void:
	var direction := Input.get_axis(&"move_left", &"move_right")
	_apply_horizontal(direction, delta)
	_apply_jump(delta)

	if not is_on_floor():
		velocity.y += GRAVITY * delta
	move_and_slide()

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
		# 上升 JUMP、下落 FALL：两者共用一套空中帧，分开是为了后面接落地/受击动作。
		_next_state(State.JUMP if velocity.y < 0.0 else State.FALL)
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
		State.JUMP, State.FALL:
			_play_walk()
			# 空中定格在一个迈步姿态，避免"在空中原地踏步"。
			var frames := sprite.sprite_frames
			sprite.frame = mini(AIR_FRAME_INDEX, frames.get_frame_count(sprite.animation) - 1)
			sprite.pause()


func _play_walk() -> void:
	if _walk_frames != null and _walk_frames.has_animation(WALK_ANIM):
		sprite.sprite_frames = _walk_frames
		sprite.play(WALK_ANIM)
	else:
		sprite.sprite_frames = _idle_frames
		sprite.play(IDLE_ANIM)


func _update_animation_speed() -> void:
	if _state != State.WALK:
		sprite.speed_scale = 1.0
		return
	sprite.speed_scale = clampf(absf(velocity.x) / WALK_REFERENCE_SPEED, 0.5, 1.6)
