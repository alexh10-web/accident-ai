import pandas as pd
import numpy as np
import joblib
import os
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier
from sklearn.metrics import classification_report, accuracy_score

# =======================================================================
# --- 1. ОПРЕДЕЛЕНИЕ ПУТЕЙ (Относительные) ---
# =======================================================================
# Определяем папку, где лежит этот скрипт
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Путь к датасету (предполагается, что он лежит в папке data внутри проекта)
DATA_PATH = os.path.join(BASE_DIR, "data", "US_Accidents_March23.csv")

# Путь для сохранения модели (в папку assets)
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
MODEL_SAVE_PATH = os.path.join(ASSETS_DIR, "xgb_model.pkl")
FEATURES_SAVE_PATH = os.path.join(ASSETS_DIR, "xgb_features.pkl")

# Создаем папку assets, если её нет
os.makedirs(ASSETS_DIR, exist_ok=True)


# =======================================================================
# --- 2. ФУНКЦИИ ---
# =======================================================================
def load_data(filepath, nrows=100000):
    print(f"Загрузка данных из {filepath}...")
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Датасет не найден по пути: {filepath}. Положите файл в папку data.")
    df = pd.read_csv(filepath, nrows=nrows)
    df['is_severe'] = df['Severity'].apply(lambda x: 1 if x >= 3 else 0)
    return df


def preprocess_data(df):
    print("Создание признаков...")
    X = df.copy()

    # Время
    X['Start_Time'] = pd.to_datetime(X['Start_Time'])
    X['Hour'] = X['Start_Time'].dt.hour
    X['Hour_Sin'] = np.sin(2 * np.pi * X['Hour'] / 24)
    X['Hour_Cos'] = np.cos(2 * np.pi * X['Hour'] / 24)

    # Погода
    X['Is_Rain'] = (X['Precipitation(in)'] > 0).astype(int)
    X['Is_Fog'] = (X['Visibility(mi)'] < 2).astype(int)

    # Дорога
    X['Road_Complexity'] = (
            X['Amenity'].astype(int) + X['Bump'].astype(int) +
            X['Crossing'].astype(int) + X['Junction'].astype(int) +
            X['Traffic_Signal'].astype(int)
    )

    # Статистика по штатам
    state_severity_map = df.groupby('State')['is_severe'].mean().to_dict()
    X['State_Severity_Mean'] = X['State'].map(state_severity_map)

    X = pd.get_dummies(X, columns=['Sunrise_Sunset'], drop_first=True)

    features = [
        'Temperature(F)', 'Visibility(mi)', 'Wind_Speed(mph)', 'Precipitation(in)',
        'Amenity', 'Bump', 'Crossing', 'Junction', 'Traffic_Signal',
        'Hour_Sin', 'Hour_Cos', 'Is_Rain', 'Is_Fog',
        'Road_Complexity', 'State_Severity_Mean', 'Sunrise_Sunset_Night'
    ]
    features = [f for f in features if f in X.columns]

    X_final = X[features].fillna(X[features].median())
    return X_final, df['is_severe'], features


def train_model(X_train, y_train):
    print("Обучение XGBoost...")
    scale_weight = (y_train == 0).sum() / (y_train == 1).sum()

    model = XGBClassifier(
        n_estimators=200, learning_rate=0.05, max_depth=6,
        scale_pos_weight=scale_weight, random_state=42, n_jobs=-1,
        eval_metric='logloss'
    )
    model.fit(X_train, y_train)
    return model


# =======================================================================
# --- 3. ГЛАВНЫЙ БЛОК ЗАПУСКА ---
# =======================================================================
if __name__ == "__main__":
    try:
        # 1. Загрузка
        df = load_data(DATA_PATH, nrows=100000)

        # 2. Обработка
        X, y, features = preprocess_data(df)

        # 3. Разделение
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

        # 4. Обучение
        model = train_model(X_train, y_train)

        # 5. Оценка
        print("\n--- Оценка модели ---")
        y_pred = model.predict(X_test)
        print(f"Accuracy: {accuracy_score(y_test, y_pred):.4f}")
        print(classification_report(y_test, y_pred))

        # 6. Сохранение
        joblib.dump(model, MODEL_SAVE_PATH)
        joblib.dump(features, FEATURES_SAVE_PATH)
        print(f"✅ Модель сохранена в: {MODEL_SAVE_PATH}")
        print(f"✅ Признаки сохранены в: {FEATURES_SAVE_PATH}")

    except Exception as e:
        print(f"❌ Произошла ошибка: {e}")