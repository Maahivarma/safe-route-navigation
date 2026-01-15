"""
Model Evaluation for Safe Route Suggestion System
Evaluates trained model performance using MAE and R² score
"""

import pandas as pd
import joblib
from sklearn.metrics import mean_absolute_error, r2_score
from pathlib import Path

# Define paths
PROCESSED_DATA_DIR = Path("data/processed")
MODELS_DIR = Path("models")


def load_model():
    """Load the trained safety score prediction model"""
    print("Loading trained model...")
    model_path = MODELS_DIR / "safety_model.pkl"
    model = joblib.load(model_path)
    print("Model loaded successfully!")
    return model


def load_data():
    """Load the processed features dataset"""
    print("Loading dataset...")
    features_path = PROCESSED_DATA_DIR / "features.csv"
    df = pd.read_csv(features_path)
    print(f"Dataset loaded: {df.shape[0]} samples")
    return df


def evaluate_model():
    """Main function to evaluate the trained model"""
    print("=" * 50)
    print("Model Evaluation")
    print("=" * 50)
    
    # Load model and data
    model = load_model()
    df = load_data()
    
    # Prepare features (exclude road_id and safety_score)
    feature_columns = [col for col in df.columns 
                      if col not in ['road_id', 'safety_score']]
    X = df[feature_columns]
    y_true = df['safety_score']
    
    # Make predictions
    print("\nMaking predictions...")
    y_pred = model.predict(X)
    
    # Calculate metrics
    mae = mean_absolute_error(y_true, y_pred)
    r2 = r2_score(y_true, y_pred)
    
    # Print results
    print("\n" + "=" * 50)
    print("Evaluation Results")
    print("=" * 50)
    print(f"Mean Absolute Error (MAE): {mae:.4f}")
    print(f"R² Score: {r2:.4f}")
    print("=" * 50)
    
    return mae, r2


if __name__ == "__main__":
    evaluate_model()
