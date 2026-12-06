
import os
import asyncio
import random
import sqlite3
from datetime import datetime

import discord
from discord.ext import commands
import requests


# CONFIGURACIÓN DEL BOT

TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = "!"

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents)

DATABASE = "climate_bot.db"

# BASE DE DATOS

def init_database():
    with sqlite3.connect(DATABASE) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                username TEXT NOT NULL,
                category TEXT NOT NULL,
                city TEXT NOT NULL,
                description TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        connection.commit()


def save_report(user_id, username, category, city, description):
    with sqlite3.connect(DATABASE) as connection:
        connection.execute("""
            INSERT INTO reports
            (user_id, username, category, city, description, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            str(user_id),
            username,
            category,
            city,
            description,
            datetime.now().strftime("%Y-%m-%d %H:%M")
        ))
        connection.commit()


def get_reports(limit=10):
    with sqlite3.connect(DATABASE) as connection:
        return connection.execute("""
            SELECT category, city, description, created_at
            FROM reports
            ORDER BY id DESC
            LIMIT ?
        """, (limit,)).fetchall()


def get_report_statistics():
    with sqlite3.connect(DATABASE) as connection:
        total = connection.execute(
            "SELECT COUNT(*) FROM reports"
        ).fetchone()[0]

        categories = connection.execute("""
            SELECT category, COUNT(*)
            FROM reports
            GROUP BY category
            ORDER BY COUNT(*) DESC
        """).fetchall()

    return total, categories


# CONSULTA DE COORDENADAS

def get_coordinates(city):
    url = "https://geocoding-api.open-meteo.com/v1/search"

    response = requests.get(
        url,
        params={
            "name": city,
            "count": 1,
            "language": "es",
            "format": "json"
        },
        timeout=15
    )

    response.raise_for_status()
    data = response.json()

    results = data.get("results", [])

    if not results:
        return None

    place = results[0]

    return {
        "latitude": place["latitude"],
        "longitude": place["longitude"],
        "name": place.get("name", city),
        "country": place.get("country", "")
    }


# CONSULTA DEL CLIMA

def get_weather(city):
    location = get_coordinates(city)

    if not location:
        return None

    url = "https://api.open-meteo.com/v1/forecast"

    response = requests.get(
        url,
        params={
            "latitude": location["latitude"],
            "longitude": location["longitude"],
            "current": (
                "temperature_2m,"
                "relative_humidity_2m,"
                "apparent_temperature,"
                "precipitation,"
                "weather_code,"
                "wind_speed_10m"
            ),
            "timezone": "auto"
        },
        timeout=15
    )

    response.raise_for_status()
    data = response.json()

    current = data.get("current")

    if not current:
        return None

    return {
        "location": location,
        "temperature": current.get("temperature_2m"),
        "humidity": current.get("relative_humidity_2m"),
        "feels_like": current.get("apparent_temperature"),
        "precipitation": current.get("precipitation"),
        "wind": current.get("wind_speed_10m"),
        "time": current.get("time")
    }


# CALIDAD DEL AIRE

def get_air_quality(city):
    location = get_coordinates(city)

    if not location:
        return None

    url = "https://air-quality-api.open-meteo.com/v1/air-quality"

    response = requests.get(
        url,
        params={
            "latitude": location["latitude"],
            "longitude": location["longitude"],
            "current": "pm10,pm2_5,european_aqi,us_aqi",
            "timezone": "auto"
        },
        timeout=15
    )

    response.raise_for_status()
    data = response.json()

    current = data.get("current")

    if not current:
        return None

    return {
        "location": location,
        "pm10": current.get("pm10"),
        "pm25": current.get("pm2_5"),
        "european_aqi": current.get("european_aqi"),
        "us_aqi": current.get("us_aqi")
    }


def get_air_quality_label(aqi):
    if aqi is None:
        return "Dato no disponible"
    elif aqi <= 20:
        return "Buena"
    elif aqi <= 40:
        return "Aceptable"
    elif aqi <= 60:
        return "Moderada"
    elif aqi <= 80:
        return "Mala"
    elif aqi <= 100:
        return "Muy mala"
    else:
        return "Extremadamente mala"


# CONSEJOS AMBIENTALES

environmental_tips = [
    "Apaga las luces cuando no las necesites.",
    "Evita desperdiciar agua.",
    "Utiliza bolsas reutilizables.",
    "Separa los residuos para facilitar su reciclaje.",
    "Usa transporte público, bicicleta o camina cuando sea posible.",
    "Evita dejar aparatos electrónicos encendidos sin necesidad.",
    "Planta y cuida árboles y plantas de tu comunidad.",
    "Reduce el uso de plásticos de un solo uso.",
    "Reutiliza materiales siempre que puedas.",
    "Consume productos locales cuando sea posible."
]


# EVENTO DE INICIO

@bot.event
async def on_ready():
    print(f"Climate-Bot está conectado como {bot.user}")
    print("El bot está listo para recibir comandos.")


# COMANDO: CLIMA

@bot.command(name="clima")
async def clima(ctx, *, city=None):
    if not city:
        await ctx.send("Uso correcto: `!clima ciudad`")
        return

    await ctx.send(f"Consultando el clima de {city}...")

    try:
        weather = await asyncio.to_thread(get_weather, city)

        if not weather:
            await ctx.send("No encontré esa ciudad. Revisa el nombre e inténtalo otra vez.")
            return

        location = weather["location"]
        place_name = location["name"]
        country = location["country"]

        embed = discord.Embed(
            title=f"Clima en {place_name}, {country}",
            description="Datos meteorológicos actuales",
            color=discord.Color.blue()
        )

        embed.add_field(
            name="Temperatura",
            value=f"{weather['temperature']} °C",
            inline=True
        )

        embed.add_field(
            name="Sensación térmica",
            value=f"{weather['feels_like']} °C",
            inline=True
        )

        embed.add_field(
            name="Humedad",
            value=f"{weather['humidity']} %",
            inline=True
        )

        embed.add_field(
            name="Viento",
            value=f"{weather['wind']} km/h",
            inline=True
        )

        embed.add_field(
            name="Precipitación",
            value=f"{weather['precipitation']} mm",
            inline=True
        )

        embed.set_footer(text=f"Hora del dato: {weather['time']}")

        await ctx.send(embed=embed)

    except requests.RequestException:
        await ctx.send("No fue posible consultar el servicio meteorológico. Inténtalo más tarde.")
    except (ValueError, KeyError, TypeError):
        await ctx.send("Ocurrió un problema al interpretar los datos del clima.")


# COMANDO: CALIDAD DEL AIRE

@bot.command(name="aire")
async def aire(ctx, *, city=None):
    if not city:
        await ctx.send("Uso correcto: `!aire ciudad`")
        return

    await ctx.send(f"Consultando la calidad del aire de {city}...")

    try:
        air = await asyncio.to_thread(get_air_quality, city)

        if not air:
            await ctx.send("No encontré datos para esa ciudad.")
            return

        location = air["location"]
        aqi = air["european_aqi"]

        embed = discord.Embed(
            title=f"Calidad del aire en {location['name']}",
            description=f"Índice europeo: {get_air_quality_label(aqi)}",
            color=discord.Color.green()
        )

        embed.add_field(
            name="Índice europeo (EAQI)",
            value=str(aqi) if aqi is not None else "No disponible",
            inline=True
        )

        embed.add_field(
            name="PM2.5",
            value=f"{air['pm25']} µg/m³" if air["pm25"] is not None else "No disponible",
            inline=True
        )

        embed.add_field(
            name="PM10",
            value=f"{air['pm10']} µg/m³" if air["pm10"] is not None else "No disponible",
            inline=True
        )

        embed.add_field(
            name="Índice estadounidense (US AQI)",
            value=str(air["us_aqi"]) if air["us_aqi"] is not None else "No disponible",
            inline=True
        )

        embed.set_footer(
            text="Datos orientativos de Open-Meteo. La disponibilidad puede variar."
        )

        await ctx.send(embed=embed)

    except requests.RequestException:
        await ctx.send("No fue posible consultar la calidad del aire. Inténtalo más tarde.")
    except (ValueError, KeyError, TypeError):
        await ctx.send("Ocurrió un problema al interpretar los datos de calidad del aire.")


# COMANDO: REPORTAR PROBLEMA AMBIENTAL

@bot.command(name="reporte")
async def reporte(ctx, *, information=None):
    if not information:
        await ctx.send(
            "Uso correcto:\n"
            "`!reporte categoría | ciudad | descripción`\n\n"
            "Categorías: basura, contaminación, deforestación, agua, otro."
        )
        return

    parts = [item.strip() for item in information.split("|", 2)]

    if len(parts) != 3 or not all(parts):
        await ctx.send(
            "Debes incluir los tres campos separados por `|`.\n"
            "Ejemplo: `!reporte basura | Querétaro | Hay residuos en el parque`"
        )
        return

    category, city, description = parts

    allowed_categories = [
        "basura",
        "contaminación",
        "deforestación",
        "agua",
        "otro"
    ]

    category = category.lower()

    if category not in allowed_categories:
        await ctx.send(
            "Categoría no válida. Usa: basura, contaminación, "
            "deforestación, agua u otro."
        )
        return

    if len(city) > 100 or len(description) > 500:
        await ctx.send("La ciudad debe tener máximo 100 caracteres y la descripción 500.")
        return

    try:
        await asyncio.to_thread(
            save_report,
            ctx.author.id,
            str(ctx.author),
            category,
            city,
            description
        )

        await ctx.send(
            "Tu reporte ambiental fue guardado correctamente. "
            "Recuerda que los reportes son aportaciones de la comunidad "
            "y no están verificados automáticamente."
        )

    except sqlite3.Error:
        await ctx.send("No se pudo guardar el reporte. Inténtalo más tarde.")


# COMANDO: VER REPORTES

@bot.command(name="reportes")
async def reportes(ctx):
    try:
        reports = await asyncio.to_thread(get_reports, 10)

        if not reports:
            await ctx.send("Todavía no hay reportes ambientales.")
            return

        embed = discord.Embed(
            title="Últimos reportes ambientales",
            color=discord.Color.green()
        )

        for category, city, description, created_at in reports:
            embed.add_field(
                name=f"{category.capitalize()} - {city}",
                value=f"{description}\nFecha: {created_at}",
                inline=False
            )

        await ctx.send(embed=embed)

    except sqlite3.Error:
        await ctx.send("No se pudieron consultar los reportes.")


# COMANDO: CONSEJO AMBIENTAL

@bot.command(name="consejo")
async def consejo(ctx):
    tip = random.choice(environmental_tips)

    embed = discord.Embed(
        title="Consejo ambiental",
        description=tip,
        color=discord.Color.green()
    )

    await ctx.send(embed=embed)


# COMANDO: ESTADÍSTICAS

@bot.command(name="estadisticas")
async def estadisticas(ctx):
    try:
        total, categories = await asyncio.to_thread(
            get_report_statistics
        )

        embed = discord.Embed(
            title="Estadísticas de Climate-Bot",
            description=f"Total de reportes registrados: **{total}**",
            color=discord.Color.blue()
        )

        if categories:
            for category, amount in categories:
                embed.add_field(
                    name=category.capitalize(),
                    value=f"{amount} reporte(s)",
                    inline=True
                )
        else:
            embed.add_field(
                name="Categorías",
                value="Todavía no hay reportes.",
                inline=False
            )

        await ctx.send(embed=embed)

    except sqlite3.Error:
        await ctx.send("No se pudieron consultar las estadísticas.")


# COMANDO: AYUDA

@bot.command(name="ayuda")
async def ayuda(ctx):
    embed = discord.Embed(
        title="Climate-Bot - Comandos",
        description="Información y participación ambiental.",
        color=discord.Color.green()
    )

    embed.add_field(
        name="!clima ciudad",
        value="Consulta el clima actual de una ciudad.",
        inline=False
    )

    embed.add_field(
        name="!aire ciudad",
        value="Consulta los indicadores de calidad del aire.",
        inline=False
    )

    embed.add_field(
        name="!reporte categoría | ciudad | descripción",
        value="Registra un problema ambiental.",
        inline=False
    )

    embed.add_field(
        name="!reportes",
        value="Muestra los últimos reportes registrados.",
        inline=False
    )

    embed.add_field(
        name="!consejo",
        value="Muestra un consejo ambiental.",
        inline=False
    )

    embed.add_field(
        name="!estadisticas",
        value="Muestra las estadísticas de los reportes.",
        inline=False
    )

    embed.add_field(
        name="!ayuda",
        value="Muestra esta lista de comandos.",
        inline=False
    )

    await ctx.send(embed=embed)


# INICIAR EL BOT

async def main():
    if not TOKEN:
        raise RuntimeError(
            "No se encontró DISCORD_TOKEN. "
            "Configura la variable de entorno antes de iniciar el bot."
        )

    init_database()

    async with bot:
        await bot.start(TOKEN)


if __name__ == "__main__":
    asyncio.run(main())
