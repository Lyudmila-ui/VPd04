import os
import time
from pathlib import Path

import requests
import vk_api
from dotenv import load_dotenv
from vk_api.bot_longpoll import VkBotEventType, VkBotLongPoll
from vk_api.exceptions import ApiError, VkApiError
from vk_api.utils import get_random_id

from bot import Bot, keyboard
from weather import Weather


def handle(event, api, bot):
    if event.type != VkBotEventType.MESSAGE_NEW:
        return
    message = event.message or event.obj
    user = message["from_id"]
    if user <= 0 or message["peer_id"] != user or message.get("out"):
        return
    answer = bot.reply(user, message.get("text", ""))
    api.messages.send(peer_id=user, random_id=get_random_id(),
                      message=answer, keyboard=keyboard())


def main():
    load_dotenv(Path(__file__).with_name(".env"))
    names = ("WEATHER_API_KEY", "VK_TOKEN", "VK_GROUP_ID")
    missing = [name for name in names if not os.getenv(name, "").strip()]
    if missing:
        raise SystemExit("Заполните в .env: " + ", ".join(missing))
    group = os.environ["VK_GROUP_ID"].strip()
    if not group.isdecimal() or int(group) <= 0:
        raise SystemExit("VK_GROUP_ID должен быть положительным числом.")
    bot = Bot(Weather(os.environ["WEATHER_API_KEY"]))
    session = vk_api.VkApi(token=os.environ["VK_TOKEN"], api_version="5.199")
    api = session.get_api()
    while True:
        try:
            poll = VkBotLongPoll(session, int(group))
            print("Long Poll подключён. Остановить бота — Ctrl+C.", flush=True)
            for event in poll.listen():
                try:
                    handle(event, api, bot)
                except ApiError as error:
                    print(f"ВК отклонил отправку, код {error.code}.")
        except ApiError as error:
            raise SystemExit(f"Ошибка ВК {error.code}. Проверьте ключ, ID и Long Poll.") from None
        except (requests.RequestException, VkApiError, ValueError):
            print("Нет связи с ВК. Повтор через 5 секунд.")
            time.sleep(5)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Бот остановлен.")
