"""Диалоги с пользователями и клавиатура ВКонтакте."""

from vk_api.keyboard import VkKeyboard
from weather import WeatherError

COMMANDS = ("Погода", "Прогноз", "Воздух", "Координаты", "Сравнить", "Помощь")
HELP = """Выберите кнопку и отправьте название города или напишите сразу:
Погода Москва
Прогноз Казань — 5 дней
Воздух Омск
Координаты Пермь
Сравнить Москва, Санкт-Петербург

Можно отправить просто город. Для отмены нажмите «Помощь»."""
LEVELS = ("хорошее", "умеренное", "вредно для чувствительных групп",
          "вредное", "очень вредное", "опасное")


def keyboard():
    keys = VkKeyboard(one_time=False)
    for i, label in enumerate(COMMANDS):
        if i and i % 2 == 0:
            keys.add_line()
        keys.add_button(label)
    return keys.get_keyboard()


def location(place):
    return f"{place['name']}, {place['country']}"


def current_text(data):
    current = data["current"]
    return (f"{location(data['location'])}: {current['temp_c']:g} °C, "
            f"{current['condition']['text'].strip().lower()}. "
            f"Ощущается как {current['feelslike_c']:g} °C. "
            f"Влажность {current['humidity']}%, ветер {current['wind_kph']:g} км/ч.")


class Bot:
    def __init__(self, weather):
        self.weather = weather
        self.pending = {}

    def reply(self, user, text):
        parts = text.strip().split(maxsplit=1)
        first = parts[0].lower().lstrip("/") if parts else ""
        if not first or first in ("начать", "старт", "start", "помощь", "отмена", "меню"):
            self.pending.pop(user, None)
            return HELP
        command = self.pending.pop(user, "погода")
        city = text.strip()
        if first.capitalize() in COMMANDS:
            command = first
            if len(parts) == 1:
                self.pending[user] = command
                if command == "сравнить":
                    return "Введите два города через запятую, например Москва, Казань."
                return "Введите название города."
            city = parts[1]
        if len(city) > 150:
            return "Слишком длинный запрос. Укажите только названия городов."
        try:
            return self.answer(command, city)
        except WeatherError as error:
            self.pending[user] = command
            return str(error)
        except (KeyError, TypeError, ValueError, IndexError, AttributeError):
            return "Сервис вернул неполные данные. Повторите запрос позже."

    def answer(self, command, city):
        if command == "сравнить":
            cities = [s.strip() for s in city.split(",")]
            if len(cities) != 2 or not all(cities):
                raise WeatherError("Нужны два города через запятую. Например, Омск, Уфа.")
            a, b = [self.weather.current(name) for name in cities]
            diff = a["current"]["temp_c"] - b["current"]["temp_c"]
            summary = "Температура одинаковая."
            if diff:
                warmer = a if diff > 0 else b
                summary = f"Теплее на {abs(diff):g} °C — {warmer['location']['name']}."
            return f"{current_text(a)}\n{current_text(b)}\n{summary}"
        if command == "координаты":
            place = self.weather.geocode(city)
            return f"{location(place)}\nШирота {place['lat']}, долгота {place['lon']}."
        if command == "прогноз":
            place, rows, source = self.weather.forecast(city)
            lines = [f"{location(place)} — минимум и максимум за 5 дней"]
            for date, low, high in rows:
                lines.append(f"{date[8:]}.{date[5:7]}   {low:g} … {high:g} °C")
            return "\n".join(lines + [f"Источник: https://{source.lower()}"])
        if command == "воздух":
            place, air = self.weather.air_quality(city)
            level = air.get("us-epa-index")
            lines = [location(place)]
            if level in range(1, 7):
                lines.append(f"Качество воздуха по шкале US EPA — {LEVELS[level-1]}.")
            for field, label in (("pm2_5", "PM2.5"), ("pm10", "PM10")):
                if air.get(field) is not None:
                    lines.append(f"{label}: {air[field]:.1f} мкг/м³")
            return "\n".join(lines)
        return current_text(self.weather.current(city))
