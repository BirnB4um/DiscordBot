import os
from pathlib import Path
import re
import time
from datetime import datetime
import random
import asyncio
# from bs4 import BeautifulSoup
import requests
import json
import psutil
import speedtest
import discord
from discord.ext import commands, tasks
# from discord import FFmpegPCMAudio
import traceback

import random_screenshot as rand_screenshot
import youtube_downloader as yt_dl
import GIF_search as GIF_search
from archive import get_archived_data
from Logger import get_logger
from osumulti_reader import OsuMultiReader


##### SETUP #####

TOKEN = os.getenv('DISCORD_TOKEN')
yt_dl.load_youtube_api()
intents = discord.Intents.all()
intents.members = True
bot = commands.Bot(command_prefix='.', intents=intents)
restart_delay = 0
link_pattern = re.compile(r'https?://\S+', re.IGNORECASE)
yt_vid_url = re.compile(r'(https?://)?(www\.)?(youtube|youtu|youtube-nocookie)\.(com|be)/(watch\?v=)?([a-zA-Z0-9_-]{11})', re.IGNORECASE)
standby_mode = False

data_folder = Path("/opt/discord-bot/data/")
temp_folder = data_folder / "temp"

osumulti = OsuMultiReader()

logger = get_logger("bot")
chat_logger = get_logger("chat")

def log(text):
    logger.info(text)

def log_error(text, exc_info=True):
    logger.error(text, exc_info=exc_info)

def constrain(x, minX, maxX):
    return max(minX, min(maxX, x))


#=======================

# id lists
user_id = {"josef":762641864335556608,
        "thimo":618140491879546881,
        "philipp":335489399968104450,
        "tim":791411006513217536,
        "birnbot":955887644578046032,
        "maups": 234467158510403585}
                    
# florida man stories
florida_man_data = []
with open(data_folder / "florida_man.json", "r") as file:
    florida_man_data = json.load(file)

#4chan links
with open(data_folder / "4chan_link.json", "r") as file:
    fourchan_links = json.load(file)


# osu multiplayer data
osu_multi_players_file = data_folder / "osu_multi_players.json"
if osu_multi_players_file.is_file():
    with open(osu_multi_players_file, "r") as file:
        osu_multi_players = json.load(file)
else:
    osu_multi_players = {}
    
osu_latest_player_data = {}

def save_osu_multi_players():
    with open(osu_multi_players_file, "w") as file:
        json.dump(osu_multi_players, file)



def get_cpu_temp():
    with open("/sys/class/thermal/thermal_zone0/temp", "r") as f:
        temp_milli = f.read()
    return int(temp_milli) / 1000.0








# @bot.command()
# async def pretty_post(ctx):
#     # 1. Create the embed and set its side-border color using a Hex code
#     # 0x3498db is a nice vibrant blue
#     embed = discord.Embed(
#         title="🚀 Project Status Update",
#         description="Here is the latest breakdown of our development cycle.",
#         color=0x3498db 
#     )
    
#     # 2. Add structured fields (inline=True puts them side-by-side)
#     embed.add_field(name="Version", value="v2.4.1", inline=True)
#     embed.add_field(name="Status", value="🟢 Online", inline=True)
    
#     # 3. Add a large main image at the bottom of the embed
#     embed.set_image(url="https://i.imgur.com/wSTF2v8.png")
    
#     # 4. Add a smaller thumbnail image in the top-right corner
#     embed.set_thumbnail(url="https://i.imgur.com/Mz6N6Zf.png")
    
#     # 5. Add a footer
#     embed.set_footer(text="Updates every minute • Powered by Python")

#     # Send the message with the embed
#     await ctx.send(embed=embed)





# class RowView(discord.ui.View):
#     def __init__(self):
#         super().__init__(timeout=None)

#     # row=0 places this button on the first component row
#     @discord.ui.button(label="Option A", style=discord.ButtonStyle.blurple, row=0)
#     async def button_a(self, interaction: discord.Interaction, button: discord.ui.Button):
#         await interaction.response.send_message("You chose Line 1 (Option A)", ephemeral=True)

#     # row=1 forces this button onto a brand new line underneath the first one
#     @discord.ui.button(label="Option B", style=discord.ButtonStyle.green, row=1)
#     async def button_b(self, interaction: discord.Interaction, button: discord.ui.Button):
#         await interaction.response.send_message("You chose Line 2 (Option B)", ephemeral=True)

#     # row=2 forces this onto a third line
#     @discord.ui.button(label="Option C", style=discord.ButtonStyle.red, row=2)
#     async def button_c(self, interaction: discord.Interaction, button: discord.ui.Button):
#         await interaction.response.send_message("You chose Line 3 (Option C)", ephemeral=True)


# @bot.command()
# async def stacked_post(ctx):
#     # Create an embed where each "line" or item is distinct
#     embed = discord.Embed(
#         title="📋 Multi-Line Menu", 
#         description="Each option below corresponds to the stacked buttons below!",
#         color=0x34495e
#     )
    
#     # Using markdown or fields to create visual separation that matches the button rows
#     embed.add_field(name="🔹 Line 1: Setup Profile", value="Click the primary blue button below.", inline=False)
#     embed.add_field(name="🔹 Line 2: View Status", value="Click the green success button below.", inline=False)
#     embed.add_field(name="🔹 Line 3: Reset Settings", value="Click the red danger button below.", inline=False)

#     view = RowView()
#     await ctx.send(embed=embed, view=view)



##### EVENTS ######

@bot.event
async def on_ready():
    bot.add_view(OsuMultiView())
    bot.add_view(OsuPlayersView())
    
    log("Bot is ready!")
    user = await bot.fetch_user(user_id["thimo"])
    await user.send("Bot Ready!")

    # clear temp folder
    for file in temp_folder.iterdir():
        file.unlink()
    
    # start osu player refresh loop
    if not refresh_osu_players.is_running():
        refresh_osu_players.start()
    
    # start osu health check loop
    if not check_osu_tracker_health.is_running():
        check_osu_tracker_health.start()


@bot.event
async def on_voice_state_update(member, before, after):
    pass


@bot.event
async def on_message(message):
    global standby_mode
    
    if (message.author.id == bot.user.id):
        return
    
    if message.author.bot:
        return
        
    # ignore messages with no content
    if len(message.content) == 0:
        return
    
    is_command = message.content[0] == "."

    if standby_mode:
        if message.content.startswith(".standby"):
            standby_mode = False
            await message.channel.send(f"standby mode: {standby_mode}")
        return

    # crazy? I was crazy once.
    if not is_command and "crazy" in message.content.lower():
        await message.channel.send("Crazy?")
        await asyncio.sleep(1)
        await message.channel.send("I was crazy once.")
        await asyncio.sleep(1)
        await message.channel.send("They locked me in a room.")
        await asyncio.sleep(1)
        await message.channel.send("A rubber room.")
        await asyncio.sleep(1)
        await message.channel.send("A rubber room with rats.")
        await asyncio.sleep(1)
        await message.channel.send("And rats make me crazy.")
        return


    #if someone sends dm
    if (message.channel.type == discord.ChannelType.private): 
        user_is_thimo = message.author.id == user_id["thimo"]
        log_message = f"{message.author}: {message.content}"

        #send to thimo
        if not user_is_thimo:
            user = await bot.fetch_user(user_id["thimo"])
            await user.send(f"```{log_message}```")
            chat_logger.info(log_message)


    #execute command
    if is_command:
        await bot.process_commands(message)


@bot.event
async def on_presence_update(before, after):

    if before.id == bot.user.id:
        return



@bot.event
async def on_user_update(before, after):
    pass

@bot.event
async def on_member_update(before, after):
    pass

@bot.event
async def on_member_ban(guild, user):
    pass

@bot.event
async def on_message_edit(before, after):
    # log(f" >> edit '{before.author.name}' message:{before.content} zu {after.content}")
    # await after.reply("edited")
    pass

@bot.event
async def on_message_delete(message):
    # log(f" >> deleted message:{message.content}")
    pass

@bot.event
async def on_reaction_add(reaction, user):
    # log(f" >> {user.name} added reaction:{reaction.message.content},{reaction.count},{reaction.emoji}")

    if reaction.message.author.id != bot.user.id:
        return
    
    if isinstance(reaction.emoji, discord.Emoji):
        emoji_name = reaction.emoji.name
        log(f"custom emoji added: {emoji_name} {emoji_name.lower()} {type(emoji_name)}")
        if "trash" in emoji_name.lower():
            await reaction.message.delete()
            return
        
    if reaction.emoji == "🗑️":
        log("deleting message")
        await reaction.message.delete()

@bot.event
async def on_reaction_remove(reaction, user):
    # log(f" >> reaction removed:{user.name},{reaction.message.content},{reaction.count},{reaction.emoji}")
    pass


@bot.event
async def on_error(event, *args, **kwargs):
    if event == 'on_message':
        log_error(f'error occured in on_message(): {args[0]}\n')
    else:
        log_error(f"other error occured! {args} {kwargs}")

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        await ctx.send("That command doesn't exist. Try .help")
        return

    tb_lines = traceback.format_exception(type(error), error, error.__traceback__)
    full_traceback_str = "".join(tb_lines)
    log_error(full_traceback_str, exc_info=False)


##### COMMANDS ######
    
    
@bot.command(name='download_audio', help=' - download audio of a YT video (.download_audio [URL] [mp3/wav])')
async def download_audio(ctx, url="", extension="mp3"):
    if url == "":
        await ctx.send("please provide a link (.download_audio <https://www.youtube.com/watch?v=dQw4w9WgXcQ>)")
        return
    
    extension = extension.replace(".", "")
    if extension not in ["mp3", "wav"]:
        await ctx.send("extension has to be either 'mp3' or 'wav'.\nTry webm extension with .download_audio [URL] mp3")
        return
    
    start_time = time.time()
    file_path, error_msg = await bot.loop.run_in_executor(None, yt_dl.download_yt_audio, url, temp_folder, extension)
    duration = int(time.time() - start_time)
    file_name = file_path.split("/")[-1]
    if file_path == "error":
        await ctx.send("error occured: " + error_msg)
        return
    else:
        if os.path.isfile(file_path):
            try:
                await ctx.send(file_name + f"\nTime taken: {duration} sec", file=discord.File(file_path))
            except:
                await ctx.send("file too big :(")
            os.remove(file_path)
        else:
            await ctx.send("file not found :(")

        

@bot.command(name='download_video', help=' - download YT video (.download_video [URL])')
async def download_video(ctx, url="", extension="mp4"):
    if url == "":
        await ctx.send("please provide a link (.download_video <https://www.youtube.com/watch?v=dQw4w9WgXcQ>)")
        return
    
    extension = extension.replace(".", "")
    if extension not in ["mp4"]:
        await ctx.send("extension can only be 'mp4'. \nTry webm extension with .download_video [URL] mp4")
        return
    
    start_time = time.time()
    file_path, error_msg = await bot.loop.run_in_executor(None, yt_dl.download_yt_video, url, temp_folder, extension)
    duration = int(time.time() - start_time)
    file_name = file_path.split("/")[-1]
    if file_path == "error":
        await ctx.send("error occured: " + error_msg)
        return
    else:
        if os.path.isfile(file_path):
            try:
                await ctx.send(file_name + f"\nTime taken: {duration} sec", file=discord.File(file_path))
            except:
                await ctx.send("file too big :(")
            os.remove(file_path)
        else:
            await ctx.send("file not found :(")


@bot.command(name='4chan_link', help=' - get a random link from 4chan (.4chan_link amount:1 category:image)')
async def fourchan_link(ctx, *message):
    amount = 1
    category = None
    for msg in message:
        if msg.split(":")[0].lower() == "amount":
            try:
                amount = int(":".join(msg.split(":")[1:]))
            except:
                await ctx.send("amount has to be an integer")
                return
        
        elif msg.split(":")[0].lower() == "category":
            cat = ":".join(msg.split(":")[1:]).lower()
            if not (cat in fourchan_links):
                await ctx.send(f"category '{cat}' not found. try one of these:\n" + ",\n".join(fourchan_links))
                return
            else:
                category = cat
                
    amount = constrain(amount, 1, 20)
    if category == None:
        await ctx.send("\n".join([random.choice(fourchan_links[random.choice(list(fourchan_links))]) for x in range(amount)]))
    else:
        await ctx.send("\n".join(random.sample(fourchan_links[category], amount)))


# @bot.command(name='pull_update', help=' - pulls the latest update from github (.pull_update [yes/no])')
# async def pull_update(ctx, restart_after="no"):
#     if ctx.author.id == user_id["thimo"]:
#         await ctx.send("pulling update...")
#         log("pulling update...")
#         code = os.system("git pull")
#         #TODO: maybe run "git reset --hard" if pull fails
#         await ctx.send(f"update completed! exitcode: {code}")
#         if restart_after.lower() == "yes":
#             await restart(ctx)


# @bot.command(name='shutdown', help=' - shuts down server (.shutdown yes)')
# async def shutdown(ctx, confirmation=""):
#     if ctx.author.id == user_id["thimo"]:
#         if confirmation.lower() == "yes":
#             await ctx.send("shutting down...")
#             log("shutting down server...")
#             os.system("sudo shutdown -h 0")
#             return
#         await ctx.send("confirm with '.shutdown yes'")


# @bot.command(name='reboot', help=' - reboot server (.reboot yes)')
# async def reboot(ctx, confirmation=""):
#     if ctx.author.id == user_id["thimo"]:
#         if confirmation.lower() == "yes":
#             await ctx.send("rebooting...")
#             log("rebooting server...")
#             os.system("sudo reboot")
#             return
#         await ctx.send("confirm with '.reboot yes'")




@bot.command(name='thumbnail', help=' - get thumbnail of a YouTube video (.thumbnail [link])')
async def thumbnail(ctx, link=""):
    if link == "":
        await ctx.send("please provide a link (Bsp: .thumbnail <https://www.youtube.com/watch?v=dQw4w9WgXcQ>)")
        return

    url, error_msg = yt_dl.get_yt_thumbnail(link)
    if url == "error":
        await ctx.send("error occured: " + error_msg)
        return
    else:
        await ctx.send(url)



@bot.command(name='screenshot', help=' - get random screenshot (.screenshot [amount])')
async def screenshot(ctx, amount="1"):
    try:
        amount = int(amount)
    except:
        await ctx.send("amount should be an integer.")
        return
    amount = constrain(amount, 1, 30)

    sleep_between_images = 1

    for number in range(amount):
        url, data, tries = await bot.loop.run_in_executor(None, rand_screenshot.get_random_screenshot)

        if url == None:
            await ctx.send(f"exceeded number of tries ({tries})! skipping this image...")
            await asyncio.sleep(sleep_between_images)
            continue
        
        msg = f"image nr.: {number+1}/{amount}, tries: {tries}, URL: {url}"
        await ctx.send(msg)

        # if "imgur" in url:
        #     await ctx.send(msg)
        # else:
        #     with open(temp_folder / "screenshot.png", 'wb') as file:
        #         file.write(data)
        #     await ctx.send(msg, file=discord.File(temp_folder / "screenshot.png"))

        await asyncio.sleep(sleep_between_images)



@bot.command(name='server_status', help=' - show server status (.server_status [do_network_speed(y/n)])')
async def server_status(ctx, do_network_speed="n"):

    if do_network_speed.lower()[0] == "y":
        try:
            st = speedtest.Speedtest()
            st.get_best_server()

            DL_SPEED = round(st.download() / 1_000_000, 3)
            UP_SPEED = round(st.upload() / 1_000_000, 3)
        except:
            DL_SPEED = -1
            UP_SPEED = -1
    else:
            DL_SPEED = -1
            UP_SPEED = -1

    try:
        CPU_TEMP = get_cpu_temp()
    except:
        CPU_TEMP = -1
    CPU = psutil.cpu_percent(interval=0.5)
    RAM = psutil.virtual_memory().percent
    await ctx.send(f"**CPU**: {CPU}%\n**CPU TEMP**: {CPU_TEMP}\n**RAM**: {RAM}%\n**Download speed**: {DL_SPEED} Mbps\n**Upload speed**: {UP_SPEED} Mbps")



@bot.command(name='delete', help=' - delete message by id (.delete [id])')
async def delete(ctx, id=0):
    if id == 0:
        return
    
    try:   
        message = await ctx.fetch_message(id)
    except:
        await ctx.send("not a valid id.")
        return

    try:
        await message.delete()
    except:
        await ctx.send("cannot delete message")




@bot.command(name='to', help=' - send a message to ... (.to [name] [message])')
async def to(ctx, name="", *message):

    if ctx.author.id != user_id["thimo"]:
        return

    if name.lower() not in user_id:
        await ctx.send(f"name '{name}' not found. try one of these: " + ", ".join(user_id.keys()))
        return
    
    message = " ".join(message)
    if message == "":
        await ctx.send("cannot send empty message")
        return

    name = name.lower()
    log(f"send message to {name}: {message}")
    user = await bot.fetch_user(user_id[name])
    await user.send(message)


@bot.command(name='gif', help=' - get random GIF of top 50 GIFs (.gif [search term])')
async def gif(ctx, *message):
    search = " ".join(message)

    if search == "":
        await ctx.send("please provide a search-term (eg. .gif uwu)")
        return
    
    gif = random.choice(GIF_search.get_list_of_gifs(search))
    log(f"sending GIF: {gif}")
    await ctx.send(gif)


@bot.command(name='set_status', help=' - change status of the bot (.status off/on)')
async def set_status(ctx, status=""):

    if ctx.author.id != user_id["thimo"]:
        return

    if status == "":
        return
    elif status.lower() == "off":
        await bot.change_presence(status=discord.Status.invisible)
        log(f"{ctx.author.name} set status to OFF")
    elif status.lower() == "on":
        await bot.change_presence(status=discord.Status.online)
        log(f"{ctx.author.name} set status to ON")



@bot.command(name='restart', help=' - restart the bot')
async def restart(ctx, delay="0"):
    global restart_delay
    
    if ctx.author.id != user_id["thimo"]:
        return
    
    try:
        restart_delay = int(delay)
        restart_delay = constrain(restart_delay, 0, 3600) # max 1 hour delay
        await ctx.send(f"restarting in {restart_delay} seconds...")
    except:
        restart_delay = 0
        await ctx.send("restarting...")
    await bot.close()


@bot.command(name='ip', help=' - get ip info')
async def ip(ctx):
    if ctx.author.id != user_id["thimo"]:
        return
    
    r = requests.get('https://ipinfo.io/json')
    if r.status_code == 200:
        data = r.json()
        try:
            msg = f"**IP**: {data['ip']}\n"
            msg += f"**City**: {data['city']}\n"
            msg += f"**Region**: {data['region']}\n"
            msg += f"**Country**: {data['country']}\n"
            msg += f"**Location**: {data['loc']}\n"
            msg += f"**Postal**: {data['postal']}\n"
            msg += f"**Timezone**: {data['timezone']}"
            await ctx.send(msg)
        except Exception as e:
            log_error(f"error when getting ip info. {e}")
            await ctx.send(f"error occured. Error: {e}")
    else:
        await ctx.send(f"error occured. status code: {r.status_code}")



@bot.command(name='standby', help=' - toggle standby mode')
async def standby(ctx):
    global standby_mode
    
    if ctx.author.id != user_id["thimo"]:
        return
    
    standby_mode = not standby_mode
    await ctx.send(f"standby mode set to {standby_mode}")






@bot.command(name='wayback', help=' - get data from the wayback machine (.wayback [URL] [oldest/newest])')
async def wayback(ctx, url="", order="oldest"):

    if url == "":
        await ctx.send("please provide a link (.wayback https://www.google.com)")
        return
    
    if order.lower() not in ["oldest", "newest"]:
        await ctx.send("order has to be either 'oldest' or 'newest'")
        return

    result = await bot.loop.run_in_executor(None, get_archived_data, url, order)
    if not result["success"]:
        await ctx.send("Error: " + result["error"])
        return

    msg = f"Date: {result['date']}, URL: {result['url']}"
    await ctx.send(msg)


@bot.command(name='imgFromURL', help=' - get image from url (.imgFromURL [URL])')
async def imgFromURL(ctx, url=""):
    
    try:
        response = requests.get(url, headers=rand_screenshot.headers)
        if response.status_code != 200:
            await ctx.send(f"error: {response.status_code}")
            return
        if "image" not in response.headers["Content-Type"]:
            await ctx.send("not an image")
            return
        
        with open(temp_folder / "image.png", 'wb') as file:
            file.write(response.content)

        await ctx.send(file=discord.File(temp_folder / "image.png"))
        
    except Exception as e:
        await ctx.send("error occured " + str(e))
        return






class OsuMultiView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None) # timeout=None means the buttons won't expire

    @discord.ui.button(label="Refresh", style=discord.ButtonStyle.blurple, custom_id="refresh_lobbies_btn")
    async def click_me(self, interaction: discord.Interaction, button: discord.ui.Button):
        # await interaction.response.send_message(f"You clicked the button, {interaction.user.mention}!", ephemeral=True)
        # flags = flags=discord.MessageFlags(suppress_embeds=True)
        
        # edit the message to show the updated lobby list
        await interaction.response.defer(ephemeral=True)
        
        search_filters_str = interaction.message.embeds[0].title if interaction.message.embeds else ""
        search_filters_str = search_filters_str.strip()
        log(f"refreshing lobby data with filters: {search_filters_str}")
        valid, response = osumulti.parse_filters(search_filters_str)
        if not valid:
            await interaction.followup.send("Error parsing filters: " + response + "\nTry `.osu_lobbies help` for more info on filter format and available keys.", 
                                            ephemeral=True)
            return
        search_filters = response
        
        await interaction.message.edit(content="refreshing data...", embed=None)
        final_text_post = osumulti.get_lobbies_as_text(search_filter=search_filters, char_limit=4096)
        emb = discord.Embed(title=search_filters_str, description=final_text_post, color=0xf668a7)
        # await interaction.message.edit(content=final_text_post)
        await interaction.message.edit(content=None, embed=emb)


class OsuPlayersView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None) # timeout=None means the buttons won't expire

    @discord.ui.button(label="Refresh", style=discord.ButtonStyle.blurple, custom_id="refresh_players_btn")
    async def click_me(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        # author_id = interaction.message.embeds[0].title if interaction.message.embeds else "<BAD_ID>"
        author_id = interaction.message.content
        
        title, msg = OsuPlayersView.create_status_message(author_id)
        
        emb = discord.Embed(title=title, description=msg, color=0xf668a7)
        await interaction.message.edit(content=author_id, embed=emb)
        
        
    @staticmethod
    def create_status_message(user_id):
        player_ids = osu_multi_players.get(user_id, [])
        
        timestamp = datetime.now().strftime("%d.%m %H:%M")
        title = f"Osu Player Tracking ({timestamp})"
        msg = ""
        if not player_ids:
            msg += "You are currently not tracking any players. Use `.osu_players add 12345678` to add players to your tracking list.\n"
            return title, msg
        
        for player_id in player_ids:
            player_data = osu_latest_player_data.get(player_id, {})
            if not player_data:
                msg += f"⬛ <NO_NAME> [{player_id}]\n"
            else:
                username = player_data.get("username", "unknown")
                is_online = player_data.get("is_online", False)
                msg += f"{'🟩' if is_online else '🟥'} {username} [{player_id}]\n"
        
        return title, msg
        


# Test Payload Command
@bot.command(name='osu_lobbies', help=' - lists all public osu multiplayer lobbies (.osu_lobbies help)')
async def osu_lobbies(ctx, *filters):
    
    async def send_help():
        msg = (
               "Use this command to get a list of all osu multiplayer lobbies with optional filters.\n\n"
               "**Filter format**: key:value; key:value; ...\n"
               "**Available keys**:\n"
               "- country (comma-separated values, e.g. `country:de,us,fr`) -> sort and filter by how many players belong to list of countries\n"
               "- public (true/false/all, e.g., `public:true`) -> filter public/private/all lobbies. Defaults to true\n"
               "- full (true/false/all, e.g., `full:all`) -> filter full lobbies. Defaults to false\n"
               "- diff (min-max star range, e.g., `diff:2.1-4.5` OR `diff:3.5`) -> filter if ranges overlap\n"
               "- playercount (min-max player count, e.g., `playercount:1-5` OR `playercount:3`) -> filter lobbies by player count\n"
               "- user (only return lobbies containing at least one of given users, e.g., `user:peppy` OR `user:peppy,BTMC`) -> filter lobbies by users\n"
               "- limit (integer, e.g., `limit:10`) -> limit the number of lobbies displayed\n"
               "Example: `.osu_lobbies country:de,us,fr; public:true; diff:2.1-4.5; playercount:1-5; limit:10`\n"
               "This example would show up to 10 public lobbies that have between 1 and 5 players, a difficulty range that overlaps with 2.1-4.5 stars, and sorts them by how many players belong to the countries Germany, USA, or France.")
        await ctx.send(msg)


    filters = " ".join(filters).strip()
    
    log(f"called osu lobbies with filters: {filters}")
    
    if "help" == filters.lower():
        await send_help()
        return
    
    # parse filters
    x = osumulti.parse_filters(filters)
    valid, response = x
    if not valid:
        await ctx.send("Error parsing filters: " + response + "\nTry `.osu_lobbies help` for more info on filter format and available keys.")
        return

    search_filter = response


    refresh_view = OsuMultiView()
    # await ctx.send("collecting data...")
    final_text_post = osumulti.get_lobbies_as_text(search_filter=search_filter, char_limit=4096)
    # await ctx.send(final_text_post, view=refresh_view)
    emb = discord.Embed(title=filters, description=final_text_post, color=0xf668a7)
    await ctx.send(embed=emb, view=refresh_view)



@tasks.loop(minutes=5)
async def check_osu_tracker_health():
    health, time_diff = osumulti.is_healthy()
    if not health:
        
        # dont spam
        if time_diff > 60 * 15:
            return
        
        log_error("osumulti tracker is not healthy!")
        
        user = await bot.fetch_user(user_id["thimo"])
        await user.send("🔥 Osu Tracker is not healthy! Osu might be down or the tokenfile is expired.\nhttps://status.ppy.sh/")
        


@tasks.loop(seconds=30)
async def refresh_osu_players():
    global osu_latest_player_data
    
    data = osumulti.get_players()
    if data is None:
        log_error("failed to refresh osu player data")
        return
    
    # dont notify on first run
    if not osu_latest_player_data:
        osu_latest_player_data = data
        return
    
    # check changes
    players_with_status_change = []
    for player_id, player_data in data.items():
        old_data = osu_latest_player_data.get(player_id, {})
        if not old_data:
            continue
        
        if player_data.get("is_online", False) != old_data.get("is_online", False):
            players_with_status_change.append((player_id, player_data))
            
    # update latest data
    osu_latest_player_data = data
    
    # notify users
    for player_id, player_data in players_with_status_change:
        is_online = player_data.get("is_online", False)
        username = player_data.get("username", "unknown")
        
        # skip notification if player is offline
        if not is_online:
            continue
        
        # find users tracking this player
        for user_id, tracked_players in osu_multi_players.items():
            if player_id in tracked_players:
                user = await bot.fetch_user(int(user_id))
                if user:
                    try:
                        await user.send(f"🟩 {username} is now online!", delete_after=60*60)
                    except Exception as e:
                        log_error(f"failed to send DM to user {user_id} about player {player_id} status change. Error: {e}")
                else:
                    log_error(f"failed to find user object for user id {user_id} when trying to send DM about player {player_id} status change.")
    
    

def update_target_players():
    all_player_ids = set()
    for player_list in osu_multi_players.values():
        all_player_ids.update(player_list)
        
    if not osumulti.set_target_players(list(all_player_ids)):
        log_error("failed to update target players in OsuMultiReader")
    

@bot.command(name='osu_players', help=' - track osu players and trigger notification when they go online  (.osu_players help)')
async def osu_players(ctx, *commands):
    global osu_multi_players

    async def send_help():
        msg = ("Use this command to track osu multiplayer players and get notifications when they go online/offline.\n\n"
                "Available commands:\n"
                "- `.osu_players`: Show your tracked players and their current status.\n"
                "- `.osu_players add <player_id>`: Add a player to your tracking list.\n"
                "- `.osu_players remove <player_id>`: Remove a player from your tracking list.\n"
                "- `.osu_players help`: Show this help message.")
        await ctx.send(msg)

    if len(commands) == 1 and commands[0].lower() == "help":
        await send_help()
        return
    
    user_id = str(ctx.author.id)
    
    # player menu
    if len(commands) == 0:
        title, msg = OsuPlayersView.create_status_message(user_id)
        emb = discord.Embed(title=title, description=msg, color=0xf668a7)
        await ctx.send(content=user_id, embed=emb, view=OsuPlayersView())
        return
    
    
    # add player
    if commands[0].lower() == "add":
        if len(commands) < 2:
            await ctx.send("please provide at least one player id to add. Example: `.osu_players add 12345678`")
            return
        
        player_ids = commands[1:]
        
        # check if ids valid
        if any([not id.isdigit() for id in player_ids]):
            await ctx.send("player ids should be integers. Try again with valid ids or use `.osu_players help` for more info.")
            return
        
        # add players
        osu_multi_players[user_id] = list(set(osu_multi_players.get(user_id, [])) | set(player_ids))
        update_target_players()
        save_osu_multi_players()
        
        await ctx.send(f"Players added to your tracking list: {', '.join(player_ids)}")
        return
        
    
    # remove player
    if commands[0].lower() == "remove":
        if len(commands) < 2:
            await ctx.send("please provide at least one player id to remove. Example: `.osu_players remove 12345678`")
            return

        player_ids = commands[1:]
        
        # check if ids valid
        if any([not id.isdigit() for id in player_ids]):
            await ctx.send("player ids should be integers. Try again with valid ids or use `.osu_players help` for more info.")
            return

        # remove players
        osu_multi_players[user_id] = list(set(osu_multi_players.get(user_id, [])) - set(player_ids))
        update_target_players()
        save_osu_multi_players()
        await ctx.send(f"Players removed from your tracking list: {', '.join(player_ids)}")
        return
    
    await send_help()
    return
        

# run bot
log("starting bot")
bot.run(TOKEN)
log("restarting...")
time.sleep(5+restart_delay)
