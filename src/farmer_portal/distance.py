from __future__ import annotations

import math
from decimal import Decimal, InvalidOperation
from numbers import Real


_EARTH_RADIUS_KM = 6371.0088


def validate_coordinates(latitude: object, longitude: object) -> tuple[float, float]:
    values = []
    for value, name in ((latitude, "latitude"), (longitude, "longitude")):
        if isinstance(value, bool):
            raise ValueError(f"{name} must be a finite number.")
        try:
            if isinstance(value, str):
                number = float(Decimal(value.strip()))
            elif isinstance(value, (Real, Decimal)):
                number = float(value)
            else:
                raise ValueError
        except (InvalidOperation, OverflowError, TypeError, ValueError) as error:
            raise ValueError(f"{name} must be a finite number.") from error
        if not math.isfinite(number):
            raise ValueError(f"{name} must be a finite number.")
        values.append(number)

    latitude_value, longitude_value = values
    if not -90 <= latitude_value <= 90:
        raise ValueError("latitude must be between -90 and 90 degrees.")
    if not -180 <= longitude_value <= 180:
        raise ValueError("longitude must be between -180 and 180 degrees.")
    return latitude_value, longitude_value


def haversine_km(
    origin: tuple[object, object],
    destination: tuple[object, object],
) -> float:
    if (
        not isinstance(origin, (tuple, list))
        or len(origin) != 2
        or not isinstance(destination, (tuple, list))
        or len(destination) != 2
    ):
        raise ValueError("Coordinates must be latitude-longitude pairs.")

    latitude_1, longitude_1 = validate_coordinates(*origin)
    latitude_2, longitude_2 = validate_coordinates(*destination)

    latitude_delta = math.radians(latitude_2 - latitude_1)
    longitude_delta = math.radians(longitude_2 - longitude_1)
    haversine = (
        math.sin(latitude_delta / 2) ** 2
        + math.cos(math.radians(latitude_1))
        * math.cos(math.radians(latitude_2))
        * math.sin(longitude_delta / 2) ** 2
    )
    haversine = min(1.0, max(0.0, haversine))
    central_angle = 2 * math.atan2(
        math.sqrt(haversine),
        math.sqrt(1 - haversine),
    )
    return _EARTH_RADIUS_KM * central_angle
