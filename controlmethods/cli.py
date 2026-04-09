"""Command-line interface for controlmethods."""

import argparse
import json
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import scipy.io as sio
import soundfile as sf

from controlmethods.perceptual_model import PerceptualModel, interpolated_threshold_of_hearing, ISO226_FREQ


def _load_vector_from_mat(path: Path) -> tuple[str, np.ndarray]:
    """Load a vector from MATLAB .mat file."""
    data = sio.loadmat(path)
    keys = [k for k in data.keys() if not k.startswith("__")]
    if not keys:
        raise ValueError(f"No data variables in {path}")

    key = keys[0]
    arr = np.asarray(data[key], dtype=np.float64).squeeze()
    if arr.ndim != 1:
        raise ValueError(f"Expected 1D signal in {path}, got shape {arr.shape}")
    return key, arr


def _fit_block(x: np.ndarray, block_size: int) -> np.ndarray:
    """Fit or pad signal to block size."""
    if x.shape[0] > block_size:
        return x[:block_size].copy()
    if x.shape[0] < block_size:
        y = np.zeros(block_size, dtype=np.float64)
        y[: x.shape[0]] = x
        return y
    return x.copy()


def _db_spl_peak(x: np.ndarray, calibration_db_spl: float = 94.0) -> float:
    """Compute peak level in dB SPL."""
    peak = float(np.max(np.abs(x)))
    if peak <= 0:
        return float("-inf")
    return 20.0 * np.log10(peak) + calibration_db_spl


def _save_report(path: Path, payload: dict) -> None:
    """Save JSON report."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def main() -> None:
    """Run detectability analysis on MAT problem pairs."""
    parser = argparse.ArgumentParser(
        description="Compute detectability metrics using perceptual model"
    )
    parser.add_argument("--input-mat", type=str, default="input_problem2.mat", help="Input MAT file")
    parser.add_argument("--pred-mat", type=str, default="pred_v1.mat", help="Prediction MAT file")
    parser.add_argument("--fs", type=int, default=44100, help="Sampling rate")
    parser.add_argument("--block-size", type=int, default=1024, help="Block size")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path.cwd() / "outputs",
        help="Output directory",
    )
    args = parser.parse_args()

    input_path = Path(args.input_mat)
    pred_path = Path(args.pred_mat)

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    if not pred_path.exists():
        raise FileNotFoundError(f"Prediction file not found: {pred_path}")

    timings = {}
    out_dir = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    # Step 1: Load problem pair
    t0 = time.perf_counter()
    input_key, input_signal = _load_vector_from_mat(input_path)
    pred_key, pred_signal = _load_vector_from_mat(pred_path)

    input_block = _fit_block(input_signal, args.block_size)
    pred_block = _fit_block(pred_signal, args.block_size)
    diff_block = input_block - pred_block

    step1 = {
        "input_file": args.input_mat,
        "input_var": input_key,
        "pred_file": args.pred_mat,
        "pred_var": pred_key,
        "fs": args.fs,
        "block_size": args.block_size,
    }
    timings["step1_load"] = time.perf_counter() - t0

    # Step 2: Compute detectability
    t0 = time.perf_counter()
    pmodel = PerceptualModel(block_size=args.block_size, fs=args.fs)
    pmodel.determine_squared_weighting_curve(input_block)
    detectability = pmodel.evaluate_detectability(diff_block)

    squared_masking_curve = pmodel.get_squared_masking_curve()
    step2 = {
        "detectability": float(detectability),
        "input_peak_db_spl": float(_db_spl_peak(input_block)),
        "pred_peak_db_spl": float(_db_spl_peak(pred_block)),
        "diff_peak_db_spl": float(_db_spl_peak(diff_block)),
    }
    timings["step2_detectability"] = time.perf_counter() - t0

    # Step 3: Generate plots
    t0 = time.perf_counter()
    freq = np.arange(0, args.fs / 2 + args.fs / args.block_size, args.fs / args.block_size)

    plt.figure(figsize=(12, 4))
    plt.plot(input_block, label="input", linewidth=1.0)
    plt.plot(pred_block, label="pred", linewidth=1.0)
    plt.plot(diff_block, label="difference", linewidth=1.0)
    plt.title("Waveforms")
    plt.xlabel("Sample")
    plt.ylabel("Amplitude")
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()
    waveform_png = out_dir / "waveforms.png"
    plt.savefig(waveform_png, dpi=140)
    plt.close()

    spec_diff = np.fft.fft(diff_block, n=args.block_size)
    mag_diff = np.abs(spec_diff[: args.block_size // 2 + 1]) / (args.block_size / 2)
    
    pref = 20e-6
    full_scale_pa = 1.0
    pressure_diff = np.maximum(mag_diff * full_scale_pa, 1e-20)
    db_diff = 20 * np.log10(pressure_diff / pref)

    iso_th = interpolated_threshold_of_hearing(ISO226_FREQ)

    plt.figure(figsize=(10, 5))
    plt.semilogx(freq[1:], db_diff[1:], label="difference spectrum", linewidth=1.0)
    plt.semilogx(ISO226_FREQ, iso_th, "o", label="ISO226 threshold", markersize=4)
    plt.xlim([20, 15000])
    plt.ylim([-10, 100])
    plt.xlabel("Frequency [Hz]")
    plt.ylabel("SPL [dB]")
    plt.title("Spectrum vs threshold")
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()
    spectrum_png = out_dir / "spectrum_threshold.png"
    plt.savefig(spectrum_png, dpi=140)
    plt.close()

    masking_db = 10 * np.log10(np.maximum(squared_masking_curve, 1e-30) / (20e-6) ** 2)
    test_sq = np.abs(np.sqrt(2) / args.block_size * np.fft.fft(diff_block))[: args.block_size // 2 + 1] ** 2
    test_db = 10 * np.log10(np.maximum(test_sq, 1e-30) / (20e-6) ** 2)

    plt.figure(figsize=(10, 5))
    plt.semilogx(freq[1:], masking_db[1:], "o", markersize=3, label="masking curve")
    plt.semilogx(freq[1:], test_db[1:], "x", markersize=3, label="test spectrum")
    plt.xlim([20, 20000])
    plt.ylim([0, 100])
    plt.xlabel("Frequency [Hz]")
    plt.ylabel("Sound pressure level [dB SPL]")
    plt.title(f"Detectability = {detectability:.4f}")
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()
    detectability_png = out_dir / "detectability_curve.png"
    plt.savefig(detectability_png, dpi=140)
    plt.close()

    step3 = {
        "plots": {
            "waveforms": str(waveform_png),
            "spectrum": str(spectrum_png),
            "detectability_curve": str(detectability_png),
        }
    }
    timings["step3_plotting"] = time.perf_counter() - t0

    report = {
        "analysis": {
            "input_file": args.input_mat,
            "pred_file": args.pred_mat,
        },
        "results": step2,
        "plots": step3["plots"],
        "timings": timings,
    }

    report_path = out_dir / "report.json"
    _save_report(report_path, report)

    print(f"Detectability: {detectability:.6f}")
    print(f"Report: {report_path}")
    for k, v in timings.items():
        print(f"  {k}: {v:.3f}s")


if __name__ == "__main__":
    main()
