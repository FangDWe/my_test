extends CharacterBody2D
## DeepSeek 玩家角色：只负责重力与待机动画播放。

const GRAVITY := 1200.0

@onready var sprite: AnimatedSprite2D = $AnimatedSprite2D


func _ready() -> void:
	sprite.play(&"idle")


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y += GRAVITY * delta
	move_and_slide()
