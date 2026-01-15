# Safe Route Suggestion System - Bengaluru

A comprehensive **production-ready** machine learning-based route suggestion system designed for safety-aware navigation in Bengaluru. The system provides intelligent route recommendations by analyzing crime data, traffic patterns, weather conditions, and real-time factors to suggest the safest routes between locations.

## 🎯 Project Overview

This system uses **OpenStreetMap + OSRM routing** with **custom safety analysis algorithms** to offer users a choice between:
- **Fastest Route**: Optimized for shortest travel time (standard navigation)
- **Safest Route**: Optimized for maximum safety score (safety-first navigation)

The system uses **route geometry analysis**, contextual risk multipliers (time and weather), and proximity-based crime risk scoring to prioritize user safety over distance when requested.

---

## 📸 Screenshots

### Main Interface
![Main interface](screenshots/map.png)

### Route Planning Panel
![Location inputs](screenshots/location.png)

### Navigation Overview
![Navigation overview](screenshots/navigation.png)

### Live Distance and ETA
![Distance metrics](screenshots/distance.png)

### Safety and Crime Checks
![Crime checks](screenshots/checking_crime.png)

### Full Route Summary
![Route summary](screenshots/overview.png)

### Legacy Visualization
![Route visualization](route_visualization.png)

---

## 🚀 Key Features

### Route Selection Modes

#### ⚡ Fastest Route
- Uses OSRM routing (OpenStreetMap)
- Optimizes for shortest travel time
- Standard navigation behavior
- Traffic overlay (demo)
- ETA calculation

#### 🛡️ Safest Route
- Requests multiple alternative routes from OSRM
- Analyzes each route using comprehensive safety scoring
- Selects route with highest safety score (even if longer)
- Context-aware safety analysis (time of day, weather)
- Crime hotspot visualization
- Route comparison metrics

### Live Navigation Features

- **Traffic Overlay (Demo)**:
  - Visual traffic overlay on the route
  - Color-coded segments for demo traffic levels
  - Toggle on/off in the UI

- **Crime Hotspot Visualization**:
  - Interactive map markers for crime hotspots
  - Severity-based color coding (High/Medium/Low)
  - Tooltip information on hover
  - Time-aware risk assessment (day/night)
  - Bounds-based filtering to reduce clutter

- **Context-Aware Safety**:
  - Time of day selection (Day/Night)
  - Weather condition selection (Clear/Rain/Fog)
  - Dynamic safety score adjustments
  - Real-time risk level updates

- **Turn-by-Turn Navigation**:
  - OSRM step instructions
  - Voice guidance (browser Text-to-Speech)
  - Step highlighting during GPS tracking

- **GPS Tracking (Mobile-first)**:
  - Live location tracking with re-route on deviation
  - Start/Stop navigation controls
  - Desktop support with warning

- **Safety Alerts**:
  - Incident alert markers (demo)
  - SOS button with demo payload logging

### Navigation Dashboard Metrics

Comprehensive route dashboard displaying:
- **Distance**: Route length in kilometers
- **ETA**: Estimated time of arrival with traffic
- **Safety Score**: Overall route safety (0-100%)
- **Crime Rate**: Crime risk percentage
- **Hotspot Count**: Number of crime hotspots along route
- **GPS Status**: Live tracking state
- **Voice**: Voice guidance state

---

## 📊 Safety Scoring Methodology

### Weighted Factor System

The safety score is calculated using a **dynamic weighted scoring system** that adjusts based on context:

#### Base Weights (Day, Clear Weather)
| Factor | Weight | Description |
|-------|--------|-------------|
| **Crime Severity** | 35% | Based on crime rates in route segments |
| **Time of Day** | 25% | Higher risk at night (night_risk > day_risk) |
| **Weather** | 15% | Rain and fog increase risk |
| **Hotspot Proximity** | 15% | Distance to crime hotspots |
| **Route Length** | 10% | Longer routes have slightly higher risk |

#### Dynamic Weight Adjustments

**Night Time Multipliers:**
- Time of Day: **1.6x** (60% increase)
- Weather: **1.4x** (40% increase)
- Crime Severity: **1.2x** (20% increase)
- Hotspot Proximity: **1.3x** (30% increase)

**Weather Multipliers:**
- **Clear**: No additional impact (1.0x)
- **Rain**: Weather weight **1.5x**, Time impact **1.2x**
- **Fog**: Weather weight **2.0x**, Time impact **1.4x** (most dangerous)

### Safety Score Calculation

```python
# Base weighted factors
weighted_risk = (
    weights['crime_severity'] * crime_severity_factor +
    weights['time_of_day'] * time_of_day_factor +
    weights['weather'] * weather_factor +
    weights['hotspot_proximity'] * hotspot_proximity_factor +
    weights['route_length'] * route_length_factor
)

# Safety score (inverse of risk)
safety_score = 1.0 - weighted_risk

# Normalized to [0, 1] range
safety_score = max(0.0, min(1.0, safety_score))
```

### Risk Level Classification

| Risk Level | Safety Score Range | Description |
|------------|-------------------|-------------|
| **Very Safe** | ≥ 0.75 | Excellent safety, minimal risk |
| **Safe** | 0.60 - 0.74 | Good safety, low risk |
| **Moderate** | 0.40 - 0.59 | Moderate safety, some risk areas |
| **Caution** | < 0.40 | Higher risk, exercise caution |

**Context-Aware Thresholds:**
- Night time: Thresholds reduced by 0.05
- Poor weather: Additional 0.05-0.10 reduction
- Combined effects: Up to 0.15 threshold reduction

### Crime Hotspot Detection

- **Hotspot Threshold**: Crime rate ≥ 5% (0.05)
- **Proximity Zones**:
  - **Close**: < 100 meters (high impact on safety score)
  - **Medium**: 100-500 meters (moderate impact)
  - **Far**: 500-1000 meters (low impact)
  - **Beyond**: > 1000 meters (no impact)

---

## 🏗️ System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         FRONTEND LAYER                          │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Interactive Map (Leaflet.js + OSRM)                    │  │
│  │  - Route visualization                                   │  │
│  │  - Crime hotspot markers                                │  │
│  │  - Real-time metrics dashboard                          │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  User Interface (HTML/CSS/JavaScript)                    │  │
│  │  - Route selection toggle (Fastest/Safest)                │  │
│  │  - Context inputs (Time of Day, Weather)                 │  │
│  │  - Navigation dashboard                                  │  │
│  │  - Turn-by-turn & voice guidance                         │  │
│  │  - SOS & incident alerts (demo)                          │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              ↕ HTTP/REST API
┌─────────────────────────────────────────────────────────────────┐
│                         API LAYER                                │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Flask Backend (app.py)                                   │  │
│  │  - POST /api/analyze-routes-safety                       │  │
│  │  - GET /api/crime-hotspots                                │  │
│  │  - POST /api/analyze-route-safety                         │  │
│  │  - CORS enabled for cross-origin requests                │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              ↕
┌─────────────────────────────────────────────────────────────────┐
│                      PROCESSING LAYER                           │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Route Safety Analyzer                                    │  │
│  │  - Crime hotspot proximity analysis                       │  │
│  │  - Context-aware safety scoring                           │  │
│  │  - Multi-route comparison                                 │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  OSRM Integration                                          │  │
│  │  - Route calculation + alternatives                        │  │
│  │  - Turn-by-turn steps                                      │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              ↕
┌─────────────────────────────────────────────────────────────────┐
│                        DATA LAYER                               │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Crime Data (CSV)                                         │  │
│  │  - Road-level crime rates                                 │  │
│  │  - Day/night risk analysis                                │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Traffic Data (CSV)                                       │  │
│  │  - Accident rates                                         │  │
│  │  - Congestion scores                                      │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Weather Data (CSV)                                       │  │
│  │  - Rain intensity                                         │  │
│  │  - Fog intensity                                         │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Safety Zones (CSV)                                      │  │
│  │  - Forest areas                                           │  │
│  │  - Safety zones                                          │  │
│  │  - Busy areas                                            │  │
│  │  - Lighting scores                                       │  │
│  │  - Police presence                                        │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              ↕
┌─────────────────────────────────────────────────────────────────┐
│                      MACHINE LEARNING LAYER                     │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  XGBoost Regressor                                        │  │
│  │  - Safety score prediction                                │  │
│  │  - Feature engineering                                    │  │
│  │  - Model training & evaluation                            │  │
│  └──────────────────────────────────────────────────────────┘  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  NetworkX Routing                                         │  │
│  │  - Graph-based route finding                             │  │
│  │  - Dijkstra's algorithm (safest path)                    │  │
│  │  - OSM road network integration                          │  │
│  └──────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘
```

### Component Interactions

1. **User Input** → Frontend captures origin, destination, route type, context
2. **Google Maps API** → Generates route alternatives (for safest route)
3. **Backend API** → Receives route polylines, analyzes safety
4. **Safety Analyzer** → Decodes polylines, calculates safety scores
5. **Data Sources** → Crime, traffic, weather data loaded and analyzed
6. **ML Models** → XGBoost predicts safety scores for route segments
7. **Response** → Ranked routes with safety metrics returned
8. **Frontend** → Visualizes routes, displays metrics, shows hotspots

---

## 🔄 Traffic Overlay (Demo)

Traffic visualization is currently provided as a demo overlay to avoid paid APIs. It shows traffic conditions along the route with color-coded segments and can be toggled on/off in the UI.

---

## 📁 Project Structure

```
safe-route-ml/
├── app.py                          # Flask backend server
├── requirements.txt                 # Python dependencies
├── README.md                       # This file
│
├── data/
│   ├── raw/                        # Raw CSV data files
│   │   ├── crime.csv               # Crime rates by road
│   │   ├── traffic.csv             # Traffic & accident data
│   │   ├── weather.csv             # Weather conditions
│   │   ├── safety_zones.csv        # Safety zone data
│   │   └── reports.csv             # User safety reports
│   └── processed/                  # Processed features
│       └── features.csv            # ML-ready features
│
├── routing/
│   ├── route_safety_analyzer.py    # Core safety analysis engine
│   ├── women_safety_route.py       # Women's safety routing
│   ├── safest_route.py             # Safest route algorithm
│   └── route_visualizer.py         # Route visualization
│
├── feature_engineering/
│   └── build_features.py           # Feature engineering pipeline
│
├── training/
│   └── train_model.py              # XGBoost model training
│
├── evaluation/
│   └── evaluate.py                 # Model evaluation
│
├── visualization/
│   ├── safe_route_map.html         # Interactive web interface
│   └── real_map.py                 # Map generation utilities
│
└── models/
    └── xgboost_safety_model.pkl    # Trained ML model
```

---

## 🚀 Installation & Setup

### Prerequisites

- Python 3.10 or higher
- Internet connection (for OSRM and map tiles)

### Installation Steps

1. **Clone the repository**
```bash
git clone <repository-url>
cd safe-route-ml
```

2. **Install dependencies**
```bash
pip install -r requirements.txt
```

3. **Prepare data** (optional, demo mode available)
```bash
# Feature engineering
python feature_engineering/build_features.py

# Train model
python training/train_model.py
```

4. **Run the application**
```bash
python app.py
```

5. **Access the interface**
   - Open browser to `http://localhost:5000`
   - Navigate to the interactive map interface

---

## 💻 Usage Examples

### Web Interface

1. **Select Route Type**: Choose "Fastest Route" or "Safest Route"
2. **Set Context**: Select time of day (Day/Night) and weather (Clear/Rain/Fog)
3. **Enter Locations**: Input origin and destination
4. **Calculate Route**: Click "Calculate Route" button
5. **View Results**: 
   - Route displayed on map
   - Metrics dashboard shows all statistics
   - Crime hotspots visualized
   - Route comparison available

### API Usage

#### Analyze Multiple Routes

```python
import requests

url = "http://localhost:5000/api/analyze-routes-safety"
payload = {
    "routes": [
        {
            "route_id": "fastest_route",
            "coordinates": [[12.97, 77.59], [12.98, 77.60]]
        },
        {
            "route_id": "alternative_route",
            "coordinates": [[12.97, 77.59], [12.99, 77.61]]
        }
    ],
    "time_of_day": "night",
    "weather": "rain"
}

response = requests.post(url, json=payload)
data = response.json()

# Access ranked routes
for route in data['routes']:
    print(f"Route: {route['route_id']}")
    print(f"Safety Score: {route['safety_score']:.2%}")
    print(f"Risk Level: {route['risk_level']}")
    print(f"Hotspots: {route['crime_hotspot_count']}")
```

#### Get Crime Hotspots

```python
url = "http://localhost:5000/api/crime-hotspots"
params = {
    "time_of_day": "night",
    "bounds": "12.9,77.5,13.0,77.6"  # Optional: lat_min,lng_min,lat_max,lng_max
}

response = requests.get(url, params=params)
hotspots = response.json()['hotspots']
```

---

## 🎭 Demo Mode

The system includes a **comprehensive demo-safe fallback mode** for presentations and interviews:

### Features

- **Automatic Activation**: When OSRM or backend APIs are unavailable
- **Realistic Mock Data**: Context-aware safety scores and steps
- **Visual Indicators**: Clear demo mode banner
- **Never Crashes**: All errors handled gracefully
- **Professional Logging**: Clear console messages

### Demo Scenarios

- No Google Maps API key → Mock routes generated
- Backend server down → Mock safety data used
- Network disconnected → Full functionality with mock data
- API quota exceeded → Graceful fallback

---

## ⚠️ Limitations

### Current Limitations

1. **Geographic Coverage**
   - Currently optimized for Bengaluru, India
   - Crime data limited to available datasets
   - Road network coverage depends on OSM data quality

2. **Data Sources**
   - Crime data may not be real-time
   - Weather data is static (not live weather API)
   - Traffic overlay is demo-only (no paid API)

3. **API Dependencies**
   - OSRM public API has rate limits and availability constraints
   - Network connectivity required for routing and tiles

4. **Safety Score Accuracy**
   - Based on historical data patterns
   - May not reflect real-time safety incidents
   - Context adjustments are heuristic-based

5. **Route Alternatives**
   - Limited to routes provided by OSRM
   - May not include all possible paths
   - Safety analysis only on provided alternatives

6. **Performance**
   - Multiple route analysis can be slow (2-5 seconds)
   - Large datasets may impact response time
   - No caching for repeated queries

### Known Issues

- Hotspot visualization limited to 50 markers (UI clutter prevention)
- Demo mode uses simplified polyline encoding
- Some edge cases in coordinate parsing may fail
- Mobile responsiveness could be improved

---

## 🔮 Future Enhancements

### Short-Term (1-3 months)

1. **Real-Time Data Integration**
   - Live weather API integration (OpenWeatherMap)
   - Real-time crime incident feeds
   - Live traffic API (beyond Google Maps)
   - Police presence API integration

2. **Enhanced User Experience**
   - Mobile app development (React Native)
   - Voice navigation integration
   - Offline mode with cached data
   - Route sharing and favorites

3. **Performance Optimization**
   - Response caching for common routes
   - Background route pre-calculation
   - Database optimization
   - CDN for static assets

4. **Advanced Features**
   - Route history and analytics
   - Safety trend analysis
   - Personalized safety preferences
   - Community reporting system

### Medium-Term (3-6 months)

1. **Machine Learning Improvements**
   - Real-time model retraining
   - Deep learning for safety prediction
   - Anomaly detection for unusual patterns
   - Reinforcement learning for route optimization

2. **Data Expansion**
   - Multi-city support (Delhi, Mumbai, etc.)
   - Historical safety trend analysis
   - Seasonal pattern recognition
   - User behavior analytics

3. **Integration Enhancements**
   - Uber/Ola API integration
   - Public transport safety scores
   - Emergency services integration
   - Social media sentiment analysis

4. **Advanced Visualization**
   - 3D route visualization
   - Heat maps for safety zones
   - Time-lapse safety changes
   - AR navigation overlay

### Long-Term (6-12 months)

1. **Platform Expansion**
   - iOS and Android native apps
   - Web app PWA optimization
   - API for third-party integrations
   - Enterprise solutions

2. **AI/ML Advancements**
   - Predictive safety modeling
   - Anomaly detection algorithms
   - Natural language route queries
   - Computer vision for road analysis

3. **Community Features**
   - User-generated safety reports
   - Community verification system
   - Safety ambassador program
   - Gamification elements

4. **Enterprise Features**
   - Fleet management integration
   - Corporate safety dashboards
   - API rate limiting and monetization
   - White-label solutions

---

## 📊 Technical Stack

### Backend
- **Flask**: Web framework and API server
- **Flask-CORS**: Cross-origin resource sharing
- **Pandas**: Data manipulation and analysis
- **NumPy**: Numerical computations
- **NetworkX**: Graph algorithms and routing
- **XGBoost**: Machine learning model

### Frontend
- **HTML5/CSS3**: Modern web standards
- **JavaScript (ES6+)**: Client-side logic
- **Leaflet.js**: Interactive map rendering
- **OSRM**: Route calculation and turn-by-turn steps
- **Bootstrap**: Responsive UI framework

### Data Processing
- **OSMnx**: OpenStreetMap data extraction
- **GeoPandas**: Geospatial data handling
- **Shapely**: Geometric operations

### Deployment
- **Production-ready**: Error handling, logging, CORS
- **Demo mode**: Fallback for presentations
- **Scalable architecture**: Modular design

---

## 📝 API Documentation

See [API_DOCUMENTATION.md](API_DOCUMENTATION.md) for detailed API endpoint documentation.

---

## 🤝 Contributing

This project is designed for demonstration and portfolio purposes. Contributions welcome for:
- Additional data sources
- Algorithm improvements
- UI/UX enhancements
- Documentation updates

---

## 📄 License

This project is for demonstration and educational purposes. Designed specifically for **safety-aware navigation** in urban environments.

---

## 👤 Author

**Safe Route ML Team**

A production-ready route suggestion system combining machine learning, real-time data, and user safety prioritization.

---

## 🙏 Acknowledgments

- OpenStreetMap and OSRM for routing and map data
- Bengaluru city data sources
- Open-source community for libraries and tools

---

**Built with ❤️ for safer navigation**
