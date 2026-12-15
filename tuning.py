"""Strojenie gry w jednym miejscu: fizyka, walka, animacja, ekonomia, kolory.

Moduł zawiera wyłącznie stałe. Zmiana wartości nie wymaga dotykania logiki.
"""

import pygame

from difficulty import DIFFICULTIES


PLAYER_SIZE = (44, 72)
SHERIFF_STAR_MS = 8000
GRAVITY = 900.0
EXTRA_FALL_GRAVITY = 700.0
MOVE_SPEED = 270.0
ACCEL = 2000.0
DRAG = 1800.0
AIR_ACCEL = 1600.0
AIR_DRAG = 900.0
JUMP_VEL = -720.0
SPRING_VEL = -980.0
MAX_VEL_Y = 1100.0
COYOTE_MS = 100
BUFFER_MS = 130
STOMP_BOUNCE = -430.0
# --- „game feel” sterowania ---
# Zawis w szczycie skoku: dopóki skok jest trzymany, a prędkość pionowa mała,
# grawitacja słabnie. Daje to chwilę na wycelowanie lądowania.
APEX_HANG_SPEED = 90.0
APEX_GRAVITY_FACTOR = 0.55
JUMP_CUT_FACTOR = 0.5
# Nie ucinaj lotu tuż przy szczycie (prędkość wznoszenia w px/s).
JUMP_CUT_MIN_RISE = 150.0
JUMP_KEYS = (pygame.K_UP, pygame.K_w, pygame.K_SPACE)
# Zawracanie jest szybsze niż rozpędzanie — postać nie „ślizga się” po zwrocie.
TURN_ACCEL_BOOST = 1.6
AIR_TURN_ACCEL_BOOST = 1.25
# Wybaczanie narożników: muśnięcie rogu sufitu głową przesuwa gracza w bok,
# a złapanie krawędzi półki stopami wciąga go na górę.
CORNER_NUDGE_PX = 12
LEDGE_SNAP_PX = 10
# Trzymany skok w chwili nadepnięcia wroga daje wyższe odbicie.
STOMP_BOUNCE_HELD = -620.0
COIN_STREAK_MS = 900
# Śmierć: krótkie zamrożenie, wyskok i upadek postaci poza kadr.
DEATH_ANIM_MS = 820          # Najpóźniej wtedy pokazuje się ekran porażki.
DEATH_RETRY_AFTER_MS = 200   # Nowe wciśnięcie nie może zlać się z trafieniem.
DEATH_FREEZE_MS = 100
DEATH_POP_VEL = -560.0
DEATH_GRAVITY = 2200.0      # Krótszy łuk animacji, nie grawitacja skoku.
DEATH_SPIN_DEG = 300.0
RESPAWN_FADE_MS = 340
# Pokonani wrogowie: odrzut z obrotem albo spłaszczenie po nadepnięciu.
DEFEAT_GRAVITY = 1500.0
DEFEAT_KNOCK_LIFE = 1.0
DEFEAT_SQUASH_LIFE = 0.55
DAMAGE_FLASH_MS = 220
SHIELD_FLASH_MS = 260
HURT_REACTION_MS = 260
WALK_FRAME_COUNT = 8
WALK_CYCLE_SPEED = 14.0
# Animacja postaci gracza (wartości w pikselach źródłowej bitmapy 256 px).
SHOOT_POSE_MS = 220
LAND_SQUASH_MS = 260
TURN_SQUASH_MS = 120
IDLE_BREATH_MS = 1900
RUN_LEAN_PX = 9.0
AIR_LEAN_PX = 6.0
POSE_CACHE_LIMIT = 700
DRAW_CULL_MARGIN = 256
BANDIT_STRIDE_PX = 22.0     # droga (px ekranu) na jeden krok bandyty
BANDIT_LEAN_PX = 7.0
BANDIT_AIM_LEAN = -5.0  # odchylenie bandyty przy celowaniu (px źródła)
BANDIT_RIG_STRIDE_PX = 18.0  # krok bandyty ze szkieletem nóg (stopa nie ślizga się)
BANDIT_WALK_LEAN = -1.5      # wyprostowany, pewny chód (lekko wypięta pierś)
OUTLAW_RIG_STRIDE_PX = 21.0  # ciężki, długi krok kapitana bandytów
# Krok rośnie z prędkością (px/s): od długości bazowej przy wolnym chodzie do
# najdłuższej przy szybkim — wtedy chód przechodzi w bieg. Bez tego szybcy
# bandyci z dalszych poziomów (do ~170 px/s) robili nawet 8 kroków na sekundę.
BANDIT_RIG_STRIDE_MAX = 36.0
BANDIT_GAIT_SPEEDS = (55.0, 150.0)
OUTLAW_RIG_STRIDE_MAX = 30.0
OUTLAW_GAIT_SPEEDS = (60.0, 105.0)
OUTLAW_WALK_LEAN = 2.5       # kapitan idzie lekko pochylony, groźnie, ale nie skulony
ENEMY_RECOIL_MS = 260
VULTURE_FLAP_HZ = 2.4
SCORPION_LEG_FRAMES = 6
SCORPION_STRIDE_PX = 16.0   # droga na pełny cykl nóżek skorpiona
GRIZZLY_STRIDE_PX = 34.0    # droga na jeden ciężki krok grizzly
GRIZZLY_ROAR_MS = 750
# Długość kroku Indianina (px ekranu) w zależności od prędkości (px/s):
# spokojny patrol → trucht szybkiego patrolu → długie susy w szarży.
INDIAN_GAIT = ((50.0, 15.0), (160.0, 27.0))
INDIAN_CHARGE_GAIT = ((100.0, 32.0), (330.0, 48.0))   # szarża: zawsze długie susy
INDIAN_WALK_LEAN_PX = 1.0
INDIAN_RUN_LEAN_PX = 4.0    # sprite szarży jest już pochylony
# Martwe strefy pada (0–1): pion jest mniej czuły, żeby nie łapać drabin bokiem.
PAD_RUN_DEADZONE = 0.32
PAD_RUN_FULL_TILT = 0.92
PAD_CLIMB_DEADZONE = 0.38
CLIMB_FRAME_SECONDS = 0.16
CLIMB_SPEED = 180.0
CLIMB_SIDE_SPEED = 110.0
LADDER_JUMP_FACTOR = 0.75
DROP_THROUGH_MS = 240
# Minimalne opuszczenie stóp poza powierzchnię półki przy zejściu.
DROP_THROUGH_NUDGE_PX = 4
LEDGE_STAND_TOLERANCE_PX = 5
LADDER_REGRAB_MS = 180

BULLET_SPEED = 760.0
BULLET_LIFE_MS = 1200
FIRE_COOLDOWN_MS = 280
START_AMMO = DIFFICULTIES["normal"].start_ammo
MAX_AMMO = 12
MAX_HEARTS = 4
DYNAMITE_FUSE_MS = 1500
DYNAMITE_RADIUS = 190
DYNAMITE_COOLDOWN_MS = 600
DUMDUM_PRICE_COINS = 3
DUMDUM_PACK_SIZE = 5
DESTRUCTIBLE_WALL_SCORE = 40
UPGRADE_OFFERS = (
    "magazine",
    "rapid_fire",
    "power",
    "high_jump",
    "shield",
)
UPGRADE_DEFS = {
    "dumdum": {
        "label": "DUM-DUM",
        "price": DUMDUM_PRICE_COINS,
        "description": f"+{DUMDUM_PACK_SIZE} pocisków przeciw bossowi",
    },
    "magazine": {
        "label": "DUŻY MAGAZYNEK",
        "price": 5,
        "description": "+3 miejsca na amunicję",
    },
    "rapid_fire": {
        "label": "SZYBKI SPUST",
        "price": 6,
        "description": "krótsza przerwa między strzałami",
    },
    "power": {
        "label": "MOCNIEJSZY PROCH",
        "price": 7,
        "description": "+1 obrażenie zwykłym pociskiem",
    },
    "high_jump": {
        "label": "SPRĘŻYSTE BUTY",
        "price": 5,
        "description": "wyższy skok",
    },
    "shield": {
        "label": "TARCZA SZERYFA",
        "price": 8,
        "description": "blokuje jedno trafienie",
    },
}
COMBO_WINDOW_MS = 2600
COMBO_MAX = 5
HITSTOP_MS = 42
# Dłuższe zatrzymania w kluczowych chwilach: utrata serca i pokonanie bossa.
HURT_HITSTOP_MS = 70
BOSS_KILL_HITSTOP_MS = 180
# Zwolnione tempo po pokonaniu bossa: świat rusza z ułamkiem prędkości
# i w ostatnich BOSS_SLOWMO_EASE_MS płynnie wraca do normalnego biegu.
BOSS_SLOWMO_MS = 650
BOSS_SLOWMO_SCALE = 0.3
BOSS_SLOWMO_EASE_MS = 260
COMBAT_FLASH_MS = 110
SCENE_FADE_MS = 420
TUTORIAL_MIN_STEP_MS = 550
TUTORIAL_DONE_MS = 1500

# Wspólna skala ludzkich postaci. Daje kowbojom i bandycie wzrost zbliżony
# do Indianina (rysowanego w skali 0.42), bez zmiany hitboxów i fizyki.
HUMAN_SPRITE_SCALE = 0.40

# Profile wpływa wyłącznie na wygląd — hitbox i fizyka gracza pozostają
# wspólne. Sprite'y mają własne detale (chusta/kapelusz/ubranie), a delikatnie
# różne skale sprawiają, że wybór postaci jest widoczny również w grze.
CHARACTER_PROFILES = {
    "A": {
        "prefix": "cowboy",
        "scale": 1.00,
        "stride": 4.0,
    },
    "B": {
        "prefix": "cowgirl",
        "scale": 0.95,
        "stride": 3.6,
    },
}

COIN_VALUE = 10
BANK_VAULT_SCORE = 200
BANK_VAULT_COINS = 8
STORY_REWARD_SCORE = 150
STORY_REWARD_COINS = 5
GEM_MIN = 50
GEM_COINS = 20  # zdobyty diament dodaje 20 monet do sakiewki

# Towary dostępne w każdym sklepie (klawisze 1-4). Piąta pozycja to
# specjalne wyposażenie danego sklepu (ulepszenie z UPGRADE_DEFS).
SHOP_AMMO_PACK = 6
SHOP_DYNAMITE_PACK = 2
SHOP_STOCK = (
    {"key": "ammo", "label": "AMUNICJA", "price": 2, "description": f"+{SHOP_AMMO_PACK} naboi"},
    {"key": "dumdum", "label": "DUM-DUM", "price": DUMDUM_PRICE_COINS,
     "description": f"+{DUMDUM_PACK_SIZE} pocisków przeciw bossowi"},
    {"key": "dynamite", "label": "DYNAMIT", "price": 3, "description": f"+{SHOP_DYNAMITE_PACK} laski dynamitu"},
    {"key": "heart", "label": "APTECZKA", "price": 6, "description": "+1 życie"},
)
HEART_FULL_SCORE = 50
ARTIFACT_SCORE = 100
LEVEL_BONUS_BASE = 100
LEVEL_BONUS_PER_HEART = 50
MEDAL_ORDER = {"bronze": 1, "silver": 2, "gold": 3}
MEDAL_LABELS = {"bronze": "BRĄZ", "silver": "SREBRO", "gold": "ZŁOTO"}

WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
CREAM = (255, 230, 179)
DUST = (250, 241, 222)   # kłęby kurzu spod butów — jaśniejsze od piasku, żeby było je widać
BROWN = (92, 46, 13)
GOLD = (255, 215, 0)
RED = (230, 80, 70)
GREEN = (100, 220, 120)
