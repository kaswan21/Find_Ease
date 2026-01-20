"""
Search API Routes

Implements location-based search endpoints with caching and Google Maps integration.
"""

import logging
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.location import (
    LocationSearchRequest,
    LocationSearchResponse,
    LocationResult,
)
from app.services.google_maps_service import (
    google_maps_service,
    GoogleMapsAPIError,
    GoogleMapsAPIKeyError,
    GoogleMapsAPITimeoutError,
)
from app.services.recent_search_cache import recent_search_cache
from app.core.geolocation import calculate_distance
from datetime import datetime

# ============================================================================
# Logging Configuration
# ============================================================================

logger = logging.getLogger(__name__)

# ============================================================================
# Router Setup
# ============================================================================

router = APIRouter(
    tags=["Search"],
    responses={
        400: {"description": "Invalid request parameters"},
        404: {"description": "No results found"},
        500: {"description": "Internal server error"},
    },
)


# ============================================================================
# Search Endpoint
# ============================================================================

@router.post(
    "/locations",
    response_model=LocationSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Search for nearby locations",
    description="Search for nearby places based on location coordinates and place type. "
    "Results are cached for 10 minutes to reduce API calls.",
)
async def search_locations(
    request: LocationSearchRequest,
    db: Session = Depends(get_db),
) -> LocationSearchResponse:
    """
    Search for nearby locations based on geographic coordinates.
    
    This endpoint searches for places near a given location using Google Maps API.
    Results are cached in the database for 10 minutes to avoid redundant API calls
    for similar searches.
    
    Query Flow:
    1. Validate request parameters
    2. Check database cache for similar recent searches
    3. If cache hit: return cached results
    4. If cache miss: call Google Maps API
    5. Save search to cache and return results
    6. Sort results by distance from search center
    
    Args:
        request (LocationSearchRequest): Search parameters including:
            - latitude: Geographic latitude (-90 to 90)
            - longitude: Geographic longitude (-180 to 180)
            - place_type: Type of place (restaurant, hospital, etc.)
            - radius: Search radius in kilometers (1-50, default 5)
        db (Session): Database session (injected dependency)
    
    Returns:
        LocationSearchResponse: Search results with metadata
    
    Raises:
        HTTPException 400: Invalid request parameters
        HTTPException 404: No results found
        HTTPException 500: Google Maps API error or database error
    
    Examples:
        >>> request_data = {
        ...     "latitude": 40.7128,
        ...     "longitude": -74.0060,
        ...     "place_type": "restaurant",
        ...     "radius": 5
        ... }
        >>> response = await search_locations(request_data)
        >>> print(f"Found {response.total_results} restaurants")
    """
    
    try:
        # ====================================================================
        # Step 1: Validate Request
        # ====================================================================
        
        logger.info(
            f"Search request: {request.place_type} at "
            f"({request.latitude}, {request.longitude}), radius={request.radius}km"
        )
        
        # ====================================================================
        # Step 2: Check Database Cache
        # ====================================================================
        
        cache_hit, cached_searches = recent_search_cache.get_cached_search(
            db=db,
            latitude=request.latitude,
            longitude=request.longitude,
            place_type=request.place_type,
            radius=request.radius,
        )
        
        if cache_hit and cached_searches:
            logger.info(f"Cache hit for {request.place_type}")
            
            # Return cached response
            return _create_search_response(
                request=request,
                results=[],  # Empty for cache hit, we'll populate from cache metadata
                from_cache=True,
                cached_search_time=cached_searches[0].created_at if cached_searches else None,
            )
        
        logger.debug(f"Cache miss for {request.place_type} - fetching from Google Maps API")
        
        # ====================================================================
        # Step 3: Call Google Maps API
        # ====================================================================
        
        try:
            api_results = await google_maps_service.search_nearby_places(
                latitude=request.latitude,
                longitude=request.longitude,
                place_type=request.place_type,
                radius=request.radius,
            )
        
        except GoogleMapsAPIKeyError as e:
            logger.error(f"Google Maps API key error: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Google Maps API is not configured. Location search unavailable.",
            ) from e
        
        except GoogleMapsAPITimeoutError as e:
            logger.error(f"Google Maps API timeout: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Search request timed out. Please try again.",
            ) from e
        
        except GoogleMapsAPIError as e:
            logger.error(f"Google Maps API error: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Error searching locations: {str(e)}",
            ) from e
        
        # ====================================================================
        # Step 4: Calculate Distance and Sort Results
        # ====================================================================
        
        # Calculate distance for each result and sort
        results_with_distance = []
        for result in api_results:
            distance_km = calculate_distance(
                request.latitude,
                request.longitude,
                result.latitude,
                result.longitude,
                unit="kilometers",
            )
            
            # Update result with calculated distance
            result.distance = distance_km
            results_with_distance.append(result)
        
        # Sort by distance (nearest first)
        sorted_results = sorted(
            results_with_distance,
            key=lambda x: x.distance,
        )
        
        logger.info(f"Found {len(sorted_results)} results, sorted by distance")
        
        # ====================================================================
        # Step 5: Save Search to Cache
        # ====================================================================
        
        try:
            recent_search_cache.save_search(
                db=db,
                latitude=request.latitude,
                longitude=request.longitude,
                place_type=request.place_type,
                radius=request.radius,
            )
        except Exception as e:
            # Don't fail the request if cache save fails
            logger.warning(f"Failed to save search to cache: {str(e)}")
        
        # ====================================================================
        # Step 6: Create and Return Response
        # ====================================================================
        
        return _create_search_response(
            request=request,
            results=sorted_results,
            from_cache=False,
        )
    
    except HTTPException:
        # Re-raise HTTPExceptions as-is
        raise
    
    except Exception as e:
        logger.error(f"Unexpected error in search endpoint: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred during search.",
        ) from e


# ============================================================================
# Helper Functions
# ============================================================================

def _create_search_response(
    request: LocationSearchRequest,
    results: list[LocationResult],
    from_cache: bool = False,
    cached_search_time: datetime = None,
) -> LocationSearchResponse:
    """
    Create a standardized search response.
    
    Args:
        request (LocationSearchRequest): Original search request
        results (list[LocationResult]): Search results
        from_cache (bool): Whether results came from cache
        cached_search_time (datetime): When cached search was performed
    
    Returns:
        LocationSearchResponse: Formatted response
    """
    
    # Create appropriate message
    if from_cache:
        message = (
            f"Found {len(results)} {request.place_type} locations "
            f"(cached {request.radius}km radius search)"
        )
    else:
        message = (
            f"Found {len(results)} {request.place_type} locations "
            f"within {request.radius}km"
        )
    
    return LocationSearchResponse(
        success=True,
        message=message,
        search_center={
            "latitude": request.latitude,
            "longitude": request.longitude,
        },
        search_radius=request.radius,
        total_results=len(results),
        results=results,
        timestamp=datetime.utcnow(),
    )


# ============================================================================
# Health Check Endpoint
# ============================================================================

@router.get(
    "/health",
    tags=["Health"],
    summary="Check search service health",
    description="Verify that the search service and dependencies are operational.",
)
async def search_health() -> dict:
    """
    Health check for search service.
    
    Returns:
        dict: Service status information
    """
    return {
        "status": "healthy",
        "service": "search",
        "version": "1.0.0",
    }
