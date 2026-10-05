"""Audio stack: ALSA, PipeWire/PulseAudio, kernel snd modules."""

from __future__ import annotations

from linux_diagnostics.model import Category
from linux_diagnostics.sources._helpers import cmd, files, journal_grep, user_journal

CATEGORY = Category(
    "audio",
    "Sound cards, PipeWire/WirePlumber/PulseAudio state and logs, ALSA, kernel snd messages.",
    [
        cmd("aplay", "ALSA playback devices", ["aplay", "-l"], optional=True),
        cmd("arecord", "ALSA capture devices", ["arecord", "-l"], optional=True),
        files("asound-cards", "Kernel sound cards", ["/proc/asound/cards", "/proc/asound/modules"], optional=True),
        cmd("wpctl", "PipeWire/WirePlumber object tree", ["wpctl", "status"], optional=True),
        cmd("pactl-info", "PulseAudio/PipeWire server info", ["pactl", "info"], optional=True),
        cmd(
            "pactl-sinks",
            "Sinks and sources with state",
            ["sh", "-c", "pactl list short sinks; echo; pactl list short sources; echo; pactl list short cards"],
            optional=True,
        ),
        cmd(
            "pw-services",
            "User audio daemon states",
            [
                "systemctl",
                "--user",
                "--no-pager",
                "status",
                "pipewire.service",
                "pipewire-pulse.service",
                "wireplumber.service",
                "pulseaudio.service",
            ],
            optional=True,
            ok_codes=(0, 3, 4),
        ),
        user_journal(
            "journal-user-audio",
            "PipeWire / WirePlumber / PulseAudio log",
            "-u",
            "pipewire.service",
            "-u",
            "pipewire-pulse.service",
            "-u",
            "wireplumber.service",
            "-u",
            "pulseaudio.service",
        ),
        journal_grep(
            "journal-audio-kernel",
            "Kernel audio driver messages",
            r"snd_|snd-|hda|sof-audio|alsa|codec|hdaudio",
            kernel=True,
        ),
        cmd("audio-modules", "Loaded sound modules", ["sh", "-c", "lsmod | grep -E '^snd'"]),
    ],
)
