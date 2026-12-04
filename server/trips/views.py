from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response


@api_view(["GET"])
def health(request: Request) -> Response:
    """Cheap endpoint for uptime checks and for waking the free Render instance."""
    return Response({"status": "ok"})
