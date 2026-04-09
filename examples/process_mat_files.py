"""Example: MATLAB .mat file processing."""

import numpy as np
import scipy.io as sio
from pathlib import Path

from controlmethods import PerceptualModel

# Load MATLAB problem pair
mat_dir = Path(__file__).parent.parent / "tests" / "fixtures"
input_path = mat_dir / "input_problem2.mat"
pred_path = mat_dir / "pred_v1.mat"

if not input_path.exists():
    print(f"Test fixtures not found. Create test files at: {mat_dir}")
    exit(1)

# Load signals
input_data = sio.loadmat(input_path)
pred_data = sio.loadmat(pred_path)

# Extract first variable (skip __xxx__ keys)
input_signal = next(v for k, v in input_data.items() if not k.startswith("__")).squeeze().astype("float64")
pred_signal = next(v for k, v in pred_data.items() if not k.startswith("__")).squeeze().astype("float64")

# Fit to block
block_size = 1024
if len(input_signal) > block_size:
    input_signal = input_signal[:block_size]
if len(pred_signal) > block_size:
    pred_signal = pred_signal[:block_size]

# Pad if needed
if len(input_signal) < block_size:
    input_signal = np.pad(input_signal, (0, block_size - len(input_signal)))
if len(pred_signal) < block_size:
    pred_signal = np.pad(pred_signal, (0, block_size - len(pred_signal)))

# Compute detectability
fs = 44100
model = PerceptualModel(block_size=block_size, fs=fs)
model.determine_squared_weighting_curve(input_signal)
detectability = model.evaluate_detectability(pred_signal - input_signal)

print(f"Input peak: {np.max(np.abs(input_signal)):.6f}")
print(f"Pred peak: {np.max(np.abs(pred_signal)):.6f}")
print(f"Detectability: {detectability:.6f}")
