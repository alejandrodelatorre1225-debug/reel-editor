"""Short sound effects made from scratch with numpy, so there is nothing to license. story.py mixes them under the voice."""
import numpy as np
from reel import SR

rng = np.random.default_rng(7)
T = lambda d: np.arange(int(d * SR)) / SR


def noise(d, lo, hi):
    n = int(d * SR)
    x, f = np.fft.rfft(rng.standard_normal(n)), np.fft.rfftfreq(n, 1 / SR)
    x[(f < lo) | (f > hi)] = 0
    x = np.fft.irfft(x, n)
    return x / np.abs(x).max()


def slide(a, b, d, k=6):
    return np.sin(2 * np.pi * np.cumsum(b + (a - b) * np.exp(-k * T(d) / d)) / SR)


def bell(f, d=0.6):
    return sum(g * np.sin(2 * np.pi * f * m * T(d)) * np.exp(-8 * m ** 0.5 * T(d)) for m, g in ((1, 1), (2.76, 0.4)))


def pop(): return slide(420, 960, 0.08, 3) * np.exp(-34 * T(0.08)) * 0.5
def whoosh(): return noise(0.35, 400, 5000) * np.sin(np.pi * (T(0.35) / 0.35) ** 0.8) ** 2 * 0.5
def boom(): return slide(170, 50, 0.7) * np.exp(-6 * T(0.7)) + noise(0.7, 30, 900) * np.exp(-25 * T(0.7)) * 0.5
def ding(): return bell(1760) * 0.5
def cash(): return np.concatenate([bell(2350, 0.11), bell(3130, 0.8)]) * 0.5
def buzz(): return np.sign(np.sin(2 * np.pi * 110 * T(0.4))) * np.minimum(1, (0.4 - T(0.4)) / 0.05) * 0.25
def cricket(): return np.sin(2 * np.pi * 4300 * T(0.9)) * (np.sin(2 * np.pi * 26 * T(0.9)) > 0.1) * (np.sin(2 * np.pi * 2.3 * T(0.9)) > -0.2) * 0.25
def click(): return noise(0.03, 1500, 9000) * np.exp(-150 * T(0.03)) * 0.7
def riser(): return (noise(0.9, 500, 6000) * 0.5 + slide(170, 700, 0.9, -3) * 0.3) * (T(0.9) / 0.9) ** 2 * 0.7
def trombone(): return np.concatenate([np.tanh(3 * np.sin(2 * np.pi * f * T(d) + 0.4 * np.sin(2 * np.pi * 6 * T(d)))) * np.minimum(1, (d - T(d)) / 0.05) * np.minimum(1, T(d) / 0.02)
                                       for f, d in ((233, .2), (220, .2), (208, .2), (196, .55))]) * 0.3
def boing(): return np.sin(2 * np.pi * np.cumsum(260 + 210 * np.sin(2 * np.pi * 9 * T(0.55)) * np.exp(-5 * T(0.55))) / SR) * np.exp(-6 * T(0.55)) * 0.6
