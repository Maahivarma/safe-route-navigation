"""
Safe Route Suggestion System
Uses NetworkX and Dijkstra's algorithm to find the safest route
based on safety scores for each road segment
"""

import networkx as nx
import pickle
import pandas as pd
from typing import Dict, List, Tuple, Optional
from pathlib import Path


def create_road_graph(edges: List[Tuple[str, str]], safety_scores: Dict[str, float]) -> nx.Graph:
    """
    Create a NetworkX graph from road edges and assign safety-based weights
    
    Args:
        edges: List of (source, target) tuples representing road connections
        safety_scores: Dictionary mapping road_id to safety_score (0-1, higher = safer)
    
    Returns:
        NetworkX graph with edge weights based on inverse safety scores
    """
    G = nx.Graph()
    
    # Add edges to the graph
    for source, target in edges:
        G.add_edge(source, target)
    
    # Assign edge weights based on inverse safety score
    # We use the minimum safety score of the two connected nodes as the edge safety
    # This ensures we consider the safety of both endpoints
    for edge in G.edges():
        source, target = edge
        
        # Get safety scores for both nodes (default to 0.5 if not found)
        source_safety = safety_scores.get(source, 0.5)
        target_safety = safety_scores.get(target, 0.5)
        
        # Use the minimum safety score (most conservative approach)
        # or average if preferred: edge_safety = (source_safety + target_safety) / 2
        edge_safety = min(source_safety, target_safety)
        
        # Assign weight as inverse of safety score
        # Why inverse? Dijkstra finds the path with minimum total weight.
        # Higher safety_score = safer road = lower weight (we want to prefer it)
        # Lower safety_score = less safe road = higher weight (we want to avoid it)
        # Formula: weight = 1 / safety_score ensures safer roads have lower weights
        weight = 1.0 / (edge_safety + 0.001)  # Add small epsilon to avoid division by zero
        G[source][target]['weight'] = weight
        G[source][target]['safety_score'] = edge_safety
    
    return G


def find_safest_route(
    graph: nx.Graph,
    start: str,
    end: str,
    safety_scores: Dict[str, float]
) -> Optional[Tuple[List[str], float, float]]:
    """
    Find the safest route between start and end nodes using Dijkstra's algorithm
    
    Args:
        graph: NetworkX graph with safety-based edge weights
        start: Starting road/node ID
        end: Destination road/node ID
        safety_scores: Dictionary mapping road_id to safety_score
    
    Returns:
        Tuple of (route_path, total_weight, average_safety) or None if no path exists
        - route_path: List of road IDs from start to end
        - total_weight: Total weight of the path (inverse safety)
        - average_safety: Average safety score along the route
    """
    # Check if start and end nodes exist in the graph
    if start not in graph:
        raise ValueError(f"Start node '{start}' not found in graph")
    if end not in graph:
        raise ValueError(f"End node '{end}' not found in graph")
    
    try:
        # Use Dijkstra's algorithm to find shortest path (lowest total weight)
        # Since we use inverse safety as weight, this finds the path with highest total safety
        path = nx.shortest_path(graph, start, end, weight='weight', method='dijkstra')
        
        # Calculate total weight and average safety along the path
        total_weight = 0.0
        total_safety = 0.0
        path_length = len(path)
        
        for i in range(path_length - 1):
            source = path[i]
            target = path[i + 1]
            edge_weight = graph[source][target]['weight']
            edge_safety = graph[source][target]['safety_score']
            total_weight += edge_weight
            total_safety += edge_safety
        
        average_safety = total_safety / (path_length - 1) if path_length > 1 else 0.0
        
        return path, total_weight, average_safety
    
    except nx.NetworkXNoPath:
        return None


def compare_with_shortest_path(
    graph: nx.Graph,
    start: str,
    end: str
) -> Dict:
    """
    Compare safest route with shortest path (by number of edges)
    
    This demonstrates how safety-based routing differs from traditional shortest path:
    - Shortest path: Minimizes number of road segments (fewest turns/hops)
    - Safest path: Minimizes risk by preferring safer roads (may be longer)
    
    Args:
        graph: NetworkX graph
        start: Starting road/node ID
        end: Destination road/node ID
    
    Returns:
        Dictionary with comparison metrics
    """
    # Find shortest path (by number of edges, no weight consideration)
    try:
        shortest_path = nx.shortest_path(graph, start, end)
        shortest_length = len(shortest_path) - 1  # Number of edges
    except nx.NetworkXNoPath:
        shortest_path = None
        shortest_length = None
    
    # Find safest path (using safety-based weights)
    safety_scores = {node: graph.nodes[node].get('safety_score', 0.5) 
                    for node in graph.nodes()}
    safest_result = find_safest_route(graph, start, end, safety_scores)
    
    if safest_result:
        safest_path, _, avg_safety = safest_result
        safest_length = len(safest_path) - 1
    else:
        safest_path = None
        safest_length = None
        avg_safety = None
    
    return {
        'shortest_path': shortest_path,
        'shortest_length': shortest_length,
        'safest_path': safest_path,
        'safest_length': safest_length,
        'average_safety': avg_safety
    }


def suggest_safest_route(
    edges: List[Tuple[str, str]],
    safety_scores: Dict[str, float],
    start: str,
    end: str
) -> Optional[Dict]:
    """
    Main function to suggest the safest route between two points
    
    Args:
        edges: List of (source, target) tuples representing road connections
        safety_scores: Dictionary mapping road_id to safety_score (0-1, higher = safer)
        start: Starting road/node ID
        end: Destination road/node ID
    
    Returns:
        Dictionary with route information or None if no path exists
    """
    print("=" * 50)
    print("Safe Route Suggestion")
    print("=" * 50)
    
    # Create graph with safety-based weights
    print("Creating road graph with safety-based weights...")
    graph = create_road_graph(edges, safety_scores)
    print(f"Graph created: {graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges")
    
    # Find safest route
    print(f"\nFinding safest route from {start} to {end}...")
    result = find_safest_route(graph, start, end, safety_scores)
    
    if result is None:
        print("No path found between start and end nodes.")
        return None
    
    path, total_weight, average_safety = result
    
    print(f"\nSafest route found:")
    print(f"Path: {' -> '.join(path)}")
    print(f"Number of road segments: {len(path) - 1}")
    print(f"Average safety score: {average_safety:.4f}")
    print(f"Total weight (inverse safety): {total_weight:.4f}")
    
    # Compare with shortest path
    print("\n" + "-" * 50)
    print("Comparison with shortest path:")
    comparison = compare_with_shortest_path(graph, start, end)
    
    if comparison['shortest_path']:
        print(f"Shortest path: {' -> '.join(comparison['shortest_path'])}")
        print(f"Shortest path length: {comparison['shortest_length']} segments")
        print(f"Safest path length: {comparison['safest_length']} segments")
        
        if comparison['shortest_path'] != comparison['safest_path']:
            print("\nNote: Safest route differs from shortest route.")
            print("The safest route prioritizes road safety over distance.")
        else:
            print("\nNote: Safest route matches shortest route.")
    
    return {
        'path': path,
        'average_safety': average_safety,
        'total_weight': total_weight,
        'comparison': comparison
    }


def load_osm_graph(graph_path: str = "data/routing/bengaluru_road_graph.pkl"):
    """
    Load OSM road graph from saved pickle file
    
    Args:
        graph_path: Path to saved OSM graph pickle file
    
    Returns:
        NetworkX MultiDiGraph of Bengaluru roads
    """
    graph_file = Path(graph_path)
    if not graph_file.exists():
        raise FileNotFoundError(
            f"OSM graph not found at {graph_path}. "
            "Please run routing/fetch_osm_roads.py first to download Bengaluru road network."
        )
    
    with open(graph_file, 'rb') as f:
        G = pickle.load(f)
    
    return G


def map_safety_scores_to_osm(
    G: nx.MultiDiGraph,
    safety_scores: pd.DataFrame,
    road_id_column: str = 'road_id',
    safety_column: str = 'safety_score'
) -> nx.MultiDiGraph:
    """
    Map safety scores to OSM graph edges
    
    Args:
        G: OSM NetworkX graph
        safety_scores: DataFrame with road_id and safety_score columns
        road_id_column: Name of road ID column in DataFrame
        safety_column: Name of safety score column in DataFrame
    
    Returns:
        Graph with safety scores assigned to edges
    """
    # Create mapping from road_id to safety_score
    safety_dict = dict(zip(
        safety_scores[road_id_column].astype(str),
        safety_scores[safety_column]
    ))
    
    # Assign safety scores to edges based on OSM way IDs
    # OSM edges have 'osmid' attribute that can be matched
    for u, v, key, data in G.edges(keys=True, data=True):
        # Try to match OSM way ID to road_id
        osmid = str(data.get('osmid', ''))
        
        # Get safety score (default to 0.5 if not found)
        edge_safety = safety_dict.get(osmid, 0.5)
        
        # Store safety score in edge data
        G[u][v][key]['safety_score'] = edge_safety
        
        # Assign weight as inverse of safety score
        weight = 1.0 / (edge_safety + 0.001)
        G[u][v][key]['weight'] = weight
    
    return G


def find_safest_route_osm(
    G: nx.MultiDiGraph,
    start_coords: Tuple[float, float],
    end_coords: Tuple[float, float],
    safety_scores: pd.DataFrame
) -> Optional[Dict]:
    """
    Find safest route using OSM graph with real Bengaluru roads
    
    Args:
        G: OSM NetworkX graph
        start_coords: (latitude, longitude) of start point
        end_coords: (latitude, longitude) of end point
        safety_scores: DataFrame with road_id and safety_score
    
    Returns:
        Dictionary with route information
    """
    import osmnx as ox
    
    # Map safety scores to graph
    G = map_safety_scores_to_osm(G, safety_scores)
    
    # Find nearest nodes to start and end coordinates
    start_node = ox.distance.nearest_nodes(G, start_coords[1], start_coords[0])
    end_node = ox.distance.nearest_nodes(G, end_coords[1], end_coords[0])
    
    # Find safest route
    try:
        path = nx.shortest_path(G, start_node, end_node, weight='weight', method='dijkstra')
        
        # Calculate route statistics
        total_safety = 0.0
        total_length = 0.0
        edge_count = 0
        
        for i in range(len(path) - 1):
            u, v = path[i], path[i + 1]
            # Get edge with minimum weight (safest)
            edge_data = min(
                G[u][v].values(),
                key=lambda x: x.get('weight', float('inf'))
            )
            total_safety += edge_data.get('safety_score', 0.5)
            total_length += edge_data.get('length', 0.0)
            edge_count += 1
        
        avg_safety = total_safety / edge_count if edge_count > 0 else 0.0
        
        return {
            'path': path,
            'average_safety': avg_safety,
            'total_length': total_length,
            'edge_count': edge_count
        }
    
    except nx.NetworkXNoPath:
        return None


if __name__ == "__main__":
    # Example usage with simple graph
    edges = [
        ('BLR_001', 'BLR_002'),
        ('BLR_002', 'BLR_003'),
        ('BLR_001', 'BLR_004'),
        ('BLR_004', 'BLR_005'),
        ('BLR_003', 'BLR_005'),
        ('BLR_005', 'BLR_006')
    ]
    
    # Define safety scores (example values)
    safety_scores = {
        'BLR_001': 0.8,
        'BLR_002': 0.6,
        'BLR_003': 0.7,
        'BLR_004': 0.9,
        'BLR_005': 0.85,
        'BLR_006': 0.75
    }
    
    # Find safest route
    suggest_safest_route(edges, safety_scores, 'BLR_001', 'BLR_006')
