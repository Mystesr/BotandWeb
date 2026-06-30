"""cogs/fun.py — Fun, low-stakes commands."""

import discord
from discord.ext import commands
from discord import app_commands
import random

WHO_QUOTES = [
    "Is it a bird? Is it a plane? No, it's {pokemon}!",
    "{pokemon} appears, ready to battle!",
    "A wild {pokemon} jumps out of the tall grass!",
]

EIGHT_BALL_RESPONSES = [
    "It is certain.", "Without a doubt.", "Yes, definitely.",
    "Ask again later.", "Cannot predict now.", "Don't count on it.",
    "My sources say no.", "Very doubtful.", "Signs point to yes.",
]

POKEMON_NAMES = [
    "pikachu", "charizard", "bulbasaur", "squirtle", "eevee", "snorlax",
    "gengar", "mewtwo", "gyarados", "lucario", "garchomp", "tyranitar",
]


class Fun(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="whosthatpokemon", description="Guess the silhouette! (text-based mini game)")
    async def whos_that(self, interaction: discord.Interaction):
        pokemon = random.choice(POKEMON_NAMES)
        quote = random.choice(WHO_QUOTES).format(pokemon="???")

        embed = discord.Embed(
            title="🔍 Who's That Pokémon?",
            description=quote + "\n\nReply with the name to guess!",
            color=0x9B59B6,
        )
        embed.set_thumbnail(
            url=f"https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork/{self._dex_num(pokemon)}.png"
        )
        await interaction.response.send_message(embed=embed)

        def check(m):
            return m.channel == interaction.channel and m.content.lower() == pokemon

        try:
            msg = await self.bot.wait_for("message", check=check, timeout=20.0)
            await interaction.followup.send(f"🎉 Correct, {msg.author.mention}! It was **{pokemon.capitalize()}**!")
        except Exception:
            await interaction.followup.send(f"⏰ Time's up! It was **{pokemon.capitalize()}**.")

    @staticmethod
    def _dex_num(name: str) -> int:
        # Minimal hardcoded mapping for the silhouette game
        mapping = {
            "pikachu": 25, "charizard": 6, "bulbasaur": 1, "squirtle": 7,
            "eevee": 133, "snorlax": 143, "gengar": 94, "mewtwo": 150,
            "gyarados": 130, "lucario": 448, "garchomp": 445, "tyranitar": 248,
        }
        return mapping.get(name, 1)

    @app_commands.command(name="8ball", description="Ask the Magic 8-Ball a question.")
    @app_commands.describe(question="Your question")
    async def eight_ball(self, interaction: discord.Interaction, question: str):
        answer = random.choice(EIGHT_BALL_RESPONSES)
        embed = discord.Embed(
            title="🎱 Magic 8-Ball",
            description=f"**Q:** {question}\n**A:** {answer}",
            color=0x2C3E50,
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="coinflip", description="Flip a PokéCoin.")
    async def coinflip(self, interaction: discord.Interaction):
        result = random.choice(["Heads", "Tails"])
        await interaction.response.send_message(f"🪙 The coin landed on **{result}**!")


async def setup(bot):
    await bot.add_cog(Fun(bot))
