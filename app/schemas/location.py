"""
Location Search Schemas

Pydantic models for request/response validation and OpenAPI documentation.
Includes input validation, type hints, and comprehensive error messages.
"""

from typing import List, Optional
from pydantic import BaseModel, Field, validator
from datetime import datetime


# ============================================================================
# Request Schema
# ============================================================================

class LocationSearchRequest(BaseModel):
    """
    Request schema for location search.
    
    Validates geographic coordinates, search parameters, and radius.
    Used for API endpoint input validation.
    
    Attributes:
        latitude: Geographic latitude (-90 to 90)
        longitude: Geographic longitude (-180 to 180)
        place_type: Category of places to search for (e.g., 'restaurant')
        radius: Search radius in kilometers (1 to 50)
    """
    
    latitude: float = Field(
        ...,
        ge=-90.0,
        le=90.0,
        description="Geographic latitude coordinate between -90 and 90"
    )
    
    longitude: float = Field(
        ...,
        ge=-180.0,
        le=180.0,
        description="Geographic longitude coordinate between -180 and 180"
    )
    
    place_type: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Type/category of place to search (e.g., 'restaurant', 'hospital', 'park')"
    )
    
    radius: int = Field(
        default=5,
        ge=1,
        le=50,
        description="Search radius in kilometers (1 to 50 km)"
    )
    
    # ========================================================================
    # Validators
    # ========================================================================
    
    @validator("place_type")
    def validate_place_type(cls, v: str) -> str:
        """
        Validate place_type format and content.
        
        Args:
            v: Place type string
            
        Returns:
            str: Normalized place type (lowercase, stripped)
            
        Raises:
            ValueError: If place_type is invalid
        """
        # Strip whitespace and convert to lowercase
        v = v.strip().lower()
        
        # Check for valid characters (alphanumeric and hyphens only)
        if not v.replace("-", "").replace("_", "").isalnum():
            raise ValueError(
                "place_type can only contain alphanumeric characters, hyphens, and underscores"
            )
        
        return v
    
    # ========================================================================
    # Pydantic Configuration
    # ========================================================================
    
    class Config:
        """Pydantic model configuration"""
        json_schema_extra = {
            "example": {
                "latitude": 40.7128,
                "longitude": -74.0060,
                "place_type": "restaurant",
                "radius": 5
            }
        }


# ============================================================================
# Response Schema - Single Location Result
# ============================================================================

class LocationResult(BaseModel):
    """
    Single location result from search.
    
    Represents a place found in the search results.
    
    Attributes:
        id: Unique identifier for the location
        name: Name of the place
        latitude: Geographic latitude
        longitude: Geographic longitude
        place_type: Type/category of place
        address: Full address of the place
        distance: Distance from search center in kilometers
        rating: Place rating (0-5 stars)
    """
    
    id: int = Field(
        ...,
        description="Unique identifier for the location"
    )
    
    name: str = Field(
        ...,
        min_length=1,
        max_length=255,
        description="Name of the place"
    )
    
    latitude: float = Field(
        ...,
        ge=-90.0,
        le=90.0,
        description="Geographic latitude coordinate"
    )
    
    longitude: float = Field(
        ...,
        ge=-180.0,
        le=180.0,
        description="Geographic longitude coordinate"
    )
    
    place_type: str = Field(
        ...,
        description="Type/category of the place"
    )
    
    address: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Full address of the place"
    )
    
    distance: float = Field(
        ...,
        ge=0.0,
        description="Distance from search center in kilometers"
    )
    
    rating: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=5.0,
        description="Place rating from 0 to 5 stars (optional)"
    )
    
    # ========================================================================
    # Pydantic Configuration
    # ========================================================================
    
    class Config:
        """Pydantic model configuration"""
        json_schema_extra = {
            "example": {
                "id": 1,
                "name": "The Grand Central Oyster Bar",
                "latitude": 40.7527,
                "longitude": -73.9772,
                "place_type": "restaurant",
                "address": "89 E 42nd St, New York, NY 10017",
                "distance": 0.5,
                "rating": 4.2
            }
        }


# ============================================================================
# Response Schema - Search Results
# ============================================================================

class LocationSearchResponse(BaseModel):
    """
    Complete response for location search.
    
    Contains search metadata, results, and pagination info.
    
    Attributes:
        success: Whether the search was successful
        message: Human-readable message about the search
        search_center: Geographic center of the search (lat, lon)
        search_radius: Radius used for the search in kilometers
        total_results: Total number of results found
        results: List of location results
        timestamp: When the search was performed
    """
    
    success: bool = Field(
        ...,
        description="Whether the search request was processed successfully"
    )
    
    message: str = Field(
        ...,
        description="Human-readable message about the search result"
    )
    
    search_center: dict = Field(
        ...,
        description="Geographic center of the search [latitude, longitude]"
    )
    
    search_radius: int = Field(
        ...,
        ge=1,
        le=50,
        description="Search radius used in kilometers"
    )
    
    total_results: int = Field(
        default=0,
        ge=0,
        description="Total number of results found"
    )
    
    results: List[LocationResult] = Field(
        default=[],
        description="List of location results"
    )
    
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="ISO 8601 timestamp when search was performed"
    )
    
    # ========================================================================
    # Pydantic Configuration
    # ========================================================================
    
    class Config:
        """Pydantic model configuration"""
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Found 3 restaurants near your location",
                "search_center": {
                    "latitude": 40.7128,
                    "longitude": -74.0060
                },
                "search_radius": 5,
                "total_results": 3,
                "results": [
                    {
                        "id": 1,
                        "name": "The Grand Central Oyster Bar",
                        "latitude": 40.7527,
                        "longitude": -73.9772,
                        "place_type": "restaurant",
                        "address": "89 E 42nd St, New York, NY 10017",
                        "distance": 0.5,
                        "rating": 4.2
                    }
                ],
                "timestamp": "2024-01-15T10:30:00Z"
            }
        }
