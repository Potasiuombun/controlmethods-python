"""Example: Masking curve visualization."""

import matplotlib.pyplot as plt
import numpy as np

from controlmethods import PerceptualModel

# Create test signal: swept sine from 100 Hz to 10 kHz
fs = 44100
block_size = 4096
t = np.arange(block_size) / fs
freq_start, freq_end = 100, 10000
chirp_signal = np.sin(2 * np.pi * (freq_start + (freq_end - freq_start) * t / t[-1]) * t)

# Normalize to 70 dB SPL
a70 = np.sqrt(2) * 10 ** (70 / 20.0) * 20e-6
chirp_signal = a70 * chirp_signal / np.sqrt(np.mean(chirp_signal**2))

# Compute masking envelope
model = PerceptualModel(block_size=block_size, fs=fs)
model.determine_squared_weighting_curve(chirp_signal)
masking_curve = model.get_squared_masking_curve()

# Plot
freq = np.arange(len(masking_curve)) * fs / block_size
masking_db = 10 * np.log10(masking_curve / (20e-6) ** 2)

plt.figure(figsize=(12, 6))
plt.semilogx(freq, masking_db, linewidth=2)
plt.xlim([20, 20000])
plt.ylim([-10, 120])
plt.xlabel("Frequency [Hz]")
plt.ylabel("Masking Threshold [dB SPL]")
plt.title("Perceptual Masking Envelope (Swept Sine Input)")
plt.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig("masking_curve_example.png", dpi=150)
print("Saved: masking_curve_example.png")
