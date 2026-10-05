"""Registry of diagnostic categories."""

from __future__ import annotations

from linux_diagnostics.model import Category
from linux_diagnostics.sources import (
    audio,
    bluetooth,
    firewall,
    graphics,
    hardware,
    kernel,
    logs,
    network,
    nfs,
    packages,
    power,
    security,
    services,
    storage,
    system,
)

CATEGORIES: tuple[Category, ...] = (
    system.CATEGORY,
    kernel.CATEGORY,
    hardware.CATEGORY,
    services.CATEGORY,
    bluetooth.CATEGORY,
    nfs.CATEGORY,
    network.CATEGORY,
    firewall.CATEGORY,
    storage.CATEGORY,
    graphics.CATEGORY,
    audio.CATEGORY,
    power.CATEGORY,
    packages.CATEGORY,
    security.CATEGORY,
    logs.CATEGORY,
)


def by_name() -> dict[str, Category]:
    return {c.name: c for c in CATEGORIES}
