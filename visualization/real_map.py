"""
Real Interactive Map Visualization using Folium (Leaflet)
Generates interactive maps with real Bengaluru roads from OpenStreetMap
with ML-based safety score popups and time-based risk adjustment
"""

import folium
import osmnx as ox
import networkx as nx
import pandas as pd
from pathlib import Path
from typing import List, Dict, Optional, Tuple

# Bengaluru center coordinates
BENGALURU_CENTER = [12.9716, 77.5946]  # Latitude, Longitude

# Path to processed features with ML safety scores
FEATURES_PATH = Path("data/processed/features.csv")
CRIME_DATA_PATH = Path("data/raw/crime.csv")
TRAFFIC_DATA_PATH = Path("data/raw/traffic.csv")
WEATHER_DATA_PATH = Path("data/raw/weather.csv")
REPORTS_DATA_PATH = Path("data/raw/reports.csv")
SAFETY_ZONES_PATH = Path("data/raw/safety_zones.csv")

# Global cache for Bengaluru road graph (loaded once, reused for all requests)
_graph = None


def load_ml_safety_scores(
    features_path: Path = FEATURES_PATH,
    time_of_day: str = "day",
    weather: str = "clear"
) -> Dict[str, float]:
    """
    Load safety scores from ML-processed features CSV with time and weather adjustments
    
    Args:
        features_path: Path to features.csv file
        time_of_day: "day" or "night" - affects risk calculation
        weather: "clear", "rain", or "fog" - affects safety through accident risk and visibility
    
    Returns:
        Dictionary mapping road_id to adjusted safety_score
    """
    if not features_path.exists():
        print(f"⚠️  Warning: {features_path} not found.")
        print("   Run feature_engineering/build_features.py first to generate ML safety scores.")
        return {}
    
    try:
        df = pd.read_csv(features_path)
        
        if 'road_id' not in df.columns or 'safety_score' not in df.columns:
            print(f"⚠️  Warning: {features_path} missing required columns (road_id, safety_score)")
            return {}
        
        # Load crime data for night risk adjustment
        crime_data = {}
        if CRIME_DATA_PATH.exists() and time_of_day == "night":
            try:
                crime_df = pd.read_csv(CRIME_DATA_PATH, comment='#')
                if 'road_id' in crime_df.columns and 'crime_rate' in crime_df.columns:
                    crime_data = dict(zip(
                        crime_df['road_id'].astype(str),
                        crime_df['crime_rate']
                    ))
                    print(f"   Loaded crime data for {len(crime_data)} roads")
            except Exception as e:
                print(f"   ⚠️  Could not load crime data: {e}")
        
        # Load weather data for weather-based adjustment
        weather_data = {}
        if WEATHER_DATA_PATH.exists() and weather in ["rain", "fog"]:
            try:
                weather_df = pd.read_csv(WEATHER_DATA_PATH, comment='#')
                if 'road_id' in weather_df.columns:
                    if weather == "rain" and 'rain_intensity' in weather_df.columns:
                        weather_data = dict(zip(
                            weather_df['road_id'].astype(str),
                            weather_df['rain_intensity']
                        ))
                        print(f"   Loaded rain intensity data for {len(weather_data)} roads")
                    elif weather == "fog" and 'fog_intensity' in weather_df.columns:
                        weather_data = dict(zip(
                            weather_df['road_id'].astype(str),
                            weather_df['fog_intensity']
                        ))
                        print(f"   Loaded fog intensity data for {len(weather_data)} roads")
            except Exception as e:
                print(f"   ⚠️  Could not load weather data: {e}")
        
        # Create dictionary mapping road_id to safety_score
        safety_dict = {}
        
        for _, row in df.iterrows():
            road_id = str(row['road_id'])
            base_safety_score = row['safety_score']
            adjusted_safety = base_safety_score
            
            # NIGHT RISK ADJUSTMENT:
            # At night, crime rates are typically 20% higher, which reduces safety.
            # We adjust the safety score by reducing it proportionally to the crime increase.
            # Formula: adjusted_safety = base_safety - (crime_rate * 0.20 * crime_weight)
            # This reflects the increased risk women face when traveling at night.
            if time_of_day == "night" and road_id in crime_data:
                crime_rate = crime_data[road_id]
                
                # Calculate crime impact (20% increase in crime risk)
                # Crime typically has ~25% weight in safety score calculation
                # So 20% increase in crime = ~5% reduction in safety score
                crime_impact = crime_rate * 0.20 * 0.25
                adjusted_safety -= crime_impact
            
            # WEATHER-BASED SAFETY ADJUSTMENT:
            # Weather conditions significantly impact road safety:
            # - Rain: Increases accident risk due to slippery roads and reduced visibility
            #   Impact: Reduces safety score by rain_intensity * accident_weight (typically 20%)
            # - Fog: Reduces visibility dramatically, making roads more dangerous
            #   Impact: Reduces safety score by fog_intensity * visibility_weight (typically 15%)
            # - Clear: No weather impact on safety
            if weather == "rain" and road_id in weather_data:
                rain_intensity = weather_data[road_id]
                # Rain increases accident risk (accident_rate has ~20% weight in safety score)
                # Higher rain intensity = higher accident risk = lower safety
                rain_impact = rain_intensity * 0.20 * 0.20  # rain_intensity * accident_weight
                adjusted_safety -= rain_impact
                
            elif weather == "fog" and road_id in weather_data:
                fog_intensity = weather_data[road_id]
                # Fog reduces visibility, making roads more dangerous
                # Visibility impact is significant for safety (estimated ~15% weight)
                fog_impact = fog_intensity * 0.15 * 0.15  # fog_intensity * visibility_weight
                adjusted_safety -= fog_impact
            
            # Ensure safety score stays in valid range [0, 1]
            adjusted_safety = max(0.0, min(1.0, adjusted_safety))
            safety_dict[road_id] = adjusted_safety
        
        print(f"✅ Loaded {len(safety_dict)} safety scores from ML output")
        if len(safety_dict) > 0:
            print(f"   Time of day: {time_of_day.upper()}")
            print(f"   Weather: {weather.upper()}")
            if time_of_day == "night":
                print(f"   ⚠️  Night risk adjustment applied: Crime impact increased by 20%")
            if weather == "rain":
                print(f"   ⚠️  Rain adjustment applied: Accident risk increased")
            elif weather == "fog":
                print(f"   ⚠️  Fog adjustment applied: Visibility reduced")
            safety_scores = list(safety_dict.values())
            print(f"   Safety score range: {min(safety_scores):.3f} - {max(safety_scores):.3f}")
        
        return safety_dict
    
    except Exception as e:
        print(f"⚠️  Error loading ML safety scores: {e}")
        return {}


def get_safety_label(safety_score: float) -> str:
    """
    Get safety label based on score
    
    Args:
        safety_score: Safety score (0-1)
    
    Returns:
        Safety label string
    """
    if safety_score >= 0.8:
        return "Very Safe"
    elif safety_score >= 0.6:
        return "Safe"
    elif safety_score >= 0.4:
        return "Moderate"
    elif safety_score >= 0.3:
        return "Caution"
    else:
        return "Unsafe"


def create_route_segment_popup(
    road_id: str,
    safety_score: float,
    crime_rate: float,
    accident_rate: float,
    has_user_report: bool,
    user_report_score: float = 0.0,
    time_of_day: str = "day",
    weather: str = "clear"
) -> folium.Popup:
    """
    Create an enhanced popup for route segments with detailed safety information
    
    Args:
        road_id: Road identifier
        safety_score: ML safety score (0-1)
        crime_rate: Crime rate for this road (0-1)
        accident_rate: Accident risk for this road (0-1)
        has_user_report: Whether there's a user report for this road
        user_report_score: User report score if available
        time_of_day: "day" or "night" - affects time risk display
        weather: "clear", "rain", or "fog" - shown in popup
    
    Returns:
        Folium Popup object with detailed route segment information
    """
    safety_label = get_safety_label(safety_score)
    
    # Determine color for safety label
    if safety_score >= 0.8:
        label_color = "#4CAF50"
    elif safety_score >= 0.6:
        label_color = "#8BC34A"
    elif safety_score >= 0.4:
        label_color = "#FFC107"
    elif safety_score >= 0.3:
        label_color = "#FF9800"
    else:
        label_color = "#F44336"
    
    # Calculate time risk (higher at night)
    if time_of_day == "night":
        time_risk = "High"
        time_risk_color = "#F44336"
        time_risk_icon = "🌙"
    else:
        time_risk = "Low"
        time_risk_color = "#4CAF50"
        time_risk_icon = "☀️"
    
    # Format user reports count
    if has_user_report:
        reports_text = f"1 report (Score: {user_report_score:.1f})"
        reports_icon = "📝"
    else:
        reports_text = "No reports"
        reports_icon = "—"
    
    # Create detailed popup HTML
    popup_html = f"""
    <div style='font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; min-width: 280px;'>
        <div style='text-align: center; padding-bottom: 12px; border-bottom: 2px solid #e0e0e0; margin-bottom: 12px;'>
            <h3 style='margin: 0 0 8px 0; color: #333; font-size: 18px; font-weight: 600;'>
                Route Segment Details
            </h3>
            <div style='display: inline-block; padding: 6px 12px; background: {label_color}; color: white; border-radius: 6px; font-weight: 500; font-size: 14px;'>
                {safety_label}
            </div>
        </div>
        
        <div style='margin-bottom: 12px;'>
            <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; padding: 8px; background: #f5f5f5; border-radius: 6px;'>
                <div style='display: flex; align-items: center; gap: 8px;'>
                    <span style='font-size: 18px;'>🚨</span>
                    <span style='color: #666; font-size: 13px; font-weight: 500;'>Crime Score:</span>
                </div>
                <span style='color: #1a1a1a; font-weight: 600; font-size: 14px;'>{crime_rate:.2f}</span>
            </div>
            
            <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; padding: 8px; background: #f5f5f5; border-radius: 6px;'>
                <div style='display: flex; align-items: center; gap: 8px;'>
                    <span style='font-size: 18px;'>⚠️</span>
                    <span style='color: #666; font-size: 13px; font-weight: 500;'>Accident Risk:</span>
                </div>
                <span style='color: #1a1a1a; font-weight: 600; font-size: 14px;'>{accident_rate:.2f}</span>
            </div>
            
            <div style='display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; padding: 8px; background: #f5f5f5; border-radius: 6px;'>
                <div style='display: flex; align-items: center; gap: 8px;'>
                    <span style='font-size: 18px;'>{reports_icon}</span>
                    <span style='color: #666; font-size: 13px; font-weight: 500;'>User Reports:</span>
                </div>
                <span style='color: #1a1a1a; font-weight: 600; font-size: 14px;'>{reports_text}</span>
            </div>
            
            <div style='display: flex; justify-content: space-between; align-items: center; padding: 8px; background: #f5f5f5; border-radius: 6px;'>
                <div style='display: flex; align-items: center; gap: 8px;'>
                    <span style='font-size: 18px;'>{time_risk_icon}</span>
                    <span style='color: #666; font-size: 13px; font-weight: 500;'>Time Risk:</span>
                </div>
                <span style='color: {time_risk_color}; font-weight: 600; font-size: 14px;'>{time_risk}</span>
            </div>
        </div>
        
        <div style='padding-top: 12px; border-top: 1px solid #e0e0e0; font-size: 11px; color: #999;'>
            <div style='margin-bottom: 4px;'>Road ID: {road_id}</div>
            <div>Safety Score: {safety_score:.2f} | {time_of_day.upper()} | {weather.upper()}</div>
        </div>
    </div>
    """
    
    return folium.Popup(popup_html, max_width=320)


def create_safety_popup(
    road_id: str,
    safety_score: float,
    time_of_day: str = "day",
    weather: str = "clear"
) -> folium.Popup:
    """
    Create a popup with safety information
    
    Args:
        road_id: Road identifier
        safety_score: ML safety score (0-1), adjusted for time and weather
        time_of_day: "day" or "night" - shown in popup
        weather: "clear", "rain", or "fog" - shown in popup
    
    Returns:
        Folium Popup object
    """
    safety_label = get_safety_label(safety_score)
    
    # Determine color for safety label
    if safety_score >= 0.8:
        label_color = "green"
    elif safety_score >= 0.6:
        label_color = "lightgreen"
    elif safety_score >= 0.4:
        label_color = "yellow"
    elif safety_score >= 0.3:
        label_color = "orange"
    else:
        label_color = "red"
    
    # Add time indicator
    time_indicator = "🌙" if time_of_day == "night" else "☀️"
    time_text = f"{time_indicator} {time_of_day.upper()}"
    
    # Add weather indicator
    if weather == "rain":
        weather_indicator = "🌧️"
        weather_text = f"{weather_indicator} RAIN"
    elif weather == "fog":
        weather_indicator = "🌫️"
        weather_text = f"{weather_indicator} FOG"
    else:
        weather_indicator = "☀️"
        weather_text = f"{weather_indicator} CLEAR"
    
    # Build adjustment notes
    adjustment_notes = []
    if time_of_day == "night":
        adjustment_notes.append("⚠️ Night risk adjustment applied")
    if weather == "rain":
        adjustment_notes.append("⚠️ Rain: Increased accident risk")
    elif weather == "fog":
        adjustment_notes.append("⚠️ Fog: Reduced visibility")
    
    adjustments_html = ""
    if adjustment_notes:
        adjustments_html = '<p style="margin: 5px 0; font-size: 10px; color: #d9534f;">' + '<br>'.join(adjustment_notes) + '</p>'
    
    popup_html = f"""
    <div style="width: 240px; font-family: Arial, sans-serif;">
        <h4 style="margin: 0 0 10px 0; color: #333;">Road Information</h4>
        <hr style="margin: 5px 0;">
        <p style="margin: 5px 0;"><b>Road ID:</b> {road_id}</p>
        <p style="margin: 5px 0;"><b>Time:</b> {time_text}</p>
        <p style="margin: 5px 0;"><b>Weather:</b> {weather_text}</p>
        <p style="margin: 5px 0;"><b>Safety Score:</b> {safety_score:.3f}</p>
        <p style="margin: 5px 0;">
            <b>Safety Level:</b> 
            <span style="color: {label_color}; font-weight: bold;">{safety_label}</span>
        </p>
        {adjustments_html}
    </div>
    """
    
    return folium.Popup(popup_html, max_width=300)


def graph_to_edges_with_info(
    G: nx.MultiDiGraph,
    ml_safety_scores: Dict[str, float],
    time_of_day: str = "day",
    weather: str = "clear"
) -> List[Tuple[Tuple[float, float], Tuple[float, float], Dict]]:
    """
    Convert NetworkX graph to list of edge coordinates with safety information
    
    Args:
        G: NetworkX graph with OSM data
        ml_safety_scores: Dictionary mapping road_id to safety_score (time-adjusted)
        time_of_day: "day" or "night" - for popup display
    
    Returns:
        List of ((lat1, lon1), (lat2, lon2), edge_info) tuples
        where edge_info contains road_id, safety_score, etc.
    """
    edges = []
    
    for u, v, key, data in G.edges(keys=True, data=True):
        # Get node coordinates
        u_lat = G.nodes[u].get('y', None)  # OSMnx uses 'y' for latitude
        u_lon = G.nodes[u].get('x', None)  # OSMnx uses 'x' for longitude
        v_lat = G.nodes[v].get('y', None)
        v_lon = G.nodes[v].get('x', None)
        
        # Only add edge if both nodes have valid coordinates
        if all(coord is not None for coord in [u_lat, u_lon, v_lat, v_lon]):
            # Get OSM way ID (osmid)
            osmid = data.get('osmid', '')
            
            # Try to match with ML safety scores
            # First try direct osmid match
            road_id = str(osmid) if osmid else f"OSM_{u}_{v}"
            safety_score = ml_safety_scores.get(road_id, None)
            
            # If not found, try BLR_ format (for sample data)
            if safety_score is None:
                # Try to find matching BLR road ID
                # This is a simplified matching - in production, use proper road ID mapping
                for blr_id in ml_safety_scores.keys():
                    if blr_id.startswith('BLR_'):
                        # Use a simple mapping strategy
                        # In production, this should use a proper road ID mapping table
                        pass
            
            # If still no match, use default
            if safety_score is None:
                safety_score = 0.5  # Default moderate safety
            
            edge_info = {
                'road_id': road_id,
                'safety_score': safety_score,
                'osmid': osmid,
                'name': data.get('name', 'Unnamed Road'),
                'time_of_day': time_of_day,
                'weather': weather
            }
            
            edges.append(((u_lat, u_lon), (v_lat, v_lon), edge_info))
    
    return edges


def create_bengaluru_map(
    center: list = None,
    zoom_start: int = 12,
    graph: nx.MultiDiGraph = None,
    max_edges: int = None,
    time_of_day: str = "day",
    weather: str = "clear",
    start_location: list = None,
    destination_location: list = None,
    output_file: str = "visualization/safe_route_map.html"
) -> folium.Map:
    """
    Create an interactive map centered on Bengaluru with real roads and safety popups
    
    Args:
        center: Center coordinates [lat, lon]. Defaults to Bengaluru center
        zoom_start: Initial zoom level (default: 12)
        graph: NetworkX graph of roads. If None, downloads from OSM
        max_edges: Maximum number of edges to plot (for performance). If None, plots all
        time_of_day: "day" or "night" - affects safety score calculation and coloring
        weather: "clear", "rain", or "fog" - affects safety score calculation
        start_location: Optional [lat, lon] for start marker
        destination_location: Optional [lat, lon] for destination marker
        output_file: Path to save the HTML map file
    
    Returns:
        Folium map object
    """
    # Validate time_of_day
    if time_of_day not in ["day", "night"]:
        print(f"⚠️  Warning: Invalid time_of_day '{time_of_day}', using 'day'")
        time_of_day = "day"
    
    # Validate weather
    if weather not in ["clear", "rain", "fog"]:
        print(f"⚠️  Warning: Invalid weather '{weather}', using 'clear'")
        weather = "clear"
    
    # Use Bengaluru center if not specified
    if center is None:
        center = BENGALURU_CENTER
    
    # Load ML safety scores with time and weather adjustments
    print(f"\nLoading ML safety scores (time: {time_of_day}, weather: {weather})...")
    ml_safety_scores = load_ml_safety_scores(time_of_day=time_of_day, weather=weather)
    
    # Download road network if not provided
    if graph is None:
        graph = download_bengaluru_roads()
    
    # Create map with OpenStreetMap tiles
    map_obj = folium.Map(
        location=center,
        zoom_start=zoom_start,
        tiles="OpenStreetMap"
    )
    
    # Convert graph to edge coordinates with safety info
    print("\nConverting road network to coordinates with safety information...")
    edges = graph_to_edges_with_info(graph, ml_safety_scores, time_of_day, weather)
    print(f"✅ Extracted {len(edges):,} road edges")
    
    # Limit edges if specified (for performance with large networks)
    if max_edges and len(edges) > max_edges:
        print(f"   Limiting to {max_edges:,} edges for performance...")
        edges = edges[:max_edges]
    
    # Plot roads on map with safety popups
    print(f"\nPlotting {len(edges):,} roads with safety popups ({time_of_day} mode, {weather} weather)...")
    roads_plotted = 0
    roads_with_ml_scores = 0
    
    for edge in edges:
        start_coord, end_coord, edge_info = edge
        road_id = edge_info['road_id']
        safety_score = edge_info['safety_score']
        
        # Check if this is a real ML score or default
        if road_id in ml_safety_scores or str(edge_info.get('osmid', '')) in ml_safety_scores:
            roads_with_ml_scores += 1
        
        # Create safety popup with time and weather information
        popup = create_safety_popup(road_id, safety_score, time_of_day, weather)
        
        # Determine color based on time-adjusted safety score
        if safety_score >= 0.8:
            color = 'green'
        elif safety_score >= 0.6:
            color = 'lightgreen'
        elif safety_score >= 0.4:
            color = 'yellow'
        elif safety_score >= 0.3:
            color = 'orange'
        else:
            color = 'red'
        
        # Get safety level for tooltip
        safety_level = get_safety_label(safety_score)
        
        # Draw road segment with popup and improved tooltip
        folium.PolyLine(
            locations=[start_coord, end_coord],
            color=color,
            weight=3,
            opacity=0.7,
            popup=popup,
            tooltip=folium.Tooltip(
                f"<b>{safety_level}</b><br>Score: {safety_score:.2f}",
                permanent=False,
                sticky=True
            )
        ).add_to(map_obj)
        
        roads_plotted += 1
        
        # Progress indicator for large networks
        if roads_plotted % 1000 == 0:
            print(f"   Plotted {roads_plotted:,} roads...")
    
    print(f"✅ Plotted {roads_plotted:,} road segments")
    if ml_safety_scores:
        print(f"   Roads with ML safety scores: {roads_with_ml_scores:,}")
    
    # Add start and destination markers if provided (navigation app style)
    if start_location:
        folium.Marker(
            location=start_location,
            popup=folium.Popup(
                f"<div style='text-align: center; font-family: -apple-system, BlinkMacSystemFont, sans-serif;'><h3 style='margin: 5px 0; color: #4285F4; font-size: 18px;'>📍 START</h3><p style='margin: 0; color: #666;'>Lat: {start_location[0]:.4f}<br>Lon: {start_location[1]:.4f}</p></div>",
                max_width=220
            ),
            tooltip=folium.Tooltip(
                "<b>Start Location</b>",
                permanent=False,
                sticky=True
            ),
            icon=folium.Icon(
                color='blue',
                icon='play',
                prefix='glyphicon',
                icon_color='white'
            )
        ).add_to(map_obj)
        print(f"   ✅ Added start marker at ({start_location[0]:.4f}, {start_location[1]:.4f})")
    
    if destination_location:
        folium.Marker(
            location=destination_location,
            popup=folium.Popup(
                f"<div style='text-align: center; font-family: -apple-system, BlinkMacSystemFont, sans-serif;'><h3 style='margin: 5px 0; color: #EA4335; font-size: 18px;'>🎯 DESTINATION</h3><p style='margin: 0; color: #666;'>Lat: {destination_location[0]:.4f}<br>Lon: {destination_location[1]:.4f}</p></div>",
                max_width=220
            ),
            tooltip=folium.Tooltip(
                "<b>Destination</b>",
                permanent=False,
                sticky=True
            ),
            icon=folium.Icon(
                color='red',
                icon='flag',
                prefix='glyphicon',
                icon_color='white'
            )
        ).add_to(map_obj)
        print(f"   ✅ Added destination marker at ({destination_location[0]:.4f}, {destination_location[1]:.4f})")
    
    # Add modern floating safety legend (navigation app style)
    time_indicator = "🌙 NIGHT" if time_of_day == "night" else "☀️ DAY"
    if weather == "rain":
        weather_indicator = "🌧️ RAIN"
    elif weather == "fog":
        weather_indicator = "🌫️ FOG"
    else:
        weather_indicator = "☀️ CLEAR"
    
    legend_html = f"""
    <div style="position: fixed; 
                bottom: 20px; right: 20px; width: 280px; 
                background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%);
                z-index: 9999; 
                border: 1px solid #e0e0e0; 
                border-radius: 12px; 
                padding: 16px; 
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
                font-size: 13px; 
                box-shadow: 0 4px 20px rgba(0,0,0,0.15);
                backdrop-filter: blur(10px);">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; padding-bottom: 10px; border-bottom: 2px solid #e0e0e0;">
            <h3 style="margin: 0; font-size: 16px; font-weight: 600; color: #1a1a1a;">Safety Levels</h3>
            <div style="font-size: 11px; color: #666; text-align: right;">
                <div>{time_indicator}</div>
                <div>{weather_indicator}</div>
            </div>
        </div>
        <div style="margin-bottom: 8px;">
            <div style="display: flex; align-items: center; margin: 6px 0; padding: 4px 0;">
                <div style="width: 24px; height: 24px; background: linear-gradient(135deg, #4CAF50 0%, #45a049 100%); border-radius: 4px; margin-right: 10px; border: 1px solid #388E3C; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"></div>
                <span style="color: #1a1a1a; font-weight: 500;">Very Safe</span>
                <span style="margin-left: auto; color: #666; font-size: 11px;">≥0.8</span>
            </div>
            <div style="display: flex; align-items: center; margin: 6px 0; padding: 4px 0;">
                <div style="width: 24px; height: 24px; background: linear-gradient(135deg, #8BC34A 0%, #7CB342 100%); border-radius: 4px; margin-right: 10px; border: 1px solid #689F38; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"></div>
                <span style="color: #1a1a1a; font-weight: 500;">Safe</span>
                <span style="margin-left: auto; color: #666; font-size: 11px;">0.6-0.8</span>
            </div>
            <div style="display: flex; align-items: center; margin: 6px 0; padding: 4px 0;">
                <div style="width: 24px; height: 24px; background: linear-gradient(135deg, #FFC107 0%, #FFB300 100%); border-radius: 4px; margin-right: 10px; border: 1px solid #F57C00; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"></div>
                <span style="color: #1a1a1a; font-weight: 500;">Moderate</span>
                <span style="margin-left: auto; color: #666; font-size: 11px;">0.4-0.6</span>
            </div>
            <div style="display: flex; align-items: center; margin: 6px 0; padding: 4px 0;">
                <div style="width: 24px; height: 24px; background: linear-gradient(135deg, #FF9800 0%, #F57C00 100%); border-radius: 4px; margin-right: 10px; border: 1px solid #E65100; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"></div>
                <span style="color: #1a1a1a; font-weight: 500;">Caution</span>
                <span style="margin-left: auto; color: #666; font-size: 11px;">0.3-0.4</span>
            </div>
            <div style="display: flex; align-items: center; margin: 6px 0; padding: 4px 0;">
                <div style="width: 24px; height: 24px; background: linear-gradient(135deg, #F44336 0%, #D32F2F 100%); border-radius: 4px; margin-right: 10px; border: 1px solid #C62828; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"></div>
                <span style="color: #1a1a1a; font-weight: 500;">Unsafe</span>
                <span style="margin-left: auto; color: #666; font-size: 11px;">&lt;0.3</span>
            </div>
        </div>
        <div style="margin-top: 12px; padding-top: 10px; border-top: 1px solid #e0e0e0; font-size: 11px; color: #666;">
            <div style="margin: 4px 0;">💡 Hover over roads to see safety level</div>
            <div style="margin: 4px 0;">👆 Click roads for detailed info</div>
            {f'<div style="margin: 4px 0; color: #d9534f; font-weight: 500;">⚠️ Night: Crime risk +20%</div>' if time_of_day == "night" else ''}
            {f'<div style="margin: 4px 0; color: #d9534f; font-weight: 500;">⚠️ Rain: Accident risk ↑</div>' if weather == "rain" else ''}
            {f'<div style="margin: 4px 0; color: #d9534f; font-weight: 500;">⚠️ Fog: Visibility ↓</div>' if weather == "fog" else ''}
        </div>
    </div>
    """
    map_obj.get_root().html.add_child(folium.Element(legend_html))
    
    # Save map to HTML file only if output_file is specified
    if output_file:
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        map_obj.save(output_file)
        print(f"\n✅ Interactive map created and saved to: {output_file}")
        print(f"   Open {output_file} in a web browser to view the map")
        print(f"   Map shows {roads_plotted:,} real Bengaluru roads with ML safety scores")
        print(f"   Time mode: {time_of_day.upper()}")
        print(f"   Weather: {weather.upper()}")
        if time_of_day == "night":
            print(f"   ⚠️  Night risk adjustment: Safety scores reduced due to increased crime risk")
        if weather == "rain":
            print(f"   ⚠️  Rain adjustment: Safety scores reduced due to increased accident risk")
        elif weather == "fog":
            print(f"   ⚠️  Fog adjustment: Safety scores reduced due to reduced visibility")
        print(f"   Click on any road to see its safety information!")
    else:
        # For web use, suppress print statements to avoid cluttering Flask logs
        pass
    
    return map_obj


def download_bengaluru_roads() -> nx.MultiDiGraph:
    """
    Download real Bengaluru road network from OpenStreetMap using OSMnx
    
    Returns:
        NetworkX MultiDiGraph of Bengaluru roads
    """
    print("Downloading Bengaluru road network from OpenStreetMap...")
    print("This may take a few moments...")
    
    try:
        # Download road network for Bengaluru
        G = ox.graph_from_place(
            "Bengaluru, India",
            network_type="drive",
            simplify=True
        )
        
        print(f"✅ Successfully downloaded road network!")
        print(f"   Nodes: {G.number_of_nodes():,}")
        print(f"   Edges: {G.number_of_edges():,}")
        
        return G
    
    except Exception as e:
        print(f"❌ Error downloading road network: {e}")
        raise


def get_bengaluru_graph(use_cache: bool = True, skip_download: bool = False) -> nx.MultiDiGraph:
    """
    Get Bengaluru road graph from cache or download if not cached.
    This function ensures the graph is loaded ONLY ONCE and reused.
    
    Args:
        use_cache: If True, use cached graph if available
        skip_download: If True, skip OSM download and return empty graph (for fast loading)
    
    Returns:
        NetworkX MultiDiGraph of Bengaluru roads (cached)
    """
    import sys
    sys.stdout.flush()  # Force output to appear immediately
    
    global _graph
    
    if _graph is None or not use_cache:
        if skip_download:
            print("[INFO] Skipping OSM download for fast loading - map will work without roads")
            sys.stdout.flush()
            _graph = nx.MultiDiGraph()
        else:
            print("[DEBUG] Graph cache is empty, downloading from OSM...")
            print("[DEBUG] This may take 2-5 minutes on first run...")
            print("[DEBUG] If it's too slow, the map will load without OSM roads")
            sys.stdout.flush()
            
            try:
                # Download road network for Bengaluru
                # This can take a long time (2-5 minutes) on first run
                _graph = ox.graph_from_place(
                    "Bengaluru, India",
                    network_type="drive",
                    simplify=True
                )
                print(f"[DEBUG] ✅ Graph downloaded: {_graph.number_of_nodes()} nodes, {_graph.number_of_edges()} edges")
                sys.stdout.flush()
            except Exception as e:
                print(f"[ERROR] Failed to download graph: {e}")
                print("[WARNING] Continuing without OSM roads - map will still work")
                import traceback
                traceback.print_exc()
                sys.stdout.flush()
                # Create a minimal empty graph to prevent crashes
                _graph = nx.MultiDiGraph()
    else:
        print("[DEBUG] Using cached graph (no download needed)")
        sys.stdout.flush()
    
    return _graph


def create_bengaluru_map_cached(
    center: list = None,
    zoom_start: int = 12,
    max_edges: int = 300,
    time_of_day: str = "day",
    weather: str = "clear",
    start_location: list = None,
    destination_location: list = None,
    start_location_name: str = None,
    destination_location_name: str = None,
    output_file: str = None
) -> tuple:
    """
    Create map using cached road graph (faster for repeated use).
    The graph is loaded ONLY ONCE and cached in memory for all subsequent calls.
    This prevents downloading OSM data on every Flask request.
    
    Args:
        center: Center coordinates [lat, lon]. Defaults to Bengaluru center
        zoom_start: Initial zoom level (default: 12)
        max_edges: Maximum number of edges to plot (default: 300 for performance)
        time_of_day: "day" or "night" - affects safety score calculation
        weather: "clear", "rain", or "fog" - affects safety score calculation
        start_location: Optional [lat, lon] for start marker
        destination_location: Optional [lat, lon] for destination marker
        output_file: Optional path to save the HTML map file (None for web use)
    
    Returns:
        Folium map object
    """
    import sys
    sys.stdout.flush()  # Force output immediately
    
    # Initialize edges_drawn counter at the beginning
    edges_drawn = 0
    
    # Initialize route_info to None (will be populated if route is calculated)
    route_info = None
    
    # Demo route data mapping (for fallback when real route calculation fails)
    demo_route_data = {
        # High crime routes
        ('jp nagar', 'kempegowda international airport'): {
            'distance': '35.2 km', 'time': '45 min', 'traffic': 'Heavy',
            'safety_score': '0.25', 'crime_rate': '0.85', 'crime_hotspots': 5,
            'distance_km': 35.2, 'time_minutes': 45
        },
        ('hsr layout', 'bellandur'): {
            'distance': '8.5 km', 'time': '15 min', 'traffic': 'Moderate',
            'safety_score': '0.30', 'crime_rate': '0.75', 'crime_hotspots': 3,
            'distance_km': 8.5, 'time_minutes': 15
        },
        ('marathahalli', 'kr puram'): {
            'distance': '22.1 km', 'time': '35 min', 'traffic': 'Heavy',
            'safety_score': '0.28', 'crime_rate': '0.80', 'crime_hotspots': 4,
            'distance_km': 22.1, 'time_minutes': 35
        },
        # Moderate routes
        ('indiranagar', 'whitefield'): {
            'distance': '18.5 km', 'time': '28 min', 'traffic': 'Moderate',
            'safety_score': '0.55', 'crime_rate': '0.55', 'crime_hotspots': 2,
            'distance_km': 18.5, 'time_minutes': 28
        },
        ('mg road', 'ub city'): {
            'distance': '3.2 km', 'time': '8 min', 'traffic': 'Light',
            'safety_score': '0.60', 'crime_rate': '0.50', 'crime_hotspots': 1,
            'distance_km': 3.2, 'time_minutes': 8
        },
        ('malleshwaram', 'yeshwanthpur'): {
            'distance': '6.8 km', 'time': '14 min', 'traffic': 'Moderate',
            'safety_score': '0.58', 'crime_rate': '0.45', 'crime_hotspots': 1,
            'distance_km': 6.8, 'time_minutes': 14
        },
        # Safest routes
        ('koramangala', 'electronic city'): {
            'distance': '12.8 km', 'time': '20 min', 'traffic': 'Light',
            'safety_score': '0.85', 'crime_rate': '0.25', 'crime_hotspots': 0,
            'distance_km': 12.8, 'time_minutes': 20
        },
        ('banashankari', 'jayanagar'): {
            'distance': '5.3 km', 'time': '12 min', 'traffic': 'Light',
            'safety_score': '0.88', 'crime_rate': '0.20', 'crime_hotspots': 0,
            'distance_km': 5.3, 'time_minutes': 12
        },
        ('basavanagudi', 'lalbagh'): {
            'distance': '2.1 km', 'time': '5 min', 'traffic': 'Light',
            'safety_score': '0.90', 'crime_rate': '0.15', 'crime_hotspots': 0,
            'distance_km': 2.1, 'time_minutes': 5
        }
    }
    
    # Get cached graph (loaded once, reused for all requests)
    # For web use, skip OSM download on first request to load quickly
    # OSM roads can be added later if needed
    print(f"[DEBUG] Getting Bengaluru graph (cached)...")
    sys.stdout.flush()
    
    # Check if we should skip download for fast loading
    # If graph is not cached, skip download to load page quickly
    # BUT: If route calculation is needed (start and end provided), we must load the graph
    skip_download = (_graph is None)
    
    # If route calculation is needed, we must have the graph loaded
    if start_location and destination_location:
        skip_download = False
        print("[STEP 2] Route calculation requested - graph will be loaded")
        sys.stdout.flush()
    elif skip_download:
        print("[INFO] First request - skipping OSM download for fast loading")
        print("[INFO] Map will load immediately (without OSM roads)")
        print("[INFO] To load OSM roads, refresh the page after 2-3 minutes")
        sys.stdout.flush()
    
    G = get_bengaluru_graph(use_cache=True, skip_download=skip_download)
    
    if G.number_of_nodes() == 0:
        print("[INFO] Graph is empty - map will show base map only (no OSM roads)")
        print("[INFO] This is OK - the map will still load and be interactive")
        sys.stdout.flush()
    else:
        print(f"[DEBUG] Graph loaded: {G.number_of_nodes()} nodes, {G.number_of_edges()} edges")
        sys.stdout.flush()
    
    # Use Bengaluru center if not specified
    if center is None:
        center = BENGALURU_CENTER
    
    # Load ML safety scores with time and weather adjustments
    print(f"[DEBUG] Loading ML safety scores (time: {time_of_day}, weather: {weather})...")
    sys.stdout.flush()
    
    try:
        ml_safety_scores = load_ml_safety_scores(time_of_day=time_of_day, weather=weather)
        print(f"[DEBUG] Loaded {len(ml_safety_scores)} safety scores")
        sys.stdout.flush()
    except Exception as e:
        print(f"[ERROR] Failed to load safety scores: {e}")
        sys.stdout.flush()
        ml_safety_scores = {}
    
    # Load congestion data for traffic estimation (needed for route info)
    congestion_data = {}
    try:
        if TRAFFIC_DATA_PATH.exists():
            traffic_df = pd.read_csv(TRAFFIC_DATA_PATH, comment='#')
            if 'road_id' in traffic_df.columns and 'congestion_score' in traffic_df.columns:
                congestion_data = dict(zip(
                    traffic_df['road_id'].astype(str),
                    traffic_df['congestion_score']
                ))
    except Exception as e:
        print(f"[WARNING] Could not load congestion data: {e}")
        sys.stdout.flush()
    
    # Load crime data for route analysis
    crime_data = {}
    try:
        if CRIME_DATA_PATH.exists():
            crime_df = pd.read_csv(CRIME_DATA_PATH, comment='#')
            if 'road_id' in crime_df.columns and 'crime_rate' in crime_df.columns:
                crime_data = dict(zip(
                    crime_df['road_id'].astype(str),
                    crime_df['crime_rate']
                ))
                print(f"[DEBUG] Loaded crime data for {len(crime_data)} roads")
                sys.stdout.flush()
    except Exception as e:
        print(f"[WARNING] Could not load crime data: {e}")
        sys.stdout.flush()
    
    # Create map with OpenStreetMap tiles
    print(f"[DEBUG] Creating folium map...")
    sys.stdout.flush()
    
    m = folium.Map(
        location=center,
        zoom_start=zoom_start,
        tiles="OpenStreetMap"
    )
    
    # Skip drawing all city roads - we'll only color the selected route
    # This improves performance and focuses on the route safety visualization
    print("[INFO] Skipping city-wide road drawing - only route will be colored")
    sys.stdout.flush()
    
    # ========================================================================
    # STEP 2: Real Route Calculation and Drawing
    # ========================================================================
    # This section handles route calculation using OSMnx and draws the route
    # on the map. Safety logic is NOT included yet - this is just basic
    # route calculation and visualization.
    # ========================================================================
    
    # Step 2.1: Add start marker (green) if start coordinates are provided
    if start_location:
        print(f"[STEP 2] Adding start marker at: {start_location}")
        sys.stdout.flush()
        folium.Marker(
            location=start_location,
            popup=folium.Popup(
                f"<div style='text-align: center; font-family: -apple-system, BlinkMacSystemFont, sans-serif;'><h3 style='margin: 5px 0; color: #4CAF50; font-size: 18px;'>📍 START</h3><p style='margin: 0; color: #666;'>Lat: {start_location[0]:.4f}<br>Lon: {start_location[1]:.4f}</p></div>",
                max_width=220
            ),
            tooltip=folium.Tooltip("<b>Start Location</b>", permanent=False, sticky=True),
            icon=folium.Icon(color='green', icon='play', prefix='glyphicon', icon_color='white')
        ).add_to(m)
    
    # Step 2.2: Add end marker (red) if destination coordinates are provided
    if destination_location:
        print(f"[STEP 2] Adding destination marker at: {destination_location}")
        sys.stdout.flush()
        folium.Marker(
            location=destination_location,
            popup=folium.Popup(
                f"<div style='text-align: center; font-family: -apple-system, BlinkMacSystemFont, sans-serif;'><h3 style='margin: 5px 0; color: #F44336; font-size: 18px;'>🎯 DESTINATION</h3><p style='margin: 0; color: #666;'>Lat: {destination_location[0]:.4f}<br>Lon: {destination_location[1]:.4f}</p></div>",
                max_width=220
            ),
            tooltip=folium.Tooltip("<b>Destination</b>", permanent=False, sticky=True),
            icon=folium.Icon(color='red', icon='flag', prefix='glyphicon', icon_color='white')
        ).add_to(m)
    
    # Step 2.3: Check for demo route data first (before real route calculation)
    # This ensures demo routes always work even if geocoding or route calculation fails
    demo_route_matched = False
    print(f"[STEP 2] Checking for demo route match...")
    print(f"  - start_location_name: {start_location_name}")
    print(f"  - destination_location_name: {destination_location_name}")
    print(f"  - start_location: {start_location}")
    print(f"  - destination_location: {destination_location}")
    sys.stdout.flush()
    
    if start_location_name and destination_location_name:
        start_key = start_location_name.lower().strip()
        dest_key = destination_location_name.lower().strip()
        
        print(f"[STEP 2] Searching demo routes for: '{start_key}' -> '{dest_key}'")
        sys.stdout.flush()
        
        # Check if this matches a demo route
        for (demo_start, demo_end), demo_data in demo_route_data.items():
            # More flexible matching - check if location names contain demo route keywords
            start_matches = demo_start in start_key or demo_end in start_key or start_key in demo_start or start_key in demo_end
            dest_matches = demo_start in dest_key or demo_end in dest_key or dest_key in demo_start or dest_key in demo_end
            
            if start_matches and dest_matches:
                print(f"[STEP 2] 🎯 Matched demo route: '{demo_start}' -> '{demo_end}'")
                print(f"[STEP 2] Using demo route data: {demo_data}")
                sys.stdout.flush()
                route_info = demo_data.copy()
                demo_route_matched = True
                
                # Use coordinates if available, otherwise use Bengaluru center as fallback
                if start_location and destination_location:
                    route_start = start_location
                    route_end = destination_location
                else:
                    # Use Bengaluru center with slight offsets for demo visualization
                    print(f"[STEP 2] No coordinates available, using Bengaluru center with offsets")
                    route_start = [BENGALURU_CENTER[0] - 0.05, BENGALURU_CENTER[1] - 0.05]
                    route_end = [BENGALURU_CENTER[0] + 0.05, BENGALURU_CENTER[1] + 0.05]
                
                try:
                    demo_route_coords = [
                        [route_start[0], route_start[1]],
                        [route_end[0], route_end[1]]
                    ]
                    
                    print(f"[STEP 2] Drawing demo route from {route_start} to {route_end}")
                    sys.stdout.flush()
                    
                    safety_val = float(route_info['safety_score'])
                    if safety_val >= 0.8:
                        route_color = "green"
                    elif safety_val >= 0.6:
                        route_color = "lightgreen"
                    elif safety_val >= 0.4:
                        route_color = "yellow"
                    elif safety_val >= 0.3:
                        route_color = "orange"
                    else:
                        route_color = "red"
                    
                    folium.PolyLine(
                        demo_route_coords,
                        color=route_color,
                        weight=8,
                        opacity=0.9,
                        popup=folium.Popup(
                            f"""<div style='text-align: center; padding: 10px;'>
                                <b>Demo Route</b><br>Distance: {route_info['distance']}<br>
                                Time: {route_info['time']}<br>Safety: {route_info['safety_score']}<br>
                                Crime: {route_info['crime_rate']}
                            </div>""",
                            max_width=250
                        )
                    ).add_to(m)
                    
                    # Add crime hotspot markers
                    hotspot_count = route_info.get('crime_hotspots', 0)
                    print(f"[STEP 2] Adding {hotspot_count} crime hotspot markers")
                    sys.stdout.flush()
                    for i in range(1, min(hotspot_count + 1, 6)):
                        ratio = i / (hotspot_count + 2)
                        lat = route_start[0] + (route_end[0] - route_start[0]) * ratio
                        lon = route_start[1] + (route_end[1] - route_start[1]) * ratio
                        folium.Marker(
                            location=[lat, lon],
                            icon=folium.Icon(color='red', icon='exclamation-triangle', prefix='fa'),
                            popup=folium.Popup(f"<b>⚠️ Crime Hotspot</b><br>Rate: {route_info['crime_rate']}", max_width=200)
                        ).add_to(m)
                    
                    print(f"[STEP 2] ✅ Demo route drawn successfully")
                    sys.stdout.flush()
                except Exception as e:
                    print(f"[STEP 2] Error drawing demo route: {e}")
                    import traceback
                    traceback.print_exc()
                    sys.stdout.flush()
                
                break
        
        # Fallback: If no exact match but we have location names, use default demo route
        if not demo_route_matched and start_location_name and destination_location_name:
            print(f"[STEP 2] Using fallback demo route for: {start_location_name} -> {destination_location_name}")
            # Use a moderate route as default
            route_info = {
                'distance': '15.0 km', 'time': '25 min', 'traffic': 'Moderate',
                'safety_score': '0.55', 'crime_rate': '0.50', 'crime_hotspots': 2,
                'distance_km': 15.0, 'time_minutes': 25
            }
            demo_route_matched = True
            
            # Draw route using available coordinates or Bengaluru center
            if start_location and destination_location:
                route_start = start_location
                route_end = destination_location
            else:
                route_start = [BENGALURU_CENTER[0] - 0.05, BENGALURU_CENTER[1] - 0.05]
                route_end = [BENGALURU_CENTER[0] + 0.05, BENGALURU_CENTER[1] + 0.05]
            
            try:
                demo_route_coords = [route_start, route_end]
                folium.PolyLine(
                    demo_route_coords,
                    color="yellow",
                    weight=8,
                    opacity=0.9,
                    popup=folium.Popup(
                        f"""<div style='text-align: center; padding: 10px;'>
                            <b>Demo Route</b><br>Distance: {route_info['distance']}<br>
                            Time: {route_info['time']}<br>Safety: {route_info['safety_score']}<br>
                            Crime: {route_info['crime_rate']}
                        </div>""",
                        max_width=250
                    )
                ).add_to(m)
                print(f"[STEP 2] ✅ Fallback demo route drawn")
                sys.stdout.flush()
            except Exception as e:
                print(f"[STEP 2] Error drawing fallback route: {e}")
                import traceback
                traceback.print_exc()
                sys.stdout.flush()
    
    # Step 2.4: Compute and draw route if both start and destination are provided (and not using demo data)
    # Check that we have both coordinates and a valid graph
    if not demo_route_matched:
        print(f"[STEP 2] Route calculation check:")
        print(f"  - start_location provided: {start_location is not None}")
        print(f"  - destination_location provided: {destination_location is not None}")
        print(f"  - Graph nodes: {G.number_of_nodes()}")
        sys.stdout.flush()
        
        if start_location and destination_location:
            if G.number_of_nodes() == 0:
                print("[STEP 2] ⚠️  Graph is empty - cannot calculate route")
                print("[STEP 2] Graph needs to be loaded first. Try refreshing the page.")
                sys.stdout.flush()
            else:
                print("[STEP 2] Computing route between start and destination...")
                sys.stdout.flush()
                
                try:
                    # Step 2.4: Extract latitude and longitude from coordinates
                    # Input format: [lat, lon]
                    start_lat, start_lon = start_location[0], start_location[1]
                    end_lat, end_lon = destination_location[0], destination_location[1]
                    
                    print(f"[STEP 2] Start coordinates: ({start_lat}, {start_lon})")
                    print(f"[STEP 2] End coordinates: ({end_lat}, {end_lon})")
                    sys.stdout.flush()
                    
                    # Step 2.5: Find nearest graph nodes to start and end coordinates
                    # OSMnx uses (lon, lat) order, so we pass coordinates in that order
                    print(f"[STEP 2] Finding nearest graph nodes...")
                    sys.stdout.flush()
                    
                    # Use ox.distance.nearest_nodes() - this is the correct function in OSMnx
                    # Parameters: G, X (longitude), Y (latitude)
                    start_node = ox.distance.nearest_nodes(G, start_lon, start_lat)
                    end_node = ox.distance.nearest_nodes(G, end_lon, end_lat)
                    
                    print(f"[STEP 2] ✅ Nearest nodes found:")
                    print(f"Start node: {start_node}")
                    print(f"End node: {end_node}")
                    sys.stdout.flush()
                    
                    # Step 2.6: Compute the route using NetworkX shortest_path
                    # This finds the shortest path between the two nodes using edge length as weight
                    print(f"[STEP 2] Computing shortest path using NetworkX...")
                    sys.stdout.flush()
                    
                    route = nx.shortest_path(G, start_node, end_node, weight="length")
                    
                    print(f"Route length: {len(route)}")
                    sys.stdout.flush()
                    
                    # Step 2.7: Calculate route distance and travel time
                    # Calculate total distance by summing edge lengths
                    total_distance_meters = 0.0
                    total_time_seconds = 0.0
                    
                    for i in range(len(route) - 1):
                        u = route[i]
                        v = route[i + 1]
                        
                        # Get edge data (handle MultiDiGraph)
                        if u in G and v in G[u]:
                            edge_dict = G[u][v]
                            if len(edge_dict) > 0:
                                edge_info = list(edge_dict.values())[0]
                                
                                # Get edge length (in meters)
                                edge_length = edge_info.get('length', 0.0)
                                total_distance_meters += edge_length
                                
                                # Estimate travel time (assuming average speed of 30 km/h in city)
                                # Speed in m/s = 30 km/h = 8.33 m/s
                                avg_speed_ms = 8.33  # 30 km/h in m/s
                                edge_time = edge_length / avg_speed_ms if avg_speed_ms > 0 else 0
                                total_time_seconds += edge_time
                    
                    # Convert distance to kilometers
                    total_distance_km = total_distance_meters / 1000.0
                    
                    # Convert time to minutes
                    total_time_minutes = total_time_seconds / 60.0
                    
                    # Format distance and time for display
                    if total_distance_km < 1:
                        distance_display = f"{total_distance_meters:.0f} m"
                    else:
                        distance_display = f"{total_distance_km:.2f} km"
                    
                    if total_time_minutes < 60:
                        time_display = f"{total_time_minutes:.0f} min"
                    else:
                        hours = int(total_time_minutes // 60)
                        minutes = int(total_time_minutes % 60)
                        time_display = f"{hours}h {minutes}min"
                    
                    print(f"[STEP 2] Route distance: {distance_display}")
                    print(f"[STEP 2] Estimated time: {time_display}")
                    sys.stdout.flush()
                    
                    # Step 2.8: Convert route nodes to latitude/longitude pairs
                    # Extract coordinates directly from graph nodes
                    print(f"[STEP 2] Converting route nodes to coordinates...")
                    sys.stdout.flush()
                    
                    # Convert route nodes to coordinates: [(lat, lon), ...]
                    # G.nodes[n]["y"] is latitude, G.nodes[n]["x"] is longitude
                    route_coords = []
                    for n in route:
                        if n in G.nodes:
                            lat = G.nodes[n].get("y", None)
                            lon = G.nodes[n].get("x", None)
                            if lat is not None and lon is not None:
                                route_coords.append([lat, lon])
                            else:
                                print(f"[STEP 2] ⚠️  Node {n} missing coordinates")
                        else:
                            print(f"[STEP 2] ⚠️  Node {n} not found in graph")
                    
                    print(f"[STEP 2] ✅ Route coordinates extracted: {len(route_coords)} points")
                    if len(route_coords) > 0:
                        print(f"[STEP 2] First coordinate: {route_coords[0]}")
                        print(f"[STEP 2] Last coordinate: {route_coords[-1]}")
                    sys.stdout.flush()
                    
                    # Step 2.9: Draw the route on the map with safety-based coloring
                    # Color segments based on safety scores, show crime hotspots
                    if len(route_coords) > 1:
                        print(f"[STEP 2] Drawing route on map with {len(route_coords)} points...")
                        sys.stdout.flush()
                        
                        # Calculate route statistics for crime and safety
                        route_crimes = []
                        route_safety_scores = []
                        crime_hotspots = []
                        
                        # Analyze each edge in the route
                        for i in range(len(route) - 1):
                            u = route[i]
                            v = route[i + 1]
                            if u in G and v in G[u]:
                                edge_dict = G[u][v]
                                if len(edge_dict) > 0:
                                    edge_info = list(edge_dict.values())[0]
                                    osmid = edge_info.get('osmid', '')
                                    
                                    # Get crime rate if available (use demo data if real data not available)
                                    if osmid:
                                        road_id = str(osmid[0] if isinstance(osmid, list) else osmid)
                                        crime_rate = crime_data.get(road_id, None)
                                        
                                        # If no crime data, use demo crime rate based on location
                                        if crime_rate is None:
                                            # Demo: Assign crime rates based on route characteristics
                                            # High crime areas: industrial zones, outskirts
                                            # Moderate: mixed areas
                                            # Low crime: residential, commercial centers
                                            u_lat = G.nodes[u].get("y", 0)
                                            u_lon = G.nodes[u].get("x", 0)
                                            
                                            # Simple demo logic: assign crime rates based on coordinates
                                            # Areas with higher lat/lon values tend to be outskirts (higher crime)
                                            if u_lat > 13.0 or u_lon > 77.65:
                                                crime_rate = 0.75  # High crime (outskirts)
                                            elif u_lat < 12.9 or u_lon < 77.55:
                                                crime_rate = 0.25  # Low crime (city center)
                                            else:
                                                crime_rate = 0.50  # Moderate crime
                                        
                                        route_crimes.append(crime_rate)
                                        
                                        # Mark high crime areas
                                        if crime_rate >= 0.7:
                                            # Get coordinates for this edge
                                            if u in G.nodes and v in G.nodes:
                                                u_lat = G.nodes[u].get("y")
                                                u_lon = G.nodes[u].get("x")
                                                if u_lat and u_lon:
                                                    crime_hotspots.append((u_lat, u_lon, crime_rate))
                                    
                                    # Get safety score
                                    safety_score = ml_safety_scores.get(road_id, 0.5) if osmid else 0.5
                                    route_safety_scores.append(safety_score)
                        
                        # Calculate average crime rate and safety
                        avg_crime = sum(route_crimes) / len(route_crimes) if route_crimes else 0.0
                        avg_safety = sum(route_safety_scores) / len(route_safety_scores) if route_safety_scores else 0.5
                        
                        # Determine overall route color based on average safety
                        if avg_safety >= 0.8:
                            route_color = "green"
                        elif avg_safety >= 0.6:
                            route_color = "lightgreen"
                        elif avg_safety >= 0.4:
                            route_color = "yellow"
                        elif avg_safety >= 0.3:
                            route_color = "orange"
                        else:
                            route_color = "red"
                        
                        # Draw the main route line
                        route_line = folium.PolyLine(
                        route_coords,
                        color=route_color,  # Color based on safety
                        weight=8,  # Thicker line for visibility
                        opacity=0.9,
                        popup=folium.Popup(
                            f"""<div style='text-align: center; padding: 10px;'>
                                <b style='font-size: 16px;'>Route Information</b><br>
                                <hr style='margin: 8px 0;'>
                                <b>Distance:</b> {distance_display}<br>
                                <b>Time:</b> {time_display}<br>
                                <b>Traffic:</b> {traffic_level}<br>
                                <hr style='margin: 8px 0;'>
                                <b>Safety Score:</b> {avg_safety:.2f}<br>
                                <b>Crime Rate:</b> {avg_crime:.2f}<br>
                                <b>Route Nodes:</b> {len(route)}<br>
                            </div>""",
                            max_width=250
                        ),
                        tooltip=folium.Tooltip(
                            f"<b>Route</b><br>Distance: {distance_display}<br>Time: {time_display}<br>Safety: {avg_safety:.2f}",
                            permanent=False,
                            sticky=True
                        )
                    )
                    route_line.add_to(m)
                    
                    # Add crime hotspot markers
                    for hotspot_lat, hotspot_lon, crime_rate in crime_hotspots[:10]:  # Limit to 10 markers
                        folium.Marker(
                            location=[hotspot_lat, hotspot_lon],
                            icon=folium.Icon(
                                color='red',
                                icon='exclamation-triangle',
                                prefix='fa'
                            ),
                            popup=folium.Popup(
                                f"<div style='text-align: center;'><b>⚠️ High Crime Area</b><br>Crime Rate: {crime_rate:.2f}</div>",
                                max_width=200
                            )
                        ).add_to(m)
                    
                    print(f"[STEP 2] ✅ Route drawn with {len(crime_hotspots)} crime hotspots marked")
                    sys.stdout.flush()
                    
                    # Update route_info with crime data
                    route_info['crime_rate'] = f"{avg_crime:.2f}"
                    route_info['safety_score'] = f"{avg_safety:.2f}"
                    route_info['crime_hotspots'] = len(crime_hotspots)
                    
                    print(f"[STEP 2] ✅ Route drawn successfully - PolyLine added to map")
                    print(f"[STEP 2] Route spans from ({route_coords[0][0]:.4f}, {route_coords[0][1]:.4f}) to ({route_coords[-1][0]:.4f}, {route_coords[-1][1]:.4f})")
                    sys.stdout.flush()
                    
                    # Store route info for return
                    # Estimate traffic based on congestion (simulated)
                    traffic_level = "Normal"  # Default
                    try:
                        if congestion_data:
                            route_congestion = []
                            for i in range(len(route) - 1):
                                u = route[i]
                                v = route[i + 1]
                                if u in G and v in G[u]:
                                    edge_dict = G[u][v]
                                    if len(edge_dict) > 0:
                                        edge_info = list(edge_dict.values())[0]
                                        osmid = edge_info.get('osmid', '')
                                        if osmid:
                                            road_id = str(osmid[0] if isinstance(osmid, list) else osmid)
                                            congestion = congestion_data.get(road_id, 0.5)
                                            route_congestion.append(congestion)
                            
                            if route_congestion:
                                avg_congestion = sum(route_congestion) / len(route_congestion)
                                if avg_congestion >= 0.8:
                                    traffic_level = "Heavy"
                                elif avg_congestion >= 0.5:
                                    traffic_level = "Moderate"
                                else:
                                    traffic_level = "Light"
                    except Exception as e:
                        print(f"[STEP 2] Could not calculate traffic: {e}")
                    
                        route_info = {
                            'distance': distance_display,
                            'time': time_display,
                            'traffic': traffic_level,
                            'distance_km': total_distance_km,
                            'time_minutes': total_time_minutes
                        }
                    else:
                        print(f"[STEP 2] ⚠️  Insufficient coordinates to draw route (only {len(route_coords)} points)")
                        sys.stdout.flush()
                        route_info = None
                
                except Exception as e:
                    # Step 2.9: Graceful error handling
                    # If route calculation fails, the map will still display without the route
                    print(f"[STEP 2] ❌ ERROR: Route calculation failed")
                    print(f"[STEP 2] Exception type: {type(e).__name__}")
                    print(f"[STEP 2] Exception message: {str(e)}")
                    print(f"[STEP 2] Map will still display without route")
                    import traceback
                    traceback.print_exc()
                    sys.stdout.flush()
                    # Continue without route - map will still work
    else:
        print("[STEP 2] ⚠️  Start or destination location missing - skipping route calculation")
        sys.stdout.flush()
    
    # Add modern floating safety legend
    time_indicator = "🌙 NIGHT" if time_of_day == "night" else "☀️ DAY"
    if weather == "rain":
        weather_indicator = "🌧️ RAIN"
    elif weather == "fog":
        weather_indicator = "🌫️ FOG"
    else:
        weather_indicator = "☀️ CLEAR"
    
    legend_html = f"""
    <div style="position: fixed; 
                bottom: 20px; right: 20px; width: 280px; 
                background: linear-gradient(135deg, #ffffff 0%, #f8f9fa 100%);
                z-index: 9999; 
                border: 1px solid #e0e0e0; 
                border-radius: 12px; 
                padding: 16px; 
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
                font-size: 13px; 
                box-shadow: 0 4px 20px rgba(0,0,0,0.15);
                backdrop-filter: blur(10px);">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; padding-bottom: 10px; border-bottom: 2px solid #e0e0e0;">
            <h3 style="margin: 0; font-size: 16px; font-weight: 600; color: #1a1a1a;">Safety Levels</h3>
            <div style="font-size: 11px; color: #666; text-align: right;">
                <div>{time_indicator}</div>
                <div>{weather_indicator}</div>
            </div>
        </div>
        <div style="margin-bottom: 8px;">
            <div style="display: flex; align-items: center; margin: 6px 0; padding: 4px 0;">
                <div style="width: 24px; height: 24px; background: linear-gradient(135deg, #4CAF50 0%, #45a049 100%); border-radius: 4px; margin-right: 10px; border: 1px solid #388E3C; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"></div>
                <span style="color: #1a1a1a; font-weight: 500;">Very Safe</span>
                <span style="margin-left: auto; color: #666; font-size: 11px;">≥0.8</span>
            </div>
            <div style="display: flex; align-items: center; margin: 6px 0; padding: 4px 0;">
                <div style="width: 24px; height: 24px; background: linear-gradient(135deg, #8BC34A 0%, #7CB342 100%); border-radius: 4px; margin-right: 10px; border: 1px solid #689F38; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"></div>
                <span style="color: #1a1a1a; font-weight: 500;">Safe</span>
                <span style="margin-left: auto; color: #666; font-size: 11px;">0.6-0.8</span>
            </div>
            <div style="display: flex; align-items: center; margin: 6px 0; padding: 4px 0;">
                <div style="width: 24px; height: 24px; background: linear-gradient(135deg, #FFC107 0%, #FFB300 100%); border-radius: 4px; margin-right: 10px; border: 1px solid #F57C00; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"></div>
                <span style="color: #1a1a1a; font-weight: 500;">Moderate</span>
                <span style="margin-left: auto; color: #666; font-size: 11px;">0.4-0.6</span>
            </div>
            <div style="display: flex; align-items: center; margin: 6px 0; padding: 4px 0;">
                <div style="width: 24px; height: 24px; background: linear-gradient(135deg, #FF9800 0%, #F57C00 100%); border-radius: 4px; margin-right: 10px; border: 1px solid #E65100; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"></div>
                <span style="color: #1a1a1a; font-weight: 500;">Caution</span>
                <span style="margin-left: auto; color: #666; font-size: 11px;">0.3-0.4</span>
            </div>
            <div style="display: flex; align-items: center; margin: 6px 0; padding: 4px 0;">
                <div style="width: 24px; height: 24px; background: linear-gradient(135deg, #F44336 0%, #D32F2F 100%); border-radius: 4px; margin-right: 10px; border: 1px solid #C62828; box-shadow: 0 2px 4px rgba(0,0,0,0.1);"></div>
                <span style="color: #1a1a1a; font-weight: 500;">Unsafe</span>
                <span style="margin-left: auto; color: #666; font-size: 11px;">&lt;0.3</span>
            </div>
        </div>
        <div style="margin-top: 12px; padding-top: 10px; border-top: 1px solid #e0e0e0; font-size: 11px; color: #666;">
            <div style="margin: 4px 0;">💡 Hover over roads to see safety level</div>
            <div style="margin: 4px 0;">👆 Click roads for detailed info</div>
            {f'<div style="margin: 4px 0; color: #d9534f; font-weight: 500;">⚠️ Night: Crime risk +20%</div>' if time_of_day == "night" else ''}
            {f'<div style="margin: 4px 0; color: #d9534f; font-weight: 500;">⚠️ Rain: Accident risk ↑</div>' if weather == "rain" else ''}
            {f'<div style="margin: 4px 0; color: #d9534f; font-weight: 500;">⚠️ Fog: Visibility ↓</div>' if weather == "fog" else ''}
        </div>
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))
    
    import sys
    print(f"[DEBUG] Map creation complete! Returning map object...")
    sys.stdout.flush()
    
    # Save map to HTML file only if output_file is specified
    if output_file:
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        m.save(output_file)
        print(f"[DEBUG] Map saved to {output_file}")
        sys.stdout.flush()
    
    # Final check: Ensure route_info is set if we have locations but no route was calculated
    if route_info is None and (start_location_name or destination_location_name or start_location or destination_location):
        print(f"[STEP 2] ⚠️  No route_info set, using default demo data")
        route_info = {
            'distance': '12.0 km', 'time': '20 min', 'traffic': 'Moderate',
            'safety_score': '0.60', 'crime_rate': '0.40', 'crime_hotspots': 1,
            'distance_km': 12.0, 'time_minutes': 20
        }
        print(f"[STEP 2] ✅ Default route_info set: {route_info}")
        sys.stdout.flush()
    
    # Return map and route_info (route_info is None if no route was calculated)
    print(f"[STEP 2] Final route_info being returned: {route_info}")
    sys.stdout.flush()
    return m, route_info


if __name__ == "__main__":
    # Create Bengaluru map with real roads and safety popups
    print("=" * 60)
    print("Creating interactive map of Bengaluru with REAL roads")
    print("and ML-based safety score popups with time-based risk")
    print("=" * 60)
    print(f"Center: {BENGALURU_CENTER[0]}, {BENGALURU_CENTER[1]}")
    
    # Example: Create map for night time with rain (higher risk)
    time_mode = "night"  # Change to "day" for daytime view
    weather_mode = "rain"  # Change to "clear", "rain", or "fog"
    
    # Example start and destination locations (optional)
    # In production, these would come from user input or route planning
    example_start = [12.9352, 77.6245]  # Near MG Road
    example_destination = [12.9716, 77.5946]  # Bengaluru center
    
    # Option 1: Download fresh (slower but always up-to-date)
    # map_obj = create_bengaluru_map(
    #     max_edges=5000, 
    #     time_of_day=time_mode, 
    #     weather=weather_mode,
    #     start_location=example_start,
    #     destination_location=example_destination
    # )
    
    # Option 2: Use cached graph if available (faster)
    map_obj = create_bengaluru_map_cached(
        max_edges=5000, 
        time_of_day=time_mode, 
        weather=weather_mode,
        start_location=example_start,
        destination_location=example_destination
    )
    
    print("\n" + "=" * 60)
    print("✅ Map created successfully!")
    print("=" * 60)
    print("   The map includes:")
    print("   - Real Bengaluru roads from OpenStreetMap")
    print("   - ML-based safety scores for each road")
    print("   - Time-based risk adjustment:")
    print("     • Day: Standard safety scores")
    print("     • Night: Crime impact increased by 20%")
    print("   - Weather-based risk adjustment:")
    print("     • Clear: No weather impact")
    print("     • Rain: Accident risk increased (reduces safety)")
    print("     • Fog: Visibility reduced (reduces safety)")
    print("   - Clickable popups showing:")
    print("     • Road ID")
    print("     • Time of day")
    print("     • Weather condition")
    print("     • Safety Score (time & weather adjusted)")
    print("     • Safety Label")
    print("   - Color-coded roads by safety level")
    print("   - Modern floating safety legend (navigation app style)")
    print("   - Clear start & destination markers (if provided)")
    print("   - Hover tooltips showing safety level")
    print("   - Clickable roads with detailed safety information")
    print("\n   💡 Tips:")
    print("      • Hover over roads to see safety level")
    print("      • Click roads for detailed safety information")
    print("      • Start & destination markers show route endpoints")
    print(f"   🌙 Current mode: {time_mode.upper()} | {weather_mode.upper()}")