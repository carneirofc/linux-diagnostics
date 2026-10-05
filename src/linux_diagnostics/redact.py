"""Best-effort redaction of identifiers that are rarely needed for diagnosis."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass

_MAC = re.compile(r"\b([0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}):[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}:[0-9A-Fa-f]{2}\b")
_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_IPV6 = re.compile(r"(?<![\w:.])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?![\w:])")
_SERIAL = re.compile(r"(?i)((?:serial(?: number)?|iSerial\s+\d+|ID_SERIAL(?:_SHORT)?|SN)\s*[:=]\s*)(\S+)")
_SSID = re.compile(r"(?i)\b(E?SSID\s*[:=]?\s*)(\"[^\"\n]*\"|\S+)")


@dataclass(frozen=True)
class Redactor:
    """Replace MACs, public IPs, serial numbers, SSIDs, hostname and home path."""

    hostname: str
    username: str

    def __call__(self, text: str) -> str:
        text = _MAC.sub(r"\1:xx:xx:xx", text)
        text = _IPV4.sub(self._ipv4, text)
        text = _IPV6.sub(self._ipv6, text)
        text = _SERIAL.sub(r"\1<redacted>", text)
        text = _SSID.sub(r"\1<ssid>", text)
        if self.username:
            text = text.replace(f"/home/{self.username}", "/home/<user>")
        if self.hostname:
            text = re.sub(rf"\b{re.escape(self.hostname)}\b", "<host>", text)
        return text

    @staticmethod
    def _ipv4(match: re.Match[str]) -> str:
        try:
            addr = ipaddress.IPv4Address(match.group(0))
        except ValueError:
            return match.group(0)
        if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_multicast:
            return match.group(0)
        return "<ipv4>"

    @staticmethod
    def _ipv6(match: re.Match[str]) -> str:
        try:
            addr = ipaddress.IPv6Address(match.group(0))
        except ValueError:
            return match.group(0)
        if addr.is_global:
            return "<ipv6>"
        return match.group(0)
