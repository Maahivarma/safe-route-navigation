"""
Women's Safety Route Suggestion System
Comprehensive safety features for women traveling in Bengaluru
Includes real-time monitoring, warnings, and multiple safety factors
"""

import pandas as pd
import networkx as nx
from typing import Dict, List, Tuple, Optional
from datetime import datetime
import json
from pathlib import Path

# Define paths
DATA_DIR = Path("data")
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"


class WomenSafetyRouteSystem:
    """
    Comprehensive route suggestion system with women's safety features
    """
    
    def __init__(self):
        self.safety_data = {}
        self.realtime_vehicles = {}
        self.load_all_safety_data()
    
    def load_all_safety_data(self):
        """Load all safety-related data files"""
        print("Loading safety data...")
        
        # Load crime data (with night/day risk)
        self.safety_data['crime'] = pd.read_csv(RAW_DATA_DIR / "crime.csv", comment='#')
        
        # Load traffic data
        self.safety_data['traffic'] = pd.read_csv(RAW_DATA_DIR / "traffic.csv", comment='#')
        
        # Load user reports
        self.safety_data['reports'] = pd.read_csv(RAW_DATA_DIR / "reports.csv", comment='#')
        
        # Load weather data
        self.safety_data['weather'] = pd.read_csv(RAW_DATA_DIR / "weather.csv", comment='#')
        
        # Load safety zones
        self.safety_data['safety_zones'] = pd.read_csv(RAW_DATA_DIR / "safety_zones.csv", comment='#')
        
        # Load real-time vehicle tracking
        self.safety_data['realtime'] = pd.read_csv(RAW_DATA_DIR / "realtime_tracking.csv", comment='#')
        
        print("All safety data loaded successfully!")
    
    def calculate_women_safety_score(self, road_id: str, time_of_day: str = "day") -> Dict:
        """
        Calculate comprehensive women's safety score for a road
        
        Args:
            road_id: Road identifier
            time_of_day: "day" or "night"
        
        Returns:
            Dictionary with safety score and breakdown
        """
        # Get all data for this road
        crime_data = self.safety_data['crime'][self.safety_data['crime']['road_id'] == road_id]
        traffic_data = self.safety_data['traffic'][self.safety_data['traffic']['road_id'] == road_id]
        reports_data = self.safety_data['reports'][self.safety_data['reports']['road_id'] == road_id]
        weather_data = self.safety_data['weather'][self.safety_data['weather']['road_id'] == road_id]
        zones_data = self.safety_data['safety_zones'][self.safety_data['safety_zones']['road_id'] == road_id]
        
        if crime_data.empty:
            return {'safety_score': 0.5, 'breakdown': {}}
        
        # Extract values
        crime_rate = crime_data['crime_rate'].iloc[0]
        night_risk = crime_data['night_risk'].iloc[0] if 'night_risk' in crime_data.columns else crime_rate
        day_risk = crime_data['day_risk'].iloc[0] if 'day_risk' in crime_data.columns else crime_rate * 0.7
        
        accident_rate = traffic_data['accident_rate'].iloc[0] if not traffic_data.empty else 0.5
        congestion = traffic_data['congestion_score'].iloc[0] if not traffic_data.empty else 0.5
        
        user_reports = reports_data['user_report_score'].iloc[0] if not reports_data.empty else 5.0
        user_reports_norm = user_reports / 10.0  # Normalize to 0-1
        
        rain = weather_data['rain_intensity'].iloc[0] if not weather_data.empty else 0.0
        fog = weather_data['fog_intensity'].iloc[0] if not weather_data.empty else 0.0
        
        # Safety zone factors
        is_forest = zones_data['is_forest_area'].iloc[0] if not zones_data.empty and 'is_forest_area' in zones_data.columns else 0
        is_safety_zone = zones_data['is_safety_zone'].iloc[0] if not zones_data.empty and 'is_safety_zone' in zones_data.columns else 0
        is_busy = zones_data['is_busy_area'].iloc[0] if not zones_data.empty and 'is_busy_area' in zones_data.columns else 0
        road_blocks = zones_data['road_blocks'].iloc[0] if not zones_data.empty and 'road_blocks' in zones_data.columns else 0
        lighting = zones_data['lighting_score'].iloc[0] if not zones_data.empty and 'lighting_score' in zones_data.columns else 0.5
        police = zones_data['police_presence'].iloc[0] if not zones_data.empty and 'police_presence' in zones_data.columns else 0.5
        
        # Time-based risk (higher at night)
        time_risk = night_risk if time_of_day == "night" else day_risk
        
        # Forest area penalty (very unsafe for women)
        forest_penalty = 0.3 if is_forest else 0.0
        
        # Safety zone bonus
        safety_bonus = 0.15 if is_safety_zone else 0.0
        
        # Busy area bonus (more people = safer)
        busy_bonus = 0.1 if is_busy else 0.0
        
        # Road blocks penalty
        block_penalty = 0.1 if road_blocks else 0.0
        
        # Calculate comprehensive safety score
        base_score = 1.0 - (
            0.20 * crime_rate +
            0.15 * time_risk +
            0.15 * accident_rate +
            0.10 * user_reports_norm +
            0.08 * (1 - lighting) +  # Low lighting = unsafe
            0.07 * (1 - police) +    # Low police presence = unsafe
            0.05 * rain +
            0.05 * fog +
            0.05 * congestion
        )
        
        # Apply bonuses and penalties
        safety_score = base_score + safety_bonus + busy_bonus - forest_penalty - block_penalty
        
        # Ensure score is in [0, 1] range
        safety_score = max(0.0, min(1.0, safety_score))
        
        breakdown = {
            'base_score': base_score,
            'crime_risk': crime_rate,
            'time_risk': time_risk,
            'accident_risk': accident_rate,
            'user_reports': user_reports_norm,
            'is_forest': bool(is_forest),
            'is_safety_zone': bool(is_safety_zone),
            'is_busy': bool(is_busy),
            'road_blocks': bool(road_blocks),
            'lighting': lighting,
            'police_presence': police,
            'weather_impact': rain + fog
        }
        
        return {
            'safety_score': safety_score,
            'breakdown': breakdown
        }
    
    def check_realtime_warnings(self, current_road: str, user_route: List[str]) -> List[Dict]:
        """
        Check for real-time warnings about vehicles on different routes
        
        Args:
            current_road: Current road the user is on
            user_route: List of roads in user's planned route
        
        Returns:
            List of warning dictionaries
        """
        warnings = []
        
        # Get vehicles on current road or nearby roads
        vehicles_on_route = self.safety_data['realtime'][
            self.safety_data['realtime']['current_road_id'].isin(user_route)
        ]
        
        for _, vehicle in vehicles_on_route.iterrows():
            vehicle_road = vehicle['current_road_id']
            vehicle_dest = vehicle['destination_road_id']
            is_suspicious = vehicle['is_suspicious']
            vehicle_type = vehicle['vehicle_type']
            
            # Warning if vehicle is going to different location
            if vehicle_dest not in user_route and vehicle_road in user_route:
                warning = {
                    'type': 'vehicle_destination_mismatch',
                    'severity': 'high' if is_suspicious else 'medium',
                    'message': f"⚠️ {vehicle_type.upper()} vehicle on {vehicle_road} going to different location",
                    'vehicle_id': vehicle['vehicle_id'],
                    'vehicle_type': vehicle_type,
                    'current_road': vehicle_road,
                    'destination': vehicle_dest,
                    'is_suspicious': bool(is_suspicious)
                }
                warnings.append(warning)
            
            # Warning for suspicious vehicles
            if is_suspicious and vehicle_road in user_route:
                warning = {
                    'type': 'suspicious_vehicle',
                    'severity': 'high',
                    'message': f"🚨 SUSPICIOUS {vehicle_type.upper()} detected on {vehicle_road}",
                    'vehicle_id': vehicle['vehicle_id'],
                    'vehicle_type': vehicle_type,
                    'current_road': vehicle_road
                }
                warnings.append(warning)
        
        return warnings
    
    def suggest_safe_route(
        self,
        start: str,
        end: str,
        time_of_day: str = "day",
        edges: Optional[List[Tuple[str, str]]] = None
    ) -> Dict:
        """
        Suggest safest route for women with comprehensive safety analysis
        
        Args:
            start: Starting road ID
            end: Destination road ID
            time_of_day: "day" or "night"
            edges: Optional list of road connections
        
        Returns:
            Dictionary with route information and safety analysis
        """
        print("=" * 60)
        print("WOMEN'S SAFETY ROUTE SUGGESTION SYSTEM")
        print("=" * 60)
        print(f"\nRoute: {start} → {end}")
        print(f"Time: {time_of_day.upper()}")
        
        # Create graph with safety scores
        if edges is None:
            # Default edges (in production, use OSM graph)
            edges = [
                ('BLR_001', 'BLR_002'), ('BLR_002', 'BLR_003'),
                ('BLR_001', 'BLR_004'), ('BLR_004', 'BLR_005'),
                ('BLR_003', 'BLR_005'), ('BLR_005', 'BLR_006'),
                ('BLR_006', 'BLR_007'), ('BLR_007', 'BLR_008'),
                ('BLR_008', 'BLR_009'), ('BLR_009', 'BLR_010')
            ]
        
        G = nx.Graph()
        
        # Calculate safety scores for all roads
        safety_scores = {}
        safety_details = {}
        
        all_roads = set()
        for u, v in edges:
            all_roads.add(u)
            all_roads.add(v)
        
        for road_id in all_roads:
            safety_info = self.calculate_women_safety_score(road_id, time_of_day)
            safety_scores[road_id] = safety_info['safety_score']
            safety_details[road_id] = safety_info['breakdown']
        
        # Build graph with safety-based weights
        for u, v in edges:
            G.add_edge(u, v)
            edge_safety = min(safety_scores.get(u, 0.5), safety_scores.get(v, 0.5))
            weight = 1.0 / (edge_safety + 0.001)
            G[u][v]['weight'] = weight
            G[u][v]['safety_score'] = edge_safety
        
        # Find safest route
        try:
            path = nx.shortest_path(G, start, end, weight='weight', method='dijkstra')
            
            # Analyze route
            route_analysis = []
            total_safety = 0.0
            warnings = []
            
            for i, road_id in enumerate(path):
                safety_info = self.calculate_women_safety_score(road_id, time_of_day)
                route_analysis.append({
                    'road_id': road_id,
                    'safety_score': safety_info['safety_score'],
                    'details': safety_info['breakdown']
                })
                total_safety += safety_info['safety_score']
                
                # Check for safety issues
                details = safety_info['breakdown']
                if details.get('is_forest'):
                    warnings.append({
                        'type': 'forest_area',
                        'severity': 'high',
                        'road': road_id,
                        'message': f"⚠️ FOREST AREA: {road_id} - High risk for women"
                    })
                if details.get('lighting', 1) < 0.5:
                    warnings.append({
                        'type': 'poor_lighting',
                        'severity': 'medium',
                        'road': road_id,
                        'message': f"⚠️ Poor lighting on {road_id}"
                    })
                if details.get('road_blocks'):
                    warnings.append({
                        'type': 'road_block',
                        'severity': 'medium',
                        'road': road_id,
                        'message': f"⚠️ Road blocks reported on {road_id}"
                    })
            
            avg_safety = total_safety / len(path) if path else 0.0
            
            # Check real-time warnings
            realtime_warnings = self.check_realtime_warnings(path[0] if path else start, path)
            warnings.extend(realtime_warnings)
            
            # Route summary
            result = {
                'route': path,
                'average_safety_score': avg_safety,
                'route_analysis': route_analysis,
                'warnings': warnings,
                'route_length': len(path) - 1,
                'time_of_day': time_of_day,
                'safety_rating': self._get_safety_rating(avg_safety)
            }
            
            # Print results
            self._print_route_results(result)
            
            return result
            
        except nx.NetworkXNoPath:
            print(f"\n❌ No path found from {start} to {end}")
            return None
    
    def _get_safety_rating(self, score: float) -> str:
        """Get safety rating text from score"""
        if score >= 0.8:
            return "🟢 VERY SAFE"
        elif score >= 0.6:
            return "🟡 MODERATELY SAFE"
        elif score >= 0.4:
            return "🟠 CAUTION ADVISED"
        else:
            return "🔴 HIGH RISK"
    
    def _print_route_results(self, result: Dict):
        """Print formatted route results"""
        print(f"\n{'='*60}")
        print("ROUTE ANALYSIS")
        print(f"{'='*60}")
        print(f"\n📍 Route: {' → '.join(result['route'])}")
        print(f"📊 Safety Score: {result['average_safety_score']:.3f}")
        print(f"🏆 Safety Rating: {result['safety_rating']}")
        print(f"📏 Route Length: {result['route_length']} segments")
        
        print(f"\n{'='*60}")
        print("DETAILED ROAD ANALYSIS")
        print(f"{'='*60}")
        for analysis in result['route_analysis']:
            road_id = analysis['road_id']
            score = analysis['safety_score']
            details = analysis['details']
            
            print(f"\n🛣️  {road_id}")
            print(f"   Safety Score: {score:.3f}")
            print(f"   • Crime Risk: {details.get('crime_risk', 0):.3f}")
            print(f"   • Time Risk: {details.get('time_risk', 0):.3f}")
            print(f"   • Forest Area: {'Yes ⚠️' if details.get('is_forest') else 'No ✅'}")
            print(f"   • Safety Zone: {'Yes ✅' if details.get('is_safety_zone') else 'No'}")
            print(f"   • Busy Area: {'Yes ✅' if details.get('is_busy') else 'No'}")
            print(f"   • Lighting: {details.get('lighting', 0):.2f}")
            print(f"   • Police Presence: {details.get('police_presence', 0):.2f}")
        
        if result['warnings']:
            print(f"\n{'='*60}")
            print("⚠️  WARNINGS & ALERTS")
            print(f"{'='*60}")
            for warning in result['warnings']:
                severity_icon = "🚨" if warning['severity'] == 'high' else "⚠️"
                print(f"\n{severity_icon} {warning['message']}")
                if 'vehicle_type' in warning:
                    print(f"   Vehicle: {warning['vehicle_type']}")
                    print(f"   Location: {warning.get('current_road', 'N/A')}")


def main():
    """Example usage"""
    system = WomenSafetyRouteSystem()
    
    # Example: Girl traveling from BLR_001 to BLR_010
    print("\n" + "="*60)
    print("EXAMPLE: Women's Safety Route Suggestion")
    print("="*60)
    
    result = system.suggest_safe_route(
        start='BLR_001',
        end='BLR_010',
        time_of_day='night'  # More dangerous at night
    )
    
    if result:
        print(f"\n✅ Safe route found!")
        print(f"Safety Rating: {result['safety_rating']}")
    else:
        print("\n❌ Could not find safe route")


if __name__ == "__main__":
    main()
