"""cogs/league.py — Server league management: record matches, view standings."""

import discord
from discord.ext import commands
from discord import app_commands
from datetime import datetime
import database as db

RANK_THRESHOLDS = [
    (50,  "Champion"),
    (35,  "Elite Four"),
    (25,  "Gym Leader"),
    (15,  "Ace Trainer"),
    (8,   "Rising Star"),
    (3,   "Challenger"),
    (0,   "Unranked"),
]

def compute_rank(points: int) -> str:
    for threshold, title in RANK_THRESHOLDS:
        if points >= threshold:
            return title
    return "Unranked"

SEASON = 1  # bump this per season

class League(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    league_group = app_commands.Group(name="league", description="Server Cobblemon league commands")

    @league_group.command(name="standings", description="View the current season league standings.")
    async def standings(self, interaction: discord.Interaction):
        rows = db.get_league_standings(season=SEASON)
        if not rows:
            await interaction.response.send_message(
                "No matches recorded yet this season. Use `/league report` to log a battle!", ephemeral=True
            )
            return

        embed = discord.Embed(
            title=f"🏆 PokéNode League — Season {SEASON} Standings",
            color=0xFFD700,
        )
        lines = []
        medals = ["🥇", "🥈", "🥉"]
        for i, row in enumerate(rows[:15]):
            medal = medals[i] if i < 3 else f"`{i+1:>2}.`"
            rank  = compute_rank(row["points"])
            lines.append(
                f"{medal} **{row['username']}** — {row['points']}pts "
                f"({row['wins']}W/{row['losses']}L) • *{rank}*"
            )

        embed.description = "\n".join(lines) if lines else "No players yet."
        embed.set_footer(text=f"Season {SEASON} • Updated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}")
        await interaction.response.send_message(embed=embed)

    @league_group.command(name="report", description="Report a match result (winner calls this).")
    @app_commands.describe(opponent="The player you defeated")
    async def report(self, interaction: discord.Interaction, opponent: discord.Member):
        if opponent.id == interaction.user.id:
            await interaction.response.send_message("❌ You can't report a match against yourself!", ephemeral=True)
            return
        if opponent.bot:
            await interaction.response.send_message("❌ You can't report a match against a bot!", ephemeral=True)
            return

        winner_id   = str(interaction.user.id)
        winner_name = interaction.user.display_name
        loser_id    = str(opponent.id)
        loser_name  = opponent.display_name

        db.record_match(winner_id, winner_name, loser_id, loser_name, season=SEASON)

        # Update rank titles
        for uid, uname in [(winner_id, winner_name), (loser_id, loser_name)]:
            rows = db.get_league_standings(season=SEASON)
            for r in rows:
                if r["user_id"] == uid:
                    new_rank = compute_rank(r["points"])
                    conn = db.get_conn()
                    conn.execute(
                        "UPDATE league_standings SET rank_title=? WHERE user_id=? AND season=?",
                        (new_rank, uid, SEASON)
                    )
                    conn.commit()
                    conn.close()

        embed = discord.Embed(
            title="⚔️ Match Recorded!",
            description=(
                f"🏆 **{winner_name}** defeated **{loser_name}**\n"
                f"+3 points for {winner_name}"
            ),
            color=0x2ECC71,
        )
        embed.set_footer(text="Dispute a result? Contact a mod.")
        await interaction.response.send_message(embed=embed)

    @league_group.command(name="profile", description="View your league profile or another player's.")
    @app_commands.describe(player="Player to look up (leave blank for yourself)")
    async def profile(self, interaction: discord.Interaction, player: discord.Member = None):
        target = player or interaction.user
        rows   = db.get_league_standings(season=SEASON)
        row    = next((r for r in rows if r["user_id"] == str(target.id)), None)

        embed = discord.Embed(
            title=f"📋 {target.display_name}'s League Profile",
            color=0x3498DB,
        )
        embed.set_thumbnail(url=target.display_avatar.url)

        if row:
            rank  = compute_rank(row["points"])
            place = next((i+1 for i, r in enumerate(rows) if r["user_id"] == str(target.id)), "?")
            total = row["wins"] + row["losses"]
            wr    = f"{row['wins']/total*100:.1f}%" if total > 0 else "N/A"
            embed.add_field(name="🏅 Rank",    value=rank,             inline=True)
            embed.add_field(name="🏆 Points",  value=str(row["points"]), inline=True)
            embed.add_field(name="📊 Position", value=f"#{place}",      inline=True)
            embed.add_field(name="✅ Wins",     value=str(row["wins"]),  inline=True)
            embed.add_field(name="❌ Losses",   value=str(row["losses"]), inline=True)
            embed.add_field(name="📈 Win Rate", value=wr,               inline=True)
        else:
            embed.description = f"**{target.display_name}** hasn't played any ranked matches yet this season."

        embed.set_footer(text=f"Season {SEASON}")
        await interaction.response.send_message(embed=embed)


async def setup(bot):
    await bot.add_cog(League(bot))
