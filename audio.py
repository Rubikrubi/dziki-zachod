"""Audio dla Dzikiego Zachodu. Ładuje nagrania i syntezuje brakujące efekty."""

import logging
import math
import random
import sys
from array import array
from pathlib import Path

import pygame

import web


LOGGER = logging.getLogger(__name__)
SFX_DIR = Path(__file__).resolve().parent / "sfx"
MUSIC_FILE_STEM = "theme"
MUSIC_SUFFIXES = (".ogg", ".mp3", ".wav", ".flac")
EFFECT_FILES = {
    "coin": "coin.ogg",
    "jump": "jump.ogg",
    "stomp": "stomp.ogg",
    "win": "win.ogg",
    "click": "click.wav",
    "shot": "shot.ogg",
    "roar": "grizzly_roar.ogg",
}


class Sounds:
    def __init__(self, muted=False, volume=0.8):
        self.available = False
        self.muted = bool(muted)
        self.volume = max(0.0, min(1.0, float(volume)))
        self.ducked = False
        self.sounds = {}
        self.recorded_music = False
        self.music: pygame.mixer.Sound | None = None
        self.music_channel: pygame.mixer.Channel | None = None
        self.base_volumes = {
            "coin": .5, "jump": .7, "stomp": .8, "win": .7, "click": .6, "shot": .9, "roar": .9,
            # Efekty syntezowane (patrz _build_effects).
            "land": .55, "step": .16, "hurt": .7, "explosion": 1.0,
            "empty": .5, "reload": .55, "checkpoint": .75, "stamp": .75, "bank_alarm": .7,
        }
        self.coin_steps = 0
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except pygame.error as exc:
            LOGGER.info("Brak wyjścia audio: %s", exc)
            return

        self.available = True
        pygame.mixer.set_num_channels(max(16, pygame.mixer.get_num_channels()))
        for name, filename in EFFECT_FILES.items():
            try:
                self.sounds[name] = pygame.mixer.Sound(SFX_DIR / filename)
            except (OSError, pygame.error) as exc:
                LOGGER.warning("Nie udało się wczytać dźwięku %s: %s", filename, exc)

        try:
            self.sounds.update(self._build_effects())
            self._build_coin_ladder()
        except pygame.error as exc:
            LOGGER.warning("Nie udało się przygotować efektów dźwiękowych: %s", exc)

        self.recorded_music = self._start_recorded_music()
        if not self.recorded_music:
            self._start_generated_music()
        self._apply_volume()

    def _start_recorded_music(self) -> bool:
        if web.WEB:
            # Przeglądarka gra nagranie sama: bez trzasków i bez obciążania gry.
            return web.start_music(self._music_gain())
        for suffix in MUSIC_SUFFIXES:
            path = SFX_DIR / (MUSIC_FILE_STEM + suffix)
            try:
                if not path.is_file():
                    continue
                pygame.mixer.music.load(path)
                pygame.mixer.music.set_volume(self._music_gain())
                pygame.mixer.music.play(loops=-1)
            except (OSError, pygame.error) as exc:
                pygame.mixer.music.unload()
                LOGGER.warning("Nie udało się odtworzyć nagrania %s: %s", path.name, exc)
            else:
                return True
        return False

    def _start_generated_music(self) -> None:
        try:
            self.music = self._build_music_loop()
            if self.music is not None:
                pygame.mixer.set_reserved(1)
                self.music_channel = pygame.mixer.Channel(0)
                self.music.set_volume(self._music_gain())
                self.music_channel.play(self.music, loops=-1, fade_ms=900)
        except pygame.error as exc:
            LOGGER.warning("Nie udało się odtworzyć muzyki: %s", exc)
            self.music = None
            self.music_channel = None

    @staticmethod
    def _note_frequency(midi_note: int) -> float:
        return 440.0 * (2.0 ** ((midi_note - 69) / 12.0))

    def _build_music_loop(self) -> pygame.mixer.Sound | None:
        """Zbuduj spokojną, zapętloną miniaturę westernową bez pliku audio."""
        mixer_state = pygame.mixer.get_init()
        if mixer_state is None:
            return None
        sample_rate, sample_format, channel_count = mixer_state
        if sample_format != -16 or channel_count not in (1, 2):
            return None

        bpm = 96.0
        beat_seconds = 60.0 / bpm
        melody = (64, None, 67, 69, 71, None, 69, 67, 64, None, 62, 64, 67, 64, None, None)
        bass_roots = (40, 40, 43, 38)
        duration = len(melody) * beat_seconds
        frame_count = int(duration * sample_rate)
        pcm = array("h")

        for frame in range(frame_count):
            t = frame / sample_rate
            beat_position = t / beat_seconds
            beat_index = min(len(melody) - 1, int(beat_position))
            beat_phase = beat_position - beat_index
            value = 0.0

            note = melody[beat_index]
            if note is not None:
                frequency = self._note_frequency(note)
                envelope = min(1.0, beat_phase * 28.0) * math.exp(-4.4 * beat_phase)
                tone = (
                    math.sin(math.tau * frequency * t)
                    + 0.32 * math.sin(math.tau * frequency * 2.0 * t)
                    + 0.11 * math.sin(math.tau * frequency * 3.0 * t)
                )
                value += 0.17 * envelope * tone

            bass_note = bass_roots[(beat_index // 4) % len(bass_roots)]
            bass_frequency = self._note_frequency(bass_note)
            bass_envelope = min(1.0, beat_phase * 18.0) * math.exp(-5.7 * beat_phase)
            value += 0.12 * bass_envelope * math.sin(math.tau * bass_frequency * t)

            # Cichy, galopujący rytm budowany z deterministycznego szumu.
            for hit_at, strength in ((0.0, 0.8), (0.56, 0.45), (0.78, 0.62)):
                since_hit = beat_phase - hit_at
                if 0.0 <= since_hit < 0.12:
                    noise = math.sin(t * 10937.0 + math.sin(t * 719.0) * 5.0)
                    value += 0.025 * strength * math.exp(-34.0 * since_hit) * noise

            edge_fade = min(1.0, t / 0.04, (duration - t) / 0.08)
            sample = int(max(-0.95, min(0.95, value * edge_fade)) * 32767)
            pcm.append(sample)
            if channel_count == 2:
                pcm.append(sample)

        if sys.byteorder != "little":
            pcm.byteswap()
        return pygame.mixer.Sound(buffer=pcm.tobytes())

    def _music_gain(self) -> float:
        if self.muted:
            return 0.0
        return self.volume * (0.08 if self.ducked else 0.20)

    def _apply_volume(self):
        master = 0.0 if self.muted else self.volume
        for key, sound in self.sounds.items():
            sound.set_volume(self.base_volumes.get(key, 1.0) * master)
        if self.recorded_music and web.WEB:
            web.set_music_volume(self._music_gain())
        elif self.recorded_music:
            pygame.mixer.music.set_volume(self._music_gain())
        elif self.music is not None:
            # Głośność należy ustawiać na obiekcie Sound. Kanał podczas fade-in
            # dochodzi do 1.0 i nadpisałby własne ograniczenie głośności.
            self.music.set_volume(self._music_gain())

    def set_volume(self, volume: float):
        self.volume = max(0.0, min(1.0, float(volume)))
        self._apply_volume()

    def set_muted(self, muted: bool):
        self.muted = bool(muted)
        self._apply_volume()

    def set_ducked(self, ducked: bool):
        ducked = bool(ducked)
        if self.ducked != ducked:
            self.ducked = ducked
            self._apply_volume()

    def toggle(self) -> bool:
        self.set_muted(not self.muted)
        return self.muted

    @staticmethod
    def _mixer_format() -> tuple[int, int] | None:
        """(częstotliwość, liczba kanałów), jeśli mikser gra 16-bitowe PCM."""
        mixer_state = pygame.mixer.get_init()
        if mixer_state is None:
            return None
        sample_rate, sample_format, channel_count = mixer_state
        if sample_format != -16 or channel_count not in (1, 2):
            return None
        return sample_rate, channel_count

    def _synth(self, duration: float, sample_fn) -> pygame.mixer.Sound | None:
        """Zbuduj krótki efekt z funkcji ``sample_fn(t, dt) -> float``.

        Wynik jest normalizowany, więc funkcje opisują tylko kształt dźwięku,
        a głośność ustala `base_volumes`.
        """
        mixer_format = self._mixer_format()
        if mixer_format is None:
            return None
        sample_rate, channel_count = mixer_format
        frame_count = max(1, int(duration * sample_rate))
        step = 1.0 / sample_rate
        values = []
        for frame in range(frame_count):
            t = frame * step
            edge_fade = min(1.0, t / 0.003, (duration - t) / 0.012)
            values.append(sample_fn(t, step) * edge_fade)
        peak = max(0.001, max(abs(value) for value in values))
        gain = 0.92 * 32767 / peak
        pcm = array("h")
        for value in values:
            sample = int(value * gain)
            pcm.append(sample)
            if channel_count == 2:
                pcm.append(sample)
        if sys.byteorder != "little":
            pcm.byteswap()
        return pygame.mixer.Sound(buffer=pcm.tobytes())

    def _build_effects(self) -> dict[str, pygame.mixer.Sound]:
        """Syntezuj efekty, których nie ma w plikach: lądowanie, kroki,
        trafienie gracza, wybuch dynamitu, pusty magazynek, przeładowanie
        i checkpoint. Wcześniej zastępował je dźwięk nadepnięcia lub klik."""
        rng = random.Random(1873)

        def noise(cutoff: float, poles: int = 1):
            """Szum po filtrze dolnoprzepustowym (współczynnik 0..1).

            Dwa bieguny tną górę pasma stromiej — potrzebne dla głuchych,
            niskich dźwięków (wybuch, lądowanie, krok), które przy jednym
            biegunie syczały.
            """
            state = [0.0] * poles

            def sample() -> float:
                value = rng.uniform(-1.0, 1.0)
                for index in range(poles):
                    state[index] += cutoff * (value - state[index])
                    value = state[index]
                return value
            return sample

        def sweep(start_hz: float, end_hz: float, seconds: float):
            """Sinus o częstotliwości płynnie zmienianej w czasie."""
            phase = [0.0]

            def sample(t: float, dt: float) -> float:
                k = max(0.0, min(1.0, t / seconds))
                phase[0] += math.tau * (start_hz + (end_hz - start_hz) * k) * dt
                return math.sin(phase[0])
            return sample

        effects = {}

        thud, grit = sweep(120, 52, 0.14), noise(0.07, 2)
        effects["land"] = self._synth(0.17, lambda t, dt: (
            0.85 * thud(t, dt) * math.exp(-24 * t) + 4.0 * grit() * math.exp(-42 * t)
        ))

        scuff, heel = noise(0.09, 2), sweep(170, 110, 0.05)
        effects["step"] = self._synth(0.07, lambda t, dt: (
            4.0 * scuff() * math.exp(-62 * t) + 0.5 * heel(t, dt) * math.exp(-55 * t)
        ))

        yelp, yelp_high, slap = sweep(520, 190, 0.24), sweep(1040, 380, 0.24), noise(0.5)
        effects["hurt"] = self._synth(0.28, lambda t, dt: (
            (0.7 * yelp(t, dt) + 0.22 * yelp_high(t, dt)) * math.exp(-7.5 * t)
            + 0.8 * slap() * math.exp(-48 * t)
        ))

        rumble, crack, boom = noise(0.03, 2), noise(0.4), sweep(84, 34, 0.7)
        effects["explosion"] = self._synth(1.05, lambda t, dt: (
            11.0 * rumble() * math.exp(-3.4 * t)
            + 0.8 * crack() * math.exp(-22 * t)
            + 0.8 * boom(t, dt) * math.exp(-4.6 * t)
        ))

        tick = noise(0.85)

        def empty_click(t: float, dt: float) -> float:
            second = t - 0.034
            value = tick() * math.exp(-320 * t)
            if second >= 0:
                value += 0.55 * tick() * math.exp(-300 * second)
            return value + 0.22 * math.sin(math.tau * 2400 * t) * math.exp(-190 * t)
        effects["empty"] = self._synth(0.075, empty_click)

        latch = noise(0.8)

        def reload_click(t: float, dt: float) -> float:
            second = t - 0.085
            value = 0.8 * latch() * math.exp(-230 * t)
            value += 0.3 * math.sin(math.tau * 1850 * t) * math.exp(-48 * t)
            if second >= 0:
                value += latch() * math.exp(-260 * second)
                value += 0.4 * math.sin(math.tau * 2780 * second) * math.exp(-60 * second)
            return value
        effects["reload"] = self._synth(0.17, reload_click)

        chime_notes = tuple(
            (index * 0.085, self._note_frequency(note))
            for index, note in enumerate((67, 71, 74, 79))
        )

        def chime(t: float, dt: float) -> float:
            value = 0.0
            for starts_at, frequency in chime_notes:
                since = t - starts_at
                if since >= 0:
                    envelope = min(1.0, since * 220.0) * math.exp(-7.5 * since)
                    value += envelope * (
                        math.sin(math.tau * frequency * since)
                        + 0.3 * math.sin(math.tau * frequency * 2.0 * since)
                    )
            return value
        # Przybicie pieczęci „ZŁAPANY” na liście gończym: głuche uderzenie
        # stempla, stuk drewnianego słupa i trzask papieru. Dzwonek odzywa
        # się chwilę później, ciszej — jako nagroda za zapisany postęp.
        stamp_thud, paper_slap, paper_crinkle = sweep(150, 52, 0.09), noise(0.35), noise(0.6)

        def stamp(t: float, dt: float) -> float:
            value = 1.0 * stamp_thud(t, dt) * math.exp(-30 * t)
            value += 0.45 * math.sin(math.tau * 380 * t) * math.exp(-58 * t)
            value += 0.18 * math.sin(math.tau * 770 * t) * math.exp(-90 * t)
            value += 2.4 * paper_slap() * math.exp(-75 * t)
            crinkle = t - 0.045
            if crinkle >= 0:
                value += 0.35 * paper_crinkle() * math.exp(-38 * crinkle)
            return value
        effects["stamp"] = self._synth(0.26, stamp)

        chime_delay = 0.15

        def stamp_then_chime(t: float, dt: float) -> float:
            value = stamp(t, dt) if t < 0.26 else 0.0
            if t >= chime_delay:
                value += 0.28 * chime(t - chime_delay, dt)
            return value
        stamp_thud, paper_slap, paper_crinkle = sweep(150, 52, 0.09), noise(0.35), noise(0.6)
        effects["checkpoint"] = self._synth(0.15 + 0.62, stamp_then_chime)

        def alarm_bell(t: float, _dt: float) -> float:
            since = t % 0.27
            envelope = min(1.0, since * 320) * math.exp(-16 * since)
            return envelope * (0.55 * math.sin(math.tau * 680 * since)
                               + 0.24 * math.sin(math.tau * 1127 * since)
                               + 0.12 * math.sin(math.tau * 1779 * since))

        effects["bank_alarm"] = self._synth(0.81, alarm_bell)

        return {name: sound for name, sound in effects.items() if sound is not None}

    def _build_coin_ladder(self) -> None:
        """Przygotuj monetę w coraz wyższych tonach dla serii zebranych monet."""
        mixer_format = self._mixer_format()
        coin = self.sounds.get("coin")
        if mixer_format is None or coin is None:
            return
        _sample_rate, channel_count = mixer_format
        source = array("h")
        source.frombytes(coin.get_raw())
        if sys.byteorder != "little":
            source.byteswap()
        frame_count = len(source) // channel_count
        if frame_count < 2:
            return
        steps = 0
        for index, semitones in enumerate((2, 4, 5, 7, 9, 11, 12), start=1):
            ratio = 2.0 ** (semitones / 12.0)
            out_frames = int((frame_count - 1) / ratio)
            pitched = array("h")
            for frame in range(out_frames):
                position = frame * ratio
                base = int(position)
                blend = position - base
                for channel in range(channel_count):
                    a = source[base * channel_count + channel]
                    b = source[(base + 1) * channel_count + channel]
                    pitched.append(int(a + (b - a) * blend))
            if sys.byteorder != "little":
                pitched.byteswap()
            name = f"coin{index}"
            self.sounds[name] = pygame.mixer.Sound(buffer=pitched.tobytes())
            self.base_volumes[name] = self.base_volumes["coin"]
            steps = index
        self.coin_steps = steps

    def play(self, name: str, gain: float = 1.0):
        """Odtwórz efekt; `gain` < 1 ścisza pojedyncze odtworzenie."""
        if not self.available or self.muted:
            return
        snd = self.sounds.get(name)
        if snd:
            try:
                channel = snd.play()
                if channel is not None:
                    channel.set_volume(max(0.0, min(1.0, gain)))
            except pygame.error as exc:
                LOGGER.debug("Nie udało się odtworzyć efektu %s: %s", name, exc)

    def _play_first(self, *names: str, gain: float = 1.0):
        """Odtwórz pierwszy dostępny dźwięk z listy (efekt lub zamiennik)."""
        for name in names:
            if name in self.sounds:
                self.play(name, gain)
                return

    def coin(self, streak: int = 0):
        """Moneta; kolejne w krótkiej serii brzmią coraz wyżej."""
        step = min(max(0, int(streak)), self.coin_steps)
        self.play(f"coin{step}" if step else "coin")

    def land(self, impact: float = 1.0):
        self._play_first("land", gain=max(0.0, min(1.0, 0.35 + 0.65 * impact)))

    def step(self):
        # Każdy krok ma nieco inną głośność — seria nie brzmi jak automat.
        self._play_first("step", gain=random.uniform(0.7, 1.0))

    def hurt(self):
        self._play_first("hurt", "stomp")

    def explosion(self):
        self._play_first("explosion", "stomp")

    def checkpoint(self):
        self._play_first("checkpoint", "win")

    def empty(self):
        self._play_first("empty", "click")

    def reload(self):
        self._play_first("reload", "click")

    def roar(self):
        self.play("roar")
