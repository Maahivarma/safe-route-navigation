"""
Fetch real Bengaluru road network from OpenStreetMap using OSMnx
Extracts road network graph and saves it for use in routing
"""

import osmnx as ox
import networkx as nx
import pandas as pd
import pickle
from pathlib import Path
import geopandas as gpd

# Define paths
DATA_DIR = Path("data")
PROCESSED_DATA_DIR = DATA_DIR / "processed"
ROUTING_DATA_DIR = DATA_DIR / "routing"

# Ensure directories exist
PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)
ROUTING_DATA_DIR.mkdir(parents=True, exist_ok=True)


def fetch_bengaluru_road_network():
    """
    Fetch Bengaluru road network from OpenStreetMap
    
    Returns:
        NetworkX MultiDiGraph of Bengaluru road network
    """
    print("=" * 50)
    print("Fetching Bengaluru Road Network from OSM")
    print("=" * 50)
    
    # Configure OSMnx settings
    ox.settings.log_console = True
    ox.settings.use_cache = True
    
    # Fetch road network for Bengaluru
    # Using 'drive' network type to get drivable roads
    print("\nDownloading road network for Bengaluru, Karnataka, India...")
    try:
        G = ox.graph_from_place(
            "Bengaluru, Karnataka, India",
            network_type="drive",
            simplify=True
        )
        print(f"\nSuccessfully fetched road network!")
        print(f"Nodes: {G.number_of_nodes():,}")
        print(f"Edges: {G.number_of_edges():,}")
        
        return G
    
    except Exception as e:
        print(f"\nError fetching OSM data: {e}")
        print("Note: This requires internet connection and OSM API access")
        return None


def extract_road_segments(G):
    """
    Extract road segments from OSM graph and create road_id mapping
    
    Args:
        G: NetworkX graph from OSM
    
    Returns:
        DataFrame with road segment information
    """
    print("\nExtracting road segments...")
    
    # Convert graph to GeoDataFrames
    nodes, edges = ox.graph_to_gdfs(G)
    
    # Create road segment IDs based on OSM way IDs
    edges['road_id'] = edges.index.get_level_values('osmid').astype(str)
    
    # Select relevant columns
    road_segments = edges[['road_id', 'name', 'highway', 'length', 'geometry']].copy()
    
    # Reset index to make road_id a regular column
    road_segments = road_segments.reset_index(drop=True)
    
    # Create unique road IDs (some OSM ways may have multiple edges)
    road_segments['road_id'] = 'OSM_' + road_segments['road_id'].astype(str)
    
    print(f"Extracted {len(road_segments)} road segments")
    
    return road_segments


def save_osm_data(G, road_segments):
    """
    Save OSM graph and road segments for later use
    
    Args:
        G: NetworkX graph
        road_segments: DataFrame with road segment information
    """
    print("\nSaving OSM data...")
    
    # Save graph as pickle
    graph_path = ROUTING_DATA_DIR / "bengaluru_road_graph.pkl"
    with open(graph_path, 'wb') as f:
        pickle.dump(G, f)
    print(f"Saved graph to: {graph_path}")
    
    # Save road segments as CSV
    segments_path = PROCESSED_DATA_DIR / "osm_road_segments.csv"
    # Save without geometry column (or convert to WKT if needed)
    road_segments_save = road_segments.drop(columns=['geometry'])
    road_segments_save.to_csv(segments_path, index=False)
    print(f"Saved road segments to: {segments_path}")
    
    # Save road segments with geometry as GeoJSON
    segments_geojson_path = ROUTING_DATA_DIR / "bengaluru_roads.geojson"
    road_segments.to_file(segments_geojson_path, driver='GeoJSON')
    print(f"Saved road segments (GeoJSON) to: {segments_geojson_path}")


def create_road_id_mapping(road_segments):
    """
    Create a mapping from OSM road IDs to simplified BLR road IDs
    for integration with existing data
    
    Args:
        road_segments: DataFrame with road segment information
    
    Returns:
        DataFrame with mapping
    """
    print("\nCreating road ID mapping...")
    
    # Sample first N roads to map to existing BLR_001 format
    # In production, you'd want a more sophisticated mapping
    mapping = pd.DataFrame({
        'osm_road_id': road_segments['road_id'].head(10).values,
        'blr_road_id': [f'BLR_{i:03d}' for i in range(1, 11)]
    })
    
    mapping_path = PROCESSED_DATA_DIR / "road_id_mapping.csv"
    mapping.to_csv(mapping_path, index=False)
    print(f"Saved road ID mapping to: {mapping_path}")
    
    return mapping


def main():
    """Main function to fetch and process Bengaluru OSM road network"""
    # Fetch road network
    G = fetch_bengaluru_road_network()
    
    if G is None:
        print("\nFailed to fetch OSM data. Please check your internet connection.")
        return
    
    # Extract road segments
    road_segments = extract_road_segments(G)
    
    # Save data
    save_osm_data(G, road_segments)
    
    # Create mapping (optional, for integration with sample data)
    create_road_id_mapping(road_segments)
    
    print("\n" + "=" * 50)
    print("OSM Data Fetching Complete!")
    print("=" * 50)
    print("\nNext steps:")
    print("1. Map safety scores to OSM road segments")
    print("2. Use the graph in routing/safest_route.py")
    print("3. Integrate with real-time weather and time-of-day data")


if __name__ == "__main__":
    main()
