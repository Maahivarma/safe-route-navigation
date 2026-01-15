"""
Model Training for Safe Route Suggestion System
Trains XGBoost Regressor to predict safety_score
"""

import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_error
import xgboost as xgb
import joblib
from pathlib import Path

# Define paths
PROCESSED_DATA_DIR = Path("data/processed")
MODELS_DIR = Path("models")

# Ensure models directory exists
MODELS_DIR.mkdir(parents=True, exist_ok=True)


def load_features():
    """Load the processed features dataset"""
    print("Loading processed features...")
    features_path = PROCESSED_DATA_DIR / "features.csv"
    df = pd.read_csv(features_path)
    print(f"Loaded dataset: {df.shape[0]} rows, {df.shape[1]} columns")
    return df


def prepare_data(df):
    """
    Prepare data for training
    - Separate features (X) from target (y)
    - Exclude road_id and safety_score from features
    """
    print("\nPreparing data for training...")
    
    # Features: all columns except road_id and safety_score
    feature_columns = [col for col in df.columns 
                      if col not in ['road_id', 'safety_score']]
    
    X = df[feature_columns]
    y = df['safety_score']
    
    print(f"Features: {list(X.columns)}")
    print(f"Target: safety_score")
    print(f"Feature shape: {X.shape}")
    
    return X, y


def split_data(X, y, test_size=0.2, random_state=42):
    """
    Split data into training and testing sets
    - 80% for training, 20% for testing
    """
    print("\nSplitting data into train and test sets...")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state
    )
    print(f"Training set: {X_train.shape[0]} samples")
    print(f"Test set: {X_test.shape[0]} samples")
    return X_train, X_test, y_train, y_test


def train_model(X_train, y_train):
    """
    Train XGBoost Regressor to predict safety_score
    XGBoost is good for handling non-linear relationships
    """
    print("\nTraining XGBoost Regressor...")
    
    # Initialize XGBoost Regressor
    model = xgb.XGBRegressor(
        n_estimators=100,      # Number of trees
        max_depth=5,            # Maximum depth of trees
        learning_rate=0.1,      # Learning rate
        random_state=42         # For reproducibility
    )
    
    # Train the model
    model.fit(X_train, y_train)
    print("Model training completed!")
    
    return model


def evaluate_model(model, X_test, y_test):
    """Evaluate model performance on test set"""
    print("\nEvaluating model on test set...")
    
    # Make predictions
    y_pred = model.predict(X_test)
    
    # Calculate metrics
    mse = mean_squared_error(y_test, y_pred)
    rmse = np.sqrt(mse)
    mae = mean_absolute_error(y_test, y_pred)
    r2 = r2_score(y_test, y_pred)
    
    print(f"Mean Squared Error (MSE): {mse:.4f}")
    print(f"Root Mean Squared Error (RMSE): {rmse:.4f}")
    print(f"Mean Absolute Error (MAE): {mae:.4f}")
    print(f"R² Score: {r2:.4f}")
    
    return y_pred


def save_model(model, filepath):
    """Save trained model to disk"""
    print(f"\nSaving model to {filepath}...")
    joblib.dump(model, filepath)
    print("Model saved successfully!")


def train_safety_model():
    """Main function to train the safety score prediction model"""
    print("=" * 50)
    print("Model Training: XGBoost Regressor")
    print("=" * 50)
    
    # Step 1: Load processed features
    df = load_features()
    
    # Step 2: Prepare data (separate features and target)
    X, y = prepare_data(df)
    
    # Step 3: Split into train and test sets
    X_train, X_test, y_train, y_test = split_data(X, y)
    
    # Step 4: Train XGBoost model
    model = train_model(X_train, y_train)
    
    # Step 5: Evaluate model
    evaluate_model(model, X_test, y_test)
    
    # Step 6: Save trained model
    model_path = MODELS_DIR / "safety_model.pkl"
    save_model(model, model_path)
    
    print("\n" + "=" * 50)
    print("Model Training Complete!")
    print("=" * 50)
    
    return model


if __name__ == "__main__":
    train_safety_model()
