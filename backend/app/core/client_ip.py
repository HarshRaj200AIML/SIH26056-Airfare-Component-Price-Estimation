"""Client identity behind reverse proxies.

The application sits behind an edge proxy and a same-origin nginx in every documented deployment
(Caddy -> nginx -> uvicorn). The TCP peer of the API process is therefore a proxy, and the real
client is only in ``X-Forwarded-For`` — a header any client can send. This module is the single place
that decides whether that header may be believed.

Rules (all enforced here, not in the route handlers):

* With no configured trusted proxy, the TCP peer address **is** the client and the forwarded header
  is ignored. That is the safe default for a directly exposed process.
* When the TCP peer is a configured trusted proxy, the ``X-Forwarded-For`` list is walked from the
  **right**, skipping trusted proxy addresses. The first address that is not a configured proxy is
  the client. Walking from the right is what makes a forged prefix harmless: a client that sends
  ``X-Forwarded-For: 1.2.3.4`` only prepends an entry, and the real address appended by the outermost
  proxy stays to the right of it.
* A malformed chain (empty entry, non-IP, or a hop that is not parseable) is never partially trusted:
  resolution falls back to the TCP peer.
* ``*``, ``0.0.0.0/0`` and ``::/0`` are rejected at configuration time. Trusting every address would
  turn the rate limiter back into a client-controlled value.

This is defence against header spoofing inside the application. It does not replace a network policy
that keeps the API port unreachable except from the proxy.
"""

from __future__ import annotations

import ipaddress
from collections.abc import Iterable, Sequence

#: Entries that would make the forwarded header client-controlled. Refused, never normalised.
WILDCARD_PROXY_TOKENS = frozenset({"*", "0.0.0.0/0", "::/0"})

#: Upper bound on how much of a forwarded chain is inspected. A longer header is truncated to the
#: right-most entries (the ones the nearest proxies appended), so the header cannot be used as a
#: cheap CPU/memory amplifier.
MAX_FORWARDED_HOPS = 16


def parse_trusted_proxies(values: Iterable[str] | None) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    """Parse IP addresses / CIDR blocks into networks, rejecting nonsense and wildcards."""
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
    for raw in values or ():
        text = str(raw).strip()
        if not text:
            continue
        if text in WILDCARD_PROXY_TOKENS:
            raise ValueError(
                f"TRUSTED_PROXY_IPS entry {text!r} trusts every address, which makes "
                "X-Forwarded-For client-controlled. List the proxy addresses or CIDR blocks instead."
            )
        try:
            networks.append(ipaddress.ip_network(text, strict=False))
        except ValueError as exc:
            raise ValueError(
                f"TRUSTED_PROXY_IPS entry {text!r} is not an IP address or CIDR block"
            ) from exc
    return tuple(networks)


def _address(value: str | None) -> ipaddress.IPv4Address | ipaddress.IPv6Address | None:
    if not value:
        return None
    try:
        return ipaddress.ip_address(str(value).strip())
    except ValueError:
        return None


def is_trusted_proxy(
    address: ipaddress.IPv4Address | ipaddress.IPv6Address | None,
    networks: Sequence[ipaddress.IPv4Network | ipaddress.IPv6Network],
) -> bool:
    if address is None:
        return False
    # A v4 address can never be inside a v6 network (and vice versa); comparing across versions
    # raises TypeError in the stdlib, so filter on version first.
    return any(
        address.version == network.version and address in network for network in networks
    )


def resolve_client_ip(
    peer_ip: str | None,
    forwarded_for: str | None,
    networks: Sequence[ipaddress.IPv4Network | ipaddress.IPv6Network],
) -> str:
    """Return the address that may be used as this client's identity (rate-limit bucket, log line)."""
    peer = _address(peer_ip)
    if peer is None:
        # No usable peer information: one explicit bucket rather than a per-header one.
        return "unknown"
    if not networks or not is_trusted_proxy(peer, networks):
        return str(peer)

    raw = (forwarded_for or "").strip()
    if not raw:
        return str(peer)

    hops = [hop.strip() for hop in raw.split(",")]
    if len(hops) > MAX_FORWARDED_HOPS:
        hops = hops[-MAX_FORWARDED_HOPS:]

    client = str(peer)
    for hop in reversed(hops):
        address = _address(hop)
        if address is None:
            # Malformed chain: do not guess a position, use the peer we actually connected to.
            return str(peer)
        if not is_trusted_proxy(address, networks):
            return str(address)
        client = str(address)
    # Every hop was a trusted proxy (an internal caller): fall back to the left-most known hop.
    return client
