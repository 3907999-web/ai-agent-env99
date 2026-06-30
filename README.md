# AI Chess Assistant Bot for Alen - Setup Guide

## 🚀 Quick Start Guide

### Prerequisites
- Python 3.8+
- Telegram account
- Lichess account (optional, for API integration)

---

## Step 1: Create Telegram Bot

1. Open Telegram and search for `@BotFather`
2. Send `/newbot` command
3. Follow the instructions:
   - Choose a name for your bot (e.g., "Alen Chess Coach")
   - Choose a username for your bot (must end in 'bot', e.g., `alen_chess_coach_bot`)
4. **Save the API token** that BotFather gives you (looks like: `1234567890:ABCdefGHIjklMNOpqrsTUVwxyz`)

---

## Step 2: Get Lichess API Token (Optional but Recommended)

1. Go to https://lichess.org/account/oauth/token
2. Click "Create a new token"
3. Give it a name (e.g., "Alen Chess Bot")
4. Select permissions:
   - ✅ Read public data
   - ✅ Study (if you want to create studies)
5. Click "Save"
6. **Save the token** (you won't see it again!)

---

## Step 3: Install Dependencies

```bash
# Navigate to the project directory
cd /workspace

# Install required packages
pip install -r requirements.txt
```

---

## Step 4: Configure Environment Variables

### Option A: Export in Terminal (Linux/Mac)
```bash
export TELEGRAM_BOT_TOKEN="your_telegram_bot_token_here"
export LICHESS_API_TOKEN="your_lichess_api_token_here"
```

### Option B: Create .env File
Create a file named `.env` in the same directory:

```bash
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here
LICHESS_API_TOKEN=your_lichess_api_token_here
```

Then install and use python-dotenv:
```bash
pip install python-dotenv
```

Add to the top of `alen_chess_bot.py`:
```python
from dotenv import load_dotenv
load_dotenv()
```

### Option C: Direct Replacement (Not Recommended for Production)
Edit `alen_chess_bot.py` and replace:
```python
TELEGRAM_BOT_TOKEN = "your_actual_token_here"
LICHESS_API_TOKEN = "your_actual_lichess_token_here"
```

---

## Step 5: Run the Bot

```bash
python alen_chess_bot.py
```

You should see:
```
2024-XX-XX XX:XX:XX - __main__ - INFO - Database initialized successfully
2024-XX-XX XX:XX:XX - __main__ - INFO - Bot is starting...
```

---

## Step 6: Start Using the Bot

1. Open Telegram
2. Search for your bot by username (e.g., `@alen_chess_coach_bot`)
3. Click "Start" or send `/start`
4. Explore the interactive menu!

---

## 📋 Features Overview

### Main Commands
- `/start` - Main menu with all features
- `/help` - Help and instructions
- `/lichess` - Check Lichess profiles status

### Key Features

#### 🎯 Daily Training Plan
- 4 training blocks (Tactics, Opening, Game, Endgame)
- ~2 hours total with mandatory breaks
- XP rewards for each completed block

#### 🎮 Gamification System
- **XP & Levels**: Earn Grandmaster XP for completing tasks
- **Achievements**: Unlock badges for milestones
- **Minecraft Tokens**: Earn 1.5 hours of guilt-free Minecraft for completing daily plan

#### ♟️ Lichess Integration
- Tracks profiles: PINGVIN77, Alen2015
- Analyzes recent games for weaknesses
- Provides personalized recommendations

#### 💡 Elite Coaching Methodologies
- **Dvoretsky Principles**: Focused, high-intensity training blocks
- **Kasparov Approach**: Deep classical thinking
- **Psychological Support**: Positive reinforcement only, no criticism
- **Opening Repertoire**: Italian Game, Fried Liver Attack, Jobava London

#### ⏰ Smart Break System
- Mandatory 10-15 minute breaks between blocks
- Fun notifications with stretch/Minecraft suggestions
- Prevents burnout in young players

---

## 🗄️ Database Structure

The bot creates `alen_chess_bot.db` with these tables:

- `user_profile` - User stats, XP, levels, Minecraft tokens
- `daily_tasks` - Daily training progress tracking
- `game_history` - Analyzed games from Lichess
- `achievements` - Unlocked achievements
- `training_sessions` - Detailed training session logs

---

## 🔧 Customization

### Change Lichess Profiles
Edit line 42 in `alen_chess_bot.py`:
```python
LICHESS_PROFILES = ["PINGVIN77", "Alen2015"]  # Add or change profiles
```

### Adjust Training Duration
Edit the `DAILY_PLAN` dictionary in `TrainingEngine` class (around line 449):
```python
DAILY_PLAN = {
    "tactics": {"duration": 30, "xp_reward": 150, ...},
    "opening": {"duration": 30, "xp_reward": 150, ...},
    # ...
}
```

### Modify XP System
Change level-up threshold in `update_xp()` method (line 213):
```python
# Level up every 1000 XP (change this value)
new_level = current_level + (new_xp // 1000)
```

### Customize Break Messages
Edit `BREAK_MESSAGES` list in `TrainingEngine` class (around line 480).

---

## 🐛 Troubleshooting

### Bot doesn't start
- Check if token is correct
- Ensure all dependencies are installed: `pip install -r requirements.txt`
- Check internet connection

### Can't connect to Lichess
- Verify API token is valid
- Check if profile names are correct
- Lichess API may have rate limits

### Database errors
- Delete `alen_chess_bot.db` and restart (will reset progress)
- Check file permissions

### Import errors
```bash
# Reinstall packages
pip uninstall python-telegram-bot aiohttp
pip install -r requirements.txt
```

---

## 📱 Running as a Service (Production)

### Using systemd (Linux)

Create `/etc/systemd/system/alen-chess-bot.service`:

```ini
[Unit]
Description=Alen Chess Assistant Bot
After=network.target

[Service]
Type=simple
User=your_username
WorkingDirectory=/path/to/workspace
Environment="TELEGRAM_BOT_TOKEN=your_token"
Environment="LICHESS_API_TOKEN=your_lichess_token"
ExecStart=/usr/bin/python3 /path/to/workspace/alen_chess_bot.py
Restart=always

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable alen-chess-bot
sudo systemctl start alen-chess-bot
sudo systemctl status alen-chess-bot
```

### Using Docker

Create `Dockerfile`:
```dockerfile
FROM python:3.10-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY alen_chess_bot.py .

ENV TELEGRAM_BOT_TOKEN=your_token
ENV LICHESS_API_TOKEN=your_lichess_token

CMD ["python", "alen_chess_bot.py"]
```

Build and run:
```bash
docker build -t alen-chess-bot .
docker run -d \
  -e TELEGRAM_BOT_TOKEN=your_token \
  -e LICHESS_API_TOKEN=your_lichess_token \
  --name alen-bot \
  alen-chess-bot
```

---

## 🎓 For Parents & Coaches

### Monitoring Progress
The database tracks everything. You can query it directly:

```bash
sqlite3 alen_chess_bot.db "SELECT * FROM user_profile;"
sqlite3 alen_chess_bot.db "SELECT * FROM daily_tasks ORDER BY task_date DESC LIMIT 7;"
```

### Encouraging Balance
- The bot enforces breaks automatically
- Minecraft is framed as a reward, not a distraction
- Focus on positive reinforcement builds confidence

### Long-term Goals
- Target: 1700 Lichess Rapid in 3 months
- Path to Candidate Master (КМС)
- Top-10 U12 in Almaty

---

## 📞 Support & Development

### Common Issues
- **Token Invalid**: Regenerate from @BotFather
- **API Timeout**: Normal, bot handles gracefully
- **Database Locked**: Restart the bot

### Future Enhancements
- Stockfish integration for deeper analysis
- Push notifications for training reminders
- Multi-user support for coaching groups
- Web dashboard for parents/coaches

---

## 📄 License

This bot is provided as-is for educational and personal use.

---

## 🏆 Credits

Developed using elite coaching methodologies from:
- Mark Dvoretsky (Training principles)
- Garry Kasparov (Deep classical thinking)
- Modern sports psychology (Gamification, positive reinforcement)

**Made with ❤️ for Alen - Future Grandmaster!**
