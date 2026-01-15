"""
Test script to show map creation output
"""

from visualization.real_map import create_bengaluru_map_cached

print("=" * 60)
print("Testing Map Creation")
print("=" * 60)

print("\n1. Creating map with default parameters...")
try:
    m = create_bengaluru_map_cached(
        time_of_day="day",
        weather="clear",
        max_edges=300
    )
    print(f"✅ Map object created: {type(m)}")
    
    print("\n2. Converting map to HTML...")
    map_html = m._repr_html_()
    print(f"✅ HTML generated: {len(map_html)} characters")
    print(f"   First 200 characters: {map_html[:200]}...")
    
    print("\n3. Testing with different parameters...")
    m2 = create_bengaluru_map_cached(
        time_of_day="night",
        weather="rain",
        max_edges=300
    )
    print(f"✅ Second map created successfully")
    
    print("\n" + "=" * 60)
    print("✅ All tests passed!")
    print("=" * 60)
    
except Exception as e:
    print(f"\n❌ Error: {e}")
    import traceback
    traceback.print_exc()
