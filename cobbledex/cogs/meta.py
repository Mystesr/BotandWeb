"""cogs/meta.py — /meta commands: Cobblemon competitive tier list & analysis."""

import discord
from discord.ext import commands
from discord import app_commands
import database as db

TIER_COLORS = {
    "Uber": 0xE74C3C,
    "OU":   0xE67E22,
    "UU":   0xF1C40F,
    "RU":   0x2ECC71,
    "NU":   0x3498DB,
    "PU":   0x9B59B6,
}

TIER_DESCRIPTIONS = {
    "Uber": "🔴 **Uber** — Broken/banned from standard play",
    "OU":   "🟠 **OU (OverUsed)** — Top-tier standard meta",
    "UU":   "🟡 **UU (UnderUsed)** — Strong but outclassed in OU",
    "RU":   "🟢 **RU (RarelyUsed)** — Solid picks, less common",
    "NU":   "🔵 **NU (NeverUsed)** — Niche or outclassed",
    "PU":   "🟣 **PU** — Barely viable, mostly fun picks",
}

class Meta(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    meta_group = app_commands.Group(name="meta", description="Cobblemon competitive meta information")

    @meta_group.command(name="tierlist", description="View the Cobblemon competitive tier list.")
    @app_commands.describe(tier="Filter by tier (Uber/OU/UU/RU/NU/PU) — leave blank for all")
    @app_commands.choices(tier=[
        app_commands.Choice(name="Uber", value="Uber"),
        app_commands.Choice(name="OU",   value="OU"),
        app_commands.Choice(name="UU",   value="UU"),
        app_commands.Choice(name="RU",   value="RU"),
        app_commands.Choice(name="NU",   value="NU"),
        app_commands.Choice(name="PU",   value="PU"),
    ])
    async def tierlist(self, interaction: discord.Interaction, tier: str = None):
        rows = db.get_meta_list(tier=tier)

        if not rows:
            await interaction.response.send_message(
                f"No data found for tier **{tier}**.", ephemeral=True
            )
            return

        if tier:
            embed = discord.Embed(
                title=f"📊 Cobblemon Meta — {tier} Tier",
                description=TIER_DESCRIPTIONS.get(tier, ""),
                color=TIER_COLORS.get(tier, 0x95A5A6),
            )
            for row in rows[:15]:
                viability = "⭐" * min(row["viability"], 5) + "☆" * (5 - min(row["viability"], 5))
                embed.add_field(
                    name=f"{row['pokemon'].capitalize()} — {row['role']}",
                    value=f"{viability} | Usage: **{row['usage_pct']:.1f}%**\n*{row['notes'] or 'No notes.'}*",
                    inline=False,
                )
        else:
            # Group by tier
            embed = discord.Embed(
                title="📊 Full Cobblemon Competitive Tier List",
                description="Server meta based on ranked battle data. Updated regularly.",
                color=0x00BCD4,
            )
            grouped: dict[str, list] = {}
            for row in rows:
                grouped.setdefault(row["tier"], []).append(row)

            for t in ["Uber", "OU", "UU", "RU", "NU", "PU"]:
                if t not in grouped:
                    continue
                mons = ", ".join(r["pokemon"].capitalize() for r in grouped[t][:8])
                if len(grouped[t]) > 8:
                    mons += f" + {len(grouped[t])-8} more"
                label = TIER_DESCRIPTIONS.get(t, t)
                embed.add_field(name=label, value=mons, inline=False)

        embed.set_footer(text="PokéNode Meta • /meta pokemon <name> for details")
        await interaction.response.send_message(embed=embed)

    @meta_group.command(name="pokemon", description="Get meta details on a specific Pokémon.")
    @app_commands.describe(pokemon="Pokémon name")
    async def pokemon_meta(self, interaction: discord.Interaction, pokemon: str):
        rows = db.get_meta_list()
        row  = next((r for r in rows if r["pokemon"].lower() == pokemon.lower()), None)

        if not row:
            await interaction.response.send_message(
                f"❌ **{pokemon}** isn't in the meta database yet. Ask a mod to add it!",
                ephemeral=True,
            )
            return

        tier      = row["tier"]
        viability = "⭐" * min(row["viability"], 5) + "☆" * (5 - min(row["viability"], 5))

        embed = discord.Embed(
            title=f"🔎 {row['pokemon'].capitalize()} — Meta Report",
            color=TIER_COLORS.get(tier, 0x95A5A6),
        )
        embed.add_field(name="📂 Tier",       value=tier,              inline=True)
        embed.add_field(name="⚔️ Role",        value=row["role"],       inline=True)
        embed.add_field(name="⭐ Viability",   value=viability,         inline=True)
        embed.add_field(name="📈 Usage",       value=f"{row['usage_pct']:.1f}%", inline=True)
        embed.add_field(name="📝 Analysis",    value=row["notes"] or "No notes recorded.", inline=False)
        embed.set_footer(text=f"Last updated: {row['updated_at']}")
        await interaction.response.send_message(embed=embed)

    @meta_group.command(name="update", description="[Mod] Add or update a Pokémon in the meta database.")
    @app_commands.describe(
        pokemon="Pokémon name",
        tier="Tier (Uber/OU/UU/RU/NU/PU)",
        role="Role (Sweeper/Wall/Support/Pivot/Tank/Trapper/Disruptor)",
        usage="Usage percentage (0-100)",
        viability="Viability score 1-10",
        notes="Analysis notes",
    )
    @app_commands.choices(tier=[
        app_commands.Choice(name=t, value=t) for t in ["Uber","OU","UU","RU","NU","PU"]
    ])
    @app_commands.default_permissions(manage_guild=True)
    async def update_meta(
        self,
        interaction: discord.Interaction,
        pokemon: str,
        tier: str,
        role: str,
        usage: float,
        viability: int,
        notes: str = "",
    ):
        db.upsert_meta(pokemon.capitalize(), tier, role, usage, viability, notes)
        await interaction.response.send_message(
            f"✅ **{pokemon.capitalize()}** updated in meta database as **{tier}** {role}.",
            ephemeral=True,
        )


async def setup(bot):
    await bot.add_cog(Meta(bot))
