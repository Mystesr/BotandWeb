"""cogs/economy.py — PokéCoins, balance, daily check-in, shiny tracking."""

import discord
from discord.ext import commands
from discord import app_commands
from datetime import datetime, timezone
import database as db


def add_coins(user_id: str, amount: int):
    """Used by main.py on_member_join and other cogs."""
    db.add_coins(user_id, amount)


class Economy(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="balance", description="Check your PokéCoin balance.")
    async def balance(self, interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        db.ensure_user(user_id, interaction.user.display_name)
        coins = db.get_coins(user_id)

        embed = discord.Embed(
            title=f"💰 {interaction.user.display_name}'s Wallet",
            description=f"**{coins}** PokéCoins",
            color=0xFFD700,
        )
        embed.set_thumbnail(url=interaction.user.display_avatar.url)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="checkin", description="Claim your daily PokéCoin reward.")
    async def checkin(self, interaction: discord.Interaction):
        user_id = str(interaction.user.id)
        db.ensure_user(user_id, interaction.user.display_name)

        conn = db.get_conn()
        row = conn.execute(
            "SELECT last_checkin FROM users WHERE user_id=?", (user_id,)
        ).fetchone()

        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        last  = row["last_checkin"] if row else None

        if last == today:
            conn.close()
            await interaction.response.send_message(
                "⏳ You've already checked in today. Come back tomorrow!", ephemeral=True
            )
            return

        reward = 50
        conn.execute(
            "UPDATE users SET coins = coins + ?, last_checkin=? WHERE user_id=?",
            (reward, today, user_id)
        )
        conn.commit()
        conn.close()

        db.add_coins  # no-op import keep
        embed = discord.Embed(
            title="✅ Daily Check-in Complete!",
            description=f"You earned **{reward}** PokéCoins. Come back tomorrow for more!",
            color=0x2ECC71,
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="give", description="Give PokéCoins to another trainer.")
    @app_commands.describe(member="Who to give coins to", amount="How many coins")
    async def give(self, interaction: discord.Interaction, member: discord.Member, amount: app_commands.Range[int, 1, 100000]):
        if member.id == interaction.user.id:
            await interaction.response.send_message("❌ You can't give coins to yourself!", ephemeral=True)
            return

        sender_id = str(interaction.user.id)
        db.ensure_user(sender_id)
        balance = db.get_coins(sender_id)

        if balance < amount:
            await interaction.response.send_message(
                f"❌ You only have **{balance}** PokéCoins.", ephemeral=True
            )
            return

        db.add_coins(sender_id, -amount)
        db.add_coins(str(member.id), amount)

        embed = discord.Embed(
            description=f"💸 **{interaction.user.display_name}** sent **{amount}** PokéCoins to **{member.display_name}**!",
            color=0x3498DB,
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="claimshiny", description="Log a shiny Pokémon catch for the records.")
    @app_commands.describe(pokemon="The shiny Pokémon you caught")
    async def claim_shiny(self, interaction: discord.Interaction, pokemon: str):
        user_id = str(interaction.user.id)
        db.ensure_user(user_id, interaction.user.display_name)

        conn = db.get_conn()
        conn.execute(
            "INSERT INTO shinies (user_id, username, pokemon, claimed_at) VALUES (?, ?, ?, datetime('now'))",
            (user_id, interaction.user.display_name, pokemon.capitalize())
        )
        conn.execute(
            "UPDATE users SET shiny_count = shiny_count + 1, coins = coins + 200 WHERE user_id=?",
            (user_id,)
        )
        conn.commit()
        conn.close()

        embed = discord.Embed(
            title="✨ Shiny Logged!",
            description=f"**{interaction.user.display_name}** caught a shiny **{pokemon.capitalize()}**!\n+200 PokéCoins bonus 🎉",
            color=0xFFD700,
        )
        await interaction.response.send_message(embed=embed)


async def setup(bot):
    await bot.add_cog(Economy(bot))
