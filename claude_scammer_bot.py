#!/usr/bin/env python3
"""
Automated Telegram Scammer Response Bot with Claude AI
- Monitors your personal Telegram messages
- Auto-responds to blacklisted users with AI-generated responses
- Completely automated - no copy/pasting needed
"""

import asyncio
import json
import logging
import os
import random
from datetime import datetime
from telethon import TelegramClient, events
from telethon.tl.types import User
import anthropic

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scammer_bot.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class ClaudeScammerBot:
    def __init__(self):
        # Load configuration
        self.load_config()

        # Initialize clients
        self.telegram_client = None
        self.claude_client = None

        # Blacklist management
        self.blacklist = self.load_blacklist()

        # Response tracking
        self.response_count = 0

    def load_config(self):
        """Load configuration from .env file"""
        try:
            with open('.env', 'r') as f:
                for line in f:
                    if '=' in line and not line.startswith('#'):
                        key, value = line.strip().split('=', 1)
                        os.environ[key] = value

            # Required credentials
            self.api_id = os.getenv('TELEGRAM_API_ID')
            self.api_hash = os.getenv('TELEGRAM_API_HASH')
            self.claude_api_key = os.getenv('CLAUDE_API_KEY')

            if not all([self.api_id, self.api_hash, self.claude_api_key]):
                raise ValueError("Missing required credentials in .env file")

        except FileNotFoundError:
            logger.error("No .env file found. Please create one with your credentials.")
            raise

    def load_blacklist(self):
        """Load blacklisted users from JSON file"""
        try:
            with open('scammer_blacklist.json', 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            logger.info("No blacklist file found, creating empty one")
            return {"users": [], "usernames": []}

    def save_blacklist(self):
        """Save blacklist to JSON file"""
        with open('scammer_blacklist.json', 'w') as f:
            json.dump(self.blacklist, f, indent=2)

    def add_to_blacklist(self, user_id=None, username=None):
        """Add user to blacklist"""
        if user_id and user_id not in self.blacklist["users"]:
            self.blacklist["users"].append(user_id)
        if username and username not in self.blacklist["usernames"]:
            self.blacklist["usernames"].append(username)
        self.save_blacklist()
        logger.info(f"Added to blacklist: {user_id or username}")

    def remove_from_blacklist(self, user_id=None, username=None):
        """Remove user from blacklist"""
        if user_id and user_id in self.blacklist["users"]:
            self.blacklist["users"].remove(user_id)
        if username and username in self.blacklist["usernames"]:
            self.blacklist["usernames"].remove(username)
        self.save_blacklist()
        logger.info(f"Removed from blacklist: {user_id or username}")

    def is_blacklisted(self, user_id, username):
        """Check if user is blacklisted"""
        return (user_id in self.blacklist["users"] or
                (username and username in self.blacklist["usernames"]))

    async def generate_response(self, scammer_message, sender_info):
        """Generate AI response using Claude"""
        try:
            prompt = f"""You are helping to waste a scammer's time. You received this message that appears to be a scam:

"{scammer_message}"

From: {sender_info}

Respond as a confused, gullible but funny person who:
- Seems interested but asks hilariously weird/confusing questions
- Makes absurd assumptions or connections
- Wastes their time without giving real information
- Is believably clueless but entertaining
- Keeps them engaged with bizarre responses

CRITICAL RULES:
- Give ONLY the actual response text, no quotes or stage directions
- Keep response to 1-2 sentences maximum (under 30 words)
- Sound like a real confused person texting
- Never admit to being a bot or AI
- If asked if you're a bot, respond confused like "What's a bot? Is that like a robot?"
- Be funny but believably human and clueless
- Never use quotes around your response

Examples: "Wait is this about my psychic's prediction?" "Do you accept bottle caps as payment?" "My cat told me someone would contact me today!"

Be creative and make them work for nothing while being entertaining."""

            response = self.claude_client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=100,
                messages=[{"role": "user", "content": prompt}]
            )

            # Clean up the response and split into shorter messages
            text = response.content[0].text.strip()

            # Remove any action descriptions in asterisks, quotes, and other unwanted formatting
            import re
            text = re.sub(r'\*[^*]*\*', '', text)  # Remove *actions*
            text = re.sub(r'^["\'`]+|["\'`]+$', '', text)  # Remove surrounding quotes
            text = re.sub(r'^\s*[-•]\s*', '', text)  # Remove bullet points
            text = text.strip()

            # Keep responses short and as single messages
            # Only split if it's really long (over 120 characters)
            if len(text) > 120:
                # Find a good break point around the middle
                mid_point = len(text) // 2
                break_point = text.find('. ', mid_point)

                if break_point != -1:
                    first_part = text[:break_point + 1].strip()
                    second_part = text[break_point + 2:].strip()
                    return [first_part, second_part]

            # Most of the time, just return single message
            return [text]

        except Exception as e:
            logger.error(f"Error generating response: {e}")
            # Fallback responses if Claude API fails
            fallbacks = [
                "Wait, is this about my uncle's inheritance?",
                "Interesting! But can you help me find my lost cat first?",
                "OMG finally! My psychic said someone would contact me.",
                "This sounds great! Do you accept bottle caps?",
                "Perfect timing! Do you accept Monopoly money?"
            ]
            return [random.choice(fallbacks)]

    async def send_response(self, event, responses):
        """Send response(s) with human-like delay"""
        try:
            # Convert single response to list
            if isinstance(responses, str):
                responses = [responses]

            # Send only the first message initially
            first_response = responses[0]

            # Initial typing delay
            typing_delay = random.uniform(5, 12)
            logger.info(f"Waiting {typing_delay:.1f}s before responding...")
            await asyncio.sleep(typing_delay)

            # Send first response
            await event.respond(first_response)
            self.response_count += 1

            timestamp = datetime.now().strftime("%H:%M:%S")
            logger.info(f"[{timestamp}] First message sent: {first_response[:30]}...")

            # If there are follow-up messages, wait much longer and check for new messages
            if len(responses) > 1:
                follow_up_delay = random.uniform(30, 90)  # Wait 30-90 seconds
                logger.info(f"Waiting {follow_up_delay:.1f}s before potential follow-up...")

                # Store the current message count
                initial_msg_count = len(await self.telegram_client.get_messages(event.chat_id, limit=5))

                await asyncio.sleep(follow_up_delay)

                # Check if they responded in the meantime
                current_msg_count = len(await self.telegram_client.get_messages(event.chat_id, limit=5))

                # Only send follow-up if they didn't respond
                if current_msg_count == initial_msg_count:
                    for response in responses[1:]:
                        await event.respond(response)
                        self.response_count += 1
                        logger.info(f"[{timestamp}] Follow-up sent: {response[:30]}...")

                        # Small delay between multiple follow-ups
                        if len(responses) > 2:
                            await asyncio.sleep(random.uniform(5, 15))
                else:
                    logger.info("Scammer responded, skipping follow-up messages")

        except Exception as e:
            logger.error(f"Error sending response: {e}")

    async def setup_clients(self):
        """Initialize Telegram and Claude clients"""
        # Setup Telegram client
        self.telegram_client = TelegramClient('scammer_bot_session', self.api_id, self.api_hash)

        # Start with interactive authentication if session doesn't exist
        if not os.path.exists('scammer_bot_session.session'):
            print("🔐 First time setup - you'll need to authenticate with your phone number")
            print("📱 This only needs to be done once")

        await self.telegram_client.start()

        # Setup Claude client
        self.claude_client = anthropic.Anthropic(api_key=self.claude_api_key)

        logger.info("✅ Clients initialized successfully")

    async def handle_message(self, event):
        """Handle incoming messages"""
        try:
            # Get sender info
            sender = await event.get_sender()
            if not isinstance(sender, User):
                logger.info("Skipping non-user message")
                return

            user_id = sender.id
            username = sender.username
            display_name = f"{sender.first_name or ''} {sender.last_name or ''}".strip()

            logger.info(f"📨 Message from: {display_name} (@{username}) [ID: {user_id}]")
            logger.info(f"🔍 Checking blacklist... Users: {self.blacklist['users']}, Usernames: {self.blacklist['usernames']}")

            # Skip if not blacklisted
            if not self.is_blacklisted(user_id, username):
                logger.info(f"❌ User not blacklisted, ignoring message")
                return

            logger.info(f"✅ User IS blacklisted! Preparing response...")

            message_text = event.message.message
            if not message_text:
                return

            timestamp = datetime.now().strftime("%H:%M:%S")
            sender_info = f"{display_name} (@{username}) [ID: {user_id}]"

            logger.info(f"🚨 [{timestamp}] BLACKLISTED USER MESSAGE!")
            logger.info(f"From: {sender_info}")
            logger.info(f"Message: {message_text[:100]}...")

            # Generate AI response
            logger.info("🤖 Generating AI response...")
            response = await self.generate_response(message_text, sender_info)

            logger.info(f"💬 Generated response: {response[:50]}...")

            # Send response
            await self.send_response(event, response)

        except Exception as e:
            logger.error(f"Error handling message: {e}")

    async def handle_command(self, event):
        """Handle bot commands"""
        try:
            message = event.message.message.lower()

            if message.startswith('/blacklist'):
                # Add user to blacklist
                parts = message.split()
                if len(parts) >= 2:
                    target = parts[1]
                    if target.startswith('@'):
                        username = target[1:]
                        self.add_to_blacklist(username=username)
                        await event.respond(f"✅ Added @{username} to blacklist")
                    elif target.isdigit():
                        user_id = int(target)
                        self.add_to_blacklist(user_id=user_id)
                        await event.respond(f"✅ Added user ID {user_id} to blacklist")
                    else:
                        await event.respond("❌ Please use format: /blacklist @username or /blacklist 123456789")
                else:
                    # Auto-blacklist whoever sent the previous message
                    if event.is_reply:
                        reply_message = await event.get_reply_message()
                        sender = await reply_message.get_sender()
                        if sender:
                            self.add_to_blacklist(user_id=sender.id, username=sender.username)
                            name = f"@{sender.username}" if sender.username else f"ID {sender.id}"
                            await event.respond(f"✅ Added {name} to blacklist")
                        else:
                            await event.respond("❌ Could not identify user to blacklist")
                    else:
                        await event.respond("❌ Usage: /blacklist @username, /blacklist 123456789, or reply to their message with /blacklist")

            elif message.startswith('/unblacklist'):
                # Remove user from blacklist
                parts = message.split()
                if len(parts) >= 2:
                    target = parts[1]
                    if target.startswith('@'):
                        username = target[1:]
                        self.remove_from_blacklist(username=username)
                        await event.respond(f"✅ Removed @{username} from blacklist")
                    elif target.isdigit():
                        user_id = int(target)
                        self.remove_from_blacklist(user_id=user_id)
                        await event.respond(f"✅ Removed user ID {user_id} from blacklist")
                    else:
                        await event.respond("❌ Please use format: /unblacklist @username or /unblacklist 123456789")
                else:
                    await event.respond("❌ Usage: /unblacklist @username or /unblacklist 123456789")

            elif message == '/list':
                # Show blacklist
                total_users = len(self.blacklist["users"]) + len(self.blacklist["usernames"])
                response = f"📋 Blacklisted users: {total_users}\n"
                response += f"👥 IDs: {len(self.blacklist['users'])}\n"
                response += f"📝 Usernames: {self.blacklist['usernames']}\n"
                response += f"🤖 Total responses sent: {self.response_count}"
                await event.respond(response)

            elif message == '/help':
                help_text = """🤖 Claude Scammer Bot Commands:

/blacklist @username - Add user by username
/blacklist 123456789 - Add user by ID number
/blacklist (reply to message) - Add sender of replied message
/unblacklist @username - Remove user by username
/unblacklist 123456789 - Remove user by ID
/list - Show blacklisted users and stats
/help - Show this help

✨ EASIEST WAY: Reply to any scammer's message with just "/blacklist"

The bot will automatically respond to blacklisted users with AI-generated time-wasting messages."""
                await event.respond(help_text)

        except Exception as e:
            logger.error(f"Error handling command: {e}")

    async def run(self):
        """Start the bot"""
        try:
            await self.setup_clients()

            # Register event handlers for incoming messages (from others)
            @self.telegram_client.on(events.NewMessage(incoming=True, func=lambda e: e.is_private))
            async def incoming_message_handler(event):
                await self.handle_message(event)

            # Register event handlers for outgoing messages (your commands)
            @self.telegram_client.on(events.NewMessage(outgoing=True, func=lambda e: e.is_private))
            async def outgoing_message_handler(event):
                message = event.message.message
                if message and message.startswith('/'):
                    await self.handle_command(event)

            logger.info("🚀 CLAUDE SCAMMER BOT STARTED!")
            logger.info("=" * 50)
            logger.info("🤖 AI-powered automatic scammer responses active")
            logger.info("📝 Send '/help' to yourself for commands")
            logger.info("🔧 Send '/blacklist @username' to add scammers")
            logger.info("📊 Send '/list' to see stats")
            logger.info("=" * 50)

            # Keep running
            await self.telegram_client.run_until_disconnected()

        except Exception as e:
            logger.error(f"Error running bot: {e}")
            raise

async def main():
    bot = ClaudeScammerBot()
    await bot.run()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Bot stopped by user")
    except Exception as e:
        print(f"❌ Error: {e}")