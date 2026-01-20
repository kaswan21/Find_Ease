"""
Recent Search Cache Service

Manages caching of location searches in the database to avoid redundant API calls.
Implements a simple TTL-based caching strategy using PostgreSQL.
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import and_, func
from app.models import RecentSearch
from app.schemas.location import LocationResult
from app.core.geolocation import calculate_distance

# ============================================================================
# Logging Configuration
# ============================================================================

logger = logging.getLogger(__name__)


# ============================================================================
# Constants
# ============================================================================

# Cache TTL (Time To Live) in minutes
CACHE_TTL_MINUTES = 10

# Radius threshold in kilometers - searches within this distance are considered similar
RADIUS_THRESHOLD_KM = 0.5

# Maximum age of cached results in minutes
MAX_CACHE_AGE_MINUTES = CACHE_TTL_MINUTES


# ============================================================================
# Recent Search Cache Service
# ============================================================================

class RecentSearchCacheService:
    """
    Service for caching and retrieving recent location searches.
    
    Uses PostgreSQL database as a simple cache layer to avoid redundant
    calls to Google Maps API for similar searches.
    
    Caching Strategy:
    - Stores search queries with geographic center and radius
    - Checks for similar searches within TTL window
    - Returns cached results if available
    - Falls back to API if no cache hit
    
    Trade-offs:
    ✅ PROS:
    - No external dependency (Redis/Memcached)
    - Persistent across application restarts
    - Database already required for app
    - Easy to add analytics/audit trail
    - Can join with other database tables
    - ACID compliance for consistency
    
    ❌ CONS:
    - Slower than in-memory cache (network latency)
    - Database load increases with cache reads
    - No automatic expiration (manual cleanup needed)
    - Geographic queries require indexes
    - Does not scale to distributed systems easily
    - Not suitable for high-frequency queries
    
    RECOMMENDATION:
    - Use for MVP/prototyping phase
    - Upgrade to Redis for production with high traffic
    - Implement hybrid: Redis + DB fallback for resilience
    """
    
    def __init__(self):
        """Initialize cache service"""
        logger.info(
            f"Recent search cache initialized with TTL={CACHE_TTL_MINUTES} minutes"
        )
    
    # ========================================================================
    # Cache Operations
    # ========================================================================
    
    @staticmethod
    def get_cached_search(
        db: Session,
        latitude: float,
        longitude: float,
        place_type: str,
        radius: int,
    ) -> Optional[Tuple[bool, List[RecentSearch]]]:
        """
        Check if a similar search exists in cache within TTL window.
        
        Args:
            db (Session): Database session
            latitude (float): Search center latitude
            longitude (float): Search center longitude
            place_type (str): Type of place searched
            radius (int): Search radius in kilometers
        
        Returns:
            Optional[Tuple[bool, List[RecentSearch]]]: 
                - (True, results) if cache hit found
                - (False, None) if cache miss
        
        Examples:
            >>> service = RecentSearchCacheService()
            >>> hit, results = service.get_cached_search(
            ...     db=session,
            ...     latitude=40.7128,
            ...     longitude=-74.0060,
            ...     place_type="restaurant",
            ...     radius=5
            ... )
            >>> if hit:
            ...     print(f"Cache hit! Found {len(results)} recent searches")
            ... else:
            ...     print("Cache miss - fetch from API")
        """
        
        # Calculate time window for cache lookup
        cache_cutoff = datetime.utcnow() - timedelta(minutes=CACHE_TTL_MINUTES)
        
        # Query similar searches within geographic radius
        similar_searches = db.query(RecentSearch).filter(
            and_(
                RecentSearch.place_type == place_type.lower(),
                RecentSearch.created_at >= cache_cutoff,
                # Use bounding box for initial filtering (efficient)
                RecentSearch.latitude.between(latitude - 0.01, latitude + 0.01),
                RecentSearch.longitude.between(longitude - 0.01, longitude + 0.01),
            )
        ).all()
        
        if not similar_searches:
            logger.debug(
                f"Cache miss for {place_type} at ({latitude}, {longitude})"
            )
            return False, None
        
        # Filter by exact distance to find true geographic proximity
        for search in similar_searches:
            distance_km = calculate_distance(
                latitude, longitude,
                search.latitude, search.longitude,
                unit="kilometers"
            )
            
            # Check if search is within radius threshold
            if distance_km <= RADIUS_THRESHOLD_KM:
                logger.info(
                    f"Cache hit for {place_type} at ({latitude}, {longitude}) "
                    f"- found {len(similar_searches)} similar searches"
                )
                return True, similar_searches
        
        logger.debug(
            f"Cache miss for {place_type} - no searches within "
            f"{RADIUS_THRESHOLD_KM}km radius"
        )
        return False, None
    
    @staticmethod
    def save_search(
        db: Session,
        latitude: float,
        longitude: float,
        place_type: str,
        radius: int,
    ) -> RecentSearch:
        """
        Save a search query to cache database.
        
        Args:
            db (Session): Database session
            latitude (float): Search center latitude
            longitude (float): Search center longitude
            place_type (str): Type of place searched
            radius (int): Search radius in kilometers
        
        Returns:
            RecentSearch: Saved search record
        
        Examples:
            >>> service = RecentSearchCacheService()
            >>> search = service.save_search(
            ...     db=session,
            ...     latitude=40.7128,
            ...     longitude=-74.0060,
            ...     place_type="restaurant",
            ...     radius=5
            ... )
            >>> print(f"Search saved with ID: {search.id}")
        """
        
        # Create new search record
        search = RecentSearch(
            latitude=latitude,
            longitude=longitude,
            place_type=place_type.lower(),
            radius=radius,
            created_at=datetime.utcnow(),
        )
        
        try:
            # Add and commit to database
            db.add(search)
            db.commit()
            db.refresh(search)
            
            logger.info(
                f"Search saved to cache: {place_type} at "
                f"({latitude}, {longitude}) with radius {radius}km"
            )
            
            return search
        
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to save search to cache: {str(e)}")
            raise
    
    # ========================================================================
    # Cache Cleanup
    # ========================================================================
    
    @staticmethod
    def cleanup_expired_searches(db: Session) -> int:
        """
        Delete searches older than cache TTL.
        
        This should be run periodically (e.g., in background task)
        to maintain database size.
        
        Args:
            db (Session): Database session
        
        Returns:
            int: Number of records deleted
        
        Examples:
            >>> service = RecentSearchCacheService()
            >>> deleted_count = service.cleanup_expired_searches(db=session)
            >>> print(f"Cleaned up {deleted_count} expired searches")
        """
        
        # Calculate expiration threshold
        expiration_time = datetime.utcnow() - timedelta(minutes=MAX_CACHE_AGE_MINUTES)
        
        try:
            # Delete expired searches
            deleted_count = db.query(RecentSearch).filter(
                RecentSearch.created_at < expiration_time
            ).delete()
            
            db.commit()
            
            if deleted_count > 0:
                logger.info(f"Cleaned up {deleted_count} expired searches")
            
            return deleted_count
        
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to cleanup expired searches: {str(e)}")
            raise
    
    # ========================================================================
    # Cache Statistics
    # ========================================================================
    
    @staticmethod
    def get_cache_stats(db: Session) -> dict:
        """
        Get cache statistics for monitoring.
        
        Args:
            db (Session): Database session
        
        Returns:
            dict: Cache statistics including total searches, by type, and age
        
        Examples:
            >>> service = RecentSearchCacheService()
            >>> stats = service.get_cache_stats(db=session)
            >>> print(f"Cache contains {stats['total']} searches")
        """
        
        try:
            # Total searches in cache
            total = db.query(func.count(RecentSearch.id)).scalar() or 0
            
            # Searches by place type
            by_type = db.query(
                RecentSearch.place_type,
                func.count(RecentSearch.id).label("count")
            ).group_by(RecentSearch.place_type).all()
            
            # Calculate cache hit rate (if available)
            cutoff = datetime.utcnow() - timedelta(minutes=CACHE_TTL_MINUTES)
            active_searches = db.query(func.count(RecentSearch.id)).filter(
                RecentSearch.created_at >= cutoff
            ).scalar() or 0
            
            return {
                "total_searches": total,
                "active_searches": active_searches,
                "cache_ttl_minutes": CACHE_TTL_MINUTES,
                "by_place_type": {
                    place_type: count for place_type, count in by_type
                },
                "estimated_cache_size_bytes": total * 200,  # Rough estimate
            }
        
        except Exception as e:
            logger.error(f"Failed to get cache statistics: {str(e)}")
            raise


# ============================================================================
# Service Instance
# ============================================================================

# Create singleton instance for use throughout the application
recent_search_cache = RecentSearchCacheService()
