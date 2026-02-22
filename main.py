import asyncio
import aiohttp  # Заменили медленный requests на быстрый aiohttp
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import ReplyKeyboardBuilder
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiohttp import web

# --- ВЕБ-СЕРВЕР ДЛЯ RENDER ---
async def handle(request):
    return web.Response(text="Метеостанция в порядке!")

app = web.Application()
app.router.add_get('/', handle)

# --- НАСТРОЙКИ ---
TOKEN = "8342314433:AAFbOf7D3OsDWjZKKiEdeaSz-fFs5hgd2kQ"
WEATHER_API_KEY = "c16383e2a90be77809f591144ace5b7f"

bot = Bot(token=TOKEN)
dp = Dispatcher()
scheduler = AsyncIOScheduler()

user_current_city = {} 
user_alarm_city = {}   

# --- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ---
def get_wind_direction(deg):
    directions = ["Северный ⬆️", "Северо-восточный ↗️", "Восточный ➡️", "Юго-восточный ↘️",
                  "Южный ⬇️", "Юго-западный ↙️", "Западный ⬅️", "Северо-западный ↖️"]
    index = int((deg + 22.5) // 45) % 8
    return directions[index]

def get_advice(data):
    temp = data["main"]["temp"]
    wind_speed = data["wind"]["speed"]
    weather_main = data["weather"][0]["main"].lower()
    
    if temp < -20: clothing = "❄️ На улице лютый мороз! Термобелье обязано быть на тебе."
    elif -20 <= temp < 0: clothing = "🧥 Морозно. Теплая куртка и шарф."
    elif 0 <= temp < 15: clothing = "🧥 Прохладно. Осенняя куртка в самый раз."
    elif 15 <= temp < 25: clothing = "👕 Приятно. Худи или свитер."
    else: clothing = "☀️ Жара! Только футболка."

    wind_advice = "\n\n⚠️ **Сильный ветер!**" if wind_speed > 10 else ""
    rain_advice = "\n\n☔️ **Зонт возьми!**" if any(x in weather_main for x in ["rain", "drizzle"]) else ""
    if "snow" in weather_main: rain_advice = "\n\n🌨 **Гололед, аккуратнее!**"

    return f"{clothing}{wind_advice}{rain_advice}"

# --- КЛАВИАТУРЫ ---
def main_menu_kb():
    builder = ReplyKeyboardBuilder()
    builder.button(text="🌡 Узнать погоду сейчас")
    builder.button(text="⏰ Мой будильник")
    builder.button(text="⚙️ Выбрать город")
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)

def cities_menu_kb():
    builder = ReplyKeyboardBuilder()
    builder.button(text="Москва")
    builder.button(text="Санкт-Петербург")
    builder.button(text="Барселона")
    builder.button(text="🔙 Назад")
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)

def alarm_setup_kb():
    builder = ReplyKeyboardBuilder()
    builder.button(text="🔔 Поставить на будильник")
    builder.button(text="🔙 Назад в меню")
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)

# --- ОБРАБОТЧИКИ ---
@dp.message(Command("start"))
@dp.message(F.text.in_(["🔙 Назад", "🔙 Назад в меню"]))
async def cmd_start(message: types.Message):
    await message.answer("Привет! Ты в метеостанции by grishvvv.\nВыбирай раздел 👇", reply_markup=main_menu_kb())

@dp.message(F.text == "⚙️ Выбрать город")
async def set_city_menu(message: types.Message):
    await message.answer("Выбери город или напиши его 👇", reply_markup=cities_menu_kb())

@dp.message(F.text == "⏰ Мой будильник")
async def timer_status(message: types.Message):
    city = user_alarm_city.get(message.chat.id, "не выбран")
    await message.answer(f"🔔 **Будильник на 08:00:**\n📍 Город: {city}")

async def handle_city_info(message, city):
    url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={WEATHER_API_KEY}&units=metric&lang=ru"
    async with aiohttp.ClientSession() as session:
        try:
            async with session.get(url) as response:
                r = await response.json()
                if r.get("cod") == 200:
                    user_current_city[message.chat.id] = city
                    temp, desc = r["main"]["temp"], r["weather"][0]["description"].capitalize()
                    wind_speed, wind_dir = r["wind"]["speed"], get_wind_direction(r["wind"]["deg"])
                    await message.answer(
                        f"📊 **Погода в г. {city}:**\n🌡 {temp}°C, {desc}\n💨 Ветер: {wind_speed} м/с, {wind_dir}\n\n💡 {get_advice(r)}",
                        reply_markup=alarm_setup_kb(), parse_mode="Markdown"
                    )
                else:
                    await message.answer("❌ Город не найден.")
        except:
            await message.answer("⚠️ Ошибка связи.")

@dp.message(F.text == "🌡 Узнать погоду сейчас")
async def weather_now_btn(message: types.Message):
    city = user_current_city.get(message.chat.id)
    if not city:
        await message.answer("❌ Сначала выбери город 👇", reply_markup=cities_menu_kb())
    else:
        await handle_city_info(message, city)

@dp.message(F.text == "🔔 Поставить на будильник")
async def subscribe_alarm(message: types.Message):
    current = user_current_city.get(message.chat.id)
    if current:
        user_alarm_city[message.chat.id] = current
        await message.answer(f"✅ **{current}** на 08:00 установлен! ☀️")
    else:
        await message.answer("❌ Сначала выбери город.")

@dp.message()
async def main_handler(message: types.Message):
    nav = ["🌡 Узнать погоду сейчас", "⏰ Мой будильник", "⚙️ Выбрать город", "🔙 Назад", "🔙 Назад в меню", "🔔 Поставить на будильник"]
    if message.text not in nav:
        await handle_city_info(message, message.text)

# --- ЗАПУСК ---
async def daily_broadcast():
    async with aiohttp.ClientSession() as session:
        for chat_id, city in user_alarm_city.items():
            url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={WEATHER_API_KEY}&units=metric&lang=ru"
            try:
                async with session.get(url) as resp:
                    r = await resp.json()
                    if r.get("cod") == 200:
                        await bot.send_message(chat_id, f"☀️ **Отчет (08:00)**\n📍 {city}: {r['main']['temp']}°C.\n\n{get_advice(r)}", parse_mode="Markdown")
            except: pass

async def main():
    scheduler.add_job(daily_broadcast, "cron", hour=8, minute=0)
    scheduler.start()
    
    # Запуск веб-сервера (обманка для Render)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', 10000)
    await site.start()
    
    print("Метеостанция запущена!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
