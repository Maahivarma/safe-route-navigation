"""
Feature Engineering for Safe Route Suggestion System
Bengaluru-based data; user reports are simulated
"""

import pandas as pd
import numpy as np
from pathlib import Path

# Define paths
RAW_DATA_DIR = Path("data/raw")
PROCESSED_DATA_DIR = Path("data/processed")

# Ensure processed directory exists
PROCESSED_DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_data():
    """Load Bengaluru-based CSV files from data/raw/"""
    print("Loading Bengaluru-based data files...")
    
    # Load crime data (includes night_risk and day_risk)
    crime_df = pd.read_csv(RAW_DATA_DIR / "crime.csv", comment='#')
    print(f"Loaded crime data: {len(crime_df)} rows")
    
    # Load traffic data
    traffic_df = pd.read_csv(RAW_DATA_DIR / "traffic.csv", comment='#')
    print(f"Loaded traffic data: {len(traffic_df)} rows")
    
    # Load reports data (simulated user safety reports)
    reports_df = pd.read_csv(RAW_DATA_DIR / "reports.csv", comment='#')
    print(f"Loaded reports data: {len(reports_df)} rows")
    
    # Load weather data (rain and fog intensity)
    weather_df = pd.read_csv(RAW_DATA_DIR / "weather.csv", comment='#')
    print(f"Loaded weather data: {len(weather_df)} rows")
    
    # Load safety zones data
    safety_zones_df = pd.read_csv(RAW_DATA_DIR / "safety_zones.csv", comment='#')
    print(f"Loaded safety zones data: {len(safety_zones_df)} rows")
    
    return crime_df, traffic_df, reports_df, weather_df, safety_zones_df


def merge_datasets(crime_df, traffic_df, reports_df, weather_df, safety_zones_df):
    """Merge all datasets using road_id"""
    print("\nMerging datasets on road_id...")
    
    # Merge crime and traffic data
    merged_df = pd.merge(crime_df, traffic_df, on="road_id", how="outer")
    
    # Merge with reports data
    merged_df = pd.merge(merged_df, reports_df, on="road_id", how="outer")
    
    # Merge with weather data
    merged_df = pd.merge(merged_df, weather_df, on="road_id", how="outer")
    
    # Merge with safety zones data
    merged_df = pd.merge(merged_df, safety_zones_df, on="road_id", how="outer")
    
    print(f"Merged dataset: {len(merged_df)} rows, {len(merged_df.columns)} columns")
    
    return merged_df


def normalize_column(series, min_val=None, max_val=None):
    """Normalize a column to range 0-1 using min-max scaling"""
    if min_val is None:
        min_val = series.min()
    if max_val is None:
        max_val = series.max()
    
    if max_val == min_val:
        return pd.Series([0.5] * len(series), index=series.index)
    
    normalized = (series - min_val) / (max_val - min_val)
    return normalized


def build_features():
    """Main function to build features from raw data"""
    print("=" * 50)
    print("Feature Engineering: Building Safety Features")
    print("Bengaluru-based data; user reports are simulated")
    print("=" * 50)
    
    # Load data
    crime_df, traffic_df, reports_df, weather_df, safety_zones_df = load_data()
    
    # Merge datasets
    features_df = merge_datasets(crime_df, traffic_df, reports_df, weather_df, safety_zones_df)
    
    # Fill missing values with 0
    print("\nFilling missing values with 0...")
    features_df = features_df.fillna(0)
    
    # Normalize columns to range 0-1
    print("\nNormalizing columns to range 0-1...")
    columns_to_normalize = [
        'crime_rate',
        'night_risk',
        'day_risk',
        'accident_rate',
        'congestion_score',
        'user_report_score',
        'rain_intensity',
        'fog_intensity'
    ]
    
    for col in columns_to_normalize:
        if col in features_df.columns:
            features_df[col] = normalize_column(features_df[col])
            print(f"Normalized {col}")
    
    # Create safety_score
    # Formula: safety_score = 1 - (weighted sum of risk factors)
    # Higher safety_score = safer route
    # Updated to include night/day risk and weather conditions
    print("\nCalculating safety_score...")
    features_df['safety_score'] = 1 - (
        0.25 * features_df['crime_rate'] +
        0.15 * features_df['night_risk'] +
        0.10 * features_df['day_risk'] +
        0.20 * features_df['accident_rate'] +
        0.10 * features_df['user_report_score'] +
        0.08 * features_df['congestion_score'] +
        0.07 * features_df['rain_intensity'] +
        0.05 * features_df['fog_intensity']
    )
    
    # Ensure safety_score is within [0, 1] range
    features_df['safety_score'] = features_df['safety_score'].clip(0, 1)
    
    print(f"\nSafety score range: {features_df['safety_score'].min():.3f} - {features_df['safety_score'].max():.3f}")
    
    # Save processed features
    output_path = PROCESSED_DATA_DIR / "features.csv"
    features_df.to_csv(output_path, index=False)
    print(f"\nFeatures saved to: {output_path}")
    print(f"Final dataset shape: {features_df.shape}")
    
    # Display summary
    print("\n" + "=" * 50)
    print("Feature Engineering Complete!")
    print("=" * 50)
    print("\nDataset Summary:")
    print(features_df.describe())
    
    return features_df


if __name__ == "__main__":
    build_features()
