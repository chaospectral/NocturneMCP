"""Scaler Intelligence Engine (SIE): plans music with the Nocturne engines and puts it into an open Scaler 3.4.

Layers: task (what is wanted) -> planning (music) -> adapter (Scaler UI / MIDI) -> readback -> verify.
Nothing here writes to Scaler's binaries, presets (.s3p) or licence data; only operations a user can do in the
plugin's own window are used, and every change is read back through Scaler's own MIDI export.
"""
from .task import ScalerTask, Status, parse_prompt  # noqa: F401
