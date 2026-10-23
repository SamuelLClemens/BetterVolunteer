"""The position a phone sends with a check-in: checked against the geofence in the request and never stored."""

from django import forms
from django.core.exceptions import ValidationError


class Reading:
    """A position as the phone reported it. It lives for the length of one request."""

    __slots__ = ("accuracy", "lat", "lng")

    def __init__(self, lat, lng, accuracy):
        self.lat, self.lng, self.accuracy = lat, lng, accuracy


class PositionForm(forms.Form):
    """Latitude, longitude and accuracy (metres) from the browser; all empty when the person shared nothing."""

    lat = forms.FloatField(required=False, min_value=-90, max_value=90)
    lng = forms.FloatField(required=False, min_value=-180, max_value=180)
    accuracy = forms.FloatField(required=False, min_value=0, max_value=1_000_000)

    def clean(self):
        data = super().clean()
        if (data.get("lat") is None) != (data.get("lng") is None):
            raise ValidationError("A position needs both latitude and longitude.")
        return data

    def reading(self):
        """The position, or None when none was shared or the values were not a real position."""
        if not self.is_valid() or self.cleaned_data["lat"] is None:
            return None
        data = self.cleaned_data
        return Reading(data["lat"], data["lng"], data["accuracy"])
