from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute


async def reject_unknown_query(request: Request) -> None:
    """Query tanımlamayan uç noktalara gönderilen parametreleri reddeder.

    Query kullanan uç noktalar StrictRequest modeli almalıdır; fazlasını o model reddeder.
    """
    route = request.scope.get("route")
    if isinstance(route, APIRoute) and not route.dependant.query_params:
        errors = [
            {"type": "extra_forbidden", "loc": ("query", name), "msg": "Tanımsız parametre"}
            for name in request.query_params
        ]
        if errors:
            raise RequestValidationError(errors)
