# Troubleshooting Infinite Loading Issue

## Problem
The page keeps loading and never finishes.

## Likely Causes

1. **OSM Download is Blocking**: Downloading Bengaluru road network from OpenStreetMap can take a long time (several minutes) and blocks the request.

2. **No Output Visible**: Print statements might be buffered and not showing immediately.

## Solutions

### Solution 1: Test Flask is Working
First, verify Flask is running:
```bash
python app.py
```

Then open: `http://localhost:5000/test`

If you see "Flask is working!", then Flask is fine and the issue is with map generation.

### Solution 2: Check Terminal Output
When you access `http://localhost:5000`, watch the terminal where you ran `python app.py`. You should see:
- `[DEBUG]` messages showing progress
- Any error messages

### Solution 3: Reduce Initial Load
The map is set to draw 300 edges by default. If OSM download is slow, try:
- URL: `http://localhost:5000?max_edges=50` (much faster)

### Solution 4: Check Internet Connection
OSM download requires internet. If offline, the download will hang.

### Solution 5: Use Cached Graph
If you've run the map before, the graph should be cached. Check if `data/routing/bengaluru_road_graph.pkl` exists.

## Quick Fix: Skip OSM Initially

If OSM download is the problem, you can modify the code to skip it temporarily and show an empty map first.

## Expected Behavior

**First Request** (if graph not cached):
- Takes 2-5 minutes (OSM download)
- Shows `[DEBUG] Graph cache is empty, downloading from OSM...`
- Terminal will show progress

**Subsequent Requests**:
- Should be fast (< 5 seconds)
- Uses cached graph
- Shows `[DEBUG] Using cached graph (no download needed)`

## Debug Steps

1. Run: `python app.py`
2. Open: `http://localhost:5000/test` - Should work immediately
3. Open: `http://localhost:5000` - Watch terminal for output
4. Check terminal for `[DEBUG]` messages
5. If stuck on "downloading from OSM", wait 2-5 minutes OR check internet connection
