from datetime import timedelta

from django.utils import timezone
from rest_framework import serializers

from .services.geometry import haversine_miles

MAX_DAYS_AHEAD = 7  # forecasts run 10 days; this leaves room for a multi-day trip
MAX_MINUTES_IN_PAST = 60  # "now" from a form can be a little stale by the time it is submitted
MAX_LOAD_LB = 80_000
INTERVAL_CHOICES = (10, 25, 50)


class PlaceSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90, max_value=90)
    lon = serializers.FloatField(min_value=-180, max_value=180)
    label = serializers.CharField(required=False, allow_blank=True, max_length=200)


class PlanTripSerializer(serializers.Serializer):
    origin = PlaceSerializer()
    destination = PlaceSerializer()
    departure = serializers.DateTimeField(help_text="ISO 8601 with a time zone, e.g. 2026-12-05T06:00:00-06:00")
    load_lb = serializers.IntegerField(min_value=0, max_value=MAX_LOAD_LB)
    interval_miles = serializers.ChoiceField(choices=INTERVAL_CHOICES, default=25)

    def validate_departure(self, value):
        now = timezone.now()
        if value < now - timedelta(minutes=MAX_MINUTES_IN_PAST):
            raise serializers.ValidationError("Departure can't be more than an hour in the past.")
        if value > now + timedelta(days=MAX_DAYS_AHEAD):
            raise serializers.ValidationError(f"Departure must be within {MAX_DAYS_AHEAD} days; forecasts don't reach further.")
        return value

    def validate(self, data):
        origin, destination = data["origin"], data["destination"]
        if haversine_miles((origin["lat"], origin["lon"]), (destination["lat"], destination["lon"])) < 1:
            raise serializers.ValidationError({"destination": "Destination must be at least a mile from the origin."})
        return data
