from __future__ import annotations

from dataclasses import dataclass
from math import factorial

import numpy as np
from scipy.interpolate import CubicSpline


ISO226_FREQ = np.array(
    [
        20,
        25,
        31.5,
        40,
        50,
        63,
        80,
        100,
        125,
        160,
        200,
        250,
        315,
        400,
        500,
        630,
        800,
        1000,
        1250,
        1600,
        2000,
        2500,
        3150,
        4000,
        5000,
        6300,
        8000,
        10000,
        12500,
    ],
    dtype=np.float64,
)

ISO226_SPL = np.array(
    [
        78.5,
        68.7,
        59.5,
        51.1,
        44.0,
        37.5,
        31.5,
        26.5,
        22.1,
        17.9,
        14.4,
        11.4,
        8.6,
        6.2,
        4.4,
        3.0,
        2.2,
        2.4,
        3.5,
        1.7,
        -1.3,
        -4.2,
        -6.0,
        -5.4,
        -1.5,
        6.0,
        12.6,
        13.9,
        12.3,
    ],
    dtype=np.float64,
)


def interpolated_threshold_of_hearing(frequency_hz: np.ndarray, method: str = "iso226_2003") -> np.ndarray:
    """
    Interpolate threshold of hearing from ISO226:2003 or other models.
    
    Parameters
    ----------
    frequency_hz : np.ndarray
        Frequency values in Hz
    method : str, optional
        Interpolation method: "iso226_2003" (default), "painter_2000", or "none"
    
    Returns
    -------
    np.ndarray
        Threshold of hearing in dB SPL at given frequencies
    """
    method = method.lower()
    if method == "none":
        return np.zeros_like(frequency_hz, dtype=np.float64)
    if method == "painter_2000":
        fk = frequency_hz / 1000.0
        return 3.64 * fk ** (-0.8) - 6.5 * np.exp(-0.6 * (fk - 3.3) ** 2) + 1e-3 * fk ** 4
    if method != "iso226_2003":
        raise ValueError(f"Unsupported method: {method}")

    spline = CubicSpline(ISO226_FREQ, ISO226_SPL, extrapolate=True)
    return spline(frequency_hz)


def _double_factorial(n: int) -> int:
    if n == 0:
        return 1
    if n % 2 == 0:
        return int(np.prod(np.arange(2, n + 1, 2)))
    return int(np.prod(np.arange(1, n + 1, 2)))


def _calculate_center_frequencies(flow: float, fhigh: float) -> tuple[np.ndarray, np.ndarray]:
    bandwidth_erb = 1.0
    erb_limits = 9.2645 * np.sign([flow, fhigh]) * np.log(1 + np.array([flow, fhigh]) * 0.00437)
    erb_range = erb_limits[1] - erb_limits[0]

    n = int(np.floor(erb_range / bandwidth_erb))
    remainder = erb_range - n * bandwidth_erb
    erb_points = erb_limits[0] + np.arange(0, n + 1, dtype=np.float64) * bandwidth_erb + remainder / 2

    center_f = (1.0 / 0.00437) * np.sign(erb_points) * (np.exp(np.abs(erb_points) / 9.2645) - 1)
    bandwidths = 24.7 + center_f / 9.265
    return center_f, bandwidths


def gammatone_filter_response(flow: float, fhigh: float, frequency_hz: np.ndarray) -> np.ndarray:
    """
    Compute Gammatone filterbank magnitude response.
    
    Generates ERB-spaced 4th-order Gammatone filters as per van de Par et al. (2005).
    
    Parameters
    ----------
    flow : float
        Lower frequency bound in Hz
    fhigh : float
        Upper frequency bound in Hz
    frequency_hz : np.ndarray
        Frequency vector in Hz (1D array)
    
    Returns
    -------
    np.ndarray
        Magnitude response of shape (len(frequency_hz), num_channels)
    """
    filter_order = 4
    center_frequencies, bandwidths = _calculate_center_frequencies(flow, fhigh)

    k = (2 ** (filter_order - 1) * factorial(filter_order - 1)) / (
        np.pi * _double_factorial(2 * filter_order - 3)
    )

    f = np.repeat(frequency_hz.reshape(-1, 1), repeats=len(center_frequencies), axis=1)
    cf = np.repeat(center_frequencies.reshape(1, -1), repeats=f.shape[0], axis=0)
    bw = np.repeat(bandwidths.reshape(1, -1), repeats=f.shape[0], axis=0)

    return (1 + ((f - cf) / (k * bw)) ** 2) ** (-filter_order / 2)


@dataclass
class PerceptualModel:
    """
    Perceptual audio weighting and detectability model.
    
    Based on:
    van de Par, S., Kohlrausch, A., Heusdens, R., Jensen, J., & Jensen, S. H. (2005).
    A Perceptual Model for Sinusoidal Audio Coding Based on Spectral Integration.
    EURASIP Journal on Applied Signal Processing, 9, 1292–1304.
    
    Attributes
    ----------
    block_size : int
        Number of samples per analysis block (must be even)
    fs : int
        Sampling rate in Hz
    fullscale_pressure_db_spl : float
        Pressure in dB SPL corresponding to digital full scale (default 94 dB)
    """
    block_size: int
    fs: int
    fullscale_pressure_db_spl: float = 94.0

    def __post_init__(self) -> None:
        if self.block_size % 2 != 0:
            raise ValueError("Block size is expected to be even")

        self.fullscale_pressure_pa = (10 ** (self.fullscale_pressure_db_spl / 20.0)) * 20e-6
        self.frequency = np.arange(0, self.fs / 2 + self.fs / self.block_size, self.fs / self.block_size)

        threshold_db = interpolated_threshold_of_hearing(self.frequency, method="iso226_2003")
        threshold_pa = (10 ** (threshold_db / 20.0)) * 20e-6
        threshold_digital = threshold_pa / self.fullscale_pressure_pa

        self.outer_middle_ear_mag = 1.0 / threshold_digital
        self.filterbank_mag = gammatone_filter_response(0.0, self.fs / 2.0, self.frequency)
        self.number_of_channels = self.filterbank_mag.shape[1]
        self.channel_freq_mag = self.outer_middle_ear_mag[:, None] * self.filterbank_mag

        self.leff = min(self.block_size / self.fs * (1.0 / 0.3), 1.0)
        self.cs, self.ca = self._compute_calibration_constants()
        self.squared_weighting_curve = np.zeros(self.block_size // 2 + 1, dtype=np.float64)

    def _compute_calibration_constants(self) -> tuple[float, float]:
        a52 = np.sqrt(2) * (10 ** (52 / 20.0)) * 20e-6 / self.fullscale_pressure_pa
        a70 = np.sqrt(2) * (10 ** (70 / 20.0)) * 20e-6 / self.fullscale_pressure_pa

        f_idx = int(np.floor(self.block_size / 48))
        cal_freq = self.frequency[f_idx]

        t = np.arange(0, self.block_size / self.fs, 1 / self.fs)
        sine52 = a52 * np.sin(2 * np.pi * cal_freq * t)
        sine70 = a70 * np.sin(2 * np.pi * cal_freq * t)

        spec52 = np.sqrt(2) / self.block_size * np.fft.fft(sine52, n=self.block_size)
        spec70 = np.sqrt(2) / self.block_size * np.fft.fft(sine70, n=self.block_size)

        s52 = np.abs(spec52[f_idx])
        s70 = np.abs(spec70[f_idx])

        k = np.sum(self.filterbank_mag[f_idx, :] ** 2) * self.leff
        k52 = self.channel_freq_mag[f_idx, :] ** 2 * s52**2
        k70 = self.channel_freq_mag[f_idx, :] ** 2 * s70**2

        def fun(x: float) -> float:
            return self.leff * np.sum(k52 / (k70 + x * k)) - (1.0 / x)

        x_neg = 1e-1
        x_pos = 200.0
        if fun(x_pos) < 0:
            x_pos = 1000.0

        if np.sign(fun(x_neg)) == np.sign(fun(x_pos)):
            raise RuntimeError("Initialization of bisection method failed")

        tolerance = 1e-6
        max_iterations = 1000
        x_mid = 0.0
        for _ in range(max_iterations):
            x_mid = (x_pos + x_neg) / 2.0
            f_mid = fun(x_mid)
            if f_mid == 0 or (x_pos - x_neg) / 2.0 < tolerance:
                break
            if np.sign(f_mid) == np.sign(fun(x_neg)):
                x_neg = x_mid
            else:
                x_pos = x_mid

        if abs(fun(x_mid)) > 1e-3:
            raise RuntimeError("Bisection residual too high")

        cs = float(x_mid)
        ca = float(x_mid * k)
        return cs, ca

    def determine_squared_weighting_curve(self, input_block: np.ndarray) -> None:
        """
        Determine the squared weighting curve for a given input signal.
        
        Parameters
        ----------
        input_block : np.ndarray
            Input audio signal (must have length block_size)
        """
        if input_block.shape[0] != self.block_size:
            raise ValueError("input_block size does not match block_size")

        if np.iscomplexobj(input_block):
            block_spectrum = input_block
        else:
            block_spectrum = np.sqrt(2) / self.block_size * np.fft.fft(input_block)

        spectrum = np.abs(block_spectrum[: self.block_size // 2 + 1])[:, None]
        masker_power = np.sum((self.channel_freq_mag * spectrum) ** 2, axis=0)

        self.squared_weighting_curve = self.cs * self.leff * np.sum(
            self.channel_freq_mag**2 / (masker_power[None, :] + self.ca),
            axis=1,
        )

    def get_squared_masking_curve(self) -> np.ndarray:
        """
        Get the squared masking curve computed from the last weighting curve.
        
        Returns
        -------
        np.ndarray
            Squared masking threshold curve
        """
        return 1.0 / self.squared_weighting_curve

    def evaluate_detectability(self, test_signal: np.ndarray) -> float:
        """
        Evaluate detectability of a test signal relative to the masking curve.
        
        Parameters
        ----------
        test_signal : np.ndarray
            Test signal (must have length block_size)
        
        Returns
        -------
        float
            Detectability metric (summed across all frequency bands)
        """
        if test_signal.shape[0] != self.block_size:
            raise ValueError("test_signal size does not match block_size")

        tmp_spectrum = np.sqrt(2) / self.block_size * np.fft.fft(test_signal)
        test_sq = np.abs(tmp_spectrum[: self.block_size // 2 + 1]) ** 2

        # Match MATLAB behavior: skip DC bin in detectability sum.
        detectability = float(np.sum(self.squared_weighting_curve[1:] * test_sq[1:]))
        return detectability
