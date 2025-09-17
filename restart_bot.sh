#!/bin/bash
echo "🔄 Restarting Claude Scammer Bot..."

# Kill existing bot processes
pkill -f claude_scammer_bot.py

# Wait a moment
sleep 2

# Start bot
cd "/Users/temp/telgram bot"
source bot_env/bin/activate
python claude_scammer_bot.py