"""
Test script for Advanced Route Safety Analysis API
Demonstrates usage and validates functionality
"""

import requests
import json
from typing import List, Dict


def test_analyze_routes_api():
    """Test the /api/analyze-routes-safety endpoint"""
    
    base_url = "http://localhost:5000"
    endpoint = f"{base_url}/api/analyze-routes-safety"
    
    # Sample polylines (encoded coordinates for Bengaluru area)
    # These are example encoded polylines - replace with real ones from Google Maps
    test_routes = [
        {
            "route_id": "fastest_route",
            "polyline": "_p~iF~ps|U_ulLnnqC_mqNvxq`@"
        },
        {
            "route_id": "alternative_route_1",
            "polyline": "_p~iF~ps|U_ulLnnqC_mqNvxq`@"
        },
        {
            "route_id": "alternative_route_2",
            "polyline": "_p~iF~ps|U_ulLnnqC_mqNvxq`@"
        }
    ]
    
    # Test case 1: Day time, clear weather
    print("=" * 60)
    print("Test Case 1: Day time, clear weather")
    print("=" * 60)
    
    payload = {
        "routes": test_routes,
        "time_of_day": "day",
        "weather": "clear"
    }
    
    try:
        response = requests.post(endpoint, json=payload, timeout=10)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"\nAnalyzed {data['analysis_metadata']['total_routes_analyzed']} routes")
            print("\nRanked Routes (by safety score):")
            print("-" * 60)
            
            for i, route in enumerate(data['routes'], 1):
                print(f"\n{i}. Route ID: {route['route_id']}")
                print(f"   Safety Score: {route['safety_score']:.4f}")
                print(f"   Risk Level: {route['risk_level']}")
                print(f"   Crime Hotspots: {route['crime_hotspot_count']}")
                print(f"   Distance: {route['total_distance_km']} km")
                print(f"   Weighted Factors:")
                for factor, value in route['weighted_factors'].items():
                    print(f"     - {factor}: {value:.4f}")
        else:
            print(f"Error: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")
    
    # Test case 2: Night time, rain
    print("\n" + "=" * 60)
    print("Test Case 2: Night time, rain")
    print("=" * 60)
    
    payload = {
        "routes": test_routes[:2],  # Test with 2 routes
        "time_of_day": "night",
        "weather": "rain"
    }
    
    try:
        response = requests.post(endpoint, json=payload, timeout=10)
        print(f"Status Code: {response.status_code}")
        
        if response.status_code == 200:
            data = response.json()
            print(f"\nAnalyzed {data['analysis_metadata']['total_routes_analyzed']} routes")
            print("\nRanked Routes:")
            print("-" * 60)
            
            for i, route in enumerate(data['routes'], 1):
                print(f"\n{i}. {route['route_id']}: {route['risk_level']} "
                      f"(Score: {route['safety_score']:.4f})")
        else:
            print(f"Error: {response.text}")
            
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")
    
    # Test case 3: Error handling - invalid input
    print("\n" + "=" * 60)
    print("Test Case 3: Error handling - invalid time_of_day")
    print("=" * 60)
    
    payload = {
        "routes": test_routes,
        "time_of_day": "invalid",  # Invalid value
        "weather": "clear"
    }
    
    try:
        response = requests.post(endpoint, json=payload, timeout=10)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()}")
        
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")


def test_health_endpoint():
    """Test the health check endpoint"""
    print("\n" + "=" * 60)
    print("Testing Health Endpoint")
    print("=" * 60)
    
    try:
        response = requests.get("http://localhost:5000/health", timeout=5)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.json()}")
    except requests.exceptions.RequestException as e:
        print(f"Request failed: {e}")


if __name__ == "__main__":
    print("Advanced Route Safety Analysis API Test Suite")
    print("=" * 60)
    print("\nMake sure the Flask server is running:")
    print("  python app.py")
    print("\n" + "=" * 60 + "\n")
    
    # Test health endpoint first
    test_health_endpoint()
    
    # Test main API endpoint
    test_analyze_routes_api()
    
    print("\n" + "=" * 60)
    print("Test Suite Complete")
    print("=" * 60)
