from __future__ import annotations

from linux_diagnostics.redact import Redactor


def test_redacts_identifiers() -> None:
    r = Redactor(hostname="myhost", username="alice")
    text = (
        "link/ether aa:bb:cc:dd:ee:ff host myhost /home/alice/x\n"
        "inet 192.168.1.5 peer 8.8.8.8 inet6 2a00:1450:4001::1 fe80::1\n"
        "Serial Number: ABC123 SSID: HomeNet\n"
    )
    out = r(text)
    assert "aa:bb:cc:xx:xx:xx" in out
    assert "<host>" in out and "myhost" not in out
    assert "/home/<user>" in out
    assert "192.168.1.5" in out  # private kept
    assert "8.8.8.8" not in out and "<ipv4>" in out
    assert "2a00:1450:4001::1" not in out and "fe80::1" in out
    assert "ABC123" not in out
    assert "HomeNet" not in out
