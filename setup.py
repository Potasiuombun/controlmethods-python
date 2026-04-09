#!/usr/bin/env python
"""Setup script for controlmethods-python."""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

with open("requirements.txt", "r", encoding="utf-8") as fh:
    requirements = [line.strip() for line in fh if line.strip() and not line.startswith("#")]

setup(
    name="controlmethods-python",
    version="0.1.0",
    author="Tudor",
    description="Pure-Python implementation of perceptual control methods for audio processing",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/tudorhind/controlmethods-python",
    packages=find_packages(include=["controlmethods", "controlmethods.*"]),
    classifiers=[
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Intended Audience :: Developers",
        "Intended Audience :: Science/Research",
        "Topic :: Multimedia :: Sound/Audio",
        "Topic :: Scientific/Engineering :: Physics",
    ],
    python_requires=">=3.9",
    install_requires=requirements,
    extras_require={
        "dev": [
            "pytest>=7.0",
            "black>=22.0",
            "mypy>=0.900",
        ]
    },
    entry_points={
        "console_scripts": [
            "controlmethods=controlmethods.cli:main",
        ]
    },
)
