"""
RecentSearch Model

Stores recent search queries made by users for analysis and optimization.
Includes location coordinates, search parameters, and timestamps.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, Float, String, DateTime, Index
from sqlalchemy.sql import func
from app.database import Base


class RecentSearch(Base):
    """
    RecentSearch Model - Stores user search history.
    
    This model tracks location-based searches performed by users, including:
    - Geographic coordinates (latitude, longitude)
    - Search parameters (place_type, radius)
    - Timestamp for temporal analysis
    
    Attributes:
        id: Unique identifier for each search record
        latitude: Geographic latitude coordinate
        longitude: Geographic longitude coordinate
        place_type: Type of place being searched (e.g., 'restaurant', 'hospital')
        radius: Search radius in kilometers
        created_at: Timestamp when search was performed
    """
    
    __tablename__ = "recent_searches"
    
    # ========================================================================
    # Columns
    # ========================================================================
    
    id = Column(
        Integer,
        primary_key=True,
        index=True,
        autoincrement=True,
        doc="Unique identifier for search record"
    )
    
    latitude = Column(
        Float,
        nullable=False,
        doc="Geographic latitude coordinate (-90 to 90)"
    )
    
    longitude = Column(
        Float,
        nullable=False,
        doc="Geographic longitude coordinate (-180 to 180)"
    )
    
    place_type = Column(
        String(100),
        nullable=False,
        index=True,
        doc="Type/category of place being searched (e.g., 'restaurant', 'hospital')"
    )
    
    radius = Column(
        Integer,
        nullable=False,
        default=5,
        doc="Search radius in kilometers"
    )
    
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
        doc="Timestamp when search was performed (auto-populated)"
    )
    
    # ========================================================================
    # Indexes
    # ========================================================================
    
    # Compound index on created_at for efficient sorting and filtering
    # WHY: Most queries will filter/sort by creation time for recent searches
    __table_args__ = (
        # Index on place_type for filtering searches by category
        # WHY: Queries often filter by place type (e.g., "show all restaurant searches")
        Index("idx_place_type", "place_type"),
        
        # Index on created_at for time-range queries
        # WHY: Queries often need recent searches (e.g., last 24 hours)
        Index("idx_created_at", "created_at"),
        
        # Compound index for geographic queries combined with time
        # WHY: Common pattern: find recent searches in specific location area
        Index("idx_geo_time", "latitude", "longitude", "created_at"),
        
        # Compound index for place_type with time filtering
        # WHY: Query pattern: "recent searches for restaurants"
        Index("idx_place_type_time", "place_type", "created_at"),
    )
    
    # ========================================================================
    # String Representation
    # ========================================================================
    
    def __repr__(self) -> str:
        """String representation of RecentSearch instance"""
        return (
            f"<RecentSearch(id={self.id}, "
            f"location=({self.latitude}, {self.longitude}), "
            f"place_type='{self.place_type}', "
            f"radius={self.radius}km, "
            f"created_at={self.created_at})>"
        )
    
    # ========================================================================
    # Methods
    # ========================================================================
    
    def to_dict(self) -> dict:
        """
        Convert model instance to dictionary.
        
        Returns:
            dict: Dictionary representation of the model
        """
        return {
            "id": self.id,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "place_type": self.place_type,
            "radius": self.radius,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
