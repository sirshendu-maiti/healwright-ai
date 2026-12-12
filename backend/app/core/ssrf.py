from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from app.core.config import get_settings


class UnsafeURLError(ValueError):
    pass


BLOCKED_SCHEMES = {"file", "ftp", "gopher", "javascript", "data"}
METADATA_IPS = {"169.254.169.254", "100.100.100.200"}


def validate_target_url(url: str) -> str:
    """Validate URL format and guard against SSRF and dangerous schemes."""
    if not url or not isinstance(url, str):
        raise UnsafeURLError("Target URL is required.")

    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in {"http", "https"} or parsed.scheme.lower() in BLOCKED_SCHEMES:
        raise UnsafeURLError("Only http:// and https:// URLs are permitted.")

    if not parsed.hostname:
        raise UnsafeURLError("URL must contain a valid hostname.")

    hostname = parsed.hostname.lower()
    settings = get_settings()

    # Always block cloud metadata endpoints
    if hostname in METADATA_IPS or hostname == "metadata.google.internal":
        raise UnsafeURLError("Access to cloud metadata endpoints is forbidden.")

    # Resolve IP if possible to prevent DNS-rebinding/SSRF to internal ranges when disabled
    try:
        addr_info = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
        for item in addr_info:
            ip_str = item[4][0]
            ip_obj = ipaddress.ip_address(ip_str)
            if str(ip_obj) in METADATA_IPS or ip_obj.is_link_local:
                raise UnsafeURLError("Link-local or metadata IP addresses are forbidden.")
            if not settings.ALLOW_PRIVATE_NETWORK_TARGETS:
                if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_reserved or ip_obj.is_multicast:
                    raise UnsafeURLError(f"Private or loopback IP address '{ip_obj}' is blocked by policy.")
    except socket.gaierror:
        # Host may be unreachable at validation time; allow format check to pass for later connectivity check
        pass

    return url.strip()
