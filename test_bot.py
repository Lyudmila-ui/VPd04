import json
import unittest
from unittest.mock import Mock, patch

from vk_api.bot_longpoll import VkBotMessageEvent

from bot import Bot, COMMANDS, HELP
from main import handle
from weather import Weather, WeatherError


def sample(city):
    temp = {"Уфа": -5, "Омск": -8}[city]
    return {"location": {"name": city, "country": "Россия"},
            "current": {"temp_c": temp, "feelslike_c": temp,
                        "humidity": 80, "wind_kph": 10, "condition": {"text": "Снег"}}}


class BotTest(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.client.current.side_effect = sample
        self.bot = Bot(self.client)

    def test_long_poll(self):
        api = Mock()
        msg = {"from_id": 1, "peer_id": 1, "text": "Начать"}
        event = VkBotMessageEvent({"group_id": 3, "type": "message_new",
                                   "object": {"message": msg}})
        handle(event, api, self.bot)
        sent = api.messages.send.call_args.kwargs
        self.assertEqual(sent["message"], HELP)
        buttons = json.loads(sent["keyboard"])["buttons"]
        self.assertEqual([b["action"]["label"] for row in buttons for b in row],
                         list(COMMANDS))
        event.message["out"] = 1
        handle(event, api, self.bot)
        api.messages.send.assert_called_once()

    def test_dialog(self):
        self.bot.reply(1, "Сравнить")
        self.assertIn("-8 °C", self.bot.reply(2, "Омск"))
        self.assertIn("запятую", self.bot.reply(1, "Омск"))
        self.assertIn("3 °C — Уфа", self.bot.reply(1, "Омск, Уфа"))
        self.assertIn("-5 °C", self.bot.reply(1, "Уфа"))

    def test_retry(self):
        self.client.geocode.side_effect = [WeatherError("Нет города"),
                                           dict(name="Уфа", country="Россия", lat=54, lon=56)]
        self.assertEqual(self.bot.reply(1, "Координаты Х"), "Нет города")
        self.assertIn("Широта 54", self.bot.reply(1, "Уфа"))

    @patch("weather.request_json")
    def test_free_forecast(self, get):
        get.side_effect = [
            {"location": {"lat": 54, "lon": 56}, "forecast": {"forecastday": [{}]*3}},
            {"daily": {"time": list(range(5)), "temperature_2m_min": [0]*5,
                       "temperature_2m_max": [5]*5}}]
        _, days, source = Weather("test").forecast("Уфа")
        self.assertEqual(len(days), 5)
        self.assertEqual(source, "Open-Meteo.com")
        self.assertNotIn("key", get.call_args.kwargs)

    @patch("weather.request_json", return_value=sample("Уфа"))
    def test_no_air_data(self, get):
        self.assertIn("Нет данных", Bot(Weather("test")).reply(1, "Воздух Уфа"))
