"""
Application Configuration Module

Manages environment variables, application settings, and configuration
using Pydantic for validation and type safety.
"""

from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field, field_validator
import os
from dotenv import load_dotenv

# ============================================================================
# Load Environment Variables
# ============================================================================

# Load variables from .env file (if it exists)
load_dotenv()


# ============================================================================
# Settings Class with Validation
# ============================================================================

class Settings(BaseSettings):
    """
    Application settings with environment variable support and validation.
    
    Variables are loaded from environment in this order:
    1. Environment variables
    2. .env file
    3. Default values (if provided)
    """
    
    # ========================================================================
    # Application Configuration
    # ========================================================================
    
    app_name: str = Field(
        default="FindEase",
        description="Application name"
    )
    
    debug: bool = Field(
        default=False,
        description="Enable debug mode"
    )
    
    version: str = Field(
        default="1.0.0",
        description="Application version"
    )
    
    # ========================================================================
    # Database Configuration
    # ========================================================================
    
    database_url: str = Field(
        default="postgresql://user:password@localhost:5432/findease",
        description="PostgreSQL database connection string"
    )
    
    db_echo: bool = Field(
        default=False,
        description="Enable SQLAlchemy SQL echo for debugging"
    )
    
    # ========================================================================
    # Third-Party API Configuration
    # ========================================================================
    
    google_maps_api_key: str = Field(
        default="",
        description="Google Maps API key for location services"
    )
    
    # ========================================================================
    # Validators
    # ========================================================================
    
    @field_validator("database_url")
    def validate_database_url(cls, v: str) -> str:
        """
        Validate that DATABASE_URL is set and properly formatted.
        
        Args:
            v: Database URL string
            
        Returns:
            str: Validated database URL
            
        Raises:
            ValueError: If DATABASE_URL is not configured
        """
        if not v or v == "":
            raise ValueError(
                "DATABASE_URL is required. Set it in .env file or environment."
            )
        if not v.startswith(("postgresql://", "postgres://")):
            raise ValueError(
                "DATABASE_URL must be a valid PostgreSQL connection string"
            )
        return v
    
    @field_validator("google_maps_api_key")
    def validate_google_maps_key(cls, v: str) -> str:
        """
        Validate Google Maps API key (warning if not set, but not required).
        
        Args:
            v: Google Maps API key
            
        Returns:
            str: API key (empty string if not provided)
        """
        if not v:
            print(
                "⚠️  WARNING: GOOGLE_MAPS_API_KEY is not set. "
                "Location services will be unavailable."
            )
        return v
    
    # ========================================================================
    # Configuration
    # ========================================================================
    
    class Config:
        """Pydantic configuration for case-insensitive environment variables"""
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        validate_assignment = True


# ============================================================================
# Application Settings Instance
# ============================================================================

# Create a singleton instance of Settings to be used throughout the app
try:
    settings = Settings()
except Exception as e:
    print(f"❌ Configuration Error: {str(e)}")
    raise
