"""Клиент WeatherAPI и резервный пятидневный прогноз Open-Meteo."""

import requests


class WeatherError(Exception):
    """Сообщение, которое можно безопасно показать пользователю."""


class PlanLimit(WeatherError):
    pass


def request_json(url, **params):
    try:
        response = requests.get(url, params=params, timeout=10)
        data = response.json()
        if isinstance(data, dict) and isinstance(data.get("error"), dict):
            code = data["error"].get("code")
            if code == 1006:
                raise WeatherError("Город не найден. Уточните название.")
            if code == 2009:
                raise PlanLimit("Данные недоступны на текущем тарифе.")
            if code == 2007:
                raise WeatherError("Исчерпан лимит запросов погоды.")
            if code in (1002, 2006, 2008):
                raise WeatherError("Проверьте ключ WeatherAPI.")
        response.raise_for_status()
        return data
    except (requests.RequestException, ValueError):
        # URL запроса может содержать ключ.
        raise WeatherError("Сервис погоды временно недоступен.") from None


class Weather:
    def __init__(self, key):
        self.key = key

    def _get(self, method, city, **options):
        return request_json(
            f"https://api.weatherapi.com/v1/{method}.json",
            key=self.key, q=city, lang="ru", **options
        )

    def geocode(self, city):
        places = self._get("search", city)
        if not places:
            raise WeatherError("Город не найден. Уточните название.")
        return places[0]

    def current(self, city):
        return self._get("current", city)

    def air_quality(self, city):
        data = self._get("current", city, aqi="yes")
        air = data["current"].get("air_quality")
        if not air or air.get("pm2_5") is None:
            raise WeatherError("Нет данных о качестве воздуха для этого города.")
        return data["location"], air

    def forecast(self, city):
        try:
            data = self._get("forecast", city, days=5)
            place = data["location"]
            days = data["forecast"]["forecastday"]
            if len(days) >= 5:
                rows = [(d["date"], d["day"]["mintemp_c"], d["day"]["maxtemp_c"])
                        for d in days[:5]]
                return place, rows, "WeatherAPI.com"
        except PlanLimit:
            place = self.geocode(city)

        # Free у WeatherAPI даёт только три дня. Берём весь ряд из одной модели.
        daily = request_json(
            "https://api.open-meteo.com/v1/forecast",
            latitude=place["lat"], longitude=place["lon"], timezone="auto",
            forecast_days=5, daily="temperature_2m_min,temperature_2m_max",
        )["daily"]
        rows = list(zip(daily["time"], daily["temperature_2m_min"],
                        daily["temperature_2m_max"]))
        if len(rows) != 5:
            raise WeatherError("Полный прогноз на пять дней временно недоступен.")
        return place, rows, "Open-Meteo.com"
