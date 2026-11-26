"""Szkielet nóg bandytów: prawdziwy cykl chodu zamiast ścinania bitmapy.

Sprite'y bandyty i kapitana narysowano w rozkroku, więc przesuwanie ich nóg
dawało wrażenie „sunięcia” w jednej pozie. Tutaj tułów zostaje z oryginalnej
grafiki, a nogi — udo, łydka i but — rysujemy w tym samym stylu (gruby
ciemny kontur, spodnie, brązowy but) i zginamy w stawach. Stopa podporowa
stoi w miejscu (odwrotna kinematyka), a tułów porusza się jak przy pewnym
chodzie: najwyżej nad stopą, najniżej w podwójnym podporze.

Wymiary każdej postaci opisuje `Rig` (współrzędne źródła 256×256, postać
patrzy w prawo). BANDIT to zwykły bandyta, CAPTAIN — kapitan bandytów (boss).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import pygame

OUTLINE = (24, 18, 14)
GUN_STEEL = (58, 60, 66)
GUN_STEEL_LIGHT = (132, 136, 146)
GUN_WOOD = (122, 72, 36)
GOLD = (214, 160, 58)


@dataclass(frozen=True)
class Rig:
    ground: float                   # spód butów (kotwica sprite'a)
    top: float                      # czubek kapelusza
    hip_y: float                    # biodra w oryginalnym rysunku
    hip_x: tuple                    # (bliższa, dalsza) — prawie jedno za drugim
    thigh: float
    shin: float
    leg_r: float                    # promień nogawki
    out_w: float                    # grubość konturu
    boot_scale: float
    trousers: tuple
    trousers_shade: tuple
    boot: tuple
    boot_shade: tuple
    sole: tuple
    walk_hip: float                 # biodro nad kostką w połowie kroku
    walk_bob: float                 # opadnięcie tułowia w podwójnym podporze
    idle_hip: float
    brace_hip: float
    brace_feet: tuple
    swing_lift: float               # wysokość łuku przenoszonej stopy
    duty: float = 0.58              # część cyklu na ziemi (> 0.5: chód)
    # Szybszy ruch: dłuższy krok, a podpór nie może przekroczyć zasięgu nóg —
    # wtedy chód przechodzi w bieg z fazą lotu (mniej kroków na sekundę).
    max_stance: float = 52.5        # najdłuższa droga stopy w podporze
    run_hip: float = 36.5           # biodro nad kostką przy postawieniu stopy w biegu
    run_bob: float = 3.0
    run_lift: float = 24.0
    min_duty: float = 0.3           # najkrótszy podpór (sus w szarży: mniej)
    boot_style: str = "boot"        # "boot" (cholewka) albo "moccasin"
    moccasin_fringe: tuple = (232, 186, 120)
    buckle: bool = False            # złota sprzączka na cholewce
    # Ręce: (obszar, staw, znak wymachu, maska: "skin" albo None = cały obszar)
    arms: tuple = ()
    arm_swing: float = 0.0
    aim_raise: float = 0.0
    # Rewolwer: (punkt chwytu, skala, "always" | "aim")
    gun: tuple | None = None
    # Poły płaszcza: (góra, dół) obszaru, który faluje i zostaje w tyle
    coat: tuple | None = None
    # Obszary usuwane z grafiki (oryginalne nogi)
    cuts: tuple = field(default_factory=tuple)
    # Usuwanie nóg maską koloru: (obszar, [obszary chronione], kolor podszewki,
    # obszar podszewki) — tylko spodnie, buty i ich kontur; płaszcz zostaje.
    leg_mask: tuple | None = None
    center_x: float = 128.0

    @property
    def ankle_lift(self) -> float:
        return 17.0 * self.boot_scale

    @property
    def toe(self) -> tuple:
        return (27.0 * self.boot_scale, 17.0 * self.boot_scale)

    @property
    def heel(self) -> tuple:
        return (-14.0 * self.boot_scale, 17.0 * self.boot_scale)


BANDIT = Rig(
    ground=243.0, top=18.0, hip_y=189.0, hip_x=(124.0, 116.0),
    thigh=25.0, shin=23.0, leg_r=11.0, out_w=4.0, boot_scale=1.0,
    trousers=(64, 59, 55), trousers_shade=(44, 40, 39),
    boot=(86, 56, 31), boot_shade=(66, 43, 25), sole=(34, 23, 14),
    walk_hip=46.5, walk_bob=4.0, idle_hip=46.5, brace_hip=43.0,
    brace_feet=(20.0, -18.0), swing_lift=16.0,
    arms=(
        (pygame.Rect(40, 126, 70, 62), (101.0, 141.0), -1.0, "skin"),
        (pygame.Rect(158, 140, 42, 48), (158.0, 163.0), 1.0, "skin"),
    ),
    arm_swing=16.0, aim_raise=6.0,
    gun=((180.0, 162.0), 1.3, "always"),
    cuts=(pygame.Rect(0, 193, 256, 63),),
)

# Kapitan: długi płaszcz zasłania uda, widać nogawkę między połami i buty.
# Ciężki, pewny krok — dłuższe nogi, większe buty ze sprzączką, mocniejsze
# opadanie tułowia. Rewolwer wyciąga z kabury dopiero do strzału.
CAPTAIN = Rig(
    ground=256.0, top=4.0, hip_y=186.0, hip_x=(138.0, 126.0),
    thigh=28.0, shin=26.0, leg_r=15.5, out_w=5.0, boot_scale=1.3,
    trousers=(50, 49, 56), trousers_shade=(36, 35, 41),
    boot=(92, 54, 30), boot_shade=(70, 41, 23), sole=(36, 22, 12),
    walk_hip=51.5, walk_bob=5.5, idle_hip=50.0, brace_hip=46.0,
    max_stance=58.0, run_hip=42.0, run_bob=3.5, run_lift=24.0,
    brace_feet=(24.0, -22.0), swing_lift=18.0, buckle=True,
    gun=((206.0, 147.0), 1.45, "aim"),
    coat=(150.0, 222.0),
    leg_mask=(
        (
            # przednia nogawka między połami i przedni but
            ((116, 177), (160, 175), (166, 196), (172, 206), (200, 210), (209, 230),
             (200, 248), (160, 256), (138, 256), (134, 228), (126, 212), (116, 202)),
            # tylna nogawka za kaburą i tylny but
            ((118, 196), (124, 214), (108, 218), (106, 244), (110, 256), (56, 256),
             (52, 236), (62, 220), (78, 217), (90, 210), (100, 206), (118, 204)),
        ),
        (46, 18, 26),                      # ciemna podszewka płaszcza
        ((98, 175), (166, 175), (172, 204), (156, 210), (128, 212), (104, 208)),  # między połami
    ),
)


# ---------------------------------------------------------------- rysowanie nóg

def _capsule(surf, color, a, b, r):
    ax, ay = a
    bx, by = b
    dx, dy = bx - ax, by - ay
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * r, dx / length * r
    pygame.draw.polygon(surf, color, [(ax + nx, ay + ny), (bx + nx, by + ny),
                                      (bx - nx, by - ny), (ax - nx, ay - ny)])
    pygame.draw.circle(surf, color, (round(ax), round(ay)), round(r))
    pygame.draw.circle(surf, color, (round(bx), round(by)), round(r))


def _boot_polys(ankle, angle, grow, k=1.0, style="boot"):
    """Wielokąty cholewki, stopy i podeszwy buta obrócone o `angle` (+ = palce w górę)."""
    ax, ay = ankle
    ca, sa = math.cos(angle), math.sin(angle)

    def tr(points):
        return [(ax + px * k * ca + py * k * sa, ay - px * k * sa + py * k * ca)
                for px, py in points]

    g = grow / k
    if style == "moccasin":
        # Niski, miękki mokasyn: krótka cholewka i zaokrąglony nosek.
        shaft = [(-12 - g, -4 - g), (11 + g, -4 - g), (12 + g, 6), (-12 - g, 6)]
        foot = [(-13 - g, 1 - g), (8, -1 - g), (18, 0 - g), (25 + g, 4),
                (27 + g, 9), (25 + g, 13 + g), (-11 - g, 13 + g), (-15 - g, 8)]
        sole = [(-12, 11), (25, 11), (24, 13), (-11, 13)]
        return tr(shaft), tr(foot), tr(sole)
    shaft = [(-13 - g, -12 - g), (12 + g, -12 - g), (13 + g, 6), (-13 - g, 6)]
    foot = [(-14 - g, 0 - g), (10, -3 - g), (19, -2 - g), (25 + g, 1 - g / 2),
            (29 + g, 6), (29 + g, 10), (27 + g, 13 + g), (-13 - g, 13 + g),
            (-15 - g, 10)]
    sole = [(-13, 9), (28, 9), (27, 13), (-13, 13)]
    return tr(shaft), tr(foot), tr(sole)


def draw_leg(surf, rig: Rig, hip, leg, far: bool):
    knee, ankle, foot_angle = leg
    k = rig.boot_scale
    trousers = rig.trousers_shade if far else rig.trousers
    boot = rig.boot_shade if far else rig.boot
    # 1) wspólny kontur nogawki i buta
    _capsule(surf, OUTLINE, hip, knee, rig.leg_r + rig.out_w)
    _capsule(surf, OUTLINE, knee, ankle, rig.leg_r + rig.out_w - 1)
    shaft, foot, _ = _boot_polys(ankle, foot_angle, rig.out_w, k, rig.boot_style)
    pygame.draw.polygon(surf, OUTLINE, shaft)
    pygame.draw.polygon(surf, OUTLINE, foot)
    # 2) wypełnienie
    _capsule(surf, trousers, hip, knee, rig.leg_r)
    _capsule(surf, trousers, knee, ankle, rig.leg_r - 1)
    shaft, foot, sole = _boot_polys(ankle, foot_angle, 0, k, rig.boot_style)
    pygame.draw.polygon(surf, boot, shaft)
    pygame.draw.polygon(surf, boot, foot)
    pygame.draw.polygon(surf, rig.sole, sole)
    if rig.boot_style == "moccasin":
        # Jasny szew na wierzchu mokasyna.
        pygame.draw.line(surf, rig.moccasin_fringe if not far else rig.boot,
                         shaft[3], foot[3], 2)
    else:
        # Wywinięcie cholewki.
        pygame.draw.line(surf, OUTLINE, shaft[0], shaft[1], 3)
    if rig.buckle:
        # Złota sprzączka na cholewce, jak w oryginalnym rysunku kapitana.
        cx = sum(p[0] for p in shaft) / 4
        cy = sum(p[1] for p in shaft) / 4
        size = round(7 * k)
        rect = pygame.Rect(0, 0, size, size)
        rect.center = (round(cx + 2 * k), round(cy + 1 * k))
        pygame.draw.rect(surf, OUTLINE, rect.inflate(4, 4))
        pygame.draw.rect(surf, (150, 110, 40) if far else GOLD, rect, 2)


# ------------------------------------------------------------- kinematyka chodu

def _smooth(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3.0 - 2.0 * t)


TOE_OFF = math.radians(-30)     # stopa przetoczona na palce przy odbiciu
HEEL_STRIKE = math.radians(12)  # palce w górę przy stawianiu pięty


def _knee_ik(rig: Rig, hip, ankle):
    """Kolano dwuczłonowej nogi (udo + łydka), zgięte do przodu (+x)."""
    hx, hy = hip
    ax, ay = ankle
    dx, dy = ax - hx, ay - hy
    dist = math.hypot(dx, dy)
    reach = rig.thigh + rig.shin - 0.01
    if dist > reach:
        k = reach / dist
        ax, ay = hx + dx * k, hy + dy * k
        dx, dy, dist = ax - hx, ay - hy, reach
    dist = max(dist, abs(rig.thigh - rig.shin) + 0.5)
    cos_a = (rig.thigh ** 2 + dist ** 2 - rig.shin ** 2) / (2 * rig.thigh * dist)
    a = math.acos(max(-1.0, min(1.0, cos_a)))
    base = math.atan2(dy, dx)
    # Z dwóch rozwiązań wybieramy to, w którym kolano wychodzi do przodu
    # względem linii biodro–kostka (normalna (dy, -dx) wskazuje „przód”).
    best = None
    for ang in (base - a, base + a):
        knee = (hx + math.cos(ang) * rig.thigh, hy + math.sin(ang) * rig.thigh)
        score = (knee[0] - hx) * dy - (knee[1] - hy) * dx
        if best is None or score > best[0]:
            best = (score, knee)
    return best[1], (ax, ay)


def _ankle_for_point(point_local, point_world, angle):
    """Kostka taka, by dany punkt buta (lokalnie) trafił w punkt świata."""
    px, py = point_local
    ca, sa = math.cos(angle), math.sin(angle)
    return (point_world[0] - (px * ca + py * sa), point_world[1] - (-px * sa + py * ca))


def _foot(rig: Rig, q: float, step_len: float, duty: float, lift: float):
    """(kostka_x względem bioder, kostka_y, kąt stopy) dla fazy nogi q∈[0,1).

    q < duty: podpór — stopa stoi w miejscu na ziemi, a ciało nad nią
    przesuwa się do przodu (względem bioder stopa jedzie do tyłu). Pięta
    ląduje z palcami lekko w górę, a pod koniec stopa przetacza się na palce.
    q ≥ duty: przeniesienie — stopa leci łukiem do przodu.
    """
    ground, toe, heel = rig.ground, rig.toe, rig.heel
    half = step_len / 2
    if q < duty:
        t = q / duty
        x = half - step_len * t
        heel_k = 1.0 - _smooth(t / 0.18)
        roll = _smooth((t - 0.68) / 0.32)
        if roll > 0:
            angle = TOE_OFF * roll
            ax, ay = _ankle_for_point(toe, (x + toe[0], ground), angle)
        else:
            angle = HEEL_STRIKE * heel_k
            ax, ay = _ankle_for_point(heel, (x + heel[0], ground), angle)
        return ax, ay, angle
    s = (q - duty) / (1.0 - duty)
    sx0, sy0 = _ankle_for_point(toe, (-half + toe[0], ground), TOE_OFF)
    ex, ey = _ankle_for_point(heel, (half + heel[0], ground), HEEL_STRIKE)
    e = _smooth(s)
    x = sx0 + (ex - sx0) * e
    y = sy0 + (ey - sy0) * s - lift * math.sin(math.pi * s)
    # Palce szybko wracają z odbicia do poziomu, a przed kontaktem unoszą się.
    angle = TOE_OFF * (1.0 - _smooth(s / 0.5)) + HEEL_STRIKE * _smooth((s - 0.55) / 0.45)
    return x, y, angle


def gait_params(rig: Rig, cycle_len: float):
    """(duty, udział biegu 0..1) dla danej drogi cyklu (dwa kroki, px źródła)."""
    duty = max(rig.min_duty, min(rig.duty, rig.max_stance / max(1.0, cycle_len)))
    run = min(1.0, max(0.0, (rig.duty - duty) / (rig.duty - 0.3)))
    return duty, run


def _hip_height(rig: Rig, t: float, duty: float, run: float) -> float:
    """Odległość biodra od kostki.

    Chód („odwrócone wahadło”): noga podporowa prawie prosta, tułów najwyżej
    nad stopą, najniżej w podwójnym podporze — pewny krok. Bieg: tułów
    ugina się w podporze i unosi w fazie lotu. Oba przebiegi mieszamy według
    prędkości, więc przejście jest płynne.
    """
    h = (2.0 * t) % 1.0                 # faza jednego kroku (0 = postawienie pięty)
    walk = rig.walk_hip - rig.walk_bob * (1.0 - math.cos(math.tau * (h - duty))) / 2.0
    if run <= 0.0:
        return walk
    stance = min(0.999, 2.0 * duty)
    if h < stance:
        running = rig.run_hip - rig.run_bob * math.sin(math.pi * h / stance)
    else:
        running = rig.run_hip + 0.6 * rig.run_bob * math.sin(math.pi * (h - stance) / (1.0 - stance))
    return walk + (running - walk) * run


def gait(rig: Rig, theta: float | None, mode: str, cycle_len: float):
    """Pozycje (biodro, kolano, kostka, kąt stopy) obu nóg i przesunięcie tułowia."""
    hip_cx = sum(rig.hip_x) / 2
    ankle_ground = rig.ground - rig.ankle_lift
    if mode == "walk" and theta is not None:
        duty, run = gait_params(rig, cycle_len)
        step_len = cycle_len * duty
        lift = rig.swing_lift + (rig.run_lift - rig.swing_lift) * run
        q0 = (theta / math.tau) % 1.0
        feet = [_foot(rig, q0, step_len, duty, lift), _foot(rig, (q0 + 0.5) % 1.0, step_len, duty, lift)]
        hip_y = ankle_ground - _hip_height(rig, q0, duty, run)
    elif mode == "brace":
        front, back = rig.brace_feet
        feet = [(front, ankle_ground, 0.0), (back, ankle_ground, 0.0)]
        hip_y = ankle_ground - rig.brace_hip
    else:
        feet = [(5.0, ankle_ground, 0.0), (-4.0, ankle_ground, 0.0)]
        hip_y = ankle_ground - rig.idle_hip
    legs = []
    for (fx, fy, angle), hx in zip(feet, rig.hip_x):
        hip = (hx, hip_y)
        knee, ankle = _knee_ik(rig, hip, (hip_cx + fx, fy))
        legs.append((hip, knee, ankle, angle))
    return legs, hip_y - rig.hip_y


# ------------------------------------------------------------------ ręce i broń

def arm_swing(rig: Rig, theta: float | None, mode: str, cycle_len: float = 0.0) -> float:
    """Kąt wymachu rąk (stopnie, + = przednia ręka w górę/do przodu)."""
    if mode == "walk" and theta is not None:
        # Ręce w przeciwfazie do nóg; lekkie opóźnienie wygląda luźniej.
        run = gait_params(rig, cycle_len)[1] if cycle_len else 0.0
        return rig.arm_swing * (1.0 + 0.4 * run) * math.cos(theta - 0.35)
    if mode == "brace":
        return rig.aim_raise
    return 0.0


def coat_swing(theta: float | None, mode: str) -> float:
    """Wychylenie dołu płaszcza (px źródła, + = do przodu)."""
    if mode == "walk" and theta is not None:
        # Poły zostają w tyle za idącym i kołyszą się z opóźnieniem.
        return -7.0 + 4.0 * math.sin(2.0 * theta - 1.2)
    if mode == "brace":
        return 2.0
    return 0.0


GUN_ORIGIN = (180.0, 162.0)     # punkt chwytu w układzie projektu rewolweru


def _gun_point(rig: Rig, x: float, y: float) -> tuple[float, float]:
    """Punkt projektu rewolweru przeniesiony do pięści danej postaci."""
    (gx, gy), scale, _ = rig.gun
    return gx + (x - GUN_ORIGIN[0]) * scale, gy + (y - GUN_ORIGIN[1]) * scale


def gun_visible(rig: Rig, mode: str) -> bool:
    return rig.gun is not None and (rig.gun[2] == "always" or mode == "brace")


def draw_revolver(surf: pygame.Surface, rig: Rig) -> pygame.Rect:
    """Rysunkowy rewolwer: kolba w pięści, bęben przed nią, lufa do przodu."""
    o = OUTLINE
    scale = rig.gun[1]

    def p(x, y):
        return _gun_point(rig, x, y)

    def poly(points):
        return [p(x, y) for x, y in points]

    parts = [
        # (kolor, wielokąt) — kolejność od tyłu
        (GUN_WOOD, poly([(176, 160), (190, 158), (192, 166), (186, 182), (176, 182), (174, 170)])),
        (GUN_STEEL, poly([(186, 151), (192, 149), (195, 154), (189, 157)])),     # kurek
        (GUN_STEEL, poly([(188, 154), (206, 154), (207, 169), (189, 169)])),     # szkielet i bęben
        (GUN_STEEL, poly([(204, 154), (227, 154), (227, 161), (204, 162)])),     # lufa
        (GUN_STEEL, poly([(219, 150), (223, 150), (223, 154), (219, 154)])),     # muszka
    ]
    gx, gy = p(190, 165)
    guard = pygame.Rect(round(gx), round(gy), round(11 * scale), round(10 * scale))
    for _, points in parts:
        pygame.draw.polygon(surf, o, points)
        pygame.draw.polygon(surf, o, points, 9)
    pygame.draw.ellipse(surf, o, guard.inflate(8, 8))
    for color, points in parts:
        pygame.draw.polygon(surf, color, points)
    pygame.draw.ellipse(surf, GUN_STEEL, guard, 3)
    # Bęben z rowkami i odblaski na stali.
    cx, cy = p(191, 156)
    pygame.draw.rect(surf, o, pygame.Rect(round(cx), round(cy), round(13 * scale),
                                          round(11 * scale)), 2, border_radius=4)
    for x in (195, 199):
        pygame.draw.line(surf, o, p(x, 158), p(x, 165), 2)
    pygame.draw.line(surf, GUN_STEEL_LIGHT, p(207, 155.5), p(225, 155.5), 2)
    pygame.draw.line(surf, GUN_STEEL_LIGHT, p(190, 155.5), p(204, 155.5), 2)
    mx, my = p(229.0, 157.5)
    pygame.draw.circle(surf, (20, 16, 14), (round(mx - 2), round(my)), 3)       # wylot
    left, top = p(168, 144)
    right, bottom = p(234, 190)
    return pygame.Rect(round(left), round(top), round(right - left) + 1, round(bottom - top) + 1)


def _front_arm(rig: Rig):
    return next(((rect, pivot) for rect, pivot, sign, _ in rig.arms if sign > 0), None)


def muzzle_point(rig: Rig, theta: float | None, mode: str, cycle_len: float):
    """Wylot lufy w układzie źródła dla danej pozy (do błysku i pocisku)."""
    _, body_dy = gait(rig, theta, mode, cycle_len)
    x, y = _gun_point(rig, 229.0, 157.5)
    arm = _front_arm(rig)
    if arm is not None:
        pivot = arm[1]
        a = math.radians(arm_swing(rig, theta, mode, cycle_len))
        dx, dy = x - pivot[0], y - pivot[1]
        x = pivot[0] + dx * math.cos(a) + dy * math.sin(a)
        y = pivot[1] - dx * math.sin(a) + dy * math.cos(a)
    return x, y + body_dy


def muzzle_offset(theta, mode, cycle_len, scale, lean=0.0, sx=1.0, sy=1.0, rig: Rig = BANDIT):
    """Wylot lufy względem środka stóp, w pikselach ekranu (postać w prawo).

    Uwzględnia pochylenie (ścięcie wokół stóp, jak w Assets._finish_pose)
    oraz squash/stretch, więc błysk i pocisk trafiają w koniec lufy.
    """
    x, y = muzzle_point(rig, theta, mode, cycle_len)
    span = max(1.0, rig.ground - rig.top)
    shear = lean * min(1.2, max(-0.2, (rig.ground - y) / span))
    return (x - rig.center_x + shear) * scale * sx, (y - rig.ground) * scale * sy


# ------------------------------------------------------------- warstwy postaci

def _arm_mask(src: pygame.Surface, rect: pygame.Rect, kind: str | None) -> pygame.Mask:
    """Piksele samej ręki w obszarze: skóra i jej kontur, bez kamizelki."""
    w, h = src.get_size()
    opaque = pygame.mask.from_surface(src, 8)
    area = pygame.mask.Mask((w, h))
    area.draw(pygame.mask.Mask(rect.size, fill=True), rect.topleft)
    if kind != "skin":
        return area.overlap_mask(opaque, (0, 0))
    skin = pygame.mask.Mask((w, h))
    for y in range(rect.top, rect.bottom):
        for x in range(rect.left, rect.right):
            r, g, b, a = src.get_at((x, y))
            if a > 40 and r > 140 and r > g + 30 and g > b + 20:
                skin.set_at((x, y))
    # Poszerzenie o grubość konturu (5 px) — kontur ręki, ale nie kamizelki.
    pen = pygame.mask.Mask((11, 11), fill=True)
    grown = skin.convolve(pen, None, (-5, -5))
    return area.overlap_mask(grown, (0, 0)).overlap_mask(opaque, (0, 0))


def torso_of(src: pygame.Surface, rig: Rig = BANDIT):
    """Warstwy postaci: (tułów, ręce, rewolwer albo None).

    ręce: [(obraz, lewy-górny róg, staw, znak)], rewolwer: (obraz, róg).
    """
    torso = src.copy()
    w, h = src.get_size()
    for rect in rig.cuts:
        torso.fill((0, 0, 0, 0), rect)
    lining = None
    if rig.leg_mask is not None:
        torso, lining = _cut_legs_by_color(src, rig.leg_mask)
    gun_layer = None
    if rig.gun is not None:
        layer = pygame.Surface((w + 80, h + 80), pygame.SRCALPHA)
        # Rysujemy z zapasem 40 px — lufa kapitana wystaje poza obrazek.
        bound = draw_revolver(layer, _shift_gun(rig, 40))
        gun_layer = (layer.subsurface(bound).copy(), (bound.x - 40, bound.y - 40))
    arms = []
    for rect, pivot, sign, kind in rig.arms:
        mask = _arm_mask(src, rect, kind)
        arm = pygame.Surface((w, h), pygame.SRCALPHA)
        # Ręka trafia na osobną warstwę, a z tułowia jest usuwana.
        cut = mask.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
        arm.blit(torso, (0, 0))
        arm.blit(cut, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        hole = mask.to_surface(setcolor=(0, 0, 0, 0), unsetcolor=(255, 255, 255, 255))
        torso.blit(hole, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        box = mask.get_bounding_rects()
        bound = box[0].unionall(box[1:]) if box else rect
        image = arm.subsurface(bound).copy()
        topleft = bound.topleft
        if sign > 0 and gun_layer is not None and rig.gun[2] == "always":
            # Rewolwer pod pięścią (palce zachodzą na kolbę) — obraca się z ręką.
            gun_img, gun_pos = gun_layer
            union = bound.union(pygame.Rect(gun_pos, gun_img.get_size()))
            merged = pygame.Surface(union.size, pygame.SRCALPHA)
            merged.blit(gun_img, (gun_pos[0] - union.x, gun_pos[1] - union.y))
            merged.blit(image, (bound.x - union.x, bound.y - union.y))
            image, topleft = merged, union.topleft
            gun_layer = None
        arms.append((image, topleft, pivot, sign))
    return torso, arms, gun_layer, lining


def _cut_legs_by_color(src: pygame.Surface, spec):
    """Usuń oryginalne nogi (obrysy wielokątów); zwróć (tułów, warstwa podszewki).

    Wewnątrz obrysu zostają piksele płaszcza: bordo oraz złote obszycie
    powyżej butów — dzięki temu rąbek poły nie jest ucięty.
    """
    polygons, lining_color, lining_rect = spec[:3]
    keep_coat = spec[3] if len(spec) > 3 else True
    w, h = src.get_size()
    shape = pygame.Surface((w, h), pygame.SRCALPHA)
    for poly in polygons:
        pygame.draw.polygon(shape, (255, 255, 255, 255), poly)
    area = pygame.mask.from_surface(shape, 1)
    cut = pygame.mask.Mask((w, h))
    for y in range(h):
        for x in range(w):
            if not area.get_at((x, y)):
                continue
            r, g, b, a = src.get_at((x, y))
            maroon = keep_coat and r > g + 35 and b + 12 >= g
            trim = keep_coat and r > 170 and g > 105 and b < 100 and y < 212
            if not (maroon or trim):
                cut.set_at((x, y))
    torso = src.copy()
    hole = cut.to_surface(setcolor=(0, 0, 0, 0), unsetcolor=(255, 255, 255, 255))
    torso.blit(hole, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    if lining_color is None:
        return torso, None
    lining = pygame.Surface((w, h), pygame.SRCALPHA)
    back = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.polygon(back, (255, 255, 255, 255), lining_rect)
    inside = area.overlap_mask(pygame.mask.from_surface(back, 1), (0, 0))
    lining.blit(inside.to_surface(setcolor=(*lining_color, 255), unsetcolor=(0, 0, 0, 0)), (0, 0))
    return torso, lining


def _shift_gun(rig: Rig, d: float) -> Rig:
    (gx, gy), scale, when = rig.gun
    return replace(rig, gun=((gx + d, gy + d), scale, when))


def _blit_rotated(canvas, image, topleft, pivot, angle, offset):
    """Obróć wycinek wokół stawu (w układzie źródła) i narysuj na płótnie."""
    ox, oy = offset
    if not angle:
        canvas.blit(image, (topleft[0] + ox, topleft[1] + oy))
        return
    px, py = pivot[0] - topleft[0], pivot[1] - topleft[1]
    w, h = image.get_size()
    # Obraz poszerzony tak, by staw był w środku — wtedy obrót go nie przesuwa.
    half_w = max(px, w - px) + 1
    half_h = max(py, h - py) + 1
    pad = pygame.Surface((round(half_w * 2), round(half_h * 2)), pygame.SRCALPHA)
    pad.blit(image, (round(half_w - px), round(half_h - py)))
    rot = pygame.transform.rotozoom(pad, angle, 1.0)
    rw, rh = rot.get_size()
    canvas.blit(rot, (round(pivot[0] + ox - rw / 2), round(pivot[1] + oy - rh / 2)))


def _sway_coat(body: pygame.Surface, rig: Rig, amount: float) -> pygame.Surface:
    """Ścięcie dolnej części płaszcza: im niżej, tym mocniej wychylone poły."""
    if not amount or rig.coat is None:
        return body
    top, bottom = rig.coat
    w, h = body.get_size()
    out = pygame.Surface((w, h), pygame.SRCALPHA)
    out.blit(body, (0, 0), pygame.Rect(0, 0, w, round(top)))
    band = 2
    for y in range(round(top), h, band):
        k = min(1.0, (y - top) / max(1.0, bottom - top))
        out.blit(body, (round(amount * k * k), y), pygame.Rect(0, y, w, band))
    return out


def compose(src: pygame.Surface, torso: tuple, margin: int,
            theta: float | None, mode: str, ground_y: float | None = None,
            cycle_len: float = 85.0, rig: Rig = BANDIT):
    """Zwraca (płótno, przesunięcie_tułowia_y) — nogi ze szkieletem + tułów."""
    w, h = src.get_size()
    canvas = pygame.Surface((w + margin * 2, h + margin * 2), pygame.SRCALPHA)
    (near, far), body_dy = gait(rig, theta, mode, cycle_len)
    body, arms, gun, lining = torso
    swing = arm_swing(rig, theta, mode, cycle_len)

    def shifted(p):
        return (p[0] + margin, p[1] + margin)

    if lining is not None:
        # Podszewka płaszcza za nogami — między połami nie ma dziury.
        canvas.blit(_sway_coat(lining, rig, coat_swing(theta, mode)),
                    (margin, margin + round(body_dy)))

    for leg, is_far in ((far, True), (near, False)):
        hip, knee, ankle, angle = leg
        draw_leg(canvas, rig, shifted(hip), (shifted(knee), shifted(ankle), angle), far=is_far)
    offset = (margin, margin + round(body_dy))
    canvas.blit(_sway_coat(body, rig, coat_swing(theta, mode)), offset)
    # Ręce na wierzchu tułowia, jak w oryginalnym rysunku.
    for image, topleft, pivot, sign in arms:
        _blit_rotated(canvas, image, topleft, pivot, swing * sign, offset)
    if gun is not None and gun_visible(rig, mode):
        image, (gx, gy) = gun
        # Wyciągnięty rewolwer trzymany w pięści: chowamy kolbę pod palcami.
        canvas.blit(image, (gx + offset[0], gy + offset[1]))
        fist = rig.gun[0]
        _redraw_fist(canvas, body, fist, offset)
    return canvas, body_dy


def _redraw_fist(canvas, body, fist, offset):
    """Pięść kapitana na wierzchu kolby rewolweru."""
    rect = pygame.Rect(0, 0, 34, 40)
    rect.center = (round(fist[0] - 4), round(fist[1]))
    rect = rect.clip(body.get_rect())
    canvas.blit(body, (rect.x + offset[0], rect.y + offset[1]), rect)


# Indianin: krótkie bose nogi spod frędzli tuniki i mokasyny. Biodra są
# schowane wysoko pod tuniką, więc nogi są dość długie na dłuższy krok.
_INDIAN_COMMON = dict(
    thigh=22.0, shin=20.0, leg_r=10.5, out_w=4.0, boot_scale=0.85, boot_style="moccasin",
    trousers=(214, 126, 46), trousers_shade=(178, 100, 36),
    boot=(200, 110, 38), boot_shade=(166, 88, 30), sole=(98, 54, 18),
    moccasin_fringe=(232, 150, 70),
    walk_bob=3.0, brace_feet=(13.0, -12.0), swing_lift=11.0,
    run_bob=3.0, run_lift=17.0,
)
INDIAN = Rig(
    ground=243.0, top=18.0, hip_y=193.0, hip_x=(134.0, 124.0),
    walk_hip=40.5, idle_hip=40.0, brace_hip=37.5,
    max_stance=42.0, run_hip=35.0,
    leg_mask=(
        (((40, 216), (220, 216), (220, 256), (40, 256)),),
        None, None, False,
    ),
    **_INDIAN_COMMON,
)
# Szarża: pochylona sylwetka z tomahawkiem nad głową; długie susy z lotem.
INDIAN_RUN = Rig(
    ground=249.0, top=13.0, hip_y=196.0, hip_x=(116.0, 106.0),
    walk_hip=40.5, idle_hip=39.0, brace_hip=37.5,
    max_stance=42.0, run_hip=34.5, min_duty=0.2,
    leg_mask=(
        (((20, 184), (66, 186), (92, 198), (112, 214), (150, 212), (178, 206),
          (220, 206), (220, 256), (10, 256)),),
        None, None, False,
    ),
    **_INDIAN_COMMON,
)

RIGS = {"bandit_walk1": BANDIT, "outlaw_captain": CAPTAIN, "indian": INDIAN, "indian_run": INDIAN_RUN}
