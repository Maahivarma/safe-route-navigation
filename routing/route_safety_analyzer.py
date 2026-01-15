"""
Advanced Route Safety Analysis System
Production-ready module for analyzing route safety with crime hotspot proximity,
weighted scoring, and scalable architecture.

This module provides:
- Polyline decoding
- Crime hotspot proximity calculation
- Weighted safety scoring (crime severity, time of day, weather)
- Route ranking and risk level classification
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional
from pathlib import Path
from dataclasses import dataclass
from enum import Enum
import math


class RiskLevel(Enum):
    """Risk level classification for routes"""
    VERY_SAFE = "Very Safe"
    SAFE = "Safe"
    MODERATE = "Moderate"
    CAUTION = "Caution"


@dataclass
class RouteAnalysis:
    """Data class for route analysis results"""
    route_id: str
    safety_score: float
    crime_hotspot_count: int
    risk_level: RiskLevel
    total_distance_km: float
    segment_analyses: List[Dict]
    weighted_factors: Dict[str, float]


class PolylineDecoder:
    """
    Decodes Google Maps encoded polyline strings to coordinate arrays.
    Implements the polyline encoding algorithm used by Google Maps.
    """
    
    @staticmethod
    def decode(encoded: str) -> List[Tuple[float, float]]:
        """
        Decode an encoded polyline string to a list of (lat, lng) tuples.
        
        Args:
            encoded: Encoded polyline string from Google Maps API
            
        Returns:
            List of (latitude, longitude) tuples
            
        Raises:
            ValueError: If polyline is invalid or cannot be decoded
            
        Example:
            >>> decoder = PolylineDecoder()
            >>> coords = decoder.decode("_p~iF~ps|U_ulLnnqC_mqNvxq`@")
            >>> len(coords) > 0
            True
        """
        if not encoded or not isinstance(encoded, str):
            raise ValueError("Polyline must be a non-empty string")
        
        coordinates = []
        index = 0
        lat = 0
        lng = 0
        
        try:
            while index < len(encoded):
                # Decode latitude
                shift = 0
                result = 0
                while True:
                    if index >= len(encoded):
                        raise ValueError("Invalid polyline: unexpected end of string")
                    b = ord(encoded[index]) - 63
                    index += 1
                    result |= (b & 0x1f) << shift
                    shift += 5
                    if b < 0x20:
                        break
                
                delta_lat = ~(result >> 1) if (result & 1) else (result >> 1)
                lat += delta_lat
                
                # Decode longitude
                shift = 0
                result = 0
                while True:
                    if index >= len(encoded):
                        raise ValueError("Invalid polyline: unexpected end of string")
                    b = ord(encoded[index]) - 63
                    index += 1
                    result |= (b & 0x1f) << shift
                    shift += 5
                    if b < 0x20:
                        break
                
                delta_lng = ~(result >> 1) if (result & 1) else (result >> 1)
                lng += delta_lng
                
                # Validate coordinates
                if not (-90 <= lat * 1e-5 <= 90) or not (-180 <= lng * 1e-5 <= 180):
                    raise ValueError(f"Invalid coordinates: lat={lat * 1e-5}, lng={lng * 1e-5}")
                
                coordinates.append((lat * 1e-5, lng * 1e-5))
        
        except (IndexError, ValueError) as e:
            raise ValueError(f"Failed to decode polyline: {str(e)}")
        
        if len(coordinates) < 2:
            raise ValueError("Polyline must contain at least 2 coordinates")
        
        return coordinates


class CrimeHotspotAnalyzer:
    """
    Analyzes proximity of route segments to crime hotspots.
    Uses crime data to identify high-risk areas and calculates proximity metrics.
    """
    
    # Hotspot detection threshold (crime_rate above this is considered a hotspot)
    HOTSPOT_THRESHOLD = 0.05  # 5% crime rate
    
    # Proximity thresholds in kilometers
    CLOSE_PROXIMITY_KM = 0.1   # 100 meters
    MEDIUM_PROXIMITY_KM = 0.5  # 500 meters
    FAR_PROXIMITY_KM = 1.0      # 1 kilometer
    
    def __init__(self, crime_data_path: Optional[Path] = None):
        """
        Initialize the crime hotspot analyzer.
        
        Args:
            crime_data_path: Path to crime data CSV file
        """
        self.crime_data = None
        self.hotspot_locations = []
        self._load_crime_data(crime_data_path)
    
    def _load_crime_data(self, crime_data_path: Optional[Path] = None):
        """Load crime data and identify hotspot locations"""
        if crime_data_path is None:
            crime_data_path = Path("data/raw/crime.csv")
        
        try:
            self.crime_data = pd.read_csv(crime_data_path, comment='#')
            
            # Identify hotspots (roads with crime_rate above threshold)
            hotspots = self.crime_data[
                self.crime_data['crime_rate'] >= self.HOTSPOT_THRESHOLD
            ].copy()
            
            # For each hotspot, we'll use a representative coordinate
            # In production, this would come from road geometry data
            # For now, we'll generate synthetic coordinates based on road_id
            self.hotspot_locations = []
            for idx, row in hotspots.iterrows():
                # Generate coordinates based on road_id hash (for demo)
                # In production, use actual road geometry
                road_id = str(row['road_id'])
                lat = 12.9716 + (hash(road_id) % 1000) / 10000.0
                lng = 77.5946 + (hash(road_id + "x") % 1000) / 10000.0
                
                self.hotspot_locations.append({
                    'road_id': road_id,
                    'lat': lat,
                    'lng': lng,
                    'crime_rate': row['crime_rate'],
                    'night_risk': row.get('night_risk', row['crime_rate']),
                    'day_risk': row.get('day_risk', row['crime_rate'] * 0.7)
                })
            
            print(f"[CrimeHotspotAnalyzer] Loaded {len(self.hotspot_locations)} crime hotspots")
            
        except Exception as e:
            print(f"[CrimeHotspotAnalyzer] Warning: Could not load crime data: {e}")
            self.crime_data = pd.DataFrame()
            self.hotspot_locations = []
    
    def calculate_proximity_risk(
        self,
        coordinates: List[Tuple[float, float]],
        time_of_day: str = "day"
    ) -> Dict:
        """
        Calculate proximity risk for a route based on crime hotspots.
        
        Args:
            coordinates: List of (lat, lng) tuples representing route segments
            time_of_day: "day" or "night" for time-based risk weighting
            
        Returns:
            Dictionary with:
            - hotspot_count: Number of hotspots near the route
            - proximity_scores: List of proximity scores for each segment
            - max_proximity_risk: Maximum risk encountered
            - average_proximity_risk: Average risk across route
        """
        if not self.hotspot_locations:
            return {
                'hotspot_count': 0,
                'proximity_scores': [0.0] * len(coordinates),
                'max_proximity_risk': 0.0,
                'average_proximity_risk': 0.0
            }
        
        proximity_scores = []
        hotspot_count = 0
        
        for coord in coordinates:
            lat, lng = coord
            min_distance = float('inf')
            closest_hotspot_risk = 0.0
            
            # Find closest hotspot
            for hotspot in self.hotspot_locations:
                distance_km = self._haversine_distance(
                    lat, lng,
                    hotspot['lat'], hotspot['lng']
                )
                
                if distance_km < min_distance:
                    min_distance = distance_km
                    # Use time-appropriate risk
                    risk = hotspot['night_risk'] if time_of_day == "night" else hotspot['day_risk']
                    closest_hotspot_risk = risk
            
            # Calculate proximity score (inverse distance weighted)
            if min_distance < self.CLOSE_PROXIMITY_KM:
                proximity_score = closest_hotspot_risk * (1.0 - min_distance / self.CLOSE_PROXIMITY_KM)
                hotspot_count += 1
            elif min_distance < self.MEDIUM_PROXIMITY_KM:
                proximity_score = closest_hotspot_risk * 0.5 * (1.0 - min_distance / self.MEDIUM_PROXIMITY_KM)
            elif min_distance < self.FAR_PROXIMITY_KM:
                proximity_score = closest_hotspot_risk * 0.2 * (1.0 - min_distance / self.FAR_PROXIMITY_KM)
            else:
                proximity_score = 0.0
            
            proximity_scores.append(proximity_score)
        
        return {
            'hotspot_count': hotspot_count,
            'proximity_scores': proximity_scores,
            'max_proximity_risk': max(proximity_scores) if proximity_scores else 0.0,
            'average_proximity_risk': sum(proximity_scores) / len(proximity_scores) if proximity_scores else 0.0
        }
    
    @staticmethod
    def _haversine_distance(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
        """
        Calculate great-circle distance between two points using Haversine formula.
        
        Args:
            lat1, lng1: First point coordinates
            lat2, lng2: Second point coordinates
            
        Returns:
            Distance in kilometers
        """
        R = 6371.0  # Earth radius in kilometers
        
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lng = math.radians(lng2 - lng1)
        
        a = (math.sin(delta_lat / 2) ** 2 +
             math.cos(lat1_rad) * math.cos(lat2_rad) *
             math.sin(delta_lng / 2) ** 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        
        return R * c


class AdvancedRouteSafetyAnalyzer:
    """
    Advanced route safety analyzer with weighted scoring system.
    Combines crime hotspot proximity, time of day, and weather conditions.
    """
    
    # Base weight configuration for safety factors
    BASE_WEIGHTS = {
        'crime_severity': 0.35,      # 35% weight on crime severity
        'time_of_day': 0.25,         # 25% weight on time-based risk
        'weather': 0.15,              # 15% weight on weather conditions
        'hotspot_proximity': 0.15,   # 15% weight on hotspot proximity
        'route_length': 0.10         # 10% weight on route length (shorter = safer)
    }
    
    # Dynamic weight adjustments based on context
    # Night time increases time_of_day and weather weights
    NIGHT_WEIGHT_MULTIPLIERS = {
        'time_of_day': 1.6,          # 60% increase for night
        'weather': 1.4,               # 40% increase for weather impact at night
        'crime_severity': 1.2,        # 20% increase for crime severity at night
        'hotspot_proximity': 1.3      # 30% increase for hotspot proximity at night
    }
    
    # Weather impact multipliers
    WEATHER_WEIGHT_MULTIPLIERS = {
        'clear': {
            'weather': 1.0,           # No additional impact
            'time_of_day': 1.0
        },
        'rain': {
            'weather': 1.5,           # 50% increase for rain
            'time_of_day': 1.2        # 20% increase for time impact in rain
        },
        'fog': {
            'weather': 2.0,           # 100% increase for fog (most dangerous)
            'time_of_day': 1.4        # 40% increase for time impact in fog
        }
    }
    
    # Risk level thresholds
    RISK_THRESHOLDS = {
        RiskLevel.VERY_SAFE: 0.75,   # Safety score >= 0.75
        RiskLevel.SAFE: 0.60,         # Safety score >= 0.60
        RiskLevel.MODERATE: 0.40,     # Safety score >= 0.40
        RiskLevel.CAUTION: 0.0        # Safety score < 0.40
    }
    
    def __init__(
        self,
        crime_data_path: Optional[Path] = None,
        weather_data_path: Optional[Path] = None
    ):
        """
        Initialize the advanced route safety analyzer.
        
        Args:
            crime_data_path: Path to crime data CSV
            weather_data_path: Path to weather data CSV
        """
        self.hotspot_analyzer = CrimeHotspotAnalyzer(crime_data_path)
        self.weather_data = None
        self._load_weather_data(weather_data_path)
    
    def _load_weather_data(self, weather_data_path: Optional[Path] = None):
        """Load weather data for weather-based risk calculation"""
        if weather_data_path is None:
            weather_data_path = Path("data/raw/weather.csv")
        
        try:
            self.weather_data = pd.read_csv(weather_data_path, comment='#')
        except Exception as e:
            print(f"[AdvancedRouteSafetyAnalyzer] Warning: Could not load weather data: {e}")
            self.weather_data = pd.DataFrame()
    
    def analyze_route(
        self,
        polyline: str,
        route_id: str,
        time_of_day: str = "day",
        weather: str = "clear"
    ) -> RouteAnalysis:
        """
        Analyze a single route for safety.
        
        Args:
            polyline: Encoded polyline string from Google Maps
            route_id: Unique identifier for the route
            time_of_day: "day" or "night"
            weather: "clear", "rain", or "fog"
            
        Returns:
            RouteAnalysis object with comprehensive safety metrics
            
        Raises:
            ValueError: If polyline is invalid or route cannot be analyzed
        """
        # Validate inputs
        if not polyline or not isinstance(polyline, str):
            raise ValueError(f"Route {route_id}: polyline must be a non-empty string")
        
        if time_of_day not in ['day', 'night']:
            raise ValueError(f"Route {route_id}: time_of_day must be 'day' or 'night'")
        
        if weather not in ['clear', 'rain', 'fog']:
            raise ValueError(f"Route {route_id}: weather must be 'clear', 'rain', or 'fog'")
        
        # Decode polyline
        decoder = PolylineDecoder()
        try:
            coordinates = decoder.decode(polyline)
        except ValueError as e:
            raise ValueError(f"Route {route_id}: {str(e)}")
        
        if len(coordinates) < 2:
            raise ValueError(f"Route {route_id} has insufficient coordinates (got {len(coordinates)}, need at least 2)")
        
        # Calculate route distance
        total_distance = self._calculate_route_distance(coordinates)
        
        # Analyze crime hotspot proximity
        proximity_analysis = self.hotspot_analyzer.calculate_proximity_risk(
            coordinates, time_of_day
        )
        
        # Calculate weighted safety factors
        weighted_factors = self._calculate_weighted_factors(
            coordinates,
            proximity_analysis,
            time_of_day,
            weather,
            total_distance
        )
        
        # Calculate overall safety score with context-aware weights
        safety_score = self._calculate_safety_score(weighted_factors, time_of_day, weather)
        
        # Determine risk level
        risk_level = self._determine_risk_level(safety_score)
        
        # Create segment analyses
        segment_analyses = self._create_segment_analyses(
            coordinates,
            proximity_analysis['proximity_scores']
        )
        
        return RouteAnalysis(
            route_id=route_id,
            safety_score=safety_score,
            crime_hotspot_count=proximity_analysis['hotspot_count'],
            risk_level=risk_level,
            total_distance_km=total_distance,
            segment_analyses=segment_analyses,
            weighted_factors=weighted_factors
        )
    
    def _calculate_route_distance(self, coordinates: List[Tuple[float, float]]) -> float:
        """Calculate total route distance in kilometers"""
        total_distance = 0.0
        for i in range(len(coordinates) - 1):
            lat1, lng1 = coordinates[i]
            lat2, lng2 = coordinates[i + 1]
            total_distance += CrimeHotspotAnalyzer._haversine_distance(lat1, lng1, lat2, lng2)
        return total_distance
    
    def _calculate_weighted_factors(
        self,
        coordinates: List[Tuple[float, float]],
        proximity_analysis: Dict,
        time_of_day: str,
        weather: str,
        total_distance: float
    ) -> Dict[str, float]:
        """
        Calculate weighted safety factors with dynamic adjustments based on time and weather.
        
        Args:
            coordinates: Route coordinates
            proximity_analysis: Crime hotspot proximity analysis
            time_of_day: "day" or "night"
            weather: "clear", "rain", or "fog"
            total_distance: Total route distance in km
            
        Returns:
            Dictionary of normalized factors (0-1 scale) for each weight category
        """
        # Crime severity factor (based on average proximity risk)
        # Higher at night due to increased vulnerability
        base_crime_severity = min(1.0, proximity_analysis['average_proximity_risk'] * 10)
        if time_of_day == "night":
            # Night increases crime risk perception by 30%
            crime_severity = min(1.0, base_crime_severity * 1.3)
        else:
            crime_severity = base_crime_severity
        
        # Time of day factor (night = significantly higher risk)
        # Day: low risk (0.1), Night: high risk (0.5)
        # Night increases risk by 5x compared to day
        if time_of_day == "night":
            time_factor = 0.5  # High risk at night
        else:
            time_factor = 0.1  # Low risk during day
        
        # Weather factor with severity scaling
        # Clear: no additional risk
        # Rain: moderate risk (reduced visibility, slippery roads)
        # Fog: high risk (severely reduced visibility, dangerous conditions)
        weather_factors = {
            "clear": 0.0,      # No weather impact
            "rain": 0.35,      # Moderate risk (35% impact)
            "fog": 0.6         # High risk (60% impact)
        }
        weather_factor = weather_factors.get(weather, 0.0)
        
        # Weather + Time interaction: Poor weather at night is especially dangerous
        if time_of_day == "night" and weather != "clear":
            # Additional 20% risk when poor weather combines with night
            weather_factor = min(1.0, weather_factor * 1.2)
        
        # Hotspot proximity factor (inverse of distance)
        # More critical at night
        base_hotspot_proximity = min(1.0, proximity_analysis['max_proximity_risk'] * 10)
        if time_of_day == "night":
            # Night increases hotspot proximity risk by 25%
            hotspot_proximity = min(1.0, base_hotspot_proximity * 1.25)
        else:
            hotspot_proximity = base_hotspot_proximity
        
        # Route length factor (longer routes = slightly higher risk)
        # Normalize: assume 0-50km range, longer = more risk
        # Poor weather makes longer routes more dangerous
        base_length_factor = min(1.0, total_distance / 50.0)
        if weather != "clear":
            # Weather increases length risk by 15%
            length_factor = min(1.0, base_length_factor * 1.15)
        else:
            length_factor = base_length_factor
        
        return {
            'crime_severity': round(crime_severity, 4),
            'time_of_day': round(time_factor, 4),
            'weather': round(weather_factor, 4),
            'hotspot_proximity': round(hotspot_proximity, 4),
            'route_length': round(length_factor, 4)
        }
    
    def _calculate_safety_score(
        self, 
        weighted_factors: Dict[str, float],
        time_of_day: str = "day",
        weather: str = "clear"
    ) -> float:
        """
        Calculate overall safety score using weighted factors with dynamic weight adjustment.
        Higher score = safer route.
        
        Args:
            weighted_factors: Dictionary of risk factors (0-1 scale)
            time_of_day: "day" or "night" for dynamic weight adjustment
            weather: "clear", "rain", or "fog" for dynamic weight adjustment
            
        Returns:
            Safety score between 0 and 1 (higher = safer)
        """
        # Get base weights
        weights = self.BASE_WEIGHTS.copy()
        
        # Adjust weights for night time (increases importance of time and weather)
        if time_of_day == "night":
            for factor, multiplier in self.NIGHT_WEIGHT_MULTIPLIERS.items():
                if factor in weights:
                    weights[factor] = weights[factor] * multiplier
        
        # Adjust weights for weather conditions
        weather_multipliers = self.WEATHER_WEIGHT_MULTIPLIERS.get(weather, {})
        for factor, multiplier in weather_multipliers.items():
            if factor in weights:
                weights[factor] = weights[factor] * multiplier
        
        # Normalize weights to sum to 1.0
        total_weight = sum(weights.values())
        if total_weight > 0:
            weights = {k: v / total_weight for k, v in weights.items()}
        
        # Calculate safety score (inverse of weighted risk)
        safety_score = 1.0 - (
            weights['crime_severity'] * weighted_factors['crime_severity'] +
            weights['time_of_day'] * weighted_factors['time_of_day'] +
            weights['weather'] * weighted_factors['weather'] +
            weights['hotspot_proximity'] * weighted_factors['hotspot_proximity'] +
            weights['route_length'] * weighted_factors['route_length']
        )
        
        # Ensure score is in [0, 1] range
        return max(0.0, min(1.0, safety_score))
    
    def _determine_risk_level(self, safety_score: float) -> RiskLevel:
        """Determine risk level based on safety score"""
        if safety_score >= self.RISK_THRESHOLDS[RiskLevel.VERY_SAFE]:
            return RiskLevel.VERY_SAFE
        elif safety_score >= self.RISK_THRESHOLDS[RiskLevel.SAFE]:
            return RiskLevel.SAFE
        elif safety_score >= self.RISK_THRESHOLDS[RiskLevel.MODERATE]:
            return RiskLevel.MODERATE
        else:
            return RiskLevel.CAUTION
    
    def _create_segment_analyses(
        self,
        coordinates: List[Tuple[float, float]],
        proximity_scores: List[float]
    ) -> List[Dict]:
        """Create detailed analysis for each route segment"""
        segment_analyses = []
        for i, (coord, proximity) in enumerate(zip(coordinates, proximity_scores)):
            segment_analyses.append({
                'segment_index': i,
                'coordinates': coord,
                'proximity_risk': proximity,
                'is_hotspot_nearby': proximity > 0.1
            })
        return segment_analyses
    
    def analyze_multiple_routes(
        self,
        routes: List[Dict],
        time_of_day: str = "day",
        weather: str = "clear"
    ) -> List[RouteAnalysis]:
        """
        Analyze multiple routes and return ranked list.
        
        Args:
            routes: List of route dictionaries with 'polyline' and 'route_id'
            time_of_day: "day" or "night"
            weather: "clear", "rain", or "fog"
            
        Returns:
            List of RouteAnalysis objects, sorted by safety_score (descending)
        """
        analyses = []
        
        for route in routes:
            try:
                polyline = route.get('polyline', '')
                route_id = route.get('route_id', f'route_{len(analyses)}')
                
                analysis = self.analyze_route(polyline, route_id, time_of_day, weather)
                analyses.append(analysis)
                
            except Exception as e:
                print(f"[AdvancedRouteSafetyAnalyzer] Error analyzing route {route.get('route_id', 'unknown')}: {e}")
                # Continue with other routes even if one fails
                continue
        
        # Sort by safety score (highest first = safest)
        analyses.sort(key=lambda x: x.safety_score, reverse=True)
        
        return analyses
