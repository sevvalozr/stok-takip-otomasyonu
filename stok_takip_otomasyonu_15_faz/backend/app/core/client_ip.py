from ipaddress import IPv4Address, IPv6Address, ip_address
from typing import Annotated

from fastapi import Depends, Request
from starlette.types import Scope

IpAddress = IPv4Address | IPv6Address


def client_ip(scope: Scope) -> IpAddress | None:
    """Bağlantının gerçek adresi; istemcinin yazabildiği X-Forwarded-For okunmaz."""
    try:
        address = ip_address(scope["client"][0])
    except (KeyError, TypeError, ValueError):
        return None
    if isinstance(address, IPv6Address) and address.ipv4_mapped:
        return address.ipv4_mapped
    return address


async def _request_ip(request: Request) -> IpAddress | None:
    return client_ip(request.scope)


ClientIp = Annotated[IpAddress | None, Depends(_request_ip)]
