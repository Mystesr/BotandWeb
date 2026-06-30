"""cogs/pokedex.py — /dex command: Pokémon info via PokeAPI, pixel sprites, moves, type matchups."""

import discord
from discord.ext import commands
from discord import app_commands
import aiohttp

TYPE_COLORS = {
    "fire":     0xEE8130, "water":   0x6390F0, "grass":  0x7AC74C,
    "electric": 0xF7D02C, "psychic": 0xF95587, "ice":    0x96D9D6,
    "dragon":   0x6F35FC, "dark":    0x705746, "fairy":  0xD685AD,
    "fighting": 0xC22E28, "poison":  0xA33EA1, "ground": 0xE2BF65,
    "rock":     0xB6A136, "bug":     0xA6B91A, "ghost":  0x735797,
    "steel":    0xB7B7CE, "normal":  0xA8A77A, "flying": 0xA98FF3,
}

# Gen 1-style "by attacker" type chart: TYPE_CHART[attack_type] = {defend_type: multiplier}
TYPE_CHART = {
    "normal":   {"rock": 0.5, "ghost": 0, "steel": 0.5},
    "fire":     {"fire": 0.5, "water": 0.5, "grass": 2, "ice": 2, "bug": 2, "rock": 0.5, "dragon": 0.5, "steel": 2},
    "water":    {"fire": 2, "water": 0.5, "grass": 0.5, "ground": 2, "rock": 2, "dragon": 0.5},
    "electric": {"water": 2, "electric": 0.5, "grass": 0.5, "ground": 0, "flying": 2, "dragon": 0.5},
    "grass":    {"fire": 0.5, "water": 2, "grass": 0.5, "poison": 0.5, "ground": 2, "flying": 0.5, "bug": 0.5, "rock": 2, "dragon": 0.5, "steel": 0.5},
    "ice":      {"fire": 0.5, "water": 0.5, "grass": 2, "ice": 0.5, "ground": 2, "flying": 2, "dragon": 2, "steel": 0.5},
    "fighting": {"normal": 2, "ice": 2, "poison": 0.5, "flying": 0.5, "psychic": 0.5, "bug": 0.5, "rock": 2, "ghost": 0, "dark": 2, "steel": 2, "fairy": 0.5},
    "poison":   {"grass": 2, "poison": 0.5, "ground": 0.5, "rock": 0.5, "ghost": 0.5, "steel": 0, "fairy": 2},
    "ground":   {"fire": 2, "electric": 2, "grass": 0.5, "poison": 2, "flying": 0, "bug": 0.5, "rock": 2, "steel": 2},
    "flying":   {"electric": 0.5, "grass": 2, "fighting": 2, "bug": 2, "rock": 0.5, "steel": 0.5},
    "psychic":  {"fighting": 2, "poison": 2, "psychic": 0.5, "dark": 0, "steel": 0.5},
    "bug":      {"fire": 0.5, "grass": 2, "fighting": 0.5, "poison": 0.5, "flying": 0.5, "psychic": 2, "ghost": 0.5, "dark": 2, "steel": 0.5, "fairy": 0.5},
    "rock":     {"fire": 2, "ice": 2, "fighting": 0.5, "ground": 0.5, "flying": 2, "bug": 2, "steel": 0.5},
    "ghost":    {"normal": 0, "psychic": 2, "ghost": 2, "dark": 0.5},
    "dragon":   {"dragon": 2, "steel": 0.5, "fairy": 0},
    "dark":     {"fighting": 0.5, "psychic": 2, "ghost": 2, "dark": 0.5, "fairy": 0.5},
    "steel":    {"fire": 0.5, "water": 0.5, "electric": 0.5, "ice": 2, "rock": 2, "steel": 0.5, "fairy": 2},
    "fairy":    {"fire": 0.5, "fighting": 2, "poison": 0.5, "dragon": 2, "dark": 2, "steel": 0.5},
}

POKEAPI = "https://pokeapi.co/api/v2/pokemon/{}"
SPECIES = "https://pokeapi.co/api/v2/pokemon-species/{}"
MOVEAPI = "https://pokeapi.co/api/v2/move/{}"


def pixel_sprite_url(dex_id: int, shiny: bool = False) -> str:
    """Gen 5-style animated pixel sprite (Black/White), falls back handled by caller."""
    base = "https://play.pokemonshowdown.com/sprites"
    folder = "ani-shiny" if shiny else "ani"
    return f"{base}/{folder}/{dex_id}.gif" if False else f"{base}/{folder}/{{}}.gif"


def static_pixel_sprite(dex_id: int) -> str:
    """Classic Gen 5 pixel sprite (static, reliable fallback)."""
    return f"https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/versions/generation-v/black-white/{dex_id}.png"


def compute_effectiveness(defender_types: list[str]) -> dict[str, float]:
    """Returns multiplier per attacking type against the given defender type(s)."""
    result = {}
    for atk_type in TYPE_CHART:
        mult = 1.0
        for d_type in defender_types:
            mult *= TYPE_CHART[atk_type].get(d_type, 1)
        result[atk_type] = mult
    return result


class Pokedex(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="dex", description="Look up a Pokémon's stats, types, abilities, and moves.")
    @app_commands.describe(pokemon="Pokémon name or National Dex number")
    async def dex(self, interaction: discord.Interaction, pokemon: str):
        await interaction.response.defer()

        async with aiohttp.ClientSession() as session:
            async with session.get(POKEAPI.format(pokemon.lower())) as r:
                if r.status != 200:
                    await interaction.followup.send(
                        f"❌ Couldn't find **{pokemon}**. Check the spelling!", ephemeral=True
                    )
                    return
                data = await r.json()

            async with session.get(SPECIES.format(data["id"])) as r:
                species = await r.json() if r.status == 200 else {}

        dex_id     = data["id"]
        name       = data["name"].capitalize()
        types_raw  = [t["type"]["name"] for t in data["types"]]
        types      = [t.capitalize() for t in types_raw]
        abilities  = [a["ability"]["name"].replace("-", " ").title()
                      for a in data["abilities"] if not a["is_hidden"]]
        hidden_ab  = [a["ability"]["name"].replace("-", " ").title()
                      for a in data["abilities"] if a["is_hidden"]]
        stats      = {s["stat"]["name"]: s["base_stat"] for s in data["stats"]}
        height_m   = data["height"] / 10
        weight_kg  = data["weight"] / 10

        # ── Pixel sprite (Gen 5 style, animated GIF via Showdown) ───────────
        sprite = f"https://play.pokemonshowdown.com/sprites/ani/{data['name']}.gif"
        sprite_fallback = static_pixel_sprite(dex_id)

        flavor = next(
            (e["flavor_text"].replace("\n", " ").replace("\f", " ")
             for e in species.get("flavor_text_entries", [])
             if e["language"]["name"] == "en"),
            "No Pokédex entry available."
        )

        color = TYPE_COLORS.get(types_raw[0], 0x9B59B6)

        # ── Stat bars ─────────────────────────────────────────────────────
        def bar(val):
            filled = round(val / 255 * 15)
            return "█" * filled + "░" * (15 - filled)

        bst = sum(stats.values())
        stat_lines = (
            f"`HP      ` {bar(stats.get('hp', 0))} **{stats.get('hp', 0)}**\n"
            f"`Attack  ` {bar(stats.get('attack', 0))} **{stats.get('attack', 0)}**\n"
            f"`Defense ` {bar(stats.get('defense', 0))} **{stats.get('defense', 0)}**\n"
            f"`Sp. Atk ` {bar(stats.get('special-attack', 0))} **{stats.get('special-attack', 0)}**\n"
            f"`Sp. Def ` {bar(stats.get('special-defense', 0))} **{stats.get('special-defense', 0)}**\n"
            f"`Speed   ` {bar(stats.get('speed', 0))} **{stats.get('speed', 0)}**\n"
            f"**BST: {bst}**"
        )

        # ── Type effectiveness (weaknesses/resistances) ──────────────────────
        eff = compute_effectiveness(types_raw)
        weak_4x  = [t for t, m in eff.items() if m == 4]
        weak_2x  = [t for t, m in eff.items() if m == 2]
        resist   = [t for t, m in eff.items() if 0 < m < 1]
        immune   = [t for t, m in eff.items() if m == 0]

        def fmt_types(lst):
            return ", ".join(t.capitalize() for t in lst) if lst else "—"

        matchup_text = (
            f"**4× Weak:** {fmt_types(weak_4x)}\n"
            f"**2× Weak:** {fmt_types(weak_2x)}\n"
            f"**Resists:** {fmt_types(resist)}\n"
            f"**Immune:** {fmt_types(immune)}"
        )

        # ── Moves: pull level-up moves, sorted by level ───────────────────
        level_moves = [
            m for m in data["moves"]
            for v in m["version_group_details"]
            if v["move_learn_method"]["name"] == "level-up"
        ]
        # dedupe keeping lowest level per move
        seen = {}
        for m in data["moves"]:
            for v in m["version_group_details"]:
                if v["move_learn_method"]["name"] == "level-up":
                    lvl = v["level_learned_at"]
                    mv_name = m["move"]["name"]
                    if mv_name not in seen or lvl < seen[mv_name]:
                        seen[mv_name] = lvl
        sorted_moves = sorted(seen.items(), key=lambda x: x[1])[:10]
        moves_text = "\n".join(
            f"`Lv.{lvl:>2}` {mv.replace('-', ' ').title()}" for mv, lvl in sorted_moves
        ) or "No level-up moves found."

        type_badges = "  ".join(f"`{t}`" for t in types)

        embed = discord.Embed(
            title=f"#{dex_id:04d} · {name}",
            description=f"{type_badges}\n\n*{flavor}*",
            color=color,
        )
        embed.set_thumbnail(url=sprite_fallback)
        embed.set_image(url=sprite)  # animated pixel sprite as the big image
        embed.add_field(name="📏 Height", value=f"{height_m} m", inline=True)
        embed.add_field(name="⚖️ Weight", value=f"{weight_kg} kg", inline=True)
        embed.add_field(name="🆔 Base Exp", value=str(data.get("base_experience", "—")), inline=True)
        embed.add_field(
            name="✨ Abilities",
            value="\n".join(f"• {a}" for a in abilities) +
                  (f"\n• *{hidden_ab[0]}* (hidden)" if hidden_ab else ""),
            inline=False,
        )
        embed.add_field(name="📊 Base Stats", value=stat_lines, inline=False)
        embed.add_field(name="🛡️ Type Matchups", value=matchup_text, inline=False)
        embed.add_field(name="📚 Level-Up Moves (first 10)", value=moves_text, inline=False)
        embed.set_footer(text="PokéNode • Pixel sprites via Showdown • Data via PokéAPI")

        await interaction.followup.send(embed=embed)

    @app_commands.command(name="moves", description="Show a Pokémon's full level-up moveset.")
    @app_commands.describe(pokemon="Pokémon name")
    async def moves(self, interaction: discord.Interaction, pokemon: str):
        await interaction.response.defer()

        async with aiohttp.ClientSession() as session:
            async with session.get(POKEAPI.format(pokemon.lower())) as r:
                if r.status != 200:
                    await interaction.followup.send(
                        f"❌ Couldn't find **{pokemon}**.", ephemeral=True
                    )
                    return
                data = await r.json()

        name = data["name"].capitalize()
        dex_id = data["id"]
        types_raw = [t["type"]["name"] for t in data["types"]]
        color = TYPE_COLORS.get(types_raw[0], 0x9B59B6)

        seen = {}
        for m in data["moves"]:
            for v in m["version_group_details"]:
                if v["move_learn_method"]["name"] == "level-up":
                    lvl = v["level_learned_at"]
                    mv_name = m["move"]["name"]
                    if mv_name not in seen or lvl < seen[mv_name]:
                        seen[mv_name] = lvl
        sorted_moves = sorted(seen.items(), key=lambda x: x[1])

        if not sorted_moves:
            await interaction.followup.send(f"No level-up moves found for **{name}**.", ephemeral=True)
            return

        # Discord embed field limit is 1024 chars — chunk into pages of ~20
        chunks = [sorted_moves[i:i+20] for i in range(0, len(sorted_moves), 20)]
        embed = discord.Embed(
            title=f"📚 {name}'s Full Moveset",
            color=color,
        )
        embed.set_thumbnail(url=static_pixel_sprite(dex_id))
        for i, chunk in enumerate(chunks[:3]):  # cap at 3 fields (60 moves) to stay under embed limits
            text = "\n".join(f"`Lv.{lvl:>2}` {mv.replace('-', ' ').title()}" for mv, lvl in chunk)
            embed.add_field(name=f"Moves {i*20+1}–{i*20+len(chunk)}", value=text, inline=True)
        embed.set_footer(text="PokéNode • Level-up moves only")
        await interaction.followup.send(embed=embed)

    @app_commands.command(name="cobblemon", description="Cobblemon-specific info: spawns, drops, Cobbledex notes.")
    @app_commands.describe(pokemon="Pokémon name")
    async def cobblemon(self, interaction: discord.Interaction, pokemon: str):
        await interaction.response.defer()

        async with aiohttp.ClientSession() as session:
            async with session.get(POKEAPI.format(pokemon.lower())) as r:
                if r.status != 200:
                    await interaction.followup.send(
                        f"❌ **{pokemon}** doesn't seem to be in Cobblemon yet.", ephemeral=True
                    )
                    return
                data = await r.json()

        name   = data["name"].capitalize()
        dex_id = data["id"]
        types  = [t["type"]["name"].capitalize() for t in data["types"]]
        color  = TYPE_COLORS.get(data["types"][0]["type"]["name"], 0x00BCD4)

        embed = discord.Embed(
            title=f"🟢 Cobblemon — {name}",
            description=(
                f"Types: {' / '.join(types)}\n\n"
                "Cobblemon uses real Minecraft biomes for spawns. "
                "Check the [Cobblemon Pokédex](https://cobblemon.tools/pokedex/) "
                f"for **{name}**'s exact spawn locations, drops, and catch rates."
            ),
            color=color,
        )
        embed.set_thumbnail(url=static_pixel_sprite(dex_id))
        embed.add_field(
            name="🌍 Useful Links",
            value=(
                f"[Cobblemon Wiki](https://wiki.cobblemon.com/)\n"
                f"[{name} on Cobblemon.tools](https://cobblemon.tools/pokedex/{name.lower()})\n"
                f"[Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/{name})"
            ),
            inline=False,
        )
        embed.set_footer(text="PokéNode • Cobblemon Edition")
        await interaction.followup.send(embed=embed)


async def setup(bot):
    await bot.add_cog(Pokedex(bot))