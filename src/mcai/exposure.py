"""Public IP classification helpers."""

import re


def is_public_ip(ip):
    ip = (ip or "").strip()
    if not re.match(r"^\d+\.\d+\.\d+\.\d+$", ip):
        return False
    if ip.startswith(("10.", "192.168.", "169.254.", "127.")):
        return False
    if ip.startswith("172."):
        try:
            return not 16 <= int(ip.split(".")[1]) <= 31
        except (ValueError, IndexError):
            return False
    if ip.startswith("100."):
        try:
            return not 64 <= int(ip.split(".")[1]) <= 127
        except (ValueError, IndexError):
            return False
    return True


def row_public_ips(row):
    return [x for x in re.split(r"[,\s]+", row.get("ips", "") or "") if is_public_ip(x)]
