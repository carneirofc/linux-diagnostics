"""GPU drivers, display server and desktop session logs."""

from __future__ import annotations

from linux_diagnostics.model import Category
from linux_diagnostics.sources._helpers import cmd, files, journal_grep, user_journal

CATEGORY = Category(
    "graphics",
    "GPU driver (amdgpu/i915/nvidia/nouveau) kernel messages, DRM state, Xorg/Wayland logs, desktop session errors.",
    [
        cmd("gpu-pci", "GPU devices and bound driver", ["sh", "-c", "lspci -nnk | grep -iA3 -E 'vga|3d|display'"]),
        cmd(
            "drm-devices",
            "DRM devices and connectors with status",
            [
                "sh",
                "-c",
                'for c in /sys/class/drm/card*-*; do echo "$c: $(cat $c/status 2>/dev/null) enabled=$(cat $c/enabled 2>/dev/null)"; done; ls -la /dev/dri/',
            ],
        ),
        journal_grep(
            "journal-gpu",
            "Kernel GPU/DRM messages (hangs, resets, mode set failures)",
            r"amdgpu|radeon|i915|xe\b|nouveau|nvidia|nvrm|drm|gpu (hang|reset|fault)|ring .*timeout|flip_done|atomic|\[drm",
            kernel=True,
        ),
        cmd("nvidia-smi", "NVIDIA driver state", ["nvidia-smi", "-q"], optional=True),
        cmd("glxinfo", "OpenGL renderer summary", ["glxinfo", "-B"], optional=True, timeout=20),
        cmd("vulkaninfo", "Vulkan summary", ["vulkaninfo", "--summary"], optional=True, timeout=20),
        files(
            "xorg-log",
            "Xorg logs (system and per-user)",
            ["/var/log/Xorg.*.log", "~/.local/share/xorg/Xorg.*.log"],
            optional=True,
            tail_lines=2000,
        ),
        files("xsession-errors", "Legacy X session error log", ["~/.xsession-errors"], optional=True, tail_lines=500),
        user_journal(
            "journal-user-session", "Desktop session errors (gnome-shell, kwin, sway, hyprland...)", "-p", "warning"
        ),
        journal_grep(
            "journal-display-manager",
            "Display manager and compositor logs",
            r"gdm|sddm|lightdm|ly\b|greetd|gnome-shell|kwin|mutter|sway|hyprland|wayland|xorg|xwayland",
        ),
        cmd(
            "gpu-modules",
            "Loaded GPU modules",
            ["sh", "-c", "lsmod | grep -E '^(amdgpu|radeon|i915|xe|nouveau|nvidia|drm)'"],
        ),
        files(
            "xorg-conf",
            "Xorg configuration",
            ["/etc/X11/xorg.conf", "/etc/X11/xorg.conf.d/*.conf", "/usr/share/X11/xorg.conf.d/*.conf"],
            optional=True,
        ),
        cmd(
            "gpu-power",
            "GPU power/performance state (amdgpu/i915 sysfs)",
            [
                "sh",
                "-c",
                'for c in /sys/class/drm/card?/device; do echo "## $c"; cat $c/power_dpm_force_performance_level $c/power_dpm_state 2>/dev/null; cat $c/gt_cur_freq_mhz $c/gt_max_freq_mhz 2>/dev/null; done',
            ],
            optional=True,
        ),
    ],
)
