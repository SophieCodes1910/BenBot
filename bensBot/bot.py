import discord
from discord.ext import commands, tasks
import json
import random
import string
from datetime import datetime, timedelta

# -----------------------------
# CONFIGURATION
# -----------------------------
GUILD_ID = 1417132348478197790  # <-- Replace with your server ID
DATA_FILE = "verification.json"
GRACE_PERIOD_DAYS = 14
YEAR_ROLES = {
    "1": "Year 1",
    "2": "Year 2",
    "3": "Year 3",
    "4": "Year 4"
}

# -----------------------------
# SETUP BOT
# -----------------------------
intents = discord.Intents.default()
intents.members = True
bot = commands.Bot(command_prefix="!", intents=intents)

# -----------------------------
# LOAD VERIFICATION DATA
# -----------------------------
try:
    with open(DATA_FILE, "r") as f:
        verification_data = json.load(f)
except FileNotFoundError:
    verification_data = {}

def save_data():
    with open(DATA_FILE, "w") as f:
        json.dump(verification_data, f, indent=4)

def generate_code(length=8):
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=length))

async def send_verification_dm(member, code):
    try:
        await member.send(
            f"Hello {member.name}! Your verification code is: **{code}**\n"
            "Please reply with this code to start your verification."
        )
    except:
        print(f"Could not DM {member.name}")

# -----------------------------
# BOT EVENTS
# -----------------------------
@bot.event
async def on_ready():
    print(f"Logged in as {bot.user.name}")
    if not remove_unverified.is_running():
        remove_unverified.start()

    # Send codes to members who joined mid-year
    guild = bot.get_guild(GUILD_ID)
    for member in guild.members:
        if member.bot:
            continue
        if str(member.id) not in verification_data:
            code = generate_code()
            verification_data[str(member.id)] = {
                "code": code,
                "verified": False,
                "join_date": datetime.now().isoformat()
            }
            await send_verification_dm(member, code)
    save_data()

@bot.event
async def on_member_join(member):
    if member.bot or member.guild.id != GUILD_ID:
        return
    code = generate_code()
    verification_data[str(member.id)] = {
        "code": code,
        "verified": False,
        "join_date": datetime.now().isoformat()
    }
    await send_verification_dm(member, code)
    save_data()

@bot.event
async def on_message(message):
    if message.author.bot:
        return

    user_id = str(message.author.id)
    if user_id not in verification_data:
        await bot.process_commands(message)
        return

    user_data = verification_data[user_id]

    # Get member object in the guild
    guild = bot.get_guild(GUILD_ID)
    member = guild.get_member(message.author.id)

    if not user_data.get("verified"):
        # Step 1: Check code
        if "awaiting_year" not in user_data:
            if message.content.strip() == user_data["code"]:
                await message.channel.send("Code verified! Please reply with your **year of study (1-4)**.")
                user_data["awaiting_year"] = True
                save_data()
            else:
                await message.channel.send("Invalid code. Please try again.")

        # Step 2: Get year
        elif user_data.get("awaiting_year"):
            year = message.content.strip()
            if year not in YEAR_ROLES:
                await message.channel.send("Invalid year. Please enter 1, 2, 3, or 4.")
            else:
                user_data["year"] = year
                user_data["awaiting_year"] = False
                user_data["awaiting_student_number"] = True
                save_data()
                await message.channel.send("Great! Now please enter your **student number**.")

        # Step 3: Get student number
        elif user_data.get("awaiting_student_number"):
            student_number = message.content.strip()
            user_data["student_number"] = student_number
            user_data["verified"] = True
            user_data["verification_date"] = datetime.now().isoformat()
            user_data.pop("awaiting_student_number", None)

            # Assign year role
            role_name = YEAR_ROLES[user_data["year"]]
            role = discord.utils.get(guild.roles, name=role_name)
            if role and member:
                await member.add_roles(role)
            await message.channel.send(f"Verification complete! You have been given the role: {role_name}.")
            save_data()
    else:
        await bot.process_commands(message)

# -----------------------------
# TASK: Remove unverified members
# -----------------------------
@tasks.loop(hours=24)
async def remove_unverified():
    guild = bot.get_guild(GUILD_ID)
    for member in guild.members:
        if member.bot:
            continue
        user_id = str(member.id)
        if user_id in verification_data:
            data = verification_data[user_id]
            if not data.get("verified"):
                join_date = datetime.fromisoformat(data["join_date"])
                if datetime.now() - join_date > timedelta(days=GRACE_PERIOD_DAYS):
                    try:
                        await member.kick(reason="Failed verification")
                        print(f"Kicked {member.name} for not verifying")
                    except:
                        print(f"Could not kick {member.name}")

# -----------------------------
# ADMIN COMMAND
# -----------------------------
@bot.command()
@commands.has_permissions(administrator=True)
async def start_verification(ctx):
    guild = ctx.guild
    for member in guild.members:
        if member.bot:
            continue
        code = generate_code()
        verification_data[str(member.id)] = {
            "code": code,
            "verified": False,
            "join_date": datetime.now().isoformat()
        }
        await send_verification_dm(member, code)
    save_data()
    await ctx.send("Verification codes generated and DMed to all members.")

# -----------------------------
# RUN BOT
# -----------------------------
bot.run("MTQxNzEzNDA3MDM1NzI5OTIxMA.G3a78R.-hMpRVkgMliose6OMbuMCW2TVIzuv2b-NH0Y_M")
