# Route Selection System - Implementation Guide

## Overview

The route selection system has been enhanced to support **Fastest Route** vs **Safest Route** selection with full Google Directions API integration and backend safety analysis.

## Features Implemented

### 1. Route Type Selection
- Toggle between "Fastest Route" and "Safest Route"
- Default selection: "Safest Route"
- Professional UI with responsive design

### 2. Fastest Route Calculation
- Uses Google Directions API default routing
- Optimizes for shortest travel time
- Displays route in blue color (#4285f4)

### 3. Safest Route Calculation
- Requests multiple alternative routes from Google Directions API
- Analyzes each route by sending coordinates to backend API
- Selects route with highest safety score (even if longer)
- Displays route in green color (#34a853)

### 4. Route Visualization
- Distinct colors for fastest (blue) vs safest (green) routes
- Start and end markers with icons
- Automatic map bounds fitting
- Route polyline rendering on Leaflet map

### 5. Route Metrics Display
- Distance (kilometers)
- Estimated time (minutes)
- Safety score (percentage)
- Route comparison (when alternatives available)
- Professional metrics panel with close button

### 6. Backend API Endpoint
- **Endpoint**: `/api/analyze-route-safety`
- **Method**: POST
- **Request Body**:
  ```json
  {
    "coordinates": [[lat1, lng1], [lat2, lng2], ...],
    "time_of_day": "day" or "night"
  }
  ```
- **Response**:
  ```json
  {
    "safety_score": 0.75,
    "average_safety_score": 0.75,
    "route_analysis": [...],
    "warnings": [...]
  }
  ```

## Setup Instructions

### 1. Google Maps API Key

**IMPORTANT**: You need to add your Google Maps API key to use the route calculation feature.

1. Get your API key from [Google Cloud Console](https://console.cloud.google.com/google/maps-apis)
2. Enable the following APIs:
   - Directions API
   - Maps JavaScript API
   - Places API (optional, for address autocomplete)
3. Replace `YOUR_API_KEY` in `visualization/safe_route_map.html`:
   ```html
   <script src="https://maps.googleapis.com/maps/api/js?key=YOUR_ACTUAL_API_KEY&libraries=places,directions"></script>
   ```

### 2. Backend Server

The Flask backend server (`app.py`) includes the safety analysis endpoint. Make sure it's running:

```bash
python app.py
```

The server will be available at `http://localhost:5000`

### 3. Using the Route System

1. Open `visualization/safe_route_map.html` in a browser
2. Enter start location (address or coordinates like "12.9716,77.5946")
3. Enter destination location
4. Select route type (Fastest or Safest)
5. Click "Calculate Route"
6. View route on map and metrics in the panel

## Code Structure

### Frontend (`visualization/safe_route_map.html`)

- **Route Calculation System**: Comprehensive JavaScript module for route calculation
- **Google Directions Integration**: Uses Google Directions Service for routing
- **Leaflet Visualization**: Renders routes on Leaflet map
- **Metrics Display**: Shows route comparison and statistics
- **Error Handling**: Production-ready error handling and user feedback

### Backend (`app.py`)

- **API Endpoint**: `/api/analyze-route-safety`
- **Safety Analysis**: Analyzes route coordinates for safety scores
- **Integration**: Uses `WomenSafetyRouteSystem` for safety calculations
- **Error Handling**: Graceful fallbacks and error responses

## Production Considerations

### Security
- **API Key**: Never commit API keys to version control
- **CORS**: Configure CORS properly for production
- **Rate Limiting**: Implement rate limiting for API endpoints
- **Input Validation**: Validate all user inputs

### Performance
- **Caching**: Cache route calculations for frequently requested routes
- **Async Processing**: Consider async processing for complex safety analysis
- **Optimization**: Optimize polyline decoding for large routes

### Error Handling
- **API Failures**: Graceful fallbacks when Google Directions API fails
- **Backend Failures**: Default safety scores when backend unavailable
- **Network Errors**: User-friendly error messages

## API Usage Examples

### Calculate Fastest Route
```javascript
// Select fastest route
setRouteType('fastest');
// Enter locations and click Calculate Route
```

### Calculate Safest Route
```javascript
// Select safest route (default)
setRouteType('safest');
// Enter locations and click Calculate Route
```

### Programmatic Route Calculation
```javascript
// Set locations programmatically
document.getElementById('start-location').value = '12.9716,77.5946';
document.getElementById('end-location').value = '12.9352,77.6245';
// Calculate route
calculateRoute();
```

## Troubleshooting

### Routes Not Displaying
- Check Google Maps API key is valid
- Verify Directions API is enabled
- Check browser console for errors
- Ensure backend server is running

### Safety Analysis Not Working
- Verify backend server is running
- Check `/api/analyze-route-safety` endpoint is accessible
- Review server logs for errors
- Check network tab for API requests

### Map Not Loading
- Verify Leaflet CSS and JS are loaded
- Check map container element exists
- Verify coordinates are valid

## Future Enhancements

1. **Real-time Safety Updates**: Live safety score updates during navigation
2. **Route Alternatives Display**: Show all analyzed routes with comparison
3. **Address Autocomplete**: Google Places API integration for address search
4. **Route History**: Save and recall previous routes
5. **Custom Safety Preferences**: User-defined safety weightings
6. **Offline Support**: Cache routes for offline access

## Support

For issues or questions:
1. Check browser console for JavaScript errors
2. Check server logs for backend errors
3. Verify API keys are correctly configured
4. Review network requests in browser DevTools
