"""Forecasts how far a market moves in the next hour, 4 hours and day from 15-minute bars."""

from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _version

try:
    __version__ = _version("market-range-forecaster")
except PackageNotFoundError:
    __version__ = "0.0.0+source"
