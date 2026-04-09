"""Test perceptual model implementation against MATLAB reference."""

import numpy as np
import pytest

from controlmethods import (
    PerceptualModel,
    interpolated_threshold_of_hearing,
    ISO226_FREQ,
    ISO226_SPL,
)


def test_iso226_interpolation():
    """Test ISO226:2003 threshold interpolation accuracy."""
    test_freqs = np.array([1000.0, 4000.0, 8000.0])
    expected = np.array([2.4, -5.4, 12.6])
    
    result = interpolated_threshold_of_hearing(test_freqs, method="iso226_2003")
    assert np.allclose(result, expected, atol=0.01)


def test_model_initialization():
    """Test perceptual model initialization."""
    model = PerceptualModel(block_size=1024, fs=44100, fullscale_pressure_db_spl=94.0)
    
    assert model.block_size == 1024
    assert model.fs == 44100
    assert model.number_of_channels > 0
    assert len(model.frequency) == 513


def test_model_even_block_size():
    """Test that odd block sizes raise an error."""
    with pytest.raises(ValueError):
        PerceptualModel(block_size=1023, fs=44100)


def test_detectability_computation():
    """Test basic detectability computation."""
    block_size = 1024
    fs = 44100
    
    # Create test signals
    t = np.arange(block_size) / fs
    input_signal = np.sin(2 * np.pi * 1000 * t)
    pred_signal = 0.95 * input_signal
    
    model = PerceptualModel(block_size=block_size, fs=fs)
    model.determine_squared_weighting_curve(input_signal)
    
    diff = input_signal - pred_signal
    detectability = model.evaluate_detectability(diff)
    
    assert detectability >= 0
    assert isinstance(detectability, float)


def test_weighting_curve_shape():
    """Test that weighting curve has correct shape."""
    model = PerceptualModel(block_size=1024, fs=44100)
    
    signal = np.random.randn(1024)
    model.determine_squared_weighting_curve(signal)
    
    curve = model.get_squared_masking_curve()
    assert len(curve) == 513


def test_masking_increases_with_signal_level():
    """Test that masking envelope increases with signal level."""
    block_size = 1024
    fs = 44100
    t = np.arange(block_size) / fs
    
    # Create two signals with different levels
    freq = 1000.0
    signal_low = 0.1 * np.sin(2 * np.pi * freq * t)
    signal_high = 0.5 * np.sin(2 * np.pi * freq * t)
    
    model1 = PerceptualModel(block_size=block_size, fs=fs)
    model1.determine_squared_weighting_curve(signal_low)
    curve_low = model1.get_squared_masking_curve()
    
    model2 = PerceptualModel(block_size=block_size, fs=fs)
    model2.determine_squared_weighting_curve(signal_high)
    curve_high = model2.get_squared_masking_curve()
    
    # Masking should increase with signal level (curve values decrease)
    assert np.mean(curve_high) < np.mean(curve_low)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
