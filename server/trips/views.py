from dataclasses import asdict

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from .clients import ExternalServiceError
from .clients.tomtom import search_places
from .serializers import PlanTripSerializer
from .services.planner import TripRequest, get_trip_plan

MIN_QUERY_LENGTH = 3
MAX_QUERY_LENGTH = 100


@api_view(["GET"])
def health(request: Request) -> Response:
    """Cheap endpoint for uptime checks and for waking the free Render instance."""
    return Response({"status": "ok"})


class PlanTripView(APIView):
    """POST a trip; get three scored routes, checkpoints, a recommendation and a 0-48 h heatmap."""

    throttle_scope = "plan"

    def post(self, request: Request) -> Response:
        serializer = PlanTripSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        trip = TripRequest(
            origin=(data["origin"]["lat"], data["origin"]["lon"]),
            destination=(data["destination"]["lat"], data["destination"]["lon"]),
            departure=data["departure"],
            load_lb=data["load_lb"],
            interval_miles=data["interval_miles"],
        )
        try:
            return Response(get_trip_plan(trip))
        except ExternalServiceError as error:
            return Response({"detail": error.message}, status=error.status)


class PlacesView(APIView):
    """GET ?q=... for origin/destination autocomplete."""

    throttle_scope = "places"

    def get(self, request: Request) -> Response:
        query = request.query_params.get("q", "").strip()
        if len(query) > MAX_QUERY_LENGTH:
            return Response({"detail": "Search text is too long."}, status=status.HTTP_400_BAD_REQUEST)
        if len(query) < MIN_QUERY_LENGTH:
            return Response({"results": []})  # too short to be useful; saves search quota
        try:
            places = search_places(query)
        except ExternalServiceError as error:
            return Response({"detail": error.message}, status=error.status)
        return Response({"results": [asdict(place) for place in places]})
