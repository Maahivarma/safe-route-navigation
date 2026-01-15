"""
Flask Web Application for Safe Route Visualization
Serves interactive folium maps with time and weather controls
"""

from flask import Flask, render_template_string, request, jsonify
from flask_cors import CORS
from visualization.real_map import create_bengaluru_map_cached
import os
import sys
import csv
import math
from pathlib import Path

app = Flask(__name__)

# Enable CORS for all routes (production: configure specific origins)
CORS(app, resources={r"/api/*": {"origins": "*"}})

CRIME_HOTSPOT_CSV = Path(__file__).resolve().parent / "data" / "demo_crime_locations.csv"
_crime_hotspot_cache = None


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate distance between two points in kilometers.
    """
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _load_crime_hotspots() -> list:
    """
    Load crime hotspot data from CSV and cache it in memory.
    """
    global _crime_hotspot_cache
    if _crime_hotspot_cache is not None:
        return _crime_hotspot_cache

    hotspots = []
    if not CRIME_HOTSPOT_CSV.exists():
        print(f"[HOTSPOTS] CSV not found at {CRIME_HOTSPOT_CSV}")
        _crime_hotspot_cache = hotspots
        return hotspots

    with CRIME_HOTSPOT_CSV.open(newline="", encoding="utf-8") as csvfile:
        reader = csv.reader(csvfile)
        for row in reader:
            if not row or row[0].startswith("#"):
                continue
            try:
                location_name, lat, lon, crime_type, crime_rate, description = row
                hotspots.append({
                    "location_name": location_name.strip(),
                    "lat": float(lat),
                    "lng": float(lon),
                    "crime_type": crime_type.strip(),
                    "crime_rate": float(crime_rate),
                    "description": description.strip()
                })
            except ValueError:
                continue

    _crime_hotspot_cache = hotspots
    print(f"[HOTSPOTS] Loaded {len(hotspots)} hotspots from CSV")
    return hotspots


def _risk_level_from_score(score: float) -> str:
    if score >= 0.75:
        return "Very Safe"
    if score >= 0.60:
        return "Safe"
    if score >= 0.40:
        return "Moderate"
    return "Caution"


def _calculate_route_safety(coordinates: list, time_of_day: str, weather: str) -> dict:
    """
    Calculate proximity-based crime risk for a route using CSV hotspots.
    Applies context multipliers for time of day and weather.
    """
    hotspots = _load_crime_hotspots()
    if not hotspots:
        raise RuntimeError("Hotspot data unavailable")

    # Sample coordinates to keep computation light on long routes
    step = max(1, len(coordinates) // 120)
    sampled_coords = coordinates[::step]

    proximity_risks = []
    hotspot_hits = set()
    route_analysis = []

    for idx, coord in enumerate(sampled_coords):
        lat, lng = coord
        min_dist_km = None
        nearest_hotspot = None
        for hotspot in hotspots:
            dist = _haversine_km(lat, lng, hotspot["lat"], hotspot["lng"])
            if min_dist_km is None or dist < min_dist_km:
                min_dist_km = dist
                nearest_hotspot = hotspot

        if min_dist_km is None:
            continue

        # Distance-weighted risk contribution
        if min_dist_km <= 0.3:
            weight = 1.0
        elif min_dist_km <= 0.6:
            weight = 0.6
        elif min_dist_km <= 1.0:
            weight = 0.3
        else:
            weight = 0.0

        proximity_risk = (nearest_hotspot["crime_rate"] * weight) if nearest_hotspot else 0.0
        proximity_risks.append(proximity_risk)

        if weight > 0:
            hotspot_hits.add(nearest_hotspot["location_name"])

        route_analysis.append({
            "segment_index": idx,
            "coordinates": coord,
            "proximity_risk": round(proximity_risk, 4),
            "is_hotspot_nearby": weight > 0
        })

    base_risk = sum(proximity_risks) / len(proximity_risks) if proximity_risks else 0.2

    # Context multipliers: higher risk at night and in poor weather
    context_multiplier = 1.0
    if time_of_day == "night":
        context_multiplier += 0.20
    if weather == "rain":
        context_multiplier += 0.10
    elif weather == "fog":
        context_multiplier += 0.20

    adjusted_risk = min(1.0, base_risk * context_multiplier)
    safety_score = max(0.05, min(0.95, 1.0 - adjusted_risk))
    risk_level = _risk_level_from_score(safety_score)

    warnings = []
    if safety_score < 0.5:
        warnings.append({
            "severity": "high" if safety_score < 0.4 else "medium",
            "message": "Route passes through higher crime risk areas",
            "segment_index": max(0, len(route_analysis) // 2)
        })
    if time_of_day == "night":
        warnings.append({
            "severity": "medium",
            "message": "Night travel increases risk in this area",
            "segment_index": 0
        })
    if weather in ["rain", "fog"]:
        warnings.append({
            "severity": "medium",
            "message": f"{weather.title()} conditions reduce safety visibility",
            "segment_index": 0
        })

    return {
        "safety_score": round(safety_score, 4),
        "average_safety_score": round(safety_score, 4),
        "hotspot_count": len(hotspot_hits),
        "risk_level": risk_level,
        "average_proximity_risk": round(adjusted_risk, 4),
        "crime_rate": round(adjusted_risk, 4),
        "route_analysis": route_analysis,
        "warnings": warnings
    }


def geocode_location(location_name: str) -> list:
    """
    Geocode a location name to coordinates using OSMnx/Nominatim.
    
    Args:
        location_name: Location name (e.g., "JP Nagar, Bengaluru")
    
    Returns:
        [lat, lon] if successful, None otherwise
    """
    try:
        import osmnx as ox
        import sys
        print(f"[GEOCODE] Geocoding location: '{location_name}'")
        sys.stdout.flush()
        
        # Add "Bengaluru" or "Bangalore" to improve geocoding accuracy
        query = location_name
        if "bengaluru" not in query.lower() and "bangalore" not in query.lower():
            query = f"{location_name}, Bengaluru, India"
        
        # Use OSMnx geocode function
        lat, lon = ox.geocode(query)
        print(f"[GEOCODE] ✅ Geocoded '{location_name}' to ({lat}, {lon})")
        sys.stdout.flush()
        return [lat, lon]
    except Exception as e:
        import sys
        print(f"[GEOCODE] ❌ Failed to geocode '{location_name}': {e}")
        sys.stdout.flush()
        return None


def parse_coordinates(coord_string: str, param_name: str) -> list:
    """
    STEP 1: Parse and validate coordinate string in format "lat,lon"
    
    This function safely parses coordinate strings from URL parameters.
    It validates the format and ensures coordinates are within valid ranges.
    
    Args:
        coord_string: Coordinate string like "12.9352,77.6245"
        param_name: Name of parameter for error messages (e.g., "start" or "end")
    
    Returns:
        [lat, lon] as floats if valid, or None if invalid/missing
    
    Example:
        parse_coordinates("12.9352,77.6245", "start") -> [12.9352, 77.6245]
        parse_coordinates("invalid", "start") -> None
    """
    # Step 1.1: Check if coordinate string is provided
    if not coord_string or coord_string.strip() == "":
        print(f"[STEP 1] {param_name} parameter is missing or empty")
        return None
    
    try:
        # Step 1.2: Split by comma to separate latitude and longitude
        parts = coord_string.split(',')
        
        # Step 1.3: Verify we have exactly 2 parts (lat and lon)
        if len(parts) != 2:
            print(f"[STEP 1] ⚠️  Invalid {param_name} format: '{coord_string}'. Expected 'lat,lon'")
            return None
        
        # Step 1.4: Convert to floats and strip whitespace
        lat = float(parts[0].strip())
        lon = float(parts[1].strip())
        
        # Step 1.5: Validate latitude range: -90 to 90
        if lat < -90 or lat > 90:
            print(f"[STEP 1] ⚠️  Invalid latitude in {param_name}: {lat}. Must be between -90 and 90")
            return None
        
        # Step 1.6: Validate longitude range: -180 to 180
        if lon < -180 or lon > 180:
            print(f"[STEP 1] ⚠️  Invalid longitude in {param_name}: {lon}. Must be between -180 and 180")
            return None
        
        # Step 1.7: Return valid coordinates
        print(f"[STEP 1] ✅ Successfully parsed {param_name}: [{lat}, {lon}]")
        return [lat, lon]
    
    except ValueError as e:
        # Step 1.8: Handle conversion errors (non-numeric values)
        print(f"[STEP 1] ⚠️  Error parsing {param_name} '{coord_string}': {e}")
        return None


@app.route('/')
def index():
    """
    Main route - displays the interactive map
    Accepts URL parameters:
    - time_of_day: "day" or "night" (default: "day")
    - weather: "clear", "rain", or "fog" (default: "clear")
    - max_edges: Maximum number of edges (default: 300)
    - start: Start location as "lat,lon" (e.g., "12.9352,77.6245")
    - end: End location as "lat,lon" (e.g., "12.9716,77.5946")
    
    Example:
        /?start=12.9352,77.6245&end=12.9716,77.5946&time_of_day=night
    """
    ui_path = Path(__file__).resolve().parent / "visualization" / "safe_route_map.html"
    if ui_path.exists():
        return ui_path.read_text(encoding="utf-8")
    import sys
    
    print("\n" + "=" * 60)
    print("Flask Request Received")
    print("=" * 60)
    sys.stdout.flush()
    
    # ========================================================================
    # STEP 1: Start & Destination Input Handling
    # ========================================================================
    # This section handles parsing and validation of start and end coordinates
    # from URL query parameters. Route calculation is NOT done here - we only
    # verify that coordinates are received and parsed correctly.
    # ========================================================================
    
    # Step 1.1: Get other URL parameters (time, weather, etc.)
    time_of_day = request.args.get('time_of_day', 'day', type=str).lower()
    weather = request.args.get('weather', 'clear', type=str).lower()
    max_edges = request.args.get('max_edges', 300, type=int)
    
    # Step 1.2: Get start and end coordinate strings from URL parameters
    # Support both "start/end" (coordinates) and "from/to" (addresses or coordinates)
    # Format: ?start=lat,lon&end=lat,lon OR ?from=location&to=location
    # Example: ?start=12.9352,77.6245&end=12.9716,77.5946
    # Example: ?from=12.9352,77.6245&to=12.9716,77.5946
    start_str = request.args.get('start', '', type=str) or request.args.get('from', '', type=str)
    end_str = request.args.get('end', '', type=str) or request.args.get('to', '', type=str)
    
    from_input = request.args.get('from', '', type=str)
    to_input = request.args.get('to', '', type=str)
    
    print(f"[STEP 1] Received URL parameters:")
    print(f"  - start parameter: '{start_str}'")
    print(f"  - end parameter: '{end_str}'")
    sys.stdout.flush()
    
    # Step 1.3: Parse start coordinates safely
    # This will return [lat, lon] if valid, or None if invalid/missing
    # First try to parse as coordinates, if that fails, try geocoding
    start_location = None
    start_location_name = start_str  # Keep original name for demo data matching
    if start_str:
        # Try parsing as coordinates first
        start_location = parse_coordinates(start_str, 'start')
        if start_location is None:
            # If parsing failed, try geocoding as location name
            print(f"[STEP 1] '{start_str}' is not coordinates, trying geocoding...")
            sys.stdout.flush()
            start_location = geocode_location(start_str)
            if start_location is None:
                print(f"[STEP 1] ⚠️  Geocoding failed for '{start_str}', will use demo data")
                sys.stdout.flush()
    else:
        print(f"[STEP 1] Start parameter is missing")
    
    # Step 1.4: Parse end coordinates safely
    # This will return [lat, lon] if valid, or None if invalid/missing
    # First try to parse as coordinates, if that fails, try geocoding
    destination_location = None
    destination_location_name = end_str  # Keep original name for demo data matching
    if end_str:
        # Try parsing as coordinates first
        destination_location = parse_coordinates(end_str, 'end')
        if destination_location is None:
            # If parsing failed, try geocoding as location name
            print(f"[STEP 1] '{end_str}' is not coordinates, trying geocoding...")
            sys.stdout.flush()
            destination_location = geocode_location(end_str)
            if destination_location is None:
                print(f"[STEP 1] ⚠️  Geocoding failed for '{end_str}', will use demo data")
                sys.stdout.flush()
    else:
        print(f"[STEP 1] End parameter is missing")
    
    # Step 1.5: Verify coordinates were parsed correctly
    print(f"\n[STEP 1] Verification Results:")
    print(f"  - time_of_day: {time_of_day}")
    print(f"  - weather: {weather}")
    print(f"  - max_edges: {max_edges}")
    print(f"  - start_location: {start_location}")
    print(f"  - destination_location: {destination_location}")
    sys.stdout.flush()
    
    # Step 1.6: Check if both coordinates are provided
    # If missing, we'll still show the map but without route calculation
    if start_location is None or destination_location is None:
        missing_params = []
        if start_location is None:
            missing_params.append("start")
        if destination_location is None:
            missing_params.append("end")
        
        print(f"[STEP 1] ⚠️  Missing required parameters: {', '.join(missing_params)}")
        print(f"[STEP 1] Map will be displayed without route calculation")
        sys.stdout.flush()
    else:
        print(f"[STEP 1] ✅ Both start and end coordinates are valid")
        print(f"[STEP 1] Coordinates will be passed to map generation function")
        sys.stdout.flush()
    
    # Validate parameters
    if time_of_day not in ['day', 'night']:
        print(f"⚠️  Invalid time_of_day '{time_of_day}', using 'day'")
        time_of_day = 'day'
    
    if weather not in ['clear', 'rain', 'fog']:
        print(f"⚠️  Invalid weather '{weather}', using 'clear'")
        weather = 'clear'
    
    # Ensure max_edges is reasonable
    if max_edges < 10 or max_edges > 10000:
        print(f"⚠️  max_edges {max_edges} out of range, using 300")
        max_edges = 300
    
    # Generate map HTML
    import sys
    sys.stdout.flush()  # Force output immediately
    
    print("\nCreating folium map...")
    sys.stdout.flush()
    
    try:
        # Call create_bengaluru_map_cached() to get the map object
        print("[STEP 1/3] Creating map object...")
        sys.stdout.flush()
        
        # Set a smaller max_edges for faster initial load
        if max_edges > 100:
            print(f"[INFO] Reducing max_edges from {max_edges} to 100 for faster loading")
            max_edges = 100
            sys.stdout.flush()
        
        # Step 1.7: Pass start and end coordinates to map generation function
        # NOTE: Route calculation is NOT done here - we only pass coordinates
        # The map generation function will handle displaying markers for start/end
        print(f"[STEP 1] Passing coordinates to map generation function:")
        print(f"  - start_location: {start_location}")
        print(f"  - destination_location: {destination_location}")
        sys.stdout.flush()
        
        m, route_info = create_bengaluru_map_cached(
            time_of_day=time_of_day,
            weather=weather,
            max_edges=max_edges,
            start_location=start_location,  # Pass parsed start coordinates
            destination_location=destination_location,  # Pass parsed end coordinates
            start_location_name=start_location_name,  # Pass original name for demo matching
            destination_location_name=destination_location_name  # Pass original name for demo matching
        )
        
        print("✅ Map object created successfully")
        print(f"   Map type: {type(m)}")
        if route_info:
            print(f"   Route info: {route_info}")
        sys.stdout.flush()
        
        # Get HTML representation of the map
        print("[STEP 2/3] Converting map to HTML...")
        sys.stdout.flush()
        
        map_html = m._repr_html_()
        
        print("✅ Map HTML generated successfully")
        print(f"   HTML length: {len(map_html)} characters")
        sys.stdout.flush()
        
        print("[STEP 3/3] Rendering template...")
        sys.stdout.flush()
        
    except Exception as e:
        print(f"❌ Error generating map: {e}")
        sys.stdout.flush()
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        # Return a simple error page instead of crashing
        error_message = f"Error generating map: {str(e)}"
        return render_template_string(f"""
        <h1>⚠️ Map Loading Error</h1>
        <p>{error_message}</p>
        <p>Check server console (terminal) for details.</p>
        <p><a href="/test">Test if Flask is working</a></p>
        """), 500
    
    # Create HTML template with search bar and navigation features
    html_template = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Bengaluru Safe Route Map</title>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }
            
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
                background: #f5f5f5;
            }
            
            .header {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 20px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            }
            
            .header h1 {
                font-size: 24px;
                margin-bottom: 10px;
            }
            
            .header p {
                font-size: 14px;
                opacity: 0.9;
            }
            
            .search-panel {
                background: white;
                padding: 20px;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
                margin-bottom: 0;
            }
            
            .search-container {
                display: flex;
                gap: 15px;
                align-items: flex-start;
                margin-bottom: 15px;
            }
            
            .search-input-group {
                flex: 1;
                display: flex;
                flex-direction: column;
                gap: 10px;
            }
            
            .search-input-wrapper {
                position: relative;
                display: flex;
                align-items: center;
            }
            
            .search-icon {
                position: absolute;
                left: 12px;
                color: #666;
                font-size: 18px;
            }
            
            .search-input {
                width: 100%;
                padding: 12px 12px 12px 40px;
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                font-size: 15px;
                transition: border-color 0.2s;
            }
            
            .search-input:focus {
                outline: none;
                border-color: #667eea;
                box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
            }
            
            .search-label {
                font-weight: 600;
                color: #333;
                font-size: 13px;
                margin-bottom: 5px;
            }
            
            .search-btn {
                padding: 12px 30px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                border: none;
                border-radius: 8px;
                font-size: 15px;
                font-weight: 600;
                cursor: pointer;
                transition: transform 0.2s, box-shadow 0.2s;
                white-space: nowrap;
                margin-top: 28px;
            }
            
            .search-btn:hover {
                transform: translateY(-1px);
                box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
            }
            
            .route-info {
                background: #f8f9fa;
                border-radius: 8px;
                padding: 15px;
                display: none;
                margin-top: 15px;
            }
            
            .route-info.active {
                display: block;
            }
            
            .route-info-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
                gap: 15px;
            }
            
            .route-info-item {
                text-align: center;
            }
            
            .route-info-value {
                font-size: 24px;
                font-weight: 700;
                color: #667eea;
                margin-bottom: 5px;
            }
            
            .route-info-label {
                font-size: 12px;
                color: #666;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }
            
            .controls {
                background: white;
                padding: 15px 20px;
                box-shadow: 0 2px 5px rgba(0,0,0,0.1);
                display: flex;
                gap: 20px;
                align-items: center;
                flex-wrap: wrap;
            }
            
            .control-group {
                display: flex;
                align-items: center;
                gap: 10px;
            }
            
            .control-group label {
                font-weight: 500;
                color: #333;
                font-size: 14px;
            }
            
            .control-group select {
                padding: 8px 12px;
                border: 1px solid #ddd;
                border-radius: 6px;
                font-size: 14px;
                background: white;
                cursor: pointer;
                transition: border-color 0.2s;
            }
            
            .control-group select:hover {
                border-color: #667eea;
            }
            
            .control-group select:focus {
                outline: none;
                border-color: #667eea;
                box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
            }
            
            .update-btn {
                padding: 8px 20px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                border: none;
                border-radius: 6px;
                font-size: 14px;
                font-weight: 500;
                cursor: pointer;
                transition: transform 0.2s, box-shadow 0.2s;
            }
            
            .update-btn:hover {
                transform: translateY(-1px);
                box-shadow: 0 4px 8px rgba(102, 126, 234, 0.3);
            }
            
            .update-btn:active {
                transform: translateY(0);
            }
            
            .map-container {
                width: 100%;
                height: calc(100vh - 280px);
                position: relative;
            }
            
            .status {
                padding: 8px 15px;
                background: #e8f5e9;
                color: #2e7d32;
                border-radius: 6px;
                font-size: 13px;
                font-weight: 500;
            }
        </style>
    </head>
    <body>
        <div class="header">
            <h1>🗺️ Bengaluru Safe Route Map</h1>
            <p>Interactive safety visualization with ML-based risk assessment</p>
        </div>
        
        <div class="search-panel">
            <div class="search-container">
                <div class="search-input-group">
                    <label class="search-label">📍 From</label>
                    <div class="search-input-wrapper">
                        <span class="search-icon">📍</span>
                        <input type="text" id="from_location" class="search-input" placeholder="Enter start location or coordinates (lat,lon)" value="{{ from_input if from_input else '' }}">
                    </div>
                </div>
                <div class="search-input-group">
                    <label class="search-label">🎯 To</label>
                    <div class="search-input-wrapper">
                        <span class="search-icon">🎯</span>
                        <input type="text" id="to_location" class="search-input" placeholder="Enter destination or coordinates (lat,lon)" value="{{ to_input if to_input else '' }}">
                    </div>
                </div>
                <button class="search-btn" onclick="searchRoute()">🔍 Get Route</button>
            </div>
            
            <div style="margin-top: 15px; padding: 15px; background: #e3f2fd; border-radius: 8px; border: 2px solid #2196f3;">
                <label style="font-weight: 600; margin-bottom: 10px; display: block; color: #1976d2;">🎯 Demo Routes (Quick Select):</label>
                <div style="display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 8px;">
                    <button onclick="selectDemoRoute('safest')" style="padding: 10px 18px; background: #4caf50; color: white; border: none; border-radius: 6px; cursor: pointer; font-size: 14px; font-weight: 600; box-shadow: 0 2px 4px rgba(0,0,0,0.2);">✅ Safest Routes</button>
                    <button onclick="selectDemoRoute('moderate')" style="padding: 10px 18px; background: #ff9800; color: white; border: none; border-radius: 6px; cursor: pointer; font-size: 14px; font-weight: 600; box-shadow: 0 2px 4px rgba(0,0,0,0.2);">⚠️ Moderate Routes</button>
                    <button onclick="selectDemoRoute('high_crime')" style="padding: 10px 18px; background: #f44336; color: white; border: none; border-radius: 6px; cursor: pointer; font-size: 14px; font-weight: 600; box-shadow: 0 2px 4px rgba(0,0,0,0.2);">🔴 High Crime Routes</button>
                </div>
                <p style="margin-top: 8px; font-size: 12px; color: #666; font-style: italic;">💡 This is a DEMO system showing different route safety levels with simulated crime data</p>
            </div>
            
            <div class="route-info" id="routeInfo">
                <div class="route-info-grid">
                    <div class="route-info-item">
                        <div class="route-info-value" id="routeDistance">-</div>
                        <div class="route-info-label">Distance</div>
                    </div>
                    <div class="route-info-item">
                        <div class="route-info-value" id="routeTime">-</div>
                        <div class="route-info-label">Est. Time</div>
                    </div>
                    <div class="route-info-item">
                        <div class="route-info-value" id="routeTraffic">-</div>
                        <div class="route-info-label">Traffic</div>
                    </div>
                    <div class="route-info-item">
                        <div class="route-info-value" id="routeSafety">-</div>
                        <div class="route-info-label">Safety Score</div>
                    </div>
                    <div class="route-info-item">
                        <div class="route-info-value" id="routeCrime">-</div>
                        <div class="route-info-label">Crime Rate</div>
                    </div>
                    <div class="route-info-item">
                        <div class="route-info-value" id="routeHotspots">-</div>
                        <div class="route-info-label">Crime Hotspots</div>
                    </div>
                </div>
            </div>
        </div>
        
        <div class="controls">
            <div class="control-group">
                <label for="time_of_day">Time:</label>
                <select id="time_of_day" name="time_of_day">
                    <option value="day" {{ 'selected' if time_of_day == 'day' else '' }}>☀️ Day</option>
                    <option value="night" {{ 'selected' if time_of_day == 'night' else '' }}>🌙 Night</option>
                </select>
            </div>
            
            <div class="control-group">
                <label for="weather">Weather:</label>
                <select id="weather" name="weather">
                    <option value="clear" {{ 'selected' if weather == 'clear' else '' }}>☀️ Clear</option>
                    <option value="rain" {{ 'selected' if weather == 'rain' else '' }}>🌧️ Rain</option>
                    <option value="fog" {{ 'selected' if weather == 'fog' else '' }}>🌫️ Fog</option>
                </select>
            </div>
            
            <button class="update-btn" onclick="updateMap()">Update Map</button>
            
            <div class="status">
                Current: {{ time_of_day.upper() }} | {{ weather.upper() }}
            </div>
        </div>
        
        <div class="map-container">
            {{ map_html|safe }}
        </div>
        
        <script>
            function parseCoordinates(input) {
                // Check if input is in "lat,lon" format
                const coordPattern = /^-?\d+\.?\d*,-?\d+\.?\d*$/;
                if (coordPattern.test(input.trim())) {
                    return input.trim();
                }
                // Otherwise, treat as address/location name
                return input.trim();
            }
            
            function selectDemoRoute(safetyLevel) {
                // Demo routes based on safety level
                const demoRoutes = {
                    'safest': [
                        {from: 'Koramangala', to: 'Electronic City'},
                        {from: 'Banashankari', to: 'Jayanagar'},
                        {from: 'Basavanagudi', to: 'Lalbagh'}
                    ],
                    'moderate': [
                        {from: 'Indiranagar', to: 'Whitefield'},
                        {from: 'MG Road', to: 'UB City'},
                        {from: 'Malleshwaram', to: 'Yeshwanthpur'}
                    ],
                    'high_crime': [
                        {from: 'JP Nagar', to: 'Kempegowda International Airport'},
                        {from: 'HSR Layout', to: 'Bellandur'},
                        {from: 'Marathahalli', to: 'KR Puram'}
                    ]
                };
                
                const routes = demoRoutes[safetyLevel];
                if (routes && routes.length > 0) {
                    const route = routes[0]; // Use first route
                    document.getElementById('from_location').value = route.from;
                    document.getElementById('to_location').value = route.to;
                    searchRoute();
                }
            }
            
            function searchRoute() {
                const fromInput = document.getElementById('from_location').value;
                const toInput = document.getElementById('to_location').value;
                const timeOfDay = document.getElementById('time_of_day').value;
                const weather = document.getElementById('weather').value;
                
                if (!fromInput || !toInput) {
                    alert('Please enter both "From" and "To" locations');
                    return;
                }
                
                // Parse coordinates or use as-is for addresses
                const fromCoords = parseCoordinates(fromInput);
                const toCoords = parseCoordinates(toInput);
                
                // Build URL with parameters
                const url = new URL(window.location.href);
                url.searchParams.set('from', fromCoords);
                url.searchParams.set('to', toCoords);
                url.searchParams.set('time_of_day', timeOfDay);
                url.searchParams.set('weather', weather);
                
                // Reload page with new parameters
                window.location.href = url.toString();
            }
            
            function updateMap() {
                const timeOfDay = document.getElementById('time_of_day').value;
                const weather = document.getElementById('weather').value;
                const fromInput = document.getElementById('from_location').value;
                const toInput = document.getElementById('to_location').value;
                
                // Update URL with new parameters
                const url = new URL(window.location.href);
                url.searchParams.set('time_of_day', timeOfDay);
                url.searchParams.set('weather', weather);
                if (fromInput) url.searchParams.set('from', fromInput);
                if (toInput) url.searchParams.set('to', toInput);
                
                // Reload page with new parameters
                window.location.href = url.toString();
            }
            
            // Show route info if route data is available
            {% if has_route or route_distance != '-' %}
            document.getElementById('routeInfo').classList.add('active');
            document.getElementById('routeDistance').textContent = '{{ route_distance }}';
            document.getElementById('routeTime').textContent = '{{ route_time }}';
            document.getElementById('routeTraffic').textContent = '{{ route_traffic }}';
            document.getElementById('routeSafety').textContent = '{{ route_safety }}';
            document.getElementById('routeCrime').textContent = '{{ route_crime }}';
            document.getElementById('routeHotspots').textContent = '{{ route_crime_hotspots }}';
            console.log('Route info displayed:', {
                distance: '{{ route_distance }}',
                time: '{{ route_time }}',
                traffic: '{{ route_traffic }}',
                safety: '{{ route_safety }}',
                crime: '{{ route_crime }}',
                hotspots: '{{ route_crime_hotspots }}'
            });
            {% else %}
            console.log('No route info to display');
            {% endif %}
        </script>
    </body>
    </html>
    """
    
    print("\nRendering HTML template...")
    sys.stdout.flush()
    
    # Step 1.8: Render HTML template with all parameters
    # Pass start_location and destination_location to template for conditional display
    # Also pass route_info if available
    # Extract route info safely with defaults (fix NameError)
    # Always show route info if we have locations, even if route_info is None
    has_route = route_info is not None
    route_distance = route_info.get('distance', '-') if route_info else '-'
    route_time = route_info.get('time', '-') if route_info else '-'
    route_traffic = route_info.get('traffic', '-') if route_info else '-'
    route_safety = route_info.get('safety_score', '-') if route_info else '-'
    route_crime = route_info.get('crime_rate', '-') if route_info else '-'
    route_crime_hotspots = route_info.get('crime_hotspots', 0) if route_info else 0
    
    # Debug: Print route info status
    print(f"[APP] Route info status:")
    print(f"  - route_info is None: {route_info is None}")
    print(f"  - route_distance: {route_distance}")
    print(f"  - route_time: {route_time}")
    print(f"  - has_route: {has_route}")
    sys.stdout.flush()
    
    # If we have locations but no route_info, create default demo data
    if not has_route and (start_location_name or destination_location_name or start_location or destination_location):
        print(f"[APP] Creating default route info for display")
        route_info = {
            'distance': '12.0 km', 'time': '20 min', 'traffic': 'Moderate',
            'safety_score': '0.60', 'crime_rate': '0.40', 'crime_hotspots': 1,
            'distance_km': 12.0, 'time_minutes': 20
        }
        route_distance = route_info['distance']
        route_time = route_info['time']
        route_traffic = route_info['traffic']
        route_safety = route_info['safety_score']
        route_crime = route_info['crime_rate']
        route_crime_hotspots = route_info['crime_hotspots']
        has_route = True
        print(f"[APP] Default route info created: {route_info}")
        sys.stdout.flush()
    
    html_response = render_template_string(
        html_template,
        map_html=map_html,
        time_of_day=time_of_day,
        weather=weather,
        start_location=start_location,  # Pass to template for verification message
        destination_location=destination_location,  # Pass to template for verification message
        from_input=from_input,  # Pass for search bar
        to_input=to_input,  # Pass for search bar
        route_distance=route_distance,  # Pass route distance
        route_time=route_time,  # Pass route time
        route_traffic=route_traffic,  # Pass traffic info
        route_safety=route_safety,  # Pass safety info
        route_crime=route_crime,  # Pass crime rate
        route_crime_hotspots=route_crime_hotspots,  # Pass crime hotspots count
        has_route=has_route  # Pass flag indicating if route exists
    )
    
    print("✅ HTML response generated")
    print(f"   Response length: {len(html_response)} characters")
    print("=" * 60 + "\n")
    sys.stdout.flush()
    
    # Return HTML string (not Map object)
    return html_response


@app.route('/health')
def health():
    """Health check endpoint"""
    return {'status': 'healthy', 'service': 'Bengaluru Safe Route Map'}, 200


@app.route('/test')
def test():
    """Simple test endpoint to verify Flask is working"""
    import sys
    sys.stdout.flush()
    print("TEST ENDPOINT CALLED")
    sys.stdout.flush()
    return "<h1>Flask is working!</h1><p>If you see this, Flask is working correctly.</p>"


@app.route('/api/analyze-routes-safety', methods=['POST'])
def analyze_routes_safety():
    """
    Analyze multiple routes using coordinate arrays and context multipliers.
    
    Accepts POST request with JSON body:
    {
        "routes": [
            {
                "route_id": "route_1",
                "coordinates": [[lat, lng], [lat, lng], ...]
            },
            ...
        ],
        "time_of_day": "day" or "night" (optional, default: "day"),
        "weather": "clear", "rain", or "fog" (optional, default: "clear")
    }
    """
    try:
        if not request.is_json:
            return jsonify({'error': 'Request must be JSON', 'status_code': 400}), 400

        data = request.get_json()
        routes = data.get('routes', [])
        time_of_day = data.get('time_of_day', 'day').lower()
        weather = data.get('weather', 'clear').lower()

        if not routes or not isinstance(routes, list):
            return jsonify({'error': 'routes must be a non-empty array', 'status_code': 400}), 400

        if time_of_day not in ['day', 'night']:
            return jsonify({'error': 'time_of_day must be "day" or "night"', 'status_code': 400}), 400

        if weather not in ['clear', 'rain', 'fog']:
            return jsonify({'error': 'weather must be "clear", "rain", or "fog"', 'status_code': 400}), 400

        for i, route in enumerate(routes):
            if not isinstance(route, dict):
                return jsonify({'error': f'Route at index {i} must be an object', 'status_code': 400}), 400
            if 'coordinates' not in route or not route['coordinates']:
                return jsonify({'error': f'Route at index {i} must have a "coordinates" field', 'status_code': 400}), 400

        print(f"[API] Analyzing {len(routes)} routes")
        print(f"[API] Time of day: {time_of_day}, Weather: {weather}")
        sys.stdout.flush()

        ranked_routes = []
        for route in routes:
            route_id = route.get('route_id', 'route')
            coords = route['coordinates']
            try:
                analysis = _calculate_route_safety(coords, time_of_day, weather)
                ranked_routes.append({
                    'route_id': route_id,
                    'safety_score': analysis['safety_score'],
                    'crime_hotspot_count': analysis['hotspot_count'],
                    'risk_level': analysis['risk_level'],
                    'average_proximity_risk': analysis['average_proximity_risk'],
                    'route_analysis': analysis['route_analysis'],
                    'warnings': analysis['warnings']
                })
            except Exception as e:
                ranked_routes.append({
                    'route_id': route_id,
                    'safety_score': 0.5,
                    'crime_hotspot_count': 0,
                    'risk_level': 'Moderate',
                    'average_proximity_risk': 0.5,
                    'route_analysis': [],
                    'warnings': [{
                        'severity': 'medium',
                        'message': f'Demo fallback for route: {e}',
                        'segment_index': 0
                    }],
                    'demo_mode': True
                })

        ranked_routes.sort(key=lambda r: r['safety_score'], reverse=True)

        response = {
            'routes': ranked_routes,
            'analysis_metadata': {
                'total_routes_analyzed': len(ranked_routes),
                'time_of_day': time_of_day,
                'weather': weather,
                'ranking_criteria': 'safety_score (descending)'
            }
        }

        print(f"[API] Successfully analyzed {len(ranked_routes)} routes")
        sys.stdout.flush()
        return jsonify(response), 200

    except Exception as e:
        import traceback
        error_msg = str(e)
        traceback.print_exc()
        print(f"[API] Unexpected error: {error_msg}")
        sys.stdout.flush()
        return jsonify({'error': 'Internal server error', 'message': error_msg, 'status_code': 500}), 500


@app.route('/api/crime-hotspots', methods=['GET'])
def get_crime_hotspots():
    """
    API endpoint to get crime hotspot locations for visualization.
    
    Query parameters:
    - time_of_day: "day" or "night" (optional, default: "day")
    - bounds: "lat1,lng1,lat2,lng2" (optional, for filtering by map bounds)
    
    Returns JSON response:
    {
        "hotspots": [
            {
                "lat": float,
                "lng": float,
                "crime_rate": float,
                "night_risk": float,
                "day_risk": float,
                "road_id": string,
                "severity": "low" | "medium" | "high"
            },
            ...
        ]
    }
    """
    import sys
    from flask import jsonify
    
    try:
        time_of_day = request.args.get('time_of_day', 'day').lower()
        bounds_str = request.args.get('bounds', None)
        
        # Validate time_of_day
        if time_of_day not in ['day', 'night']:
            time_of_day = 'day'
        
        print(f"[API] Fetching crime hotspots (time_of_day: {time_of_day})")
        sys.stdout.flush()
        
        # Import hotspot analyzer
        try:
            from routing.route_safety_analyzer import CrimeHotspotAnalyzer
            analyzer = CrimeHotspotAnalyzer()
        except Exception as e:
            print(f"[API] Error loading hotspot analyzer: {e}")
            sys.stdout.flush()
            return jsonify({
                'hotspots': [],
                'error': 'Hotspot analyzer not available'
            }), 200
        
        # Get hotspots
        hotspots = []
        for hotspot in analyzer.hotspot_locations:
            # Determine severity based on crime rate
            crime_rate = hotspot['crime_rate']
            if crime_rate >= 0.10:
                severity = 'high'
            elif crime_rate >= 0.07:
                severity = 'medium'
            else:
                severity = 'low'
            
            # Get appropriate risk for time of day
            risk = hotspot['night_risk'] if time_of_day == 'night' else hotspot['day_risk']
            
            hotspot_data = {
                'lat': hotspot['lat'],
                'lng': hotspot['lng'],
                'crime_rate': round(hotspot['crime_rate'], 4),
                'night_risk': round(hotspot['night_risk'], 4),
                'day_risk': round(hotspot['day_risk'], 4),
                'road_id': hotspot['road_id'],
                'severity': severity,
                'current_risk': round(risk, 4)
            }
            
            # Filter by bounds if provided
            if bounds_str:
                try:
                    bounds = [float(x) for x in bounds_str.split(',')]
                    if len(bounds) == 4:
                        lat1, lng1, lat2, lng2 = bounds
                        min_lat, max_lat = min(lat1, lat2), max(lat1, lat2)
                        min_lng, max_lng = min(lng1, lng2), max(lng1, lng2)
                        
                        if not (min_lat <= hotspot['lat'] <= max_lat and 
                                min_lng <= hotspot['lng'] <= max_lng):
                            continue
                except:
                    pass  # If bounds parsing fails, include all hotspots
            
            hotspots.append(hotspot_data)
        
        print(f"[API] Returning {len(hotspots)} crime hotspots")
        sys.stdout.flush()
        
        return jsonify({
            'hotspots': hotspots,
            'time_of_day': time_of_day,
            'total_count': len(hotspots)
        }), 200
        
    except Exception as e:
        import traceback
        error_msg = str(e)
        traceback.print_exc()
        print(f"[API] Error fetching hotspots: {error_msg}")
        sys.stdout.flush()
        return jsonify({
            'hotspots': [],
            'error': error_msg
        }), 500


@app.route('/api/analyze-route-safety', methods=['POST'])
def analyze_route_safety():
    """
    API endpoint to analyze route safety based on coordinates
    
    Accepts POST request with JSON body:
    {
        "coordinates": [[lat1, lng1], [lat2, lng2], ...],
        "time_of_day": "day" or "night" (optional, default: "day"),
        "weather": "clear", "rain", or "fog" (optional, default: "clear")
    }
    
    Returns JSON response:
    {
        "safety_score": float (0-1, higher = safer),
        "average_safety_score": float,
        "route_analysis": [...],
        "warnings": [...]
    }
    """
    import sys
    import json
    from flask import jsonify
    
    try:
        # Parse request data
        if not request.is_json:
            return jsonify({'error': 'Request must be JSON'}), 400

        data = request.get_json()
        coordinates = data.get('coordinates', [])
        time_of_day = data.get('time_of_day', 'day').lower()
        weather = data.get('weather', 'clear').lower()

        if not coordinates or len(coordinates) < 2:
            return jsonify({'error': 'At least 2 coordinates required'}), 400

        # Validate inputs
        if time_of_day not in ['day', 'night']:
            time_of_day = 'day'

        if weather not in ['clear', 'rain', 'fog']:
            weather = 'clear'

        print(f"[API] Analyzing route safety for {len(coordinates)} coordinates")
        print(f"[API] Time of day: {time_of_day}, Weather: {weather}")
        sys.stdout.flush()

        try:
            result = _calculate_route_safety(coordinates, time_of_day, weather)
            result.update({
                "time_of_day": time_of_day,
                "weather": weather
            })
            print(f"[API] Route analysis complete: safety_score={result['safety_score']:.3f}")
            sys.stdout.flush()
            return jsonify(result), 200
        except Exception as e:
            # Demo fallback when hotspot data is unavailable
            print(f"[API] Fallback to demo safety data: {e}")
            sys.stdout.flush()
            demo = {
                "safety_score": 0.5,
                "average_safety_score": 0.5,
                "hotspot_count": 0,
                "risk_level": "Moderate",
                "average_proximity_risk": 0.5,
                "crime_rate": 0.5,
                "route_analysis": [],
                "warnings": [{
                    "severity": "medium",
                    "message": "Demo mode: safety analysis unavailable",
                    "segment_index": 0
                }],
                "time_of_day": time_of_day,
                "weather": weather,
                "demo_mode": True
            }
            return jsonify(demo), 200

    except Exception as e:
        import traceback
        error_msg = str(e)
        traceback.print_exc()
        print(f"[API] Error analyzing route: {error_msg}")
        sys.stdout.flush()
        return jsonify({
            'error': 'Internal server error',
            'message': error_msg,
            'safety_score': 0.5
        }), 500


if __name__ == '__main__':
    print("=" * 60)
    print("Starting Bengaluru Safe Route Map Flask Server")
    print("=" * 60)
    print("\n🌐 Server will be available at:")
    print("   http://localhost:5000")
    print("\n📋 URL Parameters:")
    print("   ?time_of_day=day|night")
    print("   ?weather=clear|rain|fog")
    print("   ?max_edges=300 (optional)")
    print("   ?start=lat,lon (optional, e.g., 12.9352,77.6245)")
    print("   ?end=lat,lon (optional, e.g., 12.9716,77.5946)")
    print("\n💡 Examples:")
    print("   http://localhost:5000")
    print("   http://localhost:5000?time_of_day=night")
    print("   http://localhost:5000?time_of_day=night&weather=rain")
    print("   http://localhost:5000?start=12.9352,77.6245&end=12.9716,77.5946")
    print("   http://localhost:5000?start=12.9352,77.6245&end=12.9716,77.5946&time_of_day=night")
    print("\n" + "=" * 60)
    print("Press CTRL+C to stop the server")
    print("=" * 60 + "\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
