"""
keep_alive.py
=============
Replaces the minimal stub with a full Flask web dashboard.
Run in a background thread so the Discord bot stays alive on Render.
"""

from flask import Flask, render_template, jsonify, request, abort
from threading import Thread
import database as db
import requests, os

app = Flask(__name__, template_folder="templates", static_folder="static")

# ── Helper: fetch Pokémon sprite from PokeAPI ────────────────────────────────
POKEAPI = "https://pokeapi.co/api/v2/pokemon/{}"

def get_sprite(name: str) -> str:
    try:
        r = requests.get(POKEAPI.format(name.lower()), timeout=4)
        if r.ok:
            data = r.json()
            return (
                data["sprites"]["other"]["official-artwork"]["front_default"]
                or data["sprites"]["front_default"]
                or ""
            )
    except Exception:
        pass
    return ""

# ── Web routes ───────────────────────────────────────────────────────────────

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/pokedex")
def pokedex_page():
    return render_template("pokedex.html")

@app.route("/league")
def league_page():
    return render_template("league.html")

@app.route("/meta")
def meta_page():
    return render_template("meta.html")

# ── API endpoints used by the frontend JS ────────────────────────────────────

@app.route("/api/pokemon/<name>")
def api_pokemon(name):
    """Proxy PokeAPI so the frontend only calls one origin."""
    try:
        r = requests.get(POKEAPI.format(name.lower()), timeout=6)
        if not r.ok:
            return jsonify({"error": "Pokémon not found"}), 404
        data = r.json()

        # Species for flavour text
        species_url = data["species"]["url"]
        sr = requests.get(species_url, timeout=6).json()
        flavor = next(
            (e["flavor_text"].replace("\n", " ").replace("\f", " ")
             for e in sr.get("flavor_text_entries", [])
             if e["language"]["name"] == "en"),
            "No description available."
        )

        types      = [t["type"]["name"] for t in data["types"]]
        abilities  = [a["ability"]["name"] for a in data["abilities"]]
        stats      = {s["stat"]["name"]: s["base_stat"] for s in data["stats"]}
        sprite     = (
            data["sprites"]["other"]["official-artwork"]["front_default"]
            or data["sprites"]["front_default"]
        )

        return jsonify({
            "id":        data["id"],
            "name":      data["name"],
            "types":     types,
            "abilities": abilities,
            "stats":     stats,
            "height":    data["height"],
            "weight":    data["weight"],
            "sprite":    sprite,
            "flavor":    flavor,
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/league")
def api_league():
    season = int(request.args.get("season", 1))
    rows   = db.get_league_standings(season=season)
    return jsonify(rows)

@app.route("/api/meta")
def api_meta():
    tier = request.args.get("tier")
    rows = db.get_meta_list(tier=tier or None)
    return jsonify(rows)

@app.route("/api/status")
def api_status():
    return jsonify({"status": "online", "bot": "PokéNode"})

# ── Render keep-alive ─────────────────────────────────────────────────────────

def run():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

def keep_alive():
    t = Thread(target=run, daemon=True)
    t.start()
