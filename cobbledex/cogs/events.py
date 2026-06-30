"""cogs/events.py — Server-run events: tournaments, giveaways, community days."""

import discord
from discord.ext import commands
from discord import app_commands
import database as db


class Events(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    event_group = app_commands.Group(name="event", description="Server event commands")

    @event_group.command(name="create", description="[Mod] Create a new server event.")
    @app_commands.describe(
        name="Event name",
        event_type="Type of event (e.g. Tournament, Giveaway, Community Day)",
        description="Short description",
        ends_at="When the event ends (e.g. 2026-07-15)",
    )
    @app_commands.default_permissions(manage_guild=True)
    async def create_event(
        self,
        interaction: discord.Interaction,
        name: str,
        event_type: str,
        description: str,
        ends_at: str = "TBD",
    ):
        conn = db.get_conn()
        conn.execute(
            """INSERT INTO events (name, event_type, description, created_by, ends_at, active)
               VALUES (?, ?, ?, ?, ?, 1)""",
            (name, event_type, description, str(interaction.user.id), ends_at)
        )
        conn.commit()
        conn.close()

        embed = discord.Embed(
            title=f"📢 New Event: {name}",
            description=description,
            color=0xE74C3C,
        )
        embed.add_field(name="Type", value=event_type, inline=True)
        embed.add_field(name="Ends", value=ends_at, inline=True)
        embed.set_footer(text=f"Created by {interaction.user.display_name} • Use /event join to participate")
        await interaction.response.send_message(embed=embed)

    @event_group.command(name="list", description="View all active server events.")
    async def list_events(self, interaction: discord.Interaction):
        conn = db.get_conn()
        rows = conn.execute("SELECT * FROM events WHERE active=1 ORDER BY id DESC LIMIT 10").fetchall()
        conn.close()

        if not rows:
            await interaction.response.send_message("No active events right now. Check back soon!", ephemeral=True)
            return

        embed = discord.Embed(title="📅 Active Events", color=0xE74C3C)
        for row in rows:
            embed.add_field(
                name=f"#{row['id']} — {row['name']} ({row['event_type']})",
                value=f"{row['description']}\n*Ends: {row['ends_at']}*",
                inline=False,
            )
        await interaction.response.send_message(embed=embed)

    @event_group.command(name="join", description="Join an active event by ID.")
    @app_commands.describe(event_id="The event ID (see /event list)")
    async def join_event(self, interaction: discord.Interaction, event_id: int):
        conn = db.get_conn()
        event = conn.execute("SELECT * FROM events WHERE id=? AND active=1", (event_id,)).fetchone()

        if not event:
            conn.close()
            await interaction.response.send_message("❌ Event not found or no longer active.", ephemeral=True)
            return

        conn.execute(
            "INSERT OR IGNORE INTO event_participants (event_id, user_id, username) VALUES (?, ?, ?)",
            (event_id, str(interaction.user.id), interaction.user.display_name)
        )
        conn.commit()
        conn.close()

        await interaction.response.send_message(
            f"✅ You joined **{event['name']}**! Good luck, trainer."
        )

    @event_group.command(name="close", description="[Mod] Close/end an event.")
    @app_commands.describe(event_id="The event ID to close")
    @app_commands.default_permissions(manage_guild=True)
    async def close_event(self, interaction: discord.Interaction, event_id: int):
        conn = db.get_conn()
        conn.execute("UPDATE events SET active=0 WHERE id=?", (event_id,))
        conn.commit()
        conn.close()
        await interaction.response.send_message(f"🔒 Event #{event_id} closed.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(Events(bot))
