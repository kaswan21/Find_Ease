"""
Google Maps Service

Handles communication with Google Maps Places API for location discovery.
Includes error handling, response normalization, and async support.
"""

import httpx
import logging
from typing import List, Dict, Optional
from app.config import settings
from app.schemas.location import LocationResult

# ============================================================================
# Logging Configuration
# ============================================================================

logger = logging.getLogger(__name__)


# ============================================================================
# Constants
# ============================================================================

# Google Maps API endpoints
GOOGLE_PLACES_NEARBY_API = "https://maps.googleapis.com/maps/api/place/nearbysearch/json"
GOOGLE_PLACES_DETAILS_API = "https://maps.googleapis.com/maps/api/place/details/json"

# Request timeout in seconds
API_TIMEOUT = 10

# Maximum results per request
MAX_RESULTS = 20

# Type mapping for place types to Google Maps types
PLACE_TYPE_MAPPING = {
    "restaurant": "restaurant",
    "cafe": "cafe",
    "bar": "bar",
    "hospital": "hospital",
    "doctor": "doctor",
    "pharmacy": "pharmacy",
    "park": "park",
    "museum": "museum",
    "hotel": "lodging",
    "gym": "gym",
    "bank": "bank",
    "atm": "atm",
    "grocery": "grocery_or_supermarket",
    "school": "school",
    "university": "university",
}


# ============================================================================
# Error Classes
# ============================================================================

class GoogleMapsAPIError(Exception):
    """Base exception for Google Maps API errors"""
    pass


class GoogleMapsAPIKeyError(GoogleMapsAPIError):
    """Exception raised when API key is missing or invalid"""
    pass


class GoogleMapsAPITimeoutError(GoogleMapsAPIError):
    """Exception raised when API request times out"""
    pass


class GoogleMapsAPIInvalidRequestError(GoogleMapsAPIError):
    """Exception raised for invalid API requests"""
    pass


# ============================================================================
# Google Maps Service
# ============================================================================

class GoogleMapsService:
    """
    Service for interacting with Google Maps Places API.
    
    Provides async methods to search for nearby places, handle errors,
    and normalize API responses.
    
    Attributes:
        api_key: Google Maps API key from configuration
        timeout: Request timeout in seconds
        base_url: Base URL for API calls
    """
    
    def __init__(self):
        """Initialize service with configuration from settings"""
        self.api_key = settings.google_maps_api_key
        self.timeout = API_TIMEOUT
        self.base_url = GOOGLE_PLACES_NEARBY_API
        
        # Validate API key is configured
        if not self.api_key:
            logger.warning(
                "Google Maps API key not configured. "
                "Location search will not be available."
            )
    
    # ========================================================================
    # Main Search Methods
    # ========================================================================
    
    async def search_nearby_places(
        self,
        latitude: float,
        longitude: float,
        place_type: str,
        radius: int = 5,
    ) -> List[LocationResult]:
        """
        Search for nearby places using Google Maps Places API.
        
        Args:
            latitude (float): Search center latitude
            longitude (float): Search center longitude
            place_type (str): Type of place to search (e.g., 'restaurant')
            radius (int): Search radius in kilometers (default: 5)
        
        Returns:
            List[LocationResult]: List of normalized location results
        
        Raises:
            GoogleMapsAPIKeyError: If API key is not configured
            GoogleMapsAPITimeoutError: If request times out
            GoogleMapsAPIError: For other API errors
        
        Examples:
            >>> service = GoogleMapsService()
            >>> results = await service.search_nearby_places(
            ...     latitude=40.7128,
            ...     longitude=-74.0060,
            ...     place_type="restaurant",
            ...     radius=5
            ... )
        """
        
        # Validate API key is set
        if not self.api_key:
            raise GoogleMapsAPIKeyError(
                "Google Maps API key is not configured. "
                "Set GOOGLE_MAPS_API_KEY in environment variables."
            )
        
        # Normalize place type
        normalized_type = self._normalize_place_type(place_type)
        
        # Convert radius from km to meters (Google API expects meters)
        radius_meters = radius * 1000
        
        # Prepare request parameters
        params = {
            "location": f"{latitude},{longitude}",
            "radius": radius_meters,
            "type": normalized_type,
            "key": self.api_key,
            "fields": "place_id,name,geometry,rating,types,formatted_address",
        }
        
        try:
            # Make async request to Google API
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                logger.debug(
                    f"Requesting nearby places for {place_type} "
                    f"at ({latitude}, {longitude})"
                )
                
                response = await client.get(
                    self.base_url,
                    params=params,
                )
                
                # Check response status
                response.raise_for_status()
                
                # Parse JSON response
                data = response.json()
                
                # Check for API errors in response
                if data.get("status") != "OK":
                    error_message = data.get("error_message", "Unknown error")
                    logger.error(
                        f"Google Maps API error ({data.get('status')}): "
                        f"{error_message}"
                    )
                    raise GoogleMapsAPIError(
                        f"API returned error: {data.get('status')} - {error_message}"
                    )
                
                # Normalize and return results
                results = await self._normalize_results(data.get("results", []))
                logger.info(
                    f"Found {len(results)} places for {place_type} "
                    f"near ({latitude}, {longitude})"
                )
                return results
        
        except httpx.TimeoutException as e:
            logger.error(f"Google Maps API request timed out after {self.timeout}s")
            raise GoogleMapsAPITimeoutError(
                f"Request timed out after {self.timeout} seconds"
            ) from e
        
        except httpx.HTTPError as e:
            logger.error(f"HTTP error during Google Maps API request: {str(e)}")
            raise GoogleMapsAPIError(
                f"HTTP error: {str(e)}"
            ) from e
        
        except Exception as e:
            logger.error(f"Unexpected error during Google Maps API request: {str(e)}")
            raise GoogleMapsAPIError(
                f"Unexpected error: {str(e)}"
            ) from e
    
    # ========================================================================
    # Response Normalization
    # ========================================================================
    
    async def _normalize_results(
        self,
        results: List[Dict]
    ) -> List[LocationResult]:
        """
        Normalize Google Maps API results to LocationResult schema.
        
        Args:
            results (List[Dict]): Raw results from Google Maps API
        
        Returns:
            List[LocationResult]: Normalized location results
        """
        normalized = []
        
        for result in results[:MAX_RESULTS]:
            try:
                location_result = self._normalize_place(result)
                normalized.append(location_result)
            except (KeyError, TypeError, ValueError) as e:
                logger.warning(
                    f"Failed to normalize place result: {str(e)}"
                )
                continue
        
        return normalized
    
    def _normalize_place(self, place_data: Dict) -> LocationResult:
        """
        Convert a single Google Maps place to LocationResult schema.
        
        Args:
            place_data (Dict): Raw place data from Google Maps API
        
        Returns:
            LocationResult: Normalized location result
        
        Raises:
            KeyError: If required fields are missing
            ValueError: If data is invalid
        """
        # Extract geometry
        geometry = place_data.get("geometry", {})
        location = geometry.get("location", {})
        
        latitude = location.get("lat")
        longitude = location.get("lng")
        
        if latitude is None or longitude is None:
            raise ValueError("Missing latitude or longitude in place data")
        
        # Create normalized result
        return LocationResult(
            id=hash(place_data.get("place_id", "")),
            name=place_data.get("name", "Unknown"),
            latitude=latitude,
            longitude=longitude,
            place_type=place_data.get("types", ["unknown"])[0],
            address=place_data.get("formatted_address", ""),
            distance=0.0,  # Will be calculated by caller if needed
            rating=place_data.get("rating"),
        )
    
    # ========================================================================
    # Helper Methods
    # ========================================================================
    
    @staticmethod
    def _normalize_place_type(place_type: str) -> str:
        """
        Normalize place type to Google Maps API acceptable value.
        
        Args:
            place_type (str): User-provided place type
        
        Returns:
            str: Normalized place type for Google Maps API
        
        Examples:
            >>> GoogleMapsService._normalize_place_type("restaurant")
            "restaurant"
            >>> GoogleMapsService._normalize_place_type("hotel")
            "lodging"
        """
        normalized = place_type.lower().strip()
        return PLACE_TYPE_MAPPING.get(normalized, normalized)
    
    @staticmethod
    def _mask_api_key(api_key: str, show_chars: int = 4) -> str:
        """
        Mask API key for safe logging and error messages.
        
        Args:
            api_key (str): Full API key
            show_chars (int): Number of characters to show (default: 4)
        
        Returns:
            str: Masked API key
        
        Examples:
            >>> masked = GoogleMapsService._mask_api_key("AIzaSyD1234567890abcdef", 4)
            >>> print(masked)
            AIza****67890abcdef
        """
        if len(api_key) <= show_chars * 2:
            return "*" * len(api_key)
        
        return (
            api_key[:show_chars] +
            "*" * (len(api_key) - show_chars * 2) +
            api_key[-show_chars:]
        )


# ============================================================================
# Service Instance
# ============================================================================

# Create singleton instance for use throughout the application
google_maps_service = GoogleMapsService()
