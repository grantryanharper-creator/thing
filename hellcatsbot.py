import os
import discord
from discord.ext import commands
from discord import app_commands
import asyncio
import traceback  # For full error traces

# Bot setup
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix='!', intents=intents)
bot.owner_id = 964601293236756610  # Set owner ID here so @commands.is_owner() works for !sync

# Your guild ID for sync
GUILD_ID = 1419675158494449757

# Slash command group for moderation (organizes them under /mod)
mod_group = app_commands.Group(name="mod", description="Moderation commands")

# Slash: Ping (kept as example)
@bot.tree.command(name="ping", description="Check bot latency")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(f"Pong! Latency: {round(bot.latency * 1000)}ms")

# Slash: Kick
@mod_group.command(name="kick", description="Kick a member from the server")
@app_commands.describe(member="The member to kick", reason="Reason for kick")
async def slash_kick(interaction: discord.Interaction, member: discord.Member, reason: str = None):
    if member == interaction.user:
        await interaction.response.send_message("You can't kick yourself!")
        return
    if not interaction.user.guild_permissions.kick_members:
        await interaction.response.send_message("You don't have permission to kick members.")
        return
    try:
        await member.kick(reason=reason)
        await interaction.response.send_message(f"{member.mention} has been kicked. Reason: {reason or 'No reason provided'}")
    except discord.Forbidden:
        await interaction.response.send_message("I don't have permission to kick that member.")

# Slash: Ban
@mod_group.command(name="ban", description="Ban a member from the server")
@app_commands.describe(member="The member to ban", reason="Reason for ban")
async def slash_ban(interaction: discord.Interaction, member: discord.Member, reason: str = None):
    if member == interaction.user:
        await interaction.response.send_message("You can't ban yourself!")
        return
    if not interaction.user.guild_permissions.ban_members:
        await interaction.response.send_message("You don't have permission to ban members.")
        return
    try:
        await member.ban(reason=reason)
        await interaction.response.send_message(f"{member.mention} has been banned. Reason: {reason or 'No reason provided'}")
    except discord.Forbidden:
        await interaction.response.send_message("I don't have permission to ban that member.")

# Slash: Unban
@mod_group.command(name="unban", description="Unban a user by their ID")
@app_commands.describe(user_id="The user ID to unban", reason="Reason for unban")
async def slash_unban(interaction: discord.Interaction, user_id: str, reason: str = None):
    if not interaction.user.guild_permissions.ban_members:
        await interaction.response.send_message("You don't have permission to unban users.")
        return
    try:
        user = await bot.fetch_user(int(user_id))
        await interaction.guild.unban(user, reason=reason)
        await interaction.response.send_message(f"{user.mention} has been unbanned. Reason: {reason or 'No reason provided'}")
    except discord.NotFound:
        await interaction.response.send_message("User not found or not banned.")
    except discord.Forbidden:
        await interaction.response.send_message("I don't have permission to unban.")
    except ValueError:
        await interaction.response.send_message("Invalid user ID provided.")

# Slash: Mute
@mod_group.command(name="mute", description="Mute a member for a duration (minutes)")
@app_commands.describe(member="The member to mute", duration="Mute duration in minutes", reason="Reason for mute")
async def slash_mute(interaction: discord.Interaction, member: discord.Member, duration: int = 60, reason: str = None):
    if member == interaction.user:
        await interaction.response.send_message("You can't mute yourself!")
        return
    if not interaction.user.guild_permissions.manage_roles:
        await interaction.response.send_message("You don't have permission to manage roles.")
        return
    mute_role = discord.utils.get(interaction.guild.roles, name="Muted")
    if not mute_role:
        mute_role = await interaction.guild.create_role(name="Muted", reason="Mute role for timeouts")
        for channel in interaction.guild.channels:
            await channel.set_permissions(mute_role, send_messages=False, speak=False)
    try:
        await member.add_roles(mute_role, reason=reason)
        await interaction.response.send_message(f"{member.mention} has been muted for {duration} minutes. Reason: {reason or 'No reason provided'}")
        await asyncio.sleep(duration * 60)
        await member.remove_roles(mute_role)
        await interaction.followup.send(f"{member.mention} has been unmuted.")
    except discord.Forbidden:
        await interaction.response.send_message("I don't have permission to mute that member.")

# Slash: Unmute
@mod_group.command(name="unmute", description="Unmute a member")
@app_commands.describe(member="The member to unmute")
async def slash_unmute(interaction: discord.Interaction, member: discord.Member):
    if not interaction.user.guild_permissions.manage_roles:
        await interaction.response.send_message("You don't have permission to manage roles.")
        return
    mute_role = discord.utils.get(interaction.guild.roles, name="Muted")
    if not mute_role:
        await interaction.response.send_message("No muted role found.")
        return
    if mute_role in member.roles:
        await member.remove_roles(mute_role)
        await interaction.response.send_message(f"{member.mention} has been unmuted.")
    else:
        await interaction.response.send_message(f"{member.mention} is not muted.")

# Slash: Clear
@mod_group.command(name="clear", description="Delete the last N messages")
@app_commands.describe(amount="Number of messages to delete (max 100)")
async def slash_clear(interaction: discord.Interaction, amount: int = 10):
    if not interaction.user.guild_permissions.manage_messages:
        await interaction.response.send_message("You don't have permission to manage messages.")
        return
    if amount > 100:
        amount = 100
    try:
        deleted = await interaction.channel.purge(limit=amount + 1)
        await interaction.response.send_message(f"Deleted {len(deleted) - 1} messages.", ephemeral=True, delete_after=5)
    except discord.Forbidden:
        await interaction.response.send_message("I don't have permission to delete messages.")

# Slash: Warn
@mod_group.command(name="warn", description="Warn a member (logs to mod-logs if exists)")
@app_commands.describe(member="The member to warn", reason="Reason for warning")
async def slash_warn(interaction: discord.Interaction, member: discord.Member, reason: str = None):
    if not interaction.user.guild_permissions.manage_messages:
        await interaction.response.send_message("You don't have permission to manage messages.")
        return
    mod_channel = discord.utils.get(interaction.guild.channels, name="mod-logs")
    embed = discord.Embed(title="User Warned", color=discord.Color.orange())
    embed.add_field(name="User", value=member.mention, inline=True)
    embed.add_field(name="Moderator", value=interaction.user.mention, inline=True)
    embed.add_field(name="Reason", value=reason or "No reason provided", inline=False)
    embed.timestamp = interaction.created_at
    if mod_channel:
        await mod_channel.send(embed=embed)
    await interaction.response.send_message(f"{member.mention} has been warned. Reason: {reason or 'No reason provided'}")

# Add the mod group to the tree
bot.tree.add_command(mod_group)

# STANDALONE PREFIX COMMANDS (fixed - no slash reuse)
@bot.command(name='kick')
@commands.has_permissions(kick_members=True)
async def kick(ctx, member: discord.Member, *, reason=None):
    if member == ctx.author:
        await ctx.send("You can't kick yourself!")
        return
    try:
        await member.kick(reason=reason)
        await ctx.send(f"{member.mention} has been kicked. Reason: {reason or 'No reason provided'}")
    except discord.Forbidden:
        await ctx.send("I don't have permission to kick that member.")

@bot.command(name='ban')
@commands.has_permissions(ban_members=True)
async def ban(ctx, member: discord.Member, *, reason=None):
    if member == ctx.author:
        await ctx.send("You can't ban yourself!")
        return
    try:
        await member.ban(reason=reason)
        await ctx.send(f"{member.mention} has been banned. Reason: {reason or 'No reason provided'}")
    except discord.Forbidden:
        await ctx.send("I don't have permission to ban that member.")

@bot.command(name='unban')
@commands.has_permissions(ban_members=True)
async def unban(ctx, user_id: int, *, reason=None):
    try:
        user = await bot.fetch_user(user_id)
        await ctx.guild.unban(user, reason=reason)
        await ctx.send(f"{user.mention} has been unbanned. Reason: {reason or 'No reason provided'}")
    except discord.NotFound:
        await ctx.send("User not found or not banned.")
    except discord.Forbidden:
        await ctx.send("I don't have permission to unban.")
    except ValueError:
        await ctx.send("Invalid user ID provided.")

@bot.command(name='mute')
@commands.has_permissions(manage_roles=True)
async def mute(ctx, member: discord.Member, duration: int = 60, *, reason=None):
    if member == ctx.author:
        await ctx.send("You can't mute yourself!")
        return
    mute_role = discord.utils.get(ctx.guild.roles, name="Muted")
    if not mute_role:
        mute_role = await ctx.guild.create_role(name="Muted", reason="Mute role for timeouts")
        for channel in ctx.guild.channels:
            await channel.set_permissions(mute_role, send_messages=False, speak=False)
    try:
        await member.add_roles(mute_role, reason=reason)
        await ctx.send(f"{member.mention} has been muted for {duration} minutes. Reason: {reason or 'No reason provided'}")
        await asyncio.sleep(duration * 60)
        await member.remove_roles(mute_role)
        await ctx.send(f"{member.mention} has been unmuted.")
    except discord.Forbidden:
        await ctx.send("I don't have permission to mute that member.")

@bot.command(name='unmute')
@commands.has_permissions(manage_roles=True)
async def unmute(ctx, member: discord.Member):
    mute_role = discord.utils.get(ctx.guild.roles, name="Muted")
    if not mute_role:
        await ctx.send("No muted role found.")
        return
    if mute_role in member.roles:
        await member.remove_roles(mute_role)
        await ctx.send(f"{member.mention} has been unmuted.")
    else:
        await ctx.send(f"{member.mention} is not muted.")

@bot.command(name='clear')
@commands.has_permissions(manage_messages=True)
async def clear(ctx, amount: int = 10):
    if amount > 100:
        amount = 100
    deleted = await ctx.channel.purge(limit=amount + 1)
    await ctx.send(f"Deleted {len(deleted) - 1} messages.", delete_after=5)

@bot.command(name='warn')
@commands.has_permissions(manage_messages=True)
async def warn(ctx, member: discord.Member, *, reason=None):
    mod_channel = discord.utils.get(ctx.guild.channels, name="mod-logs")
    embed = discord.Embed(title="User Warned", color=discord.Color.orange())
    embed.add_field(name="User", value=member.mention, inline=True)
    embed.add_field(name="Moderator", value=ctx.author.mention, inline=True)
    embed.add_field(name="Reason", value=reason or "No reason provided", inline=False)
    embed.timestamp = ctx.message.created_at
    if mod_channel:
        await mod_channel.send(embed=embed)
    await ctx.send(f"{member.mention} has been warned. Reason: {reason or 'No reason provided'}")

# Sync command for testing slash (owner only - now works with owner_id set)
@bot.command(name='sync')
@commands.is_owner()
async def sync(ctx):
    try:
        guild = discord.Object(id=GUILD_ID)
        synced = await bot.tree.sync(guild=guild)
        await ctx.send(f"Synced {len(synced)} slash commands to your guild! Wait 1-2s and type / to check.")
    except Exception as e:
        await ctx.send(f"Sync failed: {e}")
        print(f"Sync error: {e}")

# Event: Leave server if not added by owner
@bot.event
async def on_guild_join(guild):
    print(f"Joined guild: {guild.name} (ID: {guild.id})")
    async for entry in guild.audit_logs(action=discord.AuditLogAction.bot_add, limit=5):
        if entry.target == bot.user:
            inviter_id = entry.user.id
            if inviter_id != OWNER_ID:
                print(f"Bot added by unauthorized user {inviter_id}. Leaving guild {guild.id}.")
                embed = discord.Embed(title="Unauthorized Addition", description="This bot can only be added by its owner. Leaving server.", color=discord.Color.red())
                try:
                    channel = guild.system_channel or guild.text_channels[0]
                    await channel.send(embed=embed)
                except:
                    pass
                await guild.leave()
            else:
                print(f"Bot added by owner {inviter_id}. Staying in guild {guild.id}.")
            break

# Error handler (enhanced with traceback)
@bot.event
async def on_command_error(ctx, error):
    print(f"Command error in {ctx.guild.name if ctx.guild else 'DM'}: {error}")
    print(f"Full traceback:\n{''.join(traceback.format_exception(type(error), error, error.__traceback__))}")
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("You don't have permission to use this command.")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send("Missing required argument. Check command usage.")
    elif isinstance(error, commands.NotOwner):
        await ctx.send("Only the bot owner can use this command.")
    else:
        await ctx.send("An unexpected error occurred.")

# on_ready
@bot.event
async def on_ready():
    print(f'{bot.user} has logged in!')
    print(f"Commands in tree: {[cmd.name for cmd in bot.tree.get_commands()]}")
    print(f"Bot is in these guilds: {[f'{g.name} (ID: {g.id})' for g in bot.guilds]}")
    try:
        guild = discord.Object(id=GUILD_ID)
        synced = await bot.tree.sync(guild=guild)
        print(f"Synced {len(synced)} command(s) to guild {GUILD_ID}")
        if len(synced) == 0:
            print("WARNING: 0 synced—run !sync in chat to retry, or re-add bot with 'applications.commands' scope.")
    except Exception as e:
        print(f"Failed to sync to guild: {e}")
    
    # Global fallback
    try:
        synced_global = await bot.tree.sync()
        print(f"Global sync: {len(synced_global)} command(s)")
    except Exception as e:
        print(f"Failed global sync: {e}")

# Run the bot
TOKEN = os.getenv('DISCORD_BOT_TOKEN')
if __name__ == '__main__':
    if not TOKEN:
        raise ValueError("DISCORD_BOT_TOKEN environment variable not set!")
    bot.run(TOKEN)