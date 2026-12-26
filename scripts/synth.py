"""Tiny synthesizer for original music and sound effects (needs numpy).

    import synth as s
    m = s.Track(62.2)
    m.pad(0, 6.9, (38, 45, 50, 53), 0.2)      # MIDI notes
    m.kick(0.0, 0.45); m.tick(6.9, 0.07); m.bass(6.9, 38, 0.28, 0.3); m.pluck(23.3, 62, 0.09)
    m.save(path)

Named effects (start time first, vol optional): click, beep, chime, whoosh, impact, alarm, heartbeat,
splash, water, wind, motor, screech, siren, crack. Plus noise, tone and riser for custom ones.
"""
import wave

import numpy as np

SR = 48000


def hz(n):
    return 440.0 * 2 ** ((n - 69) / 12)


class Track:
    def __init__(self, seconds, seed=7):
        self.out = np.zeros(int(seconds * SR))
        self.rng = np.random.default_rng(seed)

    def add(self, start, sig, vol):
        a = int(start * SR)
        if a < len(self.out):
            sig = sig[:len(self.out) - a]
            self.out[a:a + len(sig)] += sig * vol

    @staticmethod
    def t(length):
        return np.arange(int(length * SR)) / SR

    @staticmethod
    def fade(t, attack=0.008, release=0.02):
        return np.clip(np.minimum(t / attack, (t[-1] - t) / release), 0, 1)

    def pad(self, start, end, chord, vol):
        t = self.t(end - start + 0.5)
        sig = sum(np.sin(2 * np.pi * hz(n) * d * t) + 0.25 * np.sin(4 * np.pi * hz(n) * d * t)
                  for n in chord for d in (0.997, 1.003))
        self.add(start, sig / len(chord) * self.fade(t, 0.5, 0.6), vol)

    def bass(self, start, n, length, vol):
        t, f = self.t(length), hz(n)
        sig = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t) + 0.12 * np.sin(6 * np.pi * f * t)
        self.add(start, sig * np.exp(-5 * t) * self.fade(t, 0.008, 0.03), vol)

    def pluck(self, start, n, vol, decay=8.0):
        t, f = self.t(0.5), hz(n)
        sig = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2.01 * f * t) * np.exp(-6 * t)
        self.add(start, sig * np.exp(-decay * t) * self.fade(t, 0.004, 0.05), vol)

    def kick(self, start, vol):
        t = self.t(0.35)
        sig = np.sin(2 * np.pi * (48 * t + 60 * (1 - np.exp(-28 * t)) / 28))
        self.add(start, sig * np.exp(-11 * t) * self.fade(t, 0.002), vol)

    def tick(self, start, vol, length=0.05, decay=90):
        t = self.t(length)
        n = np.diff(self.rng.uniform(-1, 1, len(t) + 1))
        self.add(start, n * np.exp(-decay * t) * self.fade(t, 0.001, 0.005), vol)

    def noise(self, start, length, vol, smooth=40, swell=False):
        """Rumble / wind / hiss: larger smooth = darker."""
        t = self.t(length)
        n = np.convolve(self.rng.uniform(-1, 1, len(t) + smooth - 1), np.ones(smooth) / smooth, "valid")
        env = np.sin(np.pi * t / length) if swell else self.fade(t, 0.05, 0.1)
        self.add(start, n * np.sqrt(smooth) * env, vol)

    def tone(self, start, freq, length, vol):
        t = self.t(length)
        self.add(start, np.sin(2 * np.pi * freq * t) * self.fade(t), vol)

    def riser(self, start, end, f0, f1, vol):
        t = self.t(end - start)
        k = t / t[-1]
        phase = 2 * np.pi * np.cumsum(f0 + (f1 - f0) * k ** 2) / SR
        self.add(start, np.sin(phase) * k ** 2 * self.fade(t, 0.05, 0.04), vol)

    # ---- named effects, so scenes do not rebuild them
    def click(self, start, vol=0.5):
        self.tick(start, vol, 0.035, 160)

    def beep(self, start, vol=0.12, freq=1050, length=0.16):
        self.tone(start, freq, length, vol)

    def chime(self, start, vol=0.12):
        for i, f in enumerate((880, 660)):
            t = self.t(0.6)
            self.add(start + i * 0.18, np.sin(2 * np.pi * f * t) * np.exp(-5 * t) * self.fade(t), vol)

    def whoosh(self, start, length=0.7, vol=0.3):
        self.noise(start, length, vol, smooth=18, swell=True)

    def impact(self, start, vol=0.8):
        self.kick(start, vol)
        t = self.t(0.5)
        n = np.convolve(self.rng.uniform(-1, 1, len(t) + 119), np.ones(120) / 120, "valid")
        self.add(start, n * 8 * np.exp(-9 * t) * self.fade(t, 0.002), vol * 0.6)

    def alarm(self, start, end, vol=0.1):
        for x in np.arange(start, end - 0.3, 0.52):
            for i, f in enumerate((880, 1100, 1320)):
                self.tone(x + i * 0.09, f, 0.08, vol)

    def heartbeat(self, start, end, vol=0.45, every=1.1):
        for x in np.arange(start, end - 0.3, every):
            self.kick(x, vol)
            self.kick(x + 0.22, vol * 0.55)

    def bubble(self, start, vol):
        t = self.t(0.09)
        f0 = self.rng.uniform(300, 900)
        self.add(start, np.sin(2 * np.pi * (f0 * t + 2500 * t * t)) * self.fade(t, 0.01, 0.04), vol)

    def splash(self, start, vol=0.6):
        self.noise(start, 0.9, vol, smooth=6, swell=True)
        for x in self.rng.uniform(0.15, 1.1, 14):
            self.bubble(start + x, vol * 0.3)

    def water(self, start, end, vol=0.2):
        """Water pouring in: low gurgle with bubbles."""
        self.noise(start, end - start, vol, smooth=30)
        for x in self.rng.uniform(start, end - 0.1, int((end - start) * 12)):
            self.bubble(x, vol * 0.5)

    def wind(self, start, end, vol=0.2):
        t = self.t(end - start)
        n = np.convolve(self.rng.uniform(-1, 1, len(t) + 59), np.ones(60) / 60, "valid")
        gust = 0.7 + 0.3 * np.sin(2 * np.pi * 0.35 * t)
        self.add(start, n * 7.7 * gust * self.fade(t, 0.4, 0.4), vol)

    def motor(self, start, end, vol=0.08, freq=190):
        t = self.t(end - start)
        sig = np.sin(2 * np.pi * freq * t) + 0.5 * np.sin(2 * np.pi * freq * 2.02 * t)
        self.add(start, sig * self.fade(t, 0.08, 0.1), vol)

    def screech(self, start, length=0.45, vol=0.25):
        t = self.t(length)
        sig = np.sin(2 * np.pi * (1500 * t - 250 * t * t / length)) + 0.7 * self.rng.uniform(-1, 1, len(t))
        self.add(start, sig * self.fade(t, 0.01, 0.15), vol)

    def siren(self, start, end, vol=0.07):
        t = self.t(end - start)
        phase = 2 * np.pi * 760 * t - 320 * np.cos(2 * np.pi * 0.6 * t)
        self.add(start, np.sin(phase) * self.fade(t, 1.0, 0.02), vol)

    def crack(self, start, vol=0.5):
        """Glass or ice giving way."""
        for x in np.sort(self.rng.uniform(0, 0.35, 12)):
            self.tick(start + x, vol * self.rng.uniform(0.3, 1.0), 0.04, 120)

    def save(self, path, peak=0.85):
        out = self.out * peak / max(1e-9, np.max(np.abs(self.out)))
        with wave.open(path, "wb") as fh:
            fh.setnchannels(1)
            fh.setsampwidth(2)
            fh.setframerate(SR)
            fh.writeframes((out * 32767).astype(np.int16).tobytes())
