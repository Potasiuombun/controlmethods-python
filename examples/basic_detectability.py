"""Example: Basic detectability computation."""

import numpy as np

from controlmethods import PerceptualModel

# Parameters
block_size = 1024
fs = 44100
calibration_db_spl = 94.0

# Create test signals
t = np.arange(block_size) / fs
# Input: 1 kHz sine at 80 dB SPL
a_80 = np.sqrt(2) * 10 ** (80 / 20.0) * 20e-6
input_signal = a_80 * np.sin(2 * np.pi * 1000 * t)

# Prediction: slight amplitude variation
predicted_signal = 0.95 * input_signal

# Compute detectability
model = PerceptualModel(block_size=block_size, fs=fs, fullscale_pressure_db_spl=calibration_db_spl)
model.determine_squared_weighting_curve(input_signal)

diff_signal = input_signal - predicted_signal
detectability = model.evaluate_detectability(diff_signal)

print(f"Input level: {np.max(np.abs(input_signal)) * (10**(calibration_db_spl/20.0)) * 20e-6:.2e} Pa")
print(f"Detectability: {detectability:.6f}")
