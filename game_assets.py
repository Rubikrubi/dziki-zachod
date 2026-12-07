# -*- coding: utf-8 -*-
"""Wczytywanie, generowanie i skalowanie grafik gry."""

from __future__ import annotations

import logging
import math
import random

import pygame

from collections import OrderedDict
from gamemath import clamp
from level_format import asset_path
from pathlib import Path
from weakref import WeakKeyDictionary
import bandit_rig
from tuning import POSE_CACHE_LIMIT, SCORPION_LEG_FRAMES, WALK_FRAME_COUNT
from config import ASSET_DIR, BASE, HEIGHT, WIDTH
from decor_art import DECOR_BUILDERS, finish_flag, heart_icon, wanted_poster
from terrain_art import TERRAIN_VARIANTS, build_crate, build_ladder, build_spring, build_terrain
from graphics import (
    BACKGROUND_SIGN_RECTS, CustomArtCache, PASTEL_BG_TINTS, TERRAIN_TINTS,
    limit_sprite_size, make_pastel_background,
)

LOGGER = logging.getLogger(__name__)

BANDIT_RIG_STEPS = 48  # pośrednie pozy na pełny cykl chodu bandyty


class Assets:
    FILES = {
        "cowboy_stand": "cowboy_stand_v5.png",
        "cowboy_jump": "cowboy_jump_v5.png",
        "cowboy_shoot": "cowboy_shoot_v5.png",
        "cowboy_climb1": "cowboy_climb1_v2.png",
        "cowboy_climb2": "cowboy_climb2_v2.png",
        "cowgirl_stand": "cowgirl_stand_v10.png",
        "cowgirl_jump": "cowgirl_jump_v9.png",
        "cowgirl_shoot": "cowgirl_shoot_v9.png",
        "cowgirl_climb1": "cowgirl_climb1_v9.png",
        "cowgirl_climb2": "cowgirl_climb2_v9.png",
        "bandit_walk1": "bandit_walk1_v1.png",
        "bandit_walk2": "bandit_walk2_v1.png",
        "outlaw_captain": "outlaw_captain_v1.png",
        "vulture": "vulture.png",
        "scorpion": "scorpion.png",
        "indian": "indian.png",
        "indian_run": "indian_run.png",
        "bullet": "bullet.png",
        "coin_dollar": "coin_dollar_v1.png",
        "gem_realistic": "diamond_realistic_v1.png",
        "cartridge": "cartridge_v1.png",
        "dynamite": "dynamite.png",
        "artifact": "sheriff_star_v1.png",
        "chest_closed": "chest_closed_v3.png",
        "chest_open": "chest_open_v3.png",
        "grizzly": "grizzly_v1.png",
        "shop": "shop_v2.png",
    }

    BG_FILES = {
        "bg_canyon": "bg_canyon.png",
        "bg_town": "bg_town.png",
        "bg_mine": "bg_mine.png",
        "bg_night": "bg_night.png",
        "bg_gorge": "bg_gorge.png",
        "bg_bank": "bg_bank.png",
        "bg_shaft": "bg_shaft.png",
        "bg_prairie": "bg_prairie.png",
        "bg_fortress": "bg_fortress.png",
        "bg_duel": "bg_duel.png",
        "bg_scorpion_canyon": "bg2_scorpion_canyon.png",
    }

    def __init__(self):
        self.images: dict[str, pygame.Surface] = {}
        self.bg: dict[str, pygame.Surface] = {}
        self.scaled_cache: dict[tuple, pygame.Surface] = {}
        self.custom_art = CustomArtCache()
        self.custom_native_sizes: dict[str, tuple[int, int]] = {}
        self.opaque_padding: WeakKeyDictionary[pygame.Surface, int] = WeakKeyDictionary()
        self.sprite_metrics: dict[tuple, int] = {}
        self.pose_cache: OrderedDict[tuple, tuple] = OrderedDict()
        self._load()
        mist = pygame.Surface((80, 18), pygame.SRCALPHA)
        for y in range(mist.get_height()):
            for x in range(mist.get_width()):
                radius = ((x - 39.5) / 39.5) ** 2 + ((y - 8.5) / 8.5) ** 2
                alpha = round(54 * max(0.0, 1.0 - radius) ** 2)
                mist.set_at((x, y), (255, 225, 178, alpha))
        self.mist = pygame.transform.smoothscale(mist, (960, 172))

    def _load(self):
        for key, filename in self.FILES.items():
            image = pygame.image.load(str(ASSET_DIR / filename)).convert_alpha()
            if key == "outlaw_captain":
                # Pozy postaci składamy w tej samej rozdzielczości co bandyty.
                image = pygame.transform.smoothscale(image, (256, 256))
            self.images[key] = image

        for key, filename in self.BG_FILES.items():
            img = pygame.image.load(str(ASSET_DIR / filename)).convert()
            img = pygame.transform.smoothscale(img, (WIDTH, HEIGHT))
            self.bg[key] = make_pastel_background(img, PASTEL_BG_TINTS[key])
        neutral = pygame.Surface((1, HEIGHT)).convert()
        sky = pygame.Color(93, 69, 57)
        earth = pygame.Color(177, 133, 94)
        for y in range(HEIGHT):
            neutral.set_at((0, y), sky.lerp(earth, y / (HEIGHT - 1)))
        self.bg["bg_none"] = pygame.transform.scale(neutral, (WIDTH, HEIGHT))

    def _custom_path(self, relative_path: str) -> Path:
        return asset_path(BASE, relative_path)

    def custom_image(
        self,
        relative_path: str,
        scale: float = 1.0,
        flip: bool = False,
        size: tuple[int, int] | None = None,
    ) -> pygame.Surface:
        """Limit imported sprite surfaces without changing the gameplay hitbox."""
        source_key = ("source", relative_path)
        native = self.custom_native_sizes.get(relative_path)
        source = None
        if native is None:
            source = self.load_custom_source(relative_path, source_key)
            native = self.custom_native_sizes[relative_path]
        if size is None:
            scale = clamp(float(scale), 0.03, 4.0)
            size = (max(1, int(native[0] * scale)), max(1, int(native[1] * scale)))
        target = limit_sprite_size(size)
        key = ("sprite", relative_path, target, bool(flip))
        cached = self.custom_art.get(key)
        if cached is not None:
            return cached
        if source is None:
            source = self.custom_art.get(source_key)
        if source is None:
            source = self.load_custom_source(relative_path, source_key)

        out = pygame.transform.smoothscale(source, target) if source.get_size() != target else source
        if flip:
            out = pygame.transform.flip(out, True, False)
        self.custom_art[key] = out
        return out

    def load_custom_source(self, relative_path, key):
        try:
            image = pygame.image.load(self._custom_path(relative_path)).convert_alpha()
            native = image.get_size()
            target = limit_sprite_size(native)
            source = pygame.transform.smoothscale(image, target) if target != native else image
        except (OSError, ValueError, RuntimeError, pygame.error) as exc:
            LOGGER.warning("Nie udało się wczytać grafiki %s: %s", relative_path, exc)
            source = self.crate(True)
            native = source.get_size()
        self.custom_native_sizes[relative_path] = native
        self.custom_art[key] = source
        return source

    def custom_white(
        self, relative_path: str, scale: float = 1.0, flip: bool = False,
    ) -> pygame.Surface:
        """Biała sylwetka własnego sprite'a używana przy trafieniu przeciwnika."""
        img = self.custom_image(relative_path, scale, flip)
        key = ("custom-white", str(relative_path), round(float(scale), 4), bool(flip))
        cached = self.custom_art.get(key)
        if cached is not None:
            return cached
        mask = pygame.mask.from_surface(img)
        out = mask.to_surface(setcolor=(255, 255, 255, 220), unsetcolor=(0, 0, 0, 0))
        self.custom_art[key] = out
        return out

    def opaque_bottom_padding(self, image: pygame.Surface) -> int:
        """Liczba przezroczystych pikseli pod najniższym widocznym pikselem."""
        if image in self.opaque_padding:
            return self.opaque_padding[image]
        bounds = pygame.mask.from_surface(image).get_bounding_rects()
        padding = image.get_height() - max((rect.bottom for rect in bounds), default=image.get_height())
        self.opaque_padding[image] = padding
        return padding

    @staticmethod
    def background_key(theme: dict) -> tuple:
        tint = theme.get("bg_tint")
        return theme.get("bg"), theme.get("bg_file"), tuple(tint) if tint else None

    def background_for(self, theme: dict) -> pygame.Surface:
        """Wybierz tło wbudowane albo plik PNG/JPG zaimportowany w edytorze."""
        relative_path = theme.get("bg_file")
        if not relative_path:
            return self.bg.get(theme.get("bg"), self.bg["bg_canyon"])

        background = self.background_key(theme)
        tint = background[-1]
        key = ("background", background)
        cached = self.custom_art.get(key)
        if cached is not None:
            return cached
        try:
            path = self._custom_path(str(relative_path))
            image = pygame.image.load(path).convert()
            image = pygame.transform.smoothscale(image, (WIDTH, HEIGHT))
        except (OSError, ValueError, RuntimeError, pygame.error) as exc:
            LOGGER.warning("Nie udało się wczytać tła %s: %s", relative_path, exc)
            image = self.bg.get(theme.get("bg"), self.bg["bg_canyon"])
        if tint is not None:
            image = make_pastel_background(image, tint)
        self.custom_art[key] = image
        return image

    def background_strip(self, theme: dict) -> pygame.Surface:
        """Przygotuj płynnie przewijane tło z czytelnymi szyldami.

        Malowane tła nie są projektowane jako kafle, więc zwykłe powtórzenie
        dawało wyraźną pionową krawędź. Odbicie lustrzane łączy brzegi idealnie.
        """
        # Wbudowane panoramy i panoramy z własnym bg_tint mają już
        # pastelowy filtr. Włącz go także dla malowanych teł z opcją
        # fog, bez drugiej zasłony i bez zmiany barwy samego terenu.
        tint = None
        if theme.get("fog") and theme.get("bg_file") and theme.get("bg_tint") is None:
            tint = PASTEL_BG_TINTS.get(theme.get("bg"), PASTEL_BG_TINTS["bg_canyon"])
        key = ("bg_strip", self.background_key(theme), tint)
        cache = self.custom_art if theme.get("bg_file") else self.scaled_cache
        cached = cache.get(key)
        if cached is None:
            bg = self.background_for(theme)
            if tint is not None:
                bg = make_pastel_background(bg, tint)
            w, h = bg.get_size()
            cached = pygame.Surface((w * 2, h)).convert()
            cached.blit(bg, (0, 0))
            reflected = pygame.transform.flip(bg, True, False)
            if not theme.get("bg_file"):
                for x, y, width, height in BACKGROUND_SIGN_RECTS.get(theme.get("bg"), ()):
                    sign = pygame.Rect(
                        round(x * w / 1280), round(y * h / 720),
                        round(width * w / 1280), round(height * h / 720),
                    )
                    reflected.blit(bg, (w - sign.right, sign.y), sign)
            cached.blit(reflected, (w, 0))
            cache[key] = cached
        return cached

    def terrain_tint_for(self, theme: dict) -> tuple[int, int, int]:
        """Tint terenu dopasowany do jasności i barwy tła danej planszy."""
        base = TERRAIN_TINTS.get(theme.get("tile", ""), (255, 255, 255))
        key = ("terrain_tint", self.background_key(theme), base)
        cached = self.scaled_cache.get(key)
        if cached is not None:
            return cached
        bg = self.background_for(theme)
        avg = pygame.transform.average_color(bg)[:3]
        lum = (0.299 * avg[0] + 0.587 * avg[1] + 0.114 * avg[2]) / 255.0
        # Ciemne (nocne) tła przyciemniają teren, by nie świecił na ekranie.
        bright = clamp(0.62 + lum * 0.55, 0.72, 1.0)
        peak = max(1, max(avg))
        hue = tuple(0.68 + 0.32 * (c / peak) for c in avg)
        if not theme.get("bg_file") and theme.get("bg") in ("bg_night", "bg_shaft"):
            hue = tuple(channel * light for channel, light in zip(hue, (0.82, 0.92, 1.0)))
        cached = tuple(int(clamp(b * bright * h, 0, 255)) for b, h in zip(base, hue))
        self.scaled_cache[key] = cached
        return cached

    def image(self, key: str, scale: float = 1.0, flip: bool = False) -> pygame.Surface:
        cache_key = ("img", key, round(scale, 4), flip)
        if cache_key in self.scaled_cache:
            return self.scaled_cache[cache_key]
        src = self.images[key]
        if scale != 1.0:
            size = (max(1, int(src.get_width() * scale)), max(1, int(src.get_height() * scale)))
            out = pygame.transform.smoothscale(src, size)
        else:
            out = src
        if flip:
            out = pygame.transform.flip(out, True, False)
        self.scaled_cache[cache_key] = out
        return out

    def _pose_metrics(self, key: str) -> dict:
        """Geometria sprite'a potrzebna do składania póz (liczona raz)."""
        cache_key = ("pose-metrics", key)
        metrics = self.sprite_metrics.get(cache_key)
        if metrics is not None:
            return metrics
        src = self.images[key]
        w, h = src.get_size()
        bounds = src.get_bounding_rect()
        # Spodnie zaczynają się ok. 81% wysokości (dłonie kończą się wyżej).
        # Kolumny nóg mierzymy przy samych butach, żeby nie objęły dłoni,
        # kabury ani warkocza — te zostają przy tułowiu.
        # Miednica grizzly zostaje częścią tułowia. Ruch zaczyna się dopiero
        # przy dolnych łapach, gdzie bitmapa ma już naturalny prześwit.
        # Rozcięcie wyżej odsłaniało prostą szczelinę między nogami.
        hip_fraction, shin_fraction = (0.82, 0.86) if key == "grizzly" else (0.81, 0.85)
        hip = clamp(int(h * hip_fraction), 1, h - 2)
        shin_top = clamp(int(h * shin_fraction), hip, h - 1)
        leg_bounds = src.subsurface(pygame.Rect(0, shin_top, w, h - shin_top)).get_bounding_rect()
        if leg_bounds.w:
            legs = pygame.Rect(max(0, leg_bounds.left - 2), hip, 0, h - hip)
            legs.width = min(w, leg_bounds.right + 2) - legs.left
        else:
            legs = pygame.Rect(0, hip, w, h - hip)
        torso = src.copy()
        if key == "grizzly":
            # Zachowaj zakładkę tułowia nad ruchomymi nogami, by podczas
            # podnoszenia łap nie odsłaniać poziomej szczeliny w biodrach.
            overlap = 24
            torso.fill((0, 0, 0, 0), pygame.Rect(legs.left, hip + overlap,
                                                legs.width, h - hip - overlap))
        else:
            torso.fill((0, 0, 0, 0), legs)
        feet = bounds.bottom if bounds.h else h
        metrics = {
            "w": w,
            "h": h,
            "top": bounds.top if bounds.h else 0,
            "hip": hip,
            "legs": legs,
            "split": legs.centerx,
            "torso": torso,
            # Punkt zakotwiczenia: stopy. Sprite wspinaczki sięga dolnej
            # krawędzi pliku, więc dostaje taki sam drobny zapas jak dawniej.
            "anchor_y": min(feet, h - 7.5) if "climb" in key else feet,
        }
        self.sprite_metrics[cache_key] = metrics
        return metrics

    def character_pose(
        self,
        key: str,
        scale: float,
        flip: bool = False,
        *,
        step: int | None = None,
        stride: float = 0.0,
        breathe: float = 0.0,
        lean: float = 0.0,
        sx: float = 1.0,
        sy: float = 1.0,
    ) -> tuple[pygame.Surface, float, float]:
        """Złóż pozę postaci w pełnej rozdzielczości i dopiero potem przeskaluj.

        Zwraca (obraz, kotwica_x, kotwica_y), gdzie kotwica to środek stóp.
        Wszystkie deformacje (krok, oddech, pochylenie, squash/stretch) są
        liczone względem stóp, więc postać nie „pływa” po podłożu. Praca na
        bitmapie 256 px daje wygładzony, subpikselowy ruch po przeskalowaniu.

        step    – klatka cyklu chodu (0..WALK_FRAME_COUNT-1) albo None,
        stride  – długość kroku w pikselach ekranu,
        breathe – oddech -1..1 (lekkie rozciągnięcie tułowia),
        lean    – pochylenie czubka głowy w px źródła (+ = do przodu),
        sx, sy  – skala squash/stretch zakotwiczona w stopach.
        """
        if step is not None:
            # 64 pośrednie pozycje na cykl zamiast ośmiu skokowych klatek.
            step = round((float(step) % WALK_FRAME_COUNT) * 8) / 8
        stride = round(max(0.0, stride), 1)
        breathe = round(clamp(breathe, -1.0, 1.0) * 4) / 4
        lean = round(clamp(lean, -48.0, 48.0) / 2) * 2
        sx = round(sx, 2)
        sy = round(sy, 2)
        cache_key = (key, round(scale, 4), flip, step, stride, breathe, lean, sx, sy)
        cached = self.pose_cache.get(cache_key)
        if cached is not None:
            self.pose_cache.move_to_end(cache_key)
            return cached

        src = self.images[key]
        m = self._pose_metrics(key)
        w, h = m["w"], m["h"]
        margin = 40
        canvas = pygame.Surface((w + margin * 2, h + margin * 2), pygame.SRCALPHA)
        hip, legs = m["hip"], m["legs"]

        body_dy = 0.0
        if step is not None and stride > 0:
            # Cykl: przeniesienie lewej -> kontakt -> przeniesienie prawej ->
            # kontakt. Każda noga „obraca się” w biodrze (ścięcie rosnące
            # ku stopie), więc krok nie rozrywa spodni w kroku. Noga
            # przenoszona do przodu skraca się — wygląda jak zgięte kolano.
            amp = stride / max(0.05, scale)
            lift = amp * 0.6
            theta = step / WALK_FRAME_COUNT * math.tau
            halves = (
                (legs.left, m["split"] - legs.left, theta),
                (m["split"], legs.right - m["split"], theta + math.pi),
            )
            for left, width, phase in halves:
                if width <= 0:
                    continue
                part = src.subsurface(pygame.Rect(left, hip, width, legs.height))
                foot_offset = 0
                if key == "grizzly":
                    # W źródłowym obrazku lewa łapa kończy się wyżej od
                    # prawej. Wyrównanie pozwala obu stać na podłożu.
                    bounds = part.get_bounding_rect()
                    foot_offset = max(0, m["anchor_y"] - (hip + bounds.bottom))
                raise_px = round(lift * max(0.0, math.cos(phase)))
                if raise_px:
                    part = pygame.transform.smoothscale(part, (width, max(1, legs.height - raise_px)))
                foot_dx = amp * math.sin(phase)
                ph = part.get_height()
                band = 2
                for y in range(0, ph, band):
                    offset = round(foot_dx * (y + band / 2) / ph)
                    canvas.blit(part, (margin + left + offset, margin + hip + foot_offset + y), pygame.Rect(0, y, width, band))
            # Tułów najniżej w fazie kontaktu, najwyżej przy przenoszeniu nogi.
            body_dy = amp * 0.3 * math.sin(theta) ** 2
        else:
            if key == "grizzly":
                # W spoczynku również wyrównujemy obie łapy.
                for left, right in ((legs.left, m["split"]), (m["split"], legs.right)):
                    width = right - left
                    if width <= 0:
                        continue
                    part = src.subsurface(pygame.Rect(left, hip, width, legs.height))
                    foot_offset = max(0, m["anchor_y"] - (hip + part.get_bounding_rect().bottom))
                    canvas.blit(part, (margin + left, margin + hip + foot_offset))
            else:
                canvas.blit(src, (margin + legs.left, margin + hip), legs)

        # Tułów (z dłońmi, kaburą, warkoczem) rysujemy na wierzchu — zachodzi
        # na górę nóg, więc między pasem a spodniami nie ma szczeliny.
        upper = m["torso"]
        if breathe:
            # Oddech: lekkie wydłużenie tułowia zakotwiczone na linii bioder.
            s = 1.0 + 0.016 * breathe
            new_w = max(1, round(w * (1.0 - 0.006 * breathe)))
            upper = pygame.transform.smoothscale(upper, (new_w, max(1, round(h * s))))
            top_y = round(hip - hip * s)
        else:
            top_y = 0
        canvas.blit(
            upper,
            (margin + round((w - upper.get_width()) / 2), margin + top_y + round(body_dy)),
        )

        anchor_x = margin + w / 2
        anchor_y = margin + m["anchor_y"]
        result = self._finish_pose(canvas, margin, m, anchor_x, anchor_y, lean, scale, sx, sy, flip)
        self.pose_cache[cache_key] = result
        while len(self.pose_cache) > POSE_CACHE_LIMIT:
            self.pose_cache.popitem(last=False)
        return result

    def bandit_pose(
        self,
        key: str,
        scale: float,
        flip: bool = False,
        *,
        phase: float | None = None,
        mode: str = "idle",
        stride: float = 17.0,
        lean: float = 0.0,
        sx: float = 1.0,
        sy: float = 1.0,
    ) -> tuple[pygame.Surface, float, float]:
        """Poza bandyty ze szkieletem nóg (bandit_rig) — (obraz, kotwica_x, kotwica_y).

        phase – faza cyklu chodu 0..1 (dwa kroki), używana gdy mode == "walk",
        mode  – "walk", "idle" albo "brace" (rozkrok przed strzałem),
        stride – droga (px ekranu) na jeden krok; stopa podporowa przesuwa się
                 dokładnie o tyle, ile ciało, więc nie ślizga się po ziemi.
        """
        if mode == "walk" and phase is not None:
            phase = round((phase % 1.0) * BANDIT_RIG_STEPS) % BANDIT_RIG_STEPS
        else:
            phase = None
            if mode == "walk":
                mode = "idle"
        lean = round(clamp(lean, -48.0, 48.0) / 2) * 2
        sx = round(sx, 2)
        sy = round(sy, 2)
        stride = round(stride, 1)
        cache_key = ("rig", key, round(scale, 4), flip, mode, phase, stride, lean, sx, sy)
        cached = self.pose_cache.get(cache_key)
        if cached is not None:
            self.pose_cache.move_to_end(cache_key)
            return cached

        src = self.images[key]
        m = self._pose_metrics(key)
        rig = bandit_rig.RIGS[key]
        torso_key = ("rig-torso", key)
        torso = self.sprite_metrics.get(torso_key)
        if torso is None:
            torso = bandit_rig.torso_of(src, rig)
            self.sprite_metrics[torso_key] = torso
        margin = 40
        theta = None if phase is None else phase / BANDIT_RIG_STEPS * math.tau
        # Droga ciała w jednym pełnym cyklu (dwa kroki), w pikselach źródła.
        cycle_len = 2.0 * stride / max(0.05, scale)
        canvas, _ = bandit_rig.compose(src, torso, margin, theta, mode, None, cycle_len, rig)
        anchor_x = margin + m["w"] / 2
        anchor_y = margin + m["anchor_y"]
        result = self._finish_pose(canvas, margin, m, anchor_x, anchor_y, lean, scale, sx, sy, flip)
        self.pose_cache[cache_key] = result
        while len(self.pose_cache) > POSE_CACHE_LIMIT:
            self.pose_cache.popitem(last=False)
        return result

    @staticmethod
    def _finish_pose(canvas, margin, m, anchor_x, anchor_y, lean, scale, sx, sy, flip):
        """Pochylenie, skalowanie, odbicie i przycięcie złożonej pozy."""
        if lean:
            # Pochylenie jako ścięcie (shear) wokół stóp: brak obrotu bitmapy,
            # więc kontur się nie „gotuje” i stopy zostają w miejscu.
            sheared = pygame.Surface(canvas.get_size(), pygame.SRCALPHA)
            top = margin + m["top"]
            span = max(1.0, anchor_y - top)
            band = 3
            cw, ch = canvas.get_size()
            for y in range(0, ch, band):
                offset = lean * clamp((anchor_y - (y + band / 2)) / span, -0.2, 1.2)
                sheared.blit(canvas, (round(offset), y), pygame.Rect(0, y, cw, band))
            canvas = sheared

        cw, ch = canvas.get_size()
        tw = max(1, round(cw * scale * sx))
        th = max(1, round(ch * scale * sy))
        out = pygame.transform.smoothscale(canvas, (tw, th))
        ax = anchor_x * tw / cw
        ay = anchor_y * th / ch
        if flip:
            out = pygame.transform.flip(out, True, False)
            ax = tw - ax

        crop = out.get_bounding_rect()
        if crop.w and crop.h:
            out = out.subsurface(crop).copy()
            ax -= crop.x
            ay -= crop.y
        return out, ax, ay

    def matched_scale(self, key: str, reference: str) -> float:
        """Mnożnik skali, który wyrównuje wzrost klatki `key` do `reference`.

        Klatki chodu bandyty narysowano w różnych skalach (druga jest ok. 10%
        większa), przez co postać „pulsowała”. Porównujemy szerokość ronda
        kapelusza — najszerszy rząd górnej części sylwetki, niezależny od pozy.
        """
        cache_key = ("matched-scale", key, reference)
        cached = self.sprite_metrics.get(cache_key)
        if cached is not None:
            return cached

        def brim_width(name: str) -> int:
            src = self.images[name]
            bounds = src.get_bounding_rect()
            mask = pygame.mask.from_surface(src)
            best = 1
            for y in range(bounds.top, bounds.top + max(1, int(bounds.height * 0.30))):
                xs = [x for x in range(bounds.left, bounds.right) if mask.get_at((x, y))]
                if xs:
                    best = max(best, xs[-1] - xs[0] + 1)
            return best

        factor = clamp(brim_width(reference) / brim_width(key), 0.7, 1.3)
        self.sprite_metrics[cache_key] = factor
        return factor

    @staticmethod
    def rotate_about(surface: pygame.Surface, angle: float, point: tuple[float, float]):
        """Obróć obraz (rotozoom) i zwróć go razem z nowym położeniem punktu.

        Kąt dodatni = przeciwnie do ruchu wskazówek zegara (jak w pygame).
        """
        if not angle:
            return surface, point
        rotated = pygame.transform.rotozoom(surface, angle, 1.0)
        cx, cy = surface.get_width() / 2, surface.get_height() / 2
        vx, vy = point[0] - cx, point[1] - cy
        rad = math.radians(angle)
        rx = vx * math.cos(rad) + vy * math.sin(rad)
        ry = -vx * math.sin(rad) + vy * math.cos(rad)
        return rotated, (rotated.get_width() / 2 + rx, rotated.get_height() / 2 + ry)

    def scorpion_pose(
        self,
        key: str,
        scale: float,
        flip: bool,
        *,
        leg_step: int | None = None,
        tail: float = 0.0,
        reach: float = 0.0,
        sx: float = 1.0,
        sy: float = 1.0,
        tilt: float = 0.0,
    ) -> tuple[pygame.Surface, float, float]:
        """Poza skorpiona złożona z ogona, nóżek, szczypiec i tułowia.

        leg_step – klatka przebierania nóżkami (0..SCORPION_LEG_FRAMES-1),
        tail     – obrót ogona w stopniach (ujemny = żądło do przodu),
        reach    – wysunięcie szczypiec w px źródła,
        tilt     – pochylenie całego ciała (+ = głowa w górę).
        Współrzędne regionów dotyczą bitmapy 256 px patrzącej w prawo.
        Zwraca (obraz, kotwica_x, kotwica_y) — kotwicą jest środek odnóży.
        """
        if leg_step is not None:
            leg_step = int(leg_step) % SCORPION_LEG_FRAMES
        tail = round(clamp(tail, -40.0, 20.0))
        reach = round(clamp(reach, -4.0, 8.0))
        sx, sy = round(sx, 2), round(sy, 2)
        tilt = round(clamp(tilt, -40.0, 40.0) / 3) * 3
        cache_key = ("scorpion", key, round(scale, 4), flip, leg_step, tail, reach, sx, sy, tilt)
        cached = self.pose_cache.get(cache_key)
        if cached is not None:
            self.pose_cache.move_to_end(cache_key)
            return cached

        src = self.images[key]
        w, h = src.get_size()
        k = w / 256.0
        R = lambda x, y, rw, rh: pygame.Rect(int(x * k), int(y * k), int(rw * k), int(rh * k))
        tail_regions = (R(0, 0, 132, 120), R(0, 120, 62, 36))
        legs = R(52, 166, 82, 90)
        claws = R(132, 168, 124, 88)
        pivot = (64 * k, 138 * k)
        feet = src.get_bounding_rect().bottom

        margin = int(48 * k)
        canvas = pygame.Surface((w + margin * 2, h + margin * 2), pygame.SRCALPHA)
        body = src.copy()

        # 1) Ogon — za tułowiem, obracany wokół nasady.
        tail_layer = pygame.Surface((w, h), pygame.SRCALPHA)
        for region in tail_regions:
            tail_layer.blit(src, region.topleft, region)
            body.fill((0, 0, 0, 0), region)
        rotated, (px, py) = self.rotate_about(tail_layer, tail, pivot)
        canvas.blit(rotated, (round(margin + pivot[0] - px), round(margin + pivot[1] - py)))

        # 2) Nóżki — trzy pary przebierane z przesunięciem fazy; każda
        #    „obraca się” przy tułowiu (ścięcie) i unosi przez skrócenie.
        body.fill((0, 0, 0, 0), legs)
        columns = 3
        col_w = legs.width / columns
        for i in range(columns):
            left = legs.left + round(i * col_w)
            right = legs.left + round((i + 1) * col_w)
            part = src.subsurface(pygame.Rect(left, legs.top, right - left, legs.height))
            dx = lift = 0.0
            if leg_step is not None:
                phase = leg_step / SCORPION_LEG_FRAMES * math.tau + i * (math.tau / 3) * 2
                dx = 5.0 * k * math.sin(phase)
                lift = 5.0 * k * max(0.0, math.cos(phase))
            if lift >= 1:
                part = pygame.transform.smoothscale(part, (part.get_width(), max(1, round(part.get_height() - lift))))
            ph = part.get_height()
            for y in range(0, ph, 2):
                offset = round(dx * (y + 1) / ph)
                canvas.blit(part, (margin + left + offset, margin + legs.top + y),
                            pygame.Rect(0, y, part.get_width(), 2))

        # 3) Szczypce — wysuwane ścięciem od nasady, bez szwu przy głowie.
        if reach:
            claw_part = src.subsurface(claws).copy()
            body.fill((0, 0, 0, 0), claws)
        canvas.blit(body, (margin, margin))
        if reach:
            ch = claw_part.get_height()
            for y in range(0, ch, 2):
                offset = round(reach * k * min(1.0, (y + 1) / (ch * 0.4)))
                canvas.blit(claw_part, (margin + claws.left + offset, margin + claws.top + y),
                            pygame.Rect(0, y, claw_part.get_width(), 2))

        anchor = (margin + w / 2, margin + feet)
        cw, ch = canvas.get_size()
        tw, th = max(1, round(cw * scale * sx)), max(1, round(ch * scale * sy))
        out = pygame.transform.smoothscale(canvas, (tw, th))
        ax, ay = anchor[0] * tw / cw, anchor[1] * th / ch
        if flip:
            out = pygame.transform.flip(out, True, False)
            ax = tw - ax
        if tilt:
            # Obrót wokół środka ciała; kotwica podąża za obrotem.
            angle = tilt if not flip else -tilt
            body_c = (tw / 2, (margin + 150 * k) * th / ch)
            out, new_c = self.rotate_about(out, angle, body_c)
            vx, vy = ax - body_c[0], ay - body_c[1]
            rad = math.radians(angle)
            ax = new_c[0] + vx * math.cos(rad) + vy * math.sin(rad)
            ay = new_c[1] - vx * math.sin(rad) + vy * math.cos(rad)

        crop = out.get_bounding_rect()
        if crop.w and crop.h:
            out = out.subsurface(crop).copy()
            ax -= crop.x
            ay -= crop.y
        result = (out, ax, ay)
        self.pose_cache[cache_key] = result
        while len(self.pose_cache) > POSE_CACHE_LIMIT:
            self.pose_cache.popitem(last=False)
        return result

    def vulture_pose(
        self, key: str, scale: float, flip: bool, wing: float, angle: float, sx: float = 1.0,
    ) -> tuple[pygame.Surface, float, float]:
        """Klatka lotu sępa: machnięcie skrzydłami + pochylenie tułowia.

        Skrzydła (obszar nad linią barków, bez głowy) są ściskane w pionie
        względem barków: wing=1 to skrzydła w górze jak na grafice, 0 to
        skrzydła poziomo, wartości ujemne odbijają je w dół. Zwraca obraz
        i położenie punktu obrotu (środka tułowia) w tym obrazie.
        """
        wing = round(clamp(wing, -0.6, 1.0) * 20) / 20
        angle = round(clamp(angle, -60.0, 60.0) / 3) * 3
        sx = round(clamp(sx, 0.3, 1.0) * 20) / 20
        cache_key = ("vulture", key, round(scale, 4), flip, wing, angle, sx)
        cached = self.pose_cache.get(cache_key)
        if cached is not None:
            self.pose_cache.move_to_end(cache_key)
            return cached

        src = self.images[key]
        w, h = src.get_size()
        # Współrzędne w bitmapie 256 px: barki na wysokości ~132 px. Głowa
        # i kryza leżą na prawo od x ~158 i poniżej y ~110 — nie deformujemy
        # ich, ale czubek przedniego skrzydła nad głową należy do skrzydeł.
        shoulder = int(h * 0.515)
        # Krawędź skrzydła styka się z głową ukośnie, więc obszar skrzydeł
        # składamy z kilku prostokątów zwężających się ku barkom.
        steps = ((0.44, 0.68), (0.47, 0.655), (0.515, 0.633))
        regions = []
        top = 0
        for bottom_f, width_f in steps:
            bottom = int(h * bottom_f)
            regions.append(pygame.Rect(0, top, int(w * width_f), bottom - top))
            top = bottom
        wings = regions[0].unionall(regions[1:])
        pivot = (w * 0.51, h * 0.50)

        canvas = pygame.Surface((w, h), pygame.SRCALPHA)
        body = src.copy()
        wing_layer = pygame.Surface(wings.size, pygame.SRCALPHA)
        for region in regions:
            wing_layer.blit(src, region.topleft, region)
            body.fill((0, 0, 0, 0), region)
        canvas.blit(body, (0, 0))
        part = wing_layer
        thickness = max(0.07, abs(wing))
        new_h = max(1, round(wings.height * thickness))
        part = pygame.transform.smoothscale(part, (wings.width, new_h))
        if wing >= 0:
            canvas.blit(part, (0, shoulder - new_h + 3))
        else:
            part = pygame.transform.flip(part, False, True)
            canvas.blit(part, (0, shoulder - 6))

        size = (max(1, round(w * scale * sx)), max(1, round(h * scale)))
        out = pygame.transform.smoothscale(canvas, size)
        px, py = pivot[0] * size[0] / w, pivot[1] * size[1] / h
        if flip:
            out = pygame.transform.flip(out, True, False)
            px = size[0] - px
        if angle:
            # Obrót wokół punktu tułowia: liczymy, gdzie trafi ten punkt.
            rotated = pygame.transform.rotozoom(out, angle, 1.0)
            cx, cy = size[0] / 2, size[1] / 2
            vx, vy = px - cx, py - cy
            rad = math.radians(angle)
            rx = vx * math.cos(rad) + vy * math.sin(rad)
            ry = -vx * math.sin(rad) + vy * math.cos(rad)
            px = rotated.get_width() / 2 + rx
            py = rotated.get_height() / 2 + ry
            out = rotated

        result = (out, px, py)
        self.pose_cache[cache_key] = result
        while len(self.pose_cache) > POSE_CACHE_LIMIT:
            self.pose_cache.popitem(last=False)
        return result

    def white_of(self, key: str, scale: float = 1.0, flip: bool = False) -> pygame.Surface:
        """Biała sylwetka sprite'a — błysk przy trafieniu."""
        img = self.image(key, scale, flip)
        cache_key = ("white", key, round(scale, 4), flip)
        cached = self.scaled_cache.get(cache_key)
        if cached is not None:
            return cached
        mask = pygame.mask.from_surface(img)
        out = mask.to_surface(setcolor=(255, 255, 255, 220), unsetcolor=(0, 0, 0, 0))
        self.scaled_cache[cache_key] = out
        return out

    def shadow(self, w: int, h: int, alpha: int = 80) -> pygame.Surface:
        """Miękka eliptyczna cień-rzutowa pod postaciami."""
        w, h, alpha = max(4, int(w)), max(3, int(h)), clamp(int(alpha), 0, 255)
        key = ("shadow", w, h, alpha)
        cached = self.scaled_cache.get(key)
        if cached is not None:
            return cached
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        # Kilka półprzezroczystych warstw daje lekko rozmazany brzeg bez
        # kosztownego filtrowania każdej klatki. Wynik jest cache'owany.
        for index, fraction in enumerate((1.0, 0.86, 0.70, 0.54)):
            rect = surf.get_rect().inflate(
                -int(w * (1.0 - fraction) * 0.45),
                -int(h * (1.0 - fraction) * 0.62),
            )
            layer_alpha = int(alpha * (0.12 if index == 0 else 0.18 + index * 0.12))
            pygame.draw.ellipse(surf, (8, 5, 3, layer_alpha), rect)
        self.scaled_cache[key] = surf
        return surf

    def decor(self, name: str, scale: float = 0.5, variant: int = 0) -> pygame.Surface:
        """Dekoracja rysowana w stylu teł."""
        variant %= 4
        key = ("decor", name, round(scale, 4), variant)
        cached = self.scaled_cache.get(key)
        if cached is None:
            cached = DECOR_BUILDERS[name](max(16, int(256 * scale)), variant)
            self.scaled_cache[key] = cached
        return cached

    def heart(self, size: int, full: bool = True) -> pygame.Surface:
        """Ikona serca (HUD i znajdźka), rysowana w stylu gry."""
        key = ("heart", int(size), bool(full))
        cached = self.scaled_cache.get(key)
        if cached is None:
            cached = heart_icon(int(size), full)
            self.scaled_cache[key] = cached
        return cached

    def wanted_poster(self, caught: bool) -> pygame.Surface:
        """Checkpoint: słup z listem gończym; po dotarciu z pieczęcią „ZŁAPANY”."""
        key = ("wanted_poster", bool(caught))
        cached = self.scaled_cache.get(key)
        if cached is None:
            cached = wanted_poster(caught)
            self.scaled_cache[key] = cached
        return cached

    def finish_flag(self, frame: int = 0) -> pygame.Surface:
        """Flaga mety; cztery klatki falowania."""
        key = ("finish_flag", frame % 4)
        cached = self.scaled_cache.get(key)
        if cached is None:
            cached = finish_flag(frame % 4)
            self.scaled_cache[key] = cached
        return cached

    def ladder(self, top: bool) -> pygame.Surface:
        """Odcinek drewnianej drabiny w stylu terenu."""
        key = ("ladder", bool(top))
        cached = self.scaled_cache.get(key)
        if cached is None:
            cached = build_ladder(top)
            self.scaled_cache[key] = cached
        return cached

    def spring(self, squeeze: float = 0.0) -> pygame.Surface:
        """Sprężyna; ściśnięcie kwantujemy, by pamięć podręczna była mała."""
        level = round(max(0.0, min(1.0, squeeze)) * 8)
        key = ("spring", level)
        cached = self.scaled_cache.get(key)
        if cached is None:
            cached = build_spring(level / 8)
            self.scaled_cache[key] = cached
        return cached

    def crate(self, full: bool) -> pygame.Surface:
        """Skrzynia z monetami (zastępuje żółty blok z atlasu)."""
        key = ("crate", bool(full))
        cached = self.scaled_cache.get(key)
        if cached is None:
            cached = build_crate(full)
            self.scaled_cache[key] = cached
        return cached

    def terrain(self, name: str, depth: int | None = None, tint=(255, 255, 255),
                variant: int = 0) -> pygame.Surface:
        """Kafel terenu dopasowany kolorystycznie do malowanych teł.

        Odcień zależy od motywu. Gdy podano depth (0 = powierzchnia), kafel
        dostaje pionowy gradient, który łączy się z warstwą poniżej.
        Wynik jest cache'owany, więc koszt ponosimy tylko raz na wariant.
        """
        variant %= TERRAIN_VARIANTS
        key = ("terrain", name, depth, tuple(tint), variant)
        cached = self.scaled_cache.get(key)
        if cached is not None:
            return cached
        out = build_terrain(name, variant)
        if depth is None:
            if tuple(tint) != (255, 255, 255):
                out.fill((*tint, 255), special_flags=pygame.BLEND_RGBA_MULT)
        else:
            def factor(d: float) -> float:
                return max(0.51, 0.51 + 0.49 * (0.76 ** d))

            h = out.get_height()
            for y in range(h):
                f = factor(depth + y / h)
                col = tuple(int(clamp(c * f, 0, 255)) for c in tint)
                out.fill((*col, 255), pygame.Rect(0, y, out.get_width(), 1),
                         special_flags=pygame.BLEND_RGBA_MULT)
        self.scaled_cache[key] = out
        return out

    def grass_tuft(self, variant: int, color=(150, 138, 70)) -> pygame.Surface:
        """Proceduralna kępka suchej trawy (atlas nie ma pasującej grafiki)."""
        key = ("tuft", variant % 6, tuple(color))
        cached = self.scaled_cache.get(key)
        if cached is not None:
            return cached
        rng = random.Random(variant * 7717 + 3)
        w, h = 34, 24
        surf = pygame.Surface((w, h), pygame.SRCALPHA)
        dark = tuple(int(c * 0.62) for c in color)
        light = tuple(min(255, int(c * 1.22)) for c in color)
        blades = 7 + variant % 4
        for i in range(blades):
            base_x = 6 + (w - 12) * i / max(1, blades - 1) + rng.uniform(-2, 2)
            tip_x = base_x + rng.uniform(-8, 8)
            tip_y = rng.uniform(2, h * 0.55)
            col = (dark, color, light)[i % 3]
            pygame.draw.polygon(surf, col, [
                (base_x - 2, h), (base_x + 2, h), (tip_x, tip_y),
            ])
        self.scaled_cache[key] = surf
        return surf

    def glow(self, size: int = 48, color: tuple = (255, 214, 110)) -> pygame.Surface:
        """Promienna poświata (cache bazy, zwracamy kopię — bezpieczną do zmiany alfy)."""
        size = max(8, int(size))
        key = ("glow", size, color)
        base = self.scaled_cache.get(key)
        if base is None:
            surf = pygame.Surface((size, size), pygame.SRCALPHA)
            r = size // 2
            for rad, a in ((r, 12), (int(r * .78), 20), (int(r * .56), 30),
                           (int(r * .36), 44), (int(r * .18), 66)):
                pygame.draw.circle(surf, (*color, a), (r, r), rad)
            self.scaled_cache[key] = surf
            base = surf
        return base.copy()
