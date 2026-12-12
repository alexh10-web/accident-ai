import reflex as rx
import joblib
import pandas as pd
import numpy as np
import os

# =======================================================================
# --- 1. УМНАЯ ЗАГРУЗКА МОДЕЛИ ---
# =======================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Список возможных путей к папке assets (проверит все варианты)
possible_paths = [
    os.path.join(BASE_DIR, "assets"),
    os.path.join(BASE_DIR, "..", "assets"),
    os.path.join(BASE_DIR, "..", "..", "assets"),
    "/Users/alexh/Documents/accident_ai/assets",
    "/Users/alexh/PycharmProjects/WelcomeScreen/accident_reflex/accident_reflex/assets"
]

MODEL_PATH = None
FEATURES_PATH = None

for path in possible_paths:
    test_model = os.path.join(path, "xgb_model.pkl")
    test_feat = os.path.join(path, "xgb_features.pkl")
    if os.path.exists(test_model) and os.path.exists(test_feat):
        MODEL_PATH = test_model
        FEATURES_PATH = test_feat
        break

try:
    if MODEL_PATH and FEATURES_PATH:
        model = joblib.load(MODEL_PATH)
        expected_features = joblib.load(FEATURES_PATH)
        MODEL_LOADED_ON_START = True
        print(f"✅ Модель успешно загружена из: {MODEL_PATH}")
    else:
        raise FileNotFoundError("Не удалось найти xgb_model.pkl и xgb_features.pkl.")
except Exception as e:
    model = None
    expected_features = None
    MODEL_LOADED_ON_START = False
    print(f"❌ Ошибка загрузки модели: {e}")


# --- 2. СОСТОЯНИЕ ПРИЛОЖЕНИЯ ---
class State(rx.State):
    temp_c: float = 20.0
    visibility_km: float = 10.0
    wind_kmh: float = 10.0
    precip_mm: float = 0.0

    is_night: bool = False
    has_signal: bool = False
    has_junction: bool = False
    has_crossing: bool = False
    has_bump: bool = False
    has_amenity: bool = False

    prob_percent: float = -1.0
    is_model_loaded: bool = MODEL_LOADED_ON_START
    show_photo: bool = False

    # Сеттеры для ползунков
    def set_temp_c(self, val: list[float]): self.temp_c = val[0]

    def set_visibility_km(self, val: list[float]): self.visibility_km = val[0]

    def set_wind_kmh(self, val: list[float]): self.wind_kmh = val[0]

    def set_precip_mm(self, val: list[float]): self.precip_mm = val[0]

    # Сеттеры для тумблеров
    def set_is_night(self, val: bool): self.is_night = val

    def set_has_signal(self, val: bool): self.has_signal = val

    def set_has_junction(self, val: bool): self.has_junction = val

    def set_has_crossing(self, val: bool): self.has_crossing = val

    def set_has_bump(self, val: bool): self.has_bump = val

    def set_has_amenity(self, val: bool): self.has_amenity = val

    def toggle_photo(self):
        self.show_photo = not self.show_photo

    def calculate_risk(self):
        if not self.is_model_loaded or model is None:
            return

        temp_f = (self.temp_c * 9 / 5) + 32
        visibility_mi = self.visibility_km / 1.609
        wind_mph = self.wind_kmh / 1.609
        precip_in = self.precip_mm / 25.4

        hour = 12
        hour_sin = np.sin(2 * np.pi * hour / 24)
        hour_cos = np.cos(2 * np.pi * hour / 24)

        input_data = {
            'Temperature(F)': temp_f, 'Visibility(mi)': visibility_mi,
            'Wind_Speed(mph)': wind_mph, 'Precipitation(in)': precip_in,
            'Amenity': int(self.has_amenity), 'Bump': int(self.has_bump),
            'Crossing': int(self.has_crossing), 'Junction': int(self.has_junction),
            'Traffic_Signal': int(self.has_signal), 'Sunrise_Sunset_Night': int(self.is_night),
            'Road_Complexity': int(
                self.has_amenity + self.has_bump + self.has_crossing + self.has_junction + self.has_signal),
            'Is_Rain': int(precip_in > 0), 'Is_Fog': int(visibility_mi < 2),
            'Hour_Sin': hour_sin, 'Hour_Cos': hour_cos, 'Day_Sin': 0, 'Day_Cos': 1,
            'State_Severity_Mean': 0.3
        }

        input_df = pd.DataFrame([input_data])
        input_df = input_df.reindex(columns=expected_features, fill_value=0)

        prob = model.predict_proba(input_df)[0][1] * 100
        self.prob_percent = float(round(prob, 1))


# --- 3. ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ---
def get_risk_color():
    return rx.cond(
        State.prob_percent <= 10, "#34C759",
        rx.cond(State.prob_percent <= 40, "#FFCC00", rx.cond(State.prob_percent <= 70, "#FF9500", "#FF3B30"))
    )


def get_risk_text():
    return rx.cond(
        State.prob_percent <= 10, "🟢 Низкий риск",
        rx.cond(State.prob_percent <= 40, "🟡 Средний риск",
                rx.cond(State.prob_percent <= 70, "🟠 Высокий риск", "🔴 Критический риск"))
    )


def glass_card(title, content):
    return rx.box(
        rx.text(title, font_size="1.2em", font_weight="bold", color=rx.cond(State.is_night, "white", "#1c1c1e"),
                margin_bottom="1em"),
        content,
        background=rx.cond(State.has_signal,
                           rx.cond(State.is_night, "rgba(255, 255, 255, 0.02)", "rgba(255, 255, 255, 0.4)"),
                           rx.cond(State.is_night, "rgba(255, 255, 255, 0.05)", "rgba(255, 255, 255, 0.7)")),
        backdrop_filter="blur(25px) saturate(180%)",
        border_radius="28px", padding="24px",
        box_shadow=rx.cond(State.is_night, "0 10px 40px -10px rgba(0,0,0,0.8), inset 0 1px 1px rgba(255,255,255,0.2)",
                           "0 10px 40px -10px rgba(0,0,0,0.1), inset 0 1px 1px rgba(255,255,255,0.8)"),
        border=rx.cond(State.is_night, "1px solid rgba(255, 255, 255, 0.08)", "1px solid rgba(0, 0, 0, 0.05)"),
        width="100%", z_index="2",
    )


# --- 4. ГЛАВНАЯ СТРАНИЦА ---
def index():
    return rx.center(
        rx.box(
            rx.cond(
                State.has_signal,
                rx.box(
                    rx.box(position="absolute", top="10%", left="10%", width="200px", height="200px",
                           background="radial-gradient(circle, rgba(255, 59, 48, 0.6) 0%, rgba(255, 59, 48, 0) 70%)",
                           filter="blur(30px)", z_index="1", animation="float1 5s infinite ease-in-out"),
                    rx.box(position="absolute", top="40%", right="10%", width="200px", height="200px",
                           background="radial-gradient(circle, rgba(255, 204, 0, 0.6) 0%, rgba(255, 204, 0, 0) 70%)",
                           filter="blur(30px)", z_index="1", animation="float2 6s infinite ease-in-out"),
                    rx.box(position="absolute", bottom="20%", left="30%", width="200px", height="200px",
                           background="radial-gradient(circle, rgba(52, 199, 89, 0.6) 0%, rgba(52, 199, 89, 0) 70%)",
                           filter="blur(30px)", z_index="1", animation="float3 7s infinite ease-in-out"),
                    position="absolute", top="0", left="0", width="100%", height="100%", z_index="1",
                    pointer_events="none"
                )
            ),

            rx.vstack(
                glass_card(
                    "",
                    rx.vstack(
                        rx.heading("🚗 Accident AI", size="8", color=rx.cond(State.is_night, "white", "#1c1c1e"),
                                   text_align="center"),
                        rx.text("Анализ риска ДТП", color=rx.cond(State.is_night, "#aaa", "#666"), text_align="center"),
                        spacing="2", align="center", width="100%"
                    )
                ),

                rx.cond(
                    State.is_model_loaded,
                    rx.box(),
                    rx.text("❌ Ошибка загрузки модели. Проверьте пути.", color="#FF3B30", font_weight="bold",
                            margin_y="1em")
                ),

                rx.form(
                    rx.hstack(
                        glass_card(
                            "🌡 Погода",
                            rx.vstack(
                                rx.text(f"Температура: {State.temp_c} °C",
                                        color=rx.cond(State.is_night, "white", "#1c1c1e"), font_weight="bold"),
                                rx.slider(value=[State.temp_c], on_change=State.set_temp_c, min=-30, max=50,
                                          accent_color="#34C759", width="100%"),
                                rx.text(f"Видимость: {State.visibility_km} км",
                                        color=rx.cond(State.is_night, "white", "#1c1c1e"), font_weight="bold",
                                        margin_top="0.5em"),
                                rx.slider(value=[State.visibility_km], on_change=State.set_visibility_km, min=0, max=16,
                                          accent_color="#34C759", width="100%"),
                                rx.text(f"Ветер: {State.wind_kmh} км/ч",
                                        color=rx.cond(State.is_night, "white", "#1c1c1e"), font_weight="bold",
                                        margin_top="0.5em"),
                                rx.slider(value=[State.wind_kmh], on_change=State.set_wind_kmh, min=0, max=100,
                                          accent_color="#34C759", width="100%"),
                                rx.text(f"Осадки: {State.precip_mm} мм",
                                        color=rx.cond(State.is_night, "white", "#1c1c1e"), font_weight="bold",
                                        margin_top="0.5em"),
                                rx.slider(value=[State.precip_mm], on_change=State.set_precip_mm, min=0, max=100,
                                          accent_color="#34C759", width="100%"),
                                spacing="2", width="100%"
                            )
                        ),
                        glass_card(
                            "🛣 Дорога",
                            rx.vstack(
                                rx.hstack(rx.text("Ночь", color=rx.cond(State.is_night, "white", "#1c1c1e")),
                                          rx.switch(checked=State.is_night, on_change=State.set_is_night,
                                                    color_scheme="green")),
                                rx.hstack(rx.text("Светофор", color=rx.cond(State.is_night, "white", "#1c1c1e")),
                                          rx.switch(checked=State.has_signal, on_change=State.set_has_signal,
                                                    color_scheme="green")),
                                rx.hstack(rx.text("Перекресток", color=rx.cond(State.is_night, "white", "#1c1c1e")),
                                          rx.switch(checked=State.has_junction, on_change=State.set_has_junction,
                                                    color_scheme="green")),
                                rx.hstack(rx.text("Переход", color=rx.cond(State.is_night, "white", "#1c1c1e")),
                                          rx.switch(checked=State.has_crossing, on_change=State.set_has_crossing,
                                                    color_scheme="green")),
                                rx.hstack(rx.text("Лежачий", color=rx.cond(State.is_night, "white", "#1c1c1e")),
                                          rx.switch(checked=State.has_bump, on_change=State.set_has_bump,
                                                    color_scheme="green")),
                                rx.hstack(rx.text("Инфраструктура", color=rx.cond(State.is_night, "white", "#1c1c1e")),
                                          rx.switch(checked=State.has_amenity, on_change=State.set_has_amenity,
                                                    color_scheme="green")),
                                spacing="3", width="100%"
                            )
                        ),
                        spacing="6", width="100%"
                    ),
                    rx.button("Рассчитать риск", on_click=State.calculate_risk, width="100%", margin_top="2em",
                              background="#34C759", color="white", border_radius="16px", padding="12px",
                              is_disabled=~State.is_model_loaded),
                    width="100%",
                ),

                rx.cond(
                    State.prob_percent >= 0,
                    rx.box(
                        glass_card(
                            "Результаты анализа",
                            rx.vstack(
                                rx.hstack(
                                    rx.box(width="15px", height="15px", border_radius="50%",
                                           background=get_risk_color(), box_shadow=f"0 0 10px {get_risk_color()}"),
                                    rx.text(get_risk_text(), color=rx.cond(State.is_night, "white", "#1c1c1e"),
                                            font_size="1.1em", font_weight="bold"),
                                    spacing="3", align="center", width="100%",
                                ),
                                rx.box(
                                    rx.box(width=f"{State.prob_percent}%", height="100%",
                                           background=f"linear-gradient(90deg, {get_risk_color()}, #ffffff)",
                                           border_radius="12px", box_shadow=f"0 0 15px {get_risk_color()}",
                                           transition="width 1s ease-in-out"),
                                    width="100%", height="24px",
                                    background=rx.cond(State.is_night, "rgba(255,255,255,0.1)", "rgba(0,0,0,0.1)"),
                                    border_radius="12px", margin_top="1em", overflow="hidden",
                                ),
                                # Вывод процентов с одним знаком после запятой
                                rx.heading(f"{State.prob_percent:.1f}%", size="9",
                                           color=rx.cond(State.is_night, "white", "#1c1c1e"), text_align="center",
                                           margin_top="1em", text_shadow=f"0 0 30px {get_risk_color()}"),
                                align="center", width="100%",
                            )
                        ),
                        width="100%", margin_top="2em",
                    )
                ),

                rx.button("🚗", on_click=State.toggle_photo, background="transparent", font_size="40px",
                          cursor="pointer", margin_top="3em", z_index="2"),
                rx.cond(
                    State.show_photo,
                    rx.image(src="/easter_egg.jpg", width="100%", max_width="400px", border_radius="20px",
                             margin_top="1em", z_index="2")
                ),

                rx.text("⚠️ Отказ от ответственности: Приложение создано в образовательных целях.", color="#666",
                        font_size="0.8em", margin_top="2em"),

                spacing="6", align="center", width="100%", max_width="1000px", padding="2em", z_index="2",
            ),
            position="relative", width="100%", min_height="100vh", display="flex", justify_content="center",
            align_items="center",
        ),
        width="100%", min_height="100vh",
        background=rx.cond(
            State.is_night,
            "radial-gradient(circle at 50% 0%, #1a1a2e 0%, #000000 100%)",
            "radial-gradient(circle at 50% 0%, #ffffff 0%, #e0e0e0 100%)"
        ),
    )


# --- 5. ЗАПУСК ---
app = rx.App(
    style={
        "font_family": "-apple-system, BlinkMacSystemFont, 'SF Pro Display', sans-serif",
        "@keyframes float1": {"0%": {"transform": "translate(0, 0)"}, "50%": {"transform": "translate(50px, 30px)"},
                              "100%": {"transform": "translate(0, 0)"}},
        "@keyframes float2": {"0%": {"transform": "translate(0, 0)"}, "50%": {"transform": "translate(-40px, 50px)"},
                              "100%": {"transform": "translate(0, 0)"}},
        "@keyframes float3": {"0%": {"transform": "translate(0, 0)"}, "50%": {"transform": "translate(30px, -40px)"},
                              "100%": {"transform": "translate(0, 0)"}},
    }
)
app.add_page(index, title="Accident AI")