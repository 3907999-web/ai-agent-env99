#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI Chess Assistant Bot for Alen - Elite Training System
Telegram Bot using python-telegram-bot v20+ with Lichess API integration

Features:
- Elite coaching methodologies (Dvoretsky, Kasparov principles)
- Gamification with XP, levels, and Minecraft rewards
- Lichess API integration for game analysis
- Adaptive daily training planner
- Psychological resilience building

Author: Qwen Coder AI
"""

import asyncio
import logging
import sqlite3
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import os
import aiohttp

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

# =============================================================================
# CONFIGURATION & ENVIRONMENT VARIABLES
# =============================================================================

# Required environment variables:
# TELEGRAM_BOT_TOKEN - Your Telegram bot token from @BotFather
# LICHESS_API_TOKEN - Your Lichess API token (optional, for authenticated requests)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_TELEGRAM_BOT_TOKEN_HERE")
LICHESS_API_TOKEN = os.getenv("LICHESS_API_TOKEN", "")

# Lichess profiles to track
LICHESS_PROFILES = ["PINGVIN77", "Alen2015"]

# Database path
DATABASE_PATH = "alen_chess_bot.db"

# Logging setup
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


# =============================================================================
# DATABASE HANDLER
# =============================================================================

class DatabaseHandler:
    """Handles all SQLite database operations for tracking progress."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self.init_database()

    def init_database(self) -> None:
        """Initialize the database with required tables."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # User profile table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_profile (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER UNIQUE,
                username TEXT,
                current_xp INTEGER DEFAULT 0,
                level INTEGER DEFAULT 1,
                streak_days INTEGER DEFAULT 0,
                last_login DATE,
                minecraft_tokens INTEGER DEFAULT 0,
                total_games_analyzed INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Daily training tasks
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS daily_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                task_date DATE,
                tactics_completed BOOLEAN DEFAULT FALSE,
                opening_completed BOOLEAN DEFAULT FALSE,
                game_completed BOOLEAN DEFAULT FALSE,
                endgame_completed BOOLEAN DEFAULT FALSE,
                total_xp_earned INTEGER DEFAULT 0,
                completed_at TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES user_profile(user_id)
            )
        """)

        # Game analysis history
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS game_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                lichess_game_id TEXT,
                game_date TIMESTAMP,
                result TEXT,
                opponent_rating INTEGER,
                player_color TEXT,
                time_control TEXT,
                blunders_count INTEGER DEFAULT 0,
                accuracy REAL,
                xp_awarded INTEGER DEFAULT 0,
                analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES user_profile(user_id)
            )
        """)

        # Achievements
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS achievements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                achievement_name TEXT,
                earned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES user_profile(user_id)
            )
        """)

        # Training sessions log
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS training_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                session_date DATE,
                session_type TEXT,
                duration_minutes INTEGER,
                xp_earned INTEGER,
                completed BOOLEAN DEFAULT TRUE,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES user_profile(user_id)
            )
        """)

        conn.commit()
        conn.close()
        logger.info("Database initialized successfully")

    def get_or_create_user(self, user_id: int, username: str) -> Dict[str, Any]:
        """Get existing user or create new one."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM user_profile WHERE user_id = ?",
            (user_id,)
        )
        row = cursor.fetchone()

        if not row:
            cursor.execute(
                """INSERT INTO user_profile (user_id, username, last_login)
                   VALUES (?, ?, ?)""",
                (user_id, username, datetime.now().date().isoformat())
            )
            conn.commit()
            cursor.execute(
                "SELECT * FROM user_profile WHERE user_id = ?",
                (user_id,)
            )
            row = cursor.fetchone()

        conn.close()

        return {
            "id": row[0],
            "user_id": row[1],
            "username": row[2],
            "current_xp": row[3],
            "level": row[4],
            "streak_days": row[5],
            "last_login": row[6],
            "minecraft_tokens": row[7],
            "total_games_analyzed": row[8],
        }

    def update_xp(self, user_id: int, xp_amount: int) -> int:
        """Update user XP and return new level."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT current_xp, level FROM user_profile WHERE user_id = ?",
            (user_id,)
        )
        row = cursor.fetchone()
        current_xp = row[0]
        current_level = row[1]

        new_xp = current_xp + xp_amount
        # Level up every 1000 XP
        new_level = current_level + (new_xp // 1000)

        cursor.execute(
            """UPDATE user_profile 
               SET current_xp = ?, level = ? 
               WHERE user_id = ?""",
            (new_xp, new_level, user_id)
        )
        conn.commit()
        conn.close()

        return new_level

    def add_minecraft_token(self, user_id: int, tokens: int = 1) -> int:
        """Add Minecraft tokens to user."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT minecraft_tokens FROM user_profile WHERE user_id = ?",
            (user_id,)
        )
        current_tokens = cursor.fetchone()[0]
        new_tokens = current_tokens + tokens

        cursor.execute(
            "UPDATE user_profile SET minecraft_tokens = ? WHERE user_id = ?",
            (new_tokens, user_id)
        )
        conn.commit()
        conn.close()

        return new_tokens

    def log_daily_task(
        self,
        user_id: int,
        task_date: str,
        **kwargs
    ) -> None:
        """Log daily task completion."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """INSERT OR REPLACE INTO daily_tasks 
               (user_id, task_date, tactics_completed, opening_completed, 
                game_completed, endgame_completed, total_xp_earned, completed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                task_date,
                kwargs.get("tactics_completed", False),
                kwargs.get("opening_completed", False),
                kwargs.get("game_completed", False),
                kwargs.get("endgame_completed", False),
                kwargs.get("total_xp_earned", 0),
                datetime.now(),
            )
        )
        conn.commit()
        conn.close()

    def log_game(
        self,
        user_id: int,
        game_data: Dict[str, Any]
    ) -> None:
        """Log analyzed game to database."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """INSERT INTO game_history 
               (user_id, lichess_game_id, game_date, result, opponent_rating,
                player_color, time_control, blunders_count, accuracy, xp_awarded)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                game_data.get("game_id"),
                game_data.get("game_date"),
                game_data.get("result"),
                game_data.get("opponent_rating"),
                game_data.get("player_color"),
                game_data.get("time_control"),
                game_data.get("blunders_count", 0),
                game_data.get("accuracy", 0.0),
                game_data.get("xp_awarded", 0),
            )
        )

        # Update total games analyzed
        cursor.execute(
            "UPDATE user_profile SET total_games_analyzed = total_games_analyzed + 1 WHERE user_id = ?",
            (user_id,)
        )

        conn.commit()
        conn.close()

    def get_daily_progress(self, user_id: int, date: str) -> Optional[Dict[str, Any]]:
        """Get daily task progress for a specific date."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM daily_tasks WHERE user_id = ? AND task_date = ?",
            (user_id, date)
        )
        row = cursor.fetchone()
        conn.close()

        if row:
            return {
                "id": row[0],
                "user_id": row[1],
                "task_date": row[2],
                "tactics_completed": bool(row[3]),
                "opening_completed": bool(row[4]),
                "game_completed": bool(row[5]),
                "endgame_completed": bool(row[6]),
                "total_xp_earned": row[7],
                "completed_at": row[8],
            }
        return None

    def add_achievement(self, user_id: int, achievement_name: str) -> bool:
        """Add achievement to user. Returns True if newly earned."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Check if already earned
        cursor.execute(
            "SELECT * FROM achievements WHERE user_id = ? AND achievement_name = ?",
            (user_id, achievement_name)
        )
        if cursor.fetchone():
            conn.close()
            return False

        cursor.execute(
            "INSERT INTO achievements (user_id, achievement_name) VALUES (?, ?)",
            (user_id, achievement_name)
        )
        conn.commit()
        conn.close()
        return True

    def log_training_session(
        self,
        user_id: int,
        session_type: str,
        duration_minutes: int,
        xp_earned: int,
        notes: str = ""
    ) -> None:
        """Log a training session."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            """INSERT INTO training_sessions 
               (user_id, session_date, session_type, duration_minutes, xp_earned, notes)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                datetime.now().date().isoformat(),
                session_type,
                duration_minutes,
                xp_earned,
                notes,
            )
        )
        conn.commit()
        conn.close()


# =============================================================================
# LICHESS API CLIENT
# =============================================================================

class LichessClient:
    """Async client for Lichess API interactions."""

    def __init__(self, api_token: str = ""):
        self.api_token = api_token
        self.base_url = "https://lichess.org/api"
        self.headers = {}
        if api_token:
            self.headers["Authorization"] = f"Bearer {api_token}"

    async def get_player_profile(self, username: str) -> Optional[Dict[str, Any]]:
        """Get player profile information."""
        url = f"{self.base_url}/user/{username}"
        try:
            async with aiohttp.ClientSession(headers=self.headers) as session:
                async with session.get(url, timeout=10) as response:
                    if response.status == 200:
                        return await response.json()
                    logger.warning(f"Failed to get profile for {username}: {response.status}")
                    return None
        except asyncio.TimeoutError:
            logger.error(f"Timeout fetching profile for {username}")
            return None
        except Exception as e:
            logger.error(f"Error fetching profile for {username}: {e}")
            return None

    async def get_player_games(
        self,
        username: str,
        limit: int = 10
    ) -> list[Dict[str, Any]]:
        """Get recent games for a player."""
        url = f"{self.base_url}/games/user/{username}"
        params = {"max": limit, "vs": "me"}
        try:
            async with aiohttp.ClientSession(headers=self.headers) as session:
                async with session.get(url, params=params, timeout=15) as response:
                    if response.status == 200:
                        data = await response.json()
                        return data.get("games", [])
                    logger.warning(f"Failed to get games for {username}: {response.status}")
                    return []
        except asyncio.TimeoutError:
            logger.error(f"Timeout fetching games for {username}")
            return []
        except Exception as e:
            logger.error(f"Error fetching games for {username}: {e}")
            return []

    async def analyze_game(self, game_id: str) -> Optional[Dict[str, Any]]:
        """Get computer analysis for a game."""
        url = f"{self.base_url}/api/cloud-eval"
        params = {"id": game_id}
        try:
            async with aiohttp.ClientSession(headers=self.headers) as session:
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        return await response.json()
                    return None
        except Exception as e:
            logger.error(f"Error analyzing game {game_id}: {e}")
            return None

    async def get_player_status(self, username: str) -> Optional[Dict[str, Any]]:
        """Get player's online status and current activity."""
        url = f"{self.base_url}/users/status"
        params = {"ids": username}
        try:
            async with aiohttp.ClientSession(headers=self.headers) as session:
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        return data[0] if data else None
                    return None
        except Exception as e:
            logger.error(f"Error getting status for {username}: {e}")
            return None


# =============================================================================
# TRAINING ENGINE
# =============================================================================

class TrainingEngine:
    """Elite training engine with Dvoretsky & Kasparov methodologies."""

    # Opening repertoire focus for Alen
    OPENING_REPERTOIRE = {
        "white": [
            "Итальянская партия (Italian Game)",
            "Жареная печенка (Fried Liver Attack)",
            "Жабаро-Лондон (Jobava London System)",
        ],
        "black": [
            "Сицилианская защита",
            "Французская защита",
            "Скандинавская защита",
        ],
    }

    # Daily training blocks (in minutes)
    DAILY_PLAN = {
        "tactics": {
            "duration": 30,
            "xp_reward": 150,
            "description": "Тактические задачи и комбинации",
            "emoji": "🎯",
        },
        "opening": {
            "duration": 30,
            "xp_reward": 150,
            "description": "Теория дебютов (Итальянская, Жареная печенка, Лондон)",
            "emoji": "📚",
        },
        "game": {
            "duration": 45,
            "xp_reward": 250,
            "description": "Классическая/Рапид партия + самоанализ",
            "emoji": "♟️",
        },
        "endgame": {
            "duration": 15,
            "xp_reward": 100,
            "description": "Эндшпильная техника",
            "emoji": "🏁",
        },
    }

    # Recovery break messages
    BREAK_MESSAGES = [
        "⏰ Время для перерыва! Твоему шахматному процессору нужно охладиться!\n\n"
        "🏃‍♂️ Сделай разминку или построй что-нибудь в Майнкрафте за 10 минут!\n\n"
        "💡 Помни: чемпионы отдыхают так же эффективно, как и тренируются!",
        
        "🌟 Отличная работа! Теперь 15 минут на восстановление:\n\n"
        "🎮 Можно немного Майнкрафта\n"
        "🤸‍♂️ Или физическая разминка\n"
        "🥤 Не забудь попить воды!\n\n"
        "Вернешься свежим и готовым к новым победам!",
        
        "🧠 Мозг гроссмейстера тоже нуждается в отдыхе!\n\n"
        "⏱️ 10-15 минут перерыва:\n"
        "- Потянись\n"
        "- Пройдись по комнате\n"
        "- Или быстрый билд в Майнкрафте!\n\n"
        "После перерыва ты будешь еще сильнее! 💪",
    ]

    # Achievements system
    ACHIEVEMENTS = {
        "first_blood": "Первая кровь - Первая проанализированная партия",
        "tactical_master": "Тактический мастер - 10 решенных задач подряд",
        "opening_scholar": "Дебютный ученый - Изучил все варианты Итальянской партии",
        "time_master": "Мастер времени - Идеальное распределение времени в партии",
        "week_streak": "Недельная серия - 7 дней тренировок подряд",
        "month_warrior": "Месяц воина - 30 дней тренировок подряд",
        "analysis_expert": "Эксперт анализа - 50 проанализированных партий",
        "minecraft_balance": "Баланс чемпиона - Заработал 10 Майнкрафт токенов",
    }

    @classmethod
    def get_daily_plan_message(cls) -> str:
        """Generate formatted daily training plan message."""
        message = "📋 **ПЛАН ТРЕНИРОВКИ ГРОССМЕЙСТЕРА** 📋\n\n"
        message += "⏱️ Общее время: ~2 часа (с перерывами)\n\n"

        for key, block in cls.DAILY_PLAN.items():
            message += f"{block['emoji']} *{block['description']}*\n"
            message += f"   └─ Время: {block['duration']} мин | XP: {block['xp_reward']}\n\n"

        message += "🎁 **Награда за выполнение:**\n"
        message += "✨ 650 Grandmaster XP\n"
        message += "🎫 1.5 часа Майнкрафта без чувства вины!\n\n"
        message += "💡 *Помни: каждый блок разделен 10-15 минутными перерывами!*"

        return message

    @classmethod
    def get_break_message(cls) -> str:
        """Get random break message."""
        import random
        return random.choice(cls.BREAK_MESSAGES)

    @classmethod
    def calculate_xp_for_game(
        cls,
        result: str,
        time_management: str,
        blunders: int,
        opponent_rating: int
    ) -> int:
        """Calculate XP reward for a game based on multiple factors."""
        base_xp = 100

        # Result bonus
        result_bonus = {"win": 150, "draw": 100, "loss": 50}
        xp = base_xp + result_bonus.get(result, 50)

        # Time management bonus
        if time_management == "excellent":
            xp += 100
        elif time_management == "good":
            xp += 50

        # Blunder penalty (but keep it positive!)
        xp -= min(blunders * 10, 50)

        # Opponent rating bonus
        if opponent_rating > 1700:
            xp += 100
        elif opponent_rating > 1500:
            xp += 50

        return max(xp, 25)  # Minimum 25 XP for participation

    @classmethod
    def analyze_weaknesses(cls, games: list[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze recent games to identify weaknesses."""
        weaknesses = {
            "tactical_blunders": 0,
            "time_management": "unknown",
            "opening_issues": [],
            "endgame_issues": [],
            "recommendations": [],
        }

        total_games = len(games)
        if total_games == 0:
            weaknesses["recommendations"].append(
                "Начни с анализа своих последних партий на Lichess!"
            )
            return weaknesses

        # Simple analysis logic (can be enhanced with Stockfish integration)
        blunder_count = sum(game.get("blunders", 0) for game in games)
        avg_blunders = blunder_count / total_games

        if avg_blunders > 2:
            weaknesses["tactical_blunders"] = int(avg_blunders)
            weaknesses["recommendations"].append(
                "🎯 Удели больше внимания тактическим задачам! "
                "Заметны неточности в расчете вариантов."
            )

        # Check time usage patterns
        rapid_games = [g for g in games if g.get("time_control", "").startswith("rapid")]
        if rapid_games:
            avg_move_time = sum(g.get("avg_move_time", 30) for g in rapid_games) / len(rapid_games)
            if avg_move_time < 15:
                weaknesses["time_management"] = "rushing"
                weaknesses["recommendations"].append(
                    "⏰ Не торопись! В классике важно обдумывать ходы глубоко. "
                    "Попробуй тратить минимум 30 секунд на критические позиции."
                )
            elif avg_move_time > 120:
                weaknesses["time_management"] = "too_slow"
                weaknesses["recommendations"].append(
                    "⏳ Старайся играть быстрее в известных позициях, "
                    "чтобы сохранить время для сложных моментов."
                )
            else:
                weaknesses["time_management"] = "good"

        return weaknesses


# =============================================================================
# TELEGRAM BOT HANDLERS
# =============================================================================

# Global instances
db_handler = DatabaseHandler(DATABASE_PATH)
lichess_client = LichessClient(LICHESS_API_TOKEN)
training_engine = TrainingEngine()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /start command."""
    user = update.effective_user
    user_data = db_handler.get_or_create_user(user.id, user.username or user.first_name)

    welcome_message = f"""
👋 Привет, {user.first_name}! Добро пожаловать в твой персональный AI-ассистент шахматиста!

🏆 **Твой текущий прогресс:**
• Уровень: {user_data['level']}
• XP: {user_data['current_xp']} / {user_data['level'] * 1000}
• Серия дней: {user_data['streak_days']} 🔥
• Майнкрафт токены: {user_data['minecraft_tokens']} 🎮

🎯 **Твоя цель:** КМС (1700 Lichess Rapid) за 3 месяца!

Я здесь, чтобы помочь тебе стать супер-гроссмейстером, используя методики Дворецкого и Каспарова! 

Выбери действие ниже 👇
    """

    keyboard = [
        [InlineKeyboardButton("📋 Ежедневный план", callback_data="daily_plan")],
        [InlineKeyboardButton("🎮 Начать тренировку", callback_data="start_training")],
        [InlineKeyboardButton("📊 Моя статистика", callback_data="stats")],
        [InlineKeyboardButton("🏆 Достижения", callback_data="achievements")],
        [InlineKeyboardButton("♟️ Анализ последней партии", callback_data="analyze_last_game")],
        [InlineKeyboardButton("🎫 Мой Майнкрафт баланс", callback_data="minecraft_balance")],
    ]

    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(
        welcome_message,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=reply_markup,
    )


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle inline button callbacks."""
    query = update.callback_query
    await query.answer()

    user = update.effective_user
    user_data = db_handler.get_or_create_user(user.id, user.username or user.first_name)
    data = query.data

    if data == "daily_plan":
        message = training_engine.get_daily_plan_message()
        keyboard = [
            [InlineKeyboardButton("▶️ Начать первый блок", callback_data="start_block_tactics")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")],
        ]
        await query.edit_message_text(
            message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data == "start_training":
        message = """
🚀 **Отлично! Начинаем тренировку гроссмейстера!** 🚀

Выбери блок для начала:

1️⃣ **Тактика** (30 мин) - Решение комбинаций
2️⃣ **Дебюты** (30 мин) - Итальянская, Жареная печенка, Лондон
3️⃣ **Практика** (45 мин) - Игра + анализ
4️⃣ **Эндшпиль** (15 мин) - Техника завершения

*Помни: после каждого блока - обязательный перерыв!* 💪
        """
        keyboard = [
            [
                InlineKeyboardButton("🎯 Тактика", callback_data="start_block_tactics"),
                InlineKeyboardButton("📚 Дебюты", callback_data="start_block_opening"),
            ],
            [
                InlineKeyboardButton("♟️ Практика", callback_data="start_block_game"),
                InlineKeyboardButton("🏁 Эндшпиль", callback_data="start_block_endgame"),
            ],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")],
        ]
        await query.edit_message_text(
            message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data == "stats":
        today = datetime.now().date().isoformat()
        daily_progress = db_handler.get_daily_progress(user.id, today)

        message = f"""
📊 **ТВОЯ СТАТИСТИКА** 📊

👤 **Профиль:**
• Ник: {user_data['username'] or user.first_name}
• Уровень: {user_data['level']}
• XP: {user_data['current_xp']}
• Серия: {user_data['streak_days']} дней 🔥

📈 **Прогресс сегодня:**
"""
        if daily_progress:
            completed = sum([
                daily_progress.get("tactics_completed", False),
                daily_progress.get("opening_completed", False),
                daily_progress.get("game_completed", False),
                daily_progress.get("endgame_completed", False),
            ])
            message += f"• Выполнено блоков: {completed}/4\n"
            message += f"• XP заработано: {daily_progress.get('total_xp_earned', 0)}\n"
        else:
            message += "• Еще нет выполненных блоков сегодня\n"
            message += "Начни тренировку прямо сейчас! 💪\n"

        message += f"\n🎮 **Майнкрафт токены:** {user_data['minecraft_tokens']}\n"
        message += f"📚 **Всего партий проанализировано:** {user_data['total_games_analyzed']}"

        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")]]
        await query.edit_message_text(
            message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data == "achievements":
        message = "🏆 **ТВОИ ДОСТИЖЕНИЯ** 🏆\n\n"
        message += "Достижения открываются по мере прогресса:\n\n"

        for key, name in training_engine.ACHIEVEMENTS.items():
            message += f"• {name}\n"

        message += "\n💡 Продолжай тренироваться, чтобы открыть их все!"

        keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")]]
        await query.edit_message_text(
            message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data == "analyze_last_game":
        await query.edit_message_text(
            "🔍 Анализирую твои последние партии на Lichess...\n\n"
            f"Профили: {', '.join(LICHESS_PROFILES)}\n\n"
            "⏳ Это может занять несколько секунд...",
            parse_mode=ParseMode.MARKDOWN,
        )

        # Fetch and analyze games
        all_games = []
        for profile in LICHESS_PROFILES:
            games = await lichess_client.get_player_games(profile, limit=5)
            all_games.extend(games)

        if not all_games:
            message = """
⚠️ Не удалось получить партии с Lichess.

Возможные причины:
• Профили не найдены
• Временная ошибка API

Попробуй позже или проверь имена профилей: PINGVIN77, Alen2015
            """
            keyboard = [[InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")]]
            await query.edit_message_text(
                message,
                parse_mode=ParseMode.MARKDOWN,
                reply_markup=InlineKeyboardMarkup(keyboard),
            )
            return

        # Analyze weaknesses
        weaknesses = training_engine.analyze_weaknesses(all_games)

        message = "📊 **АНАЛИЗ ПОСЛЕДНИХ ПАРТИЙ** 📊\n\n"
        message += f"Проанализировано партий: {len(all_games)}\n\n"

        if weaknesses["recommendations"]:
            message += "💡 **Рекомендации тренера:**\n\n"
            for rec in weaknesses["recommendations"]:
                message += f"{rec}\n\n"
        else:
            message += "✅ Отличная работа! Продолжай в том же духе!\n\n"

        message += "🎯 **Следующий шаг:**\n"
        message += "Сфокусируйся на тактических задачах, чтобы устранить неточности!"

        keyboard = [
            [InlineKeyboardButton("🎯 Решить тактику", callback_data="start_block_tactics")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")],
        ]
        await query.edit_message_text(
            message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data == "minecraft_balance":
        tokens = user_data["minecraft_tokens"]
        hours_unlocked = tokens * 1.5

        message = f"""
🎮 **ТВОЙ МАЙНКРАФТ БАЛАНС** 🎮

🎫 Доступные токены: {tokens}
⏰ Часов игры разблокировано: {hours_unlocked} ч.

🏆 **Как зарабатывать токены:**
• ✅ Полный ежедневный план = 1 токен
• 🎯 10 задач подряд = 1 токен
• ♟️ Отличная партия = 1 токен
• 📈 Повышение рейтинга = 1 токен

💡 *Помни: Майнкрафт — это награда за труд, а не способ избежать тренировок!*
        """

        keyboard = [
            [InlineKeyboardButton("📋 К плану тренировок", callback_data="daily_plan")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_main")],
        ]
        await query.edit_message_text(
            message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data == "back_to_main":
        await start(update, context)

    elif data.startswith("start_block_"):
        block_type = data.replace("start_block_", "")
        await handle_training_block(update, context, block_type)

    elif data.startswith("complete_block_"):
        block_type = data.replace("complete_block_", "")
        await handle_block_completion(update, context, block_type)

    elif data == "take_break":
        message = training_engine.get_break_message()
        keyboard = [
            [InlineKeyboardButton("✅ Вернуться к тренировке", callback_data="back_to_training")],
        ]
        await query.edit_message_text(
            message,
            parse_mode=ParseMode.MARKDOWN,
            reply_markup=InlineKeyboardMarkup(keyboard),
        )

    elif data == "back_to_training":
        await button_callback(update, context)


async def handle_training_block(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    block_type: str
) -> None:
    """Handle starting a training block."""
    query = update.callback_query

    block_info = training_engine.DAILY_PLAN.get(block_type, {})
    if not block_info:
        await query.answer("Ошибка: блок не найден", show_alert=True)
        return

    emoji = block_info["emoji"]
    description = block_info["description"]
    duration = block_info["duration"]
    xp_reward = block_info["xp_reward"]

    message = f"""
{emoji} **НАЧИНАЕМ: {description.upper()}** {emoji}

⏱️ Время: {duration} минут
🎁 Награда: {xp_reward} XP

📝 **Инструкции:**
"""

    if block_type == "tactics":
        message += """
1. Открой Lichess Puzzles или Chess.com Puzzles
2. Реши минимум 10-15 задач
3. Фокусируйся на качестве, а не скорости
4. Записывай сложные моменты для разбора с тренером

💡 *Совет:* Думай как гроссмейстер - считай варианты до конца!
        """
    elif block_type == "opening":
        message += """
1. Изучи один из дебютов:
   • Итальянская партия
   • Жареная печенка
   • Жабаро-Лондон

2. Посмотри 2-3 видеоурока (10-15 мин каждый)
3. Сыграй 2-3 учебные партии с фокусом на дебют

💡 *Совет:* Понимай идеи, а не просто запоминай ходы!
        """
    elif block_type == "game":
        message += """
1. Сыграй 1 классическую или рапид партию (15+10 или дольше)
2. **ВАЖНО:** Контролируй время! Не торопись.
3. После партии сделай самоанализ:
   - Где была критическая позиция?
   - Какие были альтернативы?
   - Что можно было улучшить?

💡 *Совет:* Каждая партия — урок, независимо от результата!
        """
    elif block_type == "endgame":
        message += """
1. Повтори базовые эндшпили:
   • Король + пешка против короля
   • Ладейные окончания
   • Основы пешечных окончаний

2. Реши 5-7 эндшпильных задач

💡 *Совет:* Эндшпиль — где чемпионы превращают преимущество в победу!
        """

    message += f"\n\n⏰ Установи таймер на {duration} минут!"
    message += "\n\nКогда закончишь, нажми кнопку ниже 👇"

    keyboard = [
        [InlineKeyboardButton("✅ Завершить блок", callback_data=f"complete_block_{block_type}")],
        [InlineKeyboardButton("⏸️ Сделать перерыв", callback_data="take_break")],
        [InlineKeyboardButton("❌ Отмена", callback_data="start_training")],
    ]

    await query.edit_message_text(
        message,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def handle_block_completion(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    block_type: str
) -> None:
    """Handle completion of a training block."""
    query = update.callback_query
    user = update.effective_user
    user_data = db_handler.get_or_create_user(user.id, user.username or user.first_name)

    block_info = training_engine.DAILY_PLAN.get(block_type, {})
    if not block_info:
        await query.answer("Ошибка: блок не найден", show_alert=True)
        return

    xp_reward = block_info["xp_reward"]
    duration = block_info["duration"]

    # Update database
    new_level = db_handler.update_xp(user.id, xp_reward)
    today = datetime.now().date().isoformat()

    # Log training session
    db_handler.log_training_session(
        user_id=user.id,
        session_type=block_type,
        duration_minutes=duration,
        xp_earned=xp_reward,
        notes=f"Completed {block_type} block",
    )

    # Check for level up
    level_up_message = ""
    if new_level > user_data["level"]:
        level_up_message = f"\n\n🎉 **НОВЫЙ УРОВЕНЬ: {new_level}!** 🎉\nТы становишься сильнее с каждой тренировкой!"

    # Achievement checks
    achievements_earned = []

    # Check for daily completion (all 4 blocks)
    daily_progress = db_handler.get_daily_progress(user.id, today)
    if daily_progress:
        completed_blocks = sum([
            daily_progress.get("tactics_completed", False),
            daily_progress.get("opening_completed", False),
            daily_progress.get("game_completed", False),
            daily_progress.get("endgame_completed", False),
        ])

        if completed_blocks == 4:
            # All blocks completed! Award Minecraft token
            new_tokens = db_handler.add_minecraft_token(user.id, 1)
            achievements_earned.append(
                f"🎫 **МАЙНКРАФТ ТОКЕН ПОЛУЧЕН!**\nВсего токенов: {new_tokens}"
            )

    message = f"""
✅ **БЛОК ЗАВЕРШЕН!** ✅

{block_info['emoji']} {block_info['description']}
⏱️ Потрачено времени: {duration} мин
🎁 Получено XP: {xp_reward}
{level_up_message}
{''.join(['\n\n' + ach for ach in achievements_earned]) if achievements_earned else ''}

💪 Отличная работа, чемпион! Ты на шаг ближе к КМС!

{'🎯 Следующий блок?' if not achievements_earned else '🏆 Поздравляем с полным завершением дня!'}
    """

    keyboard = [
        [InlineKeyboardButton("➡️ Следующий блок", callback_data="start_training")],
        [InlineKeyboardButton("📊 Моя статистика", callback_data="stats")],
        [InlineKeyboardButton("🔙 В главное меню", callback_data="back_to_main")],
    ]

    await query.edit_message_text(
        message,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def check_lichess_status(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Check Lichess profiles status."""
    message = "🔍 **СТАТУС НА LICHESS** 🔍\n\n"

    for profile in LICHESS_PROFILES:
        status = await lichess_client.get_player_status(profile)
        if status:
            is_online = status.get("online", False)
            playing = status.get("playing", None)

            status_emoji = "🟢" if is_online else "🔴"
            message += f"{status_emoji} **{profile}**: "

            if is_online:
                if playing:
                    message += "Играет прямо сейчас! ♟️\n"
                else:
                    message += "Онлайн\n"
            else:
                message += "Оффлайн\n"
        else:
            message += f"⚠️ **{profile}**: Не удалось получить статус\n"

    keyboard = [[InlineKeyboardButton("🔄 Обновить", callback_data="check_lichess")]]
    await update.message.reply_text(
        message,
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle /help command."""
    help_message = """
📖 **ПОМОЩЬ - AI АССИСТЕНТ ШАХМАТИСТА** 📖

👋 Привет! Я твой персональный тренер по шахматам, созданный чтобы помочь тебе достичь уровня КМС (1700+) за 3 месяца!

🎯 **Что я умею:**

📋 *Планирование тренировок*
• Ежедневный план на 2 часа (методика Дворецкого)
• Разделение на блоки с перерывами
• Адаптация под твои слабые места

🎮 *Геймификация*
• Система XP и уровней
• Достижения за прогресс
• Майнкрафт токены за выполнение плана

♟️ *Анализ партий*
• Интеграция с Lichess API
• Поиск слабых мест в игре
• Персональные рекомендации

💡 *Психологическая поддержка*
• Только позитивное подкрепление
• Мотивация без критики
• Напоминания об отдыхе

📱 **Команды:**

/start - Главное меню
/help - Эта справка
/stats - Твоя статистика
/daily - Ежедневный план

🏆 **Твоя цель:** 1700 Lichess Rapid → Топ-10 U12 в Алматы!

💪 Ты сможешь! Каждый гроссмейстер начинал с первого разряда!
    """

    await update.message.reply_text(
        help_message,
        parse_mode=ParseMode.MARKDOWN,
    )


async def daily_reminder(context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send daily training reminder."""
    job = context.job
    chat_id = job.data.get("chat_id")

    message = """
☀️ **ДОБРОЕ УТРО, ЧЕМПИОН!** ☀️

📅 Новый день - новые возможности стать сильнее!

🎯 **Сегодняшняя цель:**
Выполни полный план тренировок (2 часа) и получи:
• 650+ Grandmaster XP
• 🎫 Майнкрафт токен (1.5 часа игры!)
• Шаг ближе к КМС!

💡 *Помни: даже Магнус Карлсен тренируется каждый день!*

Нажми /start чтобы начать! 🚀
    """

    try:
        await context.bot.send_message(
            chat_id=chat_id,
            text=message,
            parse_mode=ParseMode.MARKDOWN,
        )
    except Exception as e:
        logger.error(f"Failed to send daily reminder: {e}")


def main() -> None:
    """Main function to run the bot."""
    # Create application
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("lichess", check_lichess_status))
    application.add_handler(CallbackQueryHandler(button_callback))

    # Add daily reminder job (9:00 AM every day)
    application.job_queue.run_daily(
        daily_reminder,
        time=datetime.strptime("09:00", "%H:%M").time(),
        data={"chat_id": None},  # Will need to store chat IDs in DB
    )

    # Start the bot
    logger.info("Bot is starting...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
