import os
import json
import math
import array
import pygame

# Абсолютный путь к папке, где лежит этот файл (чтобы сохранения работали везде)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SAVE_FILE = os.path.join(BASE_DIR, "save_game.json")

# Стандартные данные нового игрока
DEFAULT_SAVE = {
    "coins": 150,
    "high_score": 0,
    "max_level": 1,
    "total_kills": 0,
    "bosses_killed": 0,
    "selected_skin": "classic",
    "unlocked_skins": ["classic"],
    "upgrades": {
        "multi": 1,   # Количество стволов (1..5)
        "power": 1,   # Урон лазера (1..5)
        "speed": 1,   # Скорострельность (1..5)
        "shield": 3   # Макс. жизни базы (3..5)
    },
    "claimed_achievements": []
}

def load_data():
    data = json.loads(json.dumps(DEFAULT_SAVE))
    if os.path.exists(SAVE_FILE):
        try:
            with open(SAVE_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            for k, v in loaded.items():
                if k == "upgrades" and isinstance(v, dict):
                    data["upgrades"].update(v)
                else:
                    data[k] = v
        except Exception:
            pass
    return data

def save_data(data):
    try:
        with open(SAVE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

# --- КОНФИГУРАЦИЯ МАГАЗИНА СКИНОВ ---
SKINS = [
    {"id": "classic", "name": "Истребитель", "price": 0, "color": (0, 225, 255), "accent": (255, 130, 40)},
    {"id": "bronze",  "name": "Бронзовый",   "price": 200, "color": (205, 130, 75), "accent": (255, 210, 120)},
    {"id": "emerald", "name": "Изумруд",     "price": 450, "color": (45, 220, 115), "accent": (180, 255, 200)},
    {"id": "gold",    "name": "Золотой Ас",  "price": 800, "color": (255, 205, 45), "accent": (255, 250, 180)},
    {"id": "crimson", "name": "Багровый",    "price": 1300, "color": (240, 60, 85), "accent": (255, 180, 180)},
    {"id": "mythic",  "name": "Мифик Неон",  "price": 2200, "color": (190, 90, 255), "accent": (0, 255, 240)}
]

# --- КОНФИГУРАЦИЯ УЛУЧШЕНИЙ ---
UPGRADES_INFO = [
    {"key": "multi",  "name": "Стволы (Веер)",   "max": 5, "base_cost": 150, "step": 200},
    {"key": "power",  "name": "Мощь лазера",     "max": 5, "base_cost": 120, "step": 180},
    {"key": "speed",  "name": "Скорострельность","max": 5, "base_cost": 120, "step": 180},
    {"key": "shield", "name": "Щит Базы (HP)",   "max": 5, "base_cost": 250, "step": 350}
]

def get_upgrade_cost(key, current_lvl):
    for item in UPGRADES_INFO:
        if item["key"] == key:
            if current_lvl >= item["max"]:
                return None
            return item["base_cost"] + (current_lvl - 1) * item["step"]
    return None

# --- БОССЫ (5, 10, 15, 20 УРОВНИ) ---
BOSSES = {
    5:  {"name": "Страж Пояса",     "hp": 140, "color": (235, 80, 65),  "pattern": 1},
    10: {"name": "Разрушитель",     "hp": 320, "color": (255, 145, 35), "pattern": 2},
    15: {"name": "Дредноут Тьмы",   "hp": 600, "color": (185, 65, 245), "pattern": 3},
    20: {"name": "Повелитель Бездны","hp": 1100,"color": (255, 45, 120), "pattern": 4}
}

# --- ДОСТИЖЕНИЯ (ПРИЗЫ) ---
ACHIEVEMENTS = [
    {"id": "kills_50",   "title": "Охотник (50 сбито)",     "stat": "total_kills",   "goal": 50,   "reward": 150},
    {"id": "kills_250",  "title": "Ас космоса (250 сбито)", "stat": "total_kills",   "goal": 250,  "reward": 400},
    {"id": "boss_1",     "title": "Убийца боссов (1 босс)", "stat": "bosses_killed", "goal": 1,    "reward": 300},
    {"id": "boss_4",     "title": "Легенда (4 босса)",      "stat": "bosses_killed", "goal": 4,    "reward": 1000},
    {"id": "score_3000", "title": "Рекордсмен (3000 оч.)",  "stat": "high_score",    "goal": 3000, "reward": 350},
    {"id": "lvl_10",     "title": "Ветеран (10 уровень)",   "stat": "max_level",     "goal": 10,   "reward": 500}
]

# --- ТАБЛИЦА ЛИДЕРОВ ---
LEADERBOARD_BOTS = [
    ("StarLord_99", 45000),
    ("Valkyrie", 28500),
    ("CyberFox", 16200),
    ("NovaPilot", 8400),
    ("CosmoBoy", 3200),
    ("Rookie_01", 950)
]

# --- ГЕНЕРАТОР 8-БИТНЫХ ЗВУКОВ ---
def make_tone(freq_start, freq_end, duration, volume=0.25, noise=False):
    if not pygame.mixer.get_init():
        return None
    sample_rate = 22050
    n_samples = int(sample_rate * duration)
    buf = array.array("h")
    phase = 0.0
    for i in range(n_samples):
        t = i / max(1, n_samples)
        freq = freq_start + (freq_end - freq_start) * t
        phase += 2.0 * math.pi * freq / sample_rate
        val = math.sin(phase)
        if noise:
            val = ((i * 1103515245 + 12345) & 0xFFFF) / 32768.0 - 1.0
        env = 1.0 - t
        sample = int(val * env * volume * 32767)
        buf.append(max(-32767, min(32767, sample)))
    try:
        return pygame.mixer.Sound(buffer=buf)
    except Exception:
        return None

def init_sounds():
    return {
        "shoot": make_tone(780, 260, 0.07, 0.14),
        "coin":  make_tone(920, 1480, 0.11, 0.20),
        "boom":  make_tone(180, 45, 0.22, 0.28, noise=True),
        "ult":   make_tone(160, 1100, 0.45, 0.32),
        "hit":   make_tone(340, 140, 0.06, 0.16)
    }
