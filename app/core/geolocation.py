"""
Geolocation Utilities

Provides geographic calculation functions for location-based services,
including distance calculations and coordinate validation.
"""

from typing import Tuple
import math


# ============================================================================
# Constants
# ============================================================================

# Earth's mean radius in meters
EARTH_RADIUS_METERS = 6371000

# Earth's mean radius in kilometers
EARTH_RADIUS_KM = 6371


# ============================================================================
# Distance Calculation
# ============================================================================

def calculate_distance(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    unit: str = "meters"
) -> float:
    """
    Calculate the great-circle distance between two points on Earth.
    
    Uses the Haversine formula to calculate the shortest distance between
    two geographic coordinates on a sphere. This is the most accurate method
    for distances up to several kilometers.
    
    The Haversine formula:
    a = sin²(Δφ/2) + cos(φ1) * cos(φ2) * sin²(Δλ/2)
    c = 2 * atan2(√a, √(1−a))
    d = R * c
    
    where:
    - φ is latitude in radians
    - λ is longitude in radians
    - R is Earth's radius
    
    Args:
        lat1 (float): Latitude of first point in degrees (-90 to 90)
        lon1 (float): Longitude of first point in degrees (-180 to 180)
        lat2 (float): Latitude of second point in degrees (-90 to 90)
        lon2 (float): Longitude of second point in degrees (-180 to 180)
        unit (str): Unit of measurement. Options: 'meters', 'kilometers', 'miles'
                   Defaults to 'meters'
    
    Returns:
        float: Distance between the two points in the specified unit
    
    Raises:
        ValueError: If unit is not a supported value
        TypeError: If coordinates are not numeric
    
    Examples:
        >>> # Distance between New York and Los Angeles
        >>> distance_m = calculate_distance(40.7128, -74.0060, 34.0522, -118.2437)
        >>> print(f"{distance_m:,.0f} meters")
        3944408 meters
        
        >>> # Get distance in kilometers
        >>> distance_km = calculate_distance(40.7128, -74.0060, 34.0522, -118.2437, unit="kilometers")
        >>> print(f"{distance_km:,.1f} km")
        3944.4 km
        
        >>> # Get distance in miles
        >>> distance_mi = calculate_distance(40.7128, -74.0060, 34.0522, -118.2437, unit="miles")
        >>> print(f"{distance_mi:,.1f} miles")
        2451.5 miles
    """
    
    # ========================================================================
    # Input Validation
    # ========================================================================
    
    # Validate unit parameter
    valid_units = {"meters", "kilometers", "miles", "m", "km", "mi"}
    if unit.lower() not in valid_units:
        raise ValueError(
            f"Unit must be one of {valid_units}, got '{unit}'"
        )
    
    # Normalize unit abbreviations
    unit = unit.lower()
    if unit == "m":
        unit = "meters"
    elif unit == "km":
        unit = "kilometers"
    elif unit == "mi":
        unit = "miles"
    
    # Validate coordinate types
    try:
        lat1 = float(lat1)
        lon1 = float(lon1)
        lat2 = float(lat2)
        lon2 = float(lon2)
    except (TypeError, ValueError) as e:
        raise TypeError(
            f"All coordinates must be numeric values. Got: "
            f"lat1={type(lat1).__name__}, lon1={type(lon1).__name__}, "
            f"lat2={type(lat2).__name__}, lon2={type(lon2).__name__}"
        ) from e
    
    # Validate coordinate ranges
    if not (-90 <= lat1 <= 90):
        raise ValueError(f"lat1 must be between -90 and 90, got {lat1}")
    if not (-180 <= lon1 <= 180):
        raise ValueError(f"lon1 must be between -180 and 180, got {lon1}")
    if not (-90 <= lat2 <= 90):
        raise ValueError(f"lat2 must be between -90 and 90, got {lat2}")
    if not (-180 <= lon2 <= 180):
        raise ValueError(f"lon2 must be between -180 and 180, got {lon2}")
    
    # ========================================================================
    # Convert degrees to radians
    # ========================================================================
    
    lat1_rad = math.radians(lat1)
    lon1_rad = math.radians(lon1)
    lat2_rad = math.radians(lat2)
    lon2_rad = math.radians(lon2)
    
    # ========================================================================
    # Haversine Formula Implementation
    # ========================================================================
    
    # Calculate differences
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    
    # Haversine formula
    a = (
        math.sin(dlat / 2) ** 2 +
        math.cos(lat1_rad) * math.cos(lat2_rad) * math.sin(dlon / 2) ** 2
    )
    
    # Calculate central angle
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    
    # Calculate distance in meters
    distance_meters = EARTH_RADIUS_METERS * c
    
    # ========================================================================
    # Convert to requested unit
    # ========================================================================
    
    if unit == "kilometers":
        return distance_meters / 1000
    elif unit == "miles":
        return distance_meters / 1609.344
    else:  # meters
        return distance_meters


# ============================================================================
# Utility Functions
# ============================================================================

def validate_coordinates(latitude: float, longitude: float) -> bool:
    """
    Validate geographic coordinates are within valid ranges.
    
    Args:
        latitude (float): Latitude value (-90 to 90)
        longitude (float): Longitude value (-180 to 180)
    
    Returns:
        bool: True if coordinates are valid, False otherwise
    
    Examples:
        >>> validate_coordinates(40.7128, -74.0060)
        True
        >>> validate_coordinates(91, -74.0060)
        False
    """
    try:
        lat = float(latitude)
        lon = float(longitude)
        return -90 <= lat <= 90 and -180 <= lon <= 180
    except (TypeError, ValueError):
        return False


def get_bounding_box(
    center_lat: float,
    center_lon: float,
    radius_km: float
) -> Tuple[float, float, float, float]:
    """
    Get bounding box (min_lat, min_lon, max_lat, max_lon) for a circle.
    
    Useful for geographic database queries to find points within a radius.
    Note: This is an approximation using a square bounding box.
    
    Args:
        center_lat (float): Center latitude in degrees
        center_lon (float): Center longitude in degrees
        radius_km (float): Radius in kilometers
    
    Returns:
        Tuple[float, float, float, float]: (min_lat, min_lon, max_lat, max_lon)
    
    Examples:
        >>> bbox = get_bounding_box(40.7128, -74.0060, 5)
        >>> print(f"Bounding box: {bbox}")
    """
    # Approximate conversion: 1 degree latitude ≈ 111 km
    lat_delta = radius_km / 111.0
    
    # Longitude varies by latitude
    lon_delta = radius_km / (111.0 * math.cos(math.radians(center_lat)))
    
    return (
        center_lat - lat_delta,  # min_lat
        center_lon - lon_delta,  # min_lon
        center_lat + lat_delta,  # max_lat
        center_lon + lon_delta,  # max_lon
    )
