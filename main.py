import asyncio
import requests
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import ReplyKeyboardBuilder
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiohttp import web

async def handle(request):
    return web.Response(text="Метеостанция в порядке!")

app = web.Application()
app.router.add_get('/', handle)

# Твои ключи
TOKEN = "8342314433:AAFbOf7D3OsDWjZKKiEdeaSz-fFs5hgd2kQ"
WEATHER_API_KEY = "c16383e2a90be77809f591144ace5b7f"

bot = Bot(token=TOKEN)
dp = Dispatcher()
scheduler = AsyncIOScheduler()

# База данных пользователей (в памяти)
user_current_city = {} 
user_alarm_city = {}   

# --- ЛОГИКА ОПРЕДЕЛЕНИЯ НАПРАВЛЕНИЯ ВЕТРА ---

def get_wind_direction(deg):
    directions = [
        "Северный ⬆️", "Северо-восточный ↗️", "Восточный ➡️", "Юго-восточный ↘️",
        "Южный ⬇️", "Юго-западный ↙️", "Западный ⬅️", "Северо-западный ↖️"
    ]
    # Формула перевода градусов в индекс списка
    index = int((deg + 22.5) // 45) % 8
    return directions[index]

# --- ЛОГИКА СОВЕТОВ ---

def get_advice(data):
    temp = data["main"]["temp"]
    wind_speed = data["wind"]["speed"]
    weather_main = data["weather"][0]["main"].lower()
    
    if temp < -20:
        clothing = "❄️ На улице лютый мороз! Надевай термобелье и самую теплую куртку."
    elif -20 <= temp < 0:
        clothing = "🧥 Морозно. Теплая куртка и шарф обязательны."
    elif 0 <= temp < 15:
        clothing = "🧥 Прохладно. Подойдет осеннее пальто или куртка."
    elif 15 <= temp < 25:
        clothing = "👕 Приятная погода. Худи или легкий свитер в самый раз."
    else:
        clothing = "☀️ Жара! Футболка и шорты."

    # Доп. совет про ветер
    wind_advice = ""
    if wind_speed > 10:
        wind_advice = "\n\n⚠️ **Осторожно! Сильный ветер, может казаться холоднее!**"

    # Проверка осадков
    rain_advice = ""
    if "rain" in weather_main or "drizzle" in weather_main:
        rain_advice = "\n\n☔️ **Возьми зонт! Обещают дождь.**"
    elif "snow" in weather_main:
        rain_advice = "\n\n🌨 **Идет снег, берегись гололеда!**"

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
@dp.message(F.text == "🔙 Назад")
@dp.message(F.text == "🔙 Назад в меню")
async def cmd_start(message: types.Message):
    await message.answer(
        "Привет! Ты в метеорологической станции by grishvvv.\n\nВыбирай нужный раздел ниже 👇👇👇",
        reply_markup=main_menu_kb()
    )

@dp.message(F.text == "⚙️ Выбрать город")
async def set_city_menu(message: types.Message):
    await message.answer(
        "Выбери город из списка или напиши вручную 👇", 
        reply_markup=cities_menu_kb()
    )

@dp.message(F.text == "⏰ Мой будильник")
async def timer_status(message: types.Message):
    city = user_alarm_city.get(message.chat.id, "не выбран")
    await message.answer(
        f"🔔 **Твой будильник на 08:00:**\n📍 Город: {city}\n\nЧтобы изменить, выбери новый город и нажми кнопку подписки."
    )

async def handle_city_info(message, city):
    url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={WEATHER_API_KEY}&units=metric&lang=ru"
    try:
        r = requests.get(url).json()
        if r.get("cod") == 200:
            user_current_city[message.chat.id] = city
            temp = r["main"]["temp"]
            desc = r["weather"][0]["description"].capitalize()
            wind_speed = r["wind"]["speed"]
            wind_deg = r["wind"]["deg"]
            
            wind_dir = get_wind_direction(wind_deg)
            advice = get_advice(r)
            
            await message.answer(
                f"📊 **Погода в г. {city}:**\n"
                f"🌡 Температура: {temp}°C\n"
                f"☁️ {desc}\n"
                f"💨 Ветер: {wind_speed} м/с, {wind_dir}\n\n"
                f"💡 **Совет:**\n{advice}",
                reply_markup=alarm_setup_kb(),
                parse_mode="Markdown"
            )
        else:
            await message.answer("❌ Город не найден. Попробуй еще раз 👇")
    except:
        await message.answer("⚠️ Ошибка связи с сервером.")

@dp.message(F.text == "🌡 Узнать погоду сейчас")
async def weather_now_btn(message: types.Message):
    city = user_current_city.get(message.chat.id)
    if not city:
        await message.answer("❌ Сначала выбери город в меню 👇", reply_markup=cities_menu_kb())
    else:
        await handle_city_info(message, city)

@dp.message(F.text == "🔔 Поставить на будильник")
async def subscribe_alarm(message: types.Message):
    current = user_current_city.get(message.chat.id)
    if current:
        user_alarm_city[message.chat.id] = current
        await message.answer(f"✅ Город **{current}** установлен для рассылки на 08:00! ☀️")
    else:
        await message.answer("❌ Сначала выбери город.")

@dp.message()
async def main_handler(message: types.Message):
    nav_buttons = ["🌡 Узнать погоду сейчас", "⏰ Мой будильник", "⚙️ Выбрать город", "🔙 Назад", "🔙 Назад в меню", "🔔 Поставить на будильник"]
    if message.text not in nav_buttons:
        await handle_city_info(message, message.text)

# --- РАССЫЛКА ---

async def daily_broadcast():
    for chat_id, city in user_alarm_city.items():
        url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={WEATHER_API_KEY}&units=metric&lang=ru"
        try:
            r = requests.get(url).json()
            if r.get("cod") == 200:
                temp = r["main"]["temp"]
                wind_speed = r["wind"]["speed"]
                advice = get_advice(r)
                await bot.send_message(
                    chat_id, 
                    f"☀️ **Отчет (08:00)**\n📍 {city}: {temp}°C, ветер {wind_speed} м/с.\n\n{advice}", 
                    parse_mode="Markdown"
                )
        except: 
            pass

async def main():
    scheduler.add_job(daily_broadcast, "cron", hour=8, minute=0)
    scheduler.start()
    print("Метеостанция запущена!")
    async def main():
    # ... твой старый код (создание сессии и т.д.) ...

    # --- Добавь вот эти 4 строчки ПЕРЕД dp.start_polling ---
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', 10000) # Открываем ту самую дверь 10000
    await site.start()
    # -----------------------------------------------------

    await dp.start_polling(bot)
    await dp.start_polling(bot)

if __name__ == "__main__":

    asyncio.run(main())
