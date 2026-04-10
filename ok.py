import discord
from discord.ext import commands, tasks
from PIL import Image, ImageDraw, ImageFont, ImageOps
import io
import requests
import sqlite3
import random
import asyncio
import os
from dotenv import load_dotenv

# ==========================================
# ⚙️ تحميل متغيرات البيئة
# ==========================================
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")

# ==========================================
# ⚙️ إعدادات البوت والبيانات
# ==========================================
ALLOWED_CHANNEL_ID = 1490843925630419035

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True
intents.members = True
intents.presences = True

bot = commands.Bot(command_prefix="#", intents=intents, help_command=None)

# ==========================================
# 📦 قاعدة البيانات
# ==========================================
conn = sqlite3.connect('rank_system.sqlite')
cursor = conn.cursor()

cursor.execute('''
CREATE TABLE IF NOT EXISTS users 
(user_id INTEGER PRIMARY KEY, 
chat_xp INTEGER DEFAULT 0, 
voice_xp INTEGER DEFAULT 0)
''')

conn.commit()

# ==========================================
# 📊 معادلات اللفل
# ==========================================
def get_lvl(xp):
    return int((xp / 100) ** 0.5)

def get_next_xp(lvl):
    return int(((lvl + 1) ** 2) * 100)

# ==========================================
# 🎨 أدوات الرسم
# ==========================================
def draw_chat_icon(draw, x, y, size, color):
    draw.rounded_rectangle([x, y, x + size, y + size*0.7], radius=7, fill=color)
    draw.polygon([(x+10, y+size*0.7), (x+25, y+size*0.7), (x+5, y+size)], fill=color)
    for i in range(3):
        draw.ellipse([x+10+(i*12), y+15, x+16+(i*12), y+21], fill=(40,40,40))

def draw_voice_icon(draw, x, y, size, color):
    draw.rounded_rectangle([x+size*0.3, y, x+size*0.7, y+size*0.6], radius=10, fill=color)
    draw.arc([x+size*0.1, y+size*0.2, x+size*0.9, y+size*0.8], start=0, end=180, fill=color, width=4)
    draw.line([(x+size*0.5, y+size*0.8), (x+size*0.5, y+size)], fill=color, width=4)

def draw_bar(draw, x, y, w, h, progress, bg, fg):
    draw.rounded_rectangle([x, y, x + w, y + h], radius=h/2, fill=bg)
    if progress > 0:
        draw.rounded_rectangle([x, y, x + (w * min(progress, 1)), y + h], radius=h/2, fill=fg)

# ==========================================
# 🚀 XP System
# ==========================================
@bot.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return

    cursor.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (message.author.id,))
    cursor.execute(
        "UPDATE users SET chat_xp = chat_xp + ? WHERE user_id = ?",
        (random.randint(5, 15), message.author.id)
    )
    conn.commit()

    await bot.process_commands(message)

@tasks.loop(minutes=1)
async def voice_counter():
    for guild in bot.guilds:
        for channel in guild.voice_channels:
            if len(channel.members) >= 1:
                for member in channel.members:
                    if not member.bot and not member.voice.self_deaf:
                        cursor.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (member.id,))
                        cursor.execute(
                            "UPDATE users SET voice_xp = voice_xp + 20 WHERE user_id = ?",
                            (member.id,)
                        )
    conn.commit()

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user}")
    voice_counter.start()

# ==========================================
# 📊 أوامر ID
# ==========================================
@bot.command()
async def id(ctx, member: discord.Member = None):

    if ctx.channel.id != ALLOWED_CHANNEL_ID:
        return await ctx.send(f"❌ هذا الأمر مسموح فقط في <#{ALLOWED_CHANNEL_ID}>", delete_after=5)

    member = member or ctx.author
    await ctx.typing()

    cursor.execute("SELECT chat_xp, voice_xp FROM users WHERE user_id = ?", (member.id,))
    res = cursor.fetchone()

    if not res:
        return await ctx.send("❌ لا يوجد بيانات لهذا المستخدم", delete_after=10)

    c_xp, v_xp = res

    cursor.execute("SELECT user_id FROM users ORDER BY chat_xp DESC")
    c_rank = [r[0] for r in cursor.fetchall()].index(member.id) + 1

    cursor.execute("SELECT user_id FROM users ORDER BY voice_xp DESC")
    v_rank = [r[0] for r in cursor.fetchall()].index(member.id) + 1

    c_lvl, v_lvl = get_lvl(c_xp), get_lvl(v_xp)
    c_next, v_next = get_next_xp(c_lvl), get_next_xp(v_lvl)

    W, H = 934, 382
    img = Image.new('RGB', (W, H), color=(15, 15, 17))
    draw = ImageDraw.Draw(img)

    draw.polygon([(350, 0), (W, 0), (W, H), (550, H)], fill=(55, 15, 100))
    draw.polygon([(420, 0), (W, 0), (W, 260), (650, 260)], fill=(85, 35, 150))

    try:
        f_name = ImageFont.truetype("arial.ttf", 48)
        f_info = ImageFont.truetype("arial.ttf", 22)
        f_lvl = ImageFont.truetype("arial.ttf", 60)
    except:
        f_name = f_info = f_lvl = ImageFont.load_default()

    draw.text((440, 65), f"{member.display_name}", fill=(255, 255, 255), font=f_name)
    draw.text((345, 140), f"{c_lvl}", fill=(255, 255, 255), font=f_lvl)

    draw_chat_icon(draw, 420, 145, 50, (220, 220, 220))
    draw.text((500, 142), f"Rank: #{c_rank} | Total: {c_xp}", fill=(190, 190, 190), font=f_info)

    draw_bar(draw, 500, 175, 370, 30, (c_xp / c_next if c_next > 0 else 0), (40, 40, 40), (140, 80, 250))
    draw.text((620, 178), f"{c_xp} / {c_next}", fill=(255, 255, 255), font=f_info)

    draw.text((345, 260), f"{v_lvl}", fill=(255, 255, 255), font=f_lvl)
    draw_voice_icon(draw, 420, 265, 50, (220, 220, 220))
    draw.text((500, 262), f"Rank: #{v_rank} | Total: {v_xp}", fill=(190, 190, 190), font=f_info)

    draw_bar(draw, 500, 295, 370, 30, (v_xp / v_next if v_next > 0 else 0), (40, 40, 40), (0, 180, 220))
    draw.text((620, 298), f"{v_xp} / {v_next}", fill=(255, 255, 255), font=f_info)

    pfp_res = requests.get(member.display_avatar.url)
    pfp = Image.open(io.BytesIO(pfp_res.content)).convert("RGBA").resize((235, 235))

    mask = Image.new("L", (235, 235), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 235, 235), fill=255)
    img.paste(pfp, (75, 75), mask)

    with io.BytesIO() as out:
        img.save(out, format="PNG")
        out.seek(0)
        await ctx.send(file=discord.File(out, "rank.png"), delete_after=10)

# ==========================================
# 🏆 TOP
# ==========================================
@bot.command()
async def top(ctx):
    if ctx.channel.id != ALLOWED_CHANNEL_ID:
        return await ctx.send("❌ غير مسموح هنا", delete_after=5)

    cursor.execute("SELECT user_id, chat_xp + voice_xp as total FROM users ORDER BY total DESC LIMIT 10")
    data = cursor.fetchall()

    embed = discord.Embed(title="🏆 Top Players", color=discord.Color.gold())

    desc = ""
    for i, (user_id, xp) in enumerate(data, 1):
        user = bot.get_user(user_id) or await bot.fetch_user(user_id)
        name = user.name if user else "Unknown"
        desc += f"**#{i}** {name} - `{xp} XP`\n"

    embed.description = desc
    await ctx.send(embed=embed, delete_after=10)

# ==========================================
# ▶️ تشغيل البوت
# ==========================================
bot.run(TOKEN)