# Expected Output Guide

## When you run `python app.py`, you should see:

```
============================================================
Starting Bengaluru Safe Route Map Flask Server
============================================================

Server will be available at:
   http://localhost:5000

URL Parameters:
   ?time_of_day=day|night
   ?weather=clear|rain|fog
   ?max_edges=300 (optional)

Examples:
   http://localhost:5000
   http://localhost:5000?time_of_day=night
   http://localhost:5000?time_of_day=night&weather=rain

============================================================
Press CTRL+C to stop the server
============================================================

 * Running on http://127.0.0.1:5000
 * Running on http://0.0.0.0:5000
Press CTRL+C to quit
```

## When you make a request (open browser or curl), you should see:

```
============================================================
Flask Request Received
============================================================
Parameters received:
  - time_of_day: day
  - weather: clear
  - max_edges: 300

Creating folium map...
[DEBUG] Getting Bengaluru graph (cached)...
[DEBUG] Graph cache is empty, downloading from OSM...
[DEBUG] This may take a few moments...
[DEBUG] Graph downloaded: XXXX nodes, XXXX edges
[DEBUG] Graph loaded: XXXX nodes, XXXX edges
[DEBUG] Loading ML safety scores (time: day, weather: clear)...
Loading ML safety scores (time: day, weather: clear)...
   Loaded X safety scores from ML output
   Time of day: DAY
   Weather: CLEAR
   Safety score range: 0.XXX - 0.XXX
[DEBUG] Loaded X safety scores
[DEBUG] Creating folium map...
[DEBUG] Drawing 300 road edges...
[DEBUG] Drawn 300 road segments
Map object created successfully
   Map type: <class 'folium.folium.Map'>
Converting map to HTML...
Map HTML generated successfully
   HTML length: XXXXX characters

Rendering HTML template...
HTML response generated
   Response length: XXXXX characters
============================================================

127.0.0.1 - - [DATE] "GET / HTTP/1.1" 200 -
```

## Notes:

1. **First Request**: Will download OSM data (takes time)
2. **Subsequent Requests**: Will use cached graph (fast)
3. **All print statements** appear in the terminal/console where you ran `python app.py`
4. **Debug statements** are prefixed with `[DEBUG]` for easy identification

## To see the output:

1. Open a terminal/command prompt
2. Navigate to the project directory
3. Run: `python app.py`
4. Open browser to: `http://localhost:5000`
5. Watch the terminal for all print statements
