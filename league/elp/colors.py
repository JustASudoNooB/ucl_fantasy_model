"""Club colours (primary, secondary) for the badges on the web page. The badges are plain shields in
these colours with the club's three-letter code, not the clubs' crests. A club missing here gets a
neutral pair."""
from __future__ import annotations

COLORS = {
    # Premier League
    "AFC Bournemouth": ("#da291c", "#111111"), "Arsenal FC": ("#ef0107", "#ffffff"),
    "Aston Villa FC": ("#670e36", "#95bfe5"), "Brentford FC": ("#e30613", "#ffffff"),
    "Brighton & Hove Albion FC": ("#0057b8", "#ffffff"), "Chelsea FC": ("#034694", "#ffffff"),
    "Coventry City FC": ("#59cbe8", "#ffffff"), "Crystal Palace FC": ("#1b458f", "#c4122e"),
    "Everton FC": ("#003399", "#ffffff"), "Fulham FC": ("#ffffff", "#111111"),
    "Hull City AFC": ("#f5a12d", "#111111"), "Ipswich Town FC": ("#3a64a3", "#ffffff"),
    "Leeds United FC": ("#ffffff", "#1d428a"), "Liverpool FC": ("#c8102e", "#ffffff"),
    "Manchester City FC": ("#6cabdd", "#ffffff"), "Manchester United FC": ("#da291c", "#ffffff"),
    "Newcastle United FC": ("#241f20", "#ffffff"), "Nottingham Forest FC": ("#dd0000", "#ffffff"),
    "Sunderland AFC": ("#eb172b", "#ffffff"), "Tottenham Hotspur FC": ("#ffffff", "#132257"),
    "Burnley FC": ("#6c1d45", "#99d6ea"), "West Ham United FC": ("#7a263a", "#1bb1e7"),
    "Wolverhampton Wanderers FC": ("#fdb913", "#231f20"), "Leicester City FC": ("#003090", "#fdbe11"),
    "Southampton FC": ("#d71920", "#ffffff"),
    # La Liga
    "Athletic Club": ("#ee2523", "#ffffff"), "CA Osasuna": ("#d91a21", "#0a346f"),
    "Club Atlético de Madrid": ("#cb3524", "#ffffff"), "Deportivo Alavés": ("#0761af", "#ffffff"),
    "Elche CF": ("#ffffff", "#05642c"), "FC Barcelona": ("#004d98", "#a50044"),
    "Getafe CF": ("#005999", "#ffffff"), "Levante UD": ("#b4053f", "#004e9e"),
    "Málaga CF": ("#2b63ad", "#ffffff"), "RC Celta de Vigo": ("#8ac3ee", "#ffffff"),
    "RC Deportivo La Coruña": ("#1b5ba6", "#ffffff"), "RCD Espanyol de Barcelona": ("#007fc8", "#ffffff"),
    "Rayo Vallecano de Madrid": ("#ffffff", "#e53027"), "Real Betis Balompié": ("#00954c", "#ffffff"),
    "Real Madrid CF": ("#ffffff", "#febe10"), "Real Racing Club de Santander": ("#ffffff", "#007a33"),
    "Real Sociedad de Fútbol": ("#0067b1", "#ffffff"), "Sevilla FC": ("#ffffff", "#d3122b"),
    "Valencia CF": ("#ffffff", "#111111"), "Villarreal CF": ("#ffe114", "#005187"),
    "Girona FC": ("#cd2534", "#ffffff"), "RCD Mallorca": ("#e20613", "#111111"),
    "UD Las Palmas": ("#ffe400", "#0055a5"), "CD Leganés": ("#0d58a6", "#ffffff"),
    "Real Valladolid CF": ("#5d2a85", "#ffffff"), "Real Oviedo": ("#0b4e9c", "#ffffff"),
    # Bundesliga
    "1. FC Köln": ("#ffffff", "#ed1c24"), "1. FC Union Berlin": ("#eb1923", "#ffffff"),
    "1. FSV Mainz 05": ("#c3141e", "#ffffff"), "Bayer 04 Leverkusen": ("#e32221", "#111111"),
    "Borussia Dortmund": ("#fde100", "#111111"), "Borussia Mönchengladbach": ("#ffffff", "#009b48"),
    "Eintracht Frankfurt": ("#111111", "#e1000f"), "FC Augsburg": ("#ba3733", "#46714d"),
    "FC Bayern München": ("#dc052d", "#ffffff"), "FC Schalke 04": ("#004d9d", "#ffffff"),
    "Hamburger SV": ("#0a3f86", "#ffffff"), "RB Leipzig": ("#ffffff", "#dd0741"),
    "SC Freiburg": ("#d9001e", "#111111"), "SC Paderborn 07": ("#003f7d", "#111111"),
    "SV 07 Elversberg": ("#111111", "#ffffff"), "SV Werder Bremen": ("#1d9053", "#ffffff"),
    "TSG 1899 Hoffenheim": ("#1961b5", "#ffffff"), "VfB Stuttgart": ("#ffffff", "#e32219"),
    "VfL Wolfsburg": ("#65b32e", "#ffffff"), "FC St. Pauli 1910": ("#5c3a21", "#ffffff"),
    "1. FC Heidenheim 1846": ("#e2001a", "#003b79"), "VfL Bochum 1848": ("#005ca9", "#ffffff"),
    "Holstein Kiel": ("#004b93", "#ffffff"),
    # Serie A
    "AC Milan": ("#fb090b", "#111111"), "AC Monza": ("#e4002b", "#ffffff"),
    "ACF Fiorentina": ("#482e92", "#ffffff"), "AS Roma": ("#8e1f2f", "#f0bc42"),
    "Atalanta BC": ("#1e71b8", "#111111"), "Bologna FC 1909": ("#a21c26", "#1a2f48"),
    "Cagliari Calcio": ("#b6001c", "#00205b"), "Como 1907": ("#1e5ea8", "#ffffff"),
    "FC Internazionale Milano": ("#0068a8", "#111111"), "Frosinone Calcio": ("#ffdd00", "#0045a0"),
    "Genoa CFC": ("#ae1919", "#1a1b4b"), "Juventus FC": ("#111111", "#ffffff"),
    "Parma Calcio 1913": ("#ffd200", "#1b4f9c"), "SS Lazio": ("#87d8f7", "#ffffff"),
    "SSC Napoli": ("#12a0d7", "#ffffff"), "Torino FC": ("#8a1e03", "#ffffff"),
    "US Lecce": ("#ffed00", "#d41e1e"), "US Sassuolo Calcio": ("#00a752", "#111111"),
    "Udinese Calcio": ("#111111", "#ffffff"), "Venezia FC": ("#111111", "#f37021"),
    "Hellas Verona FC": ("#002f6c", "#ffd400"), "Empoli FC": ("#005ca9", "#ffffff"),
    "US Cremonese": ("#c8102e", "#a4a9ad"), "Pisa SC": ("#1c1c1c", "#0057b8"),
    # Ligue 1
    "AJ Auxerre": ("#ffffff", "#0a5ca8"), "AS Monaco FC": ("#e51b22", "#ffffff"),
    "Angers SCO": ("#111111", "#ffffff"), "ES Troyes AC": ("#1b4e9b", "#ffffff"),
    "FC Lorient": ("#f58113", "#111111"), "Le Havre AC": ("#8dc6ea", "#0b1e4b"),
    "Le Mans FC": ("#d2001f", "#f6d200"), "Lille OSC": ("#e01e13", "#20325f"),
    "OGC Nice": ("#c4161c", "#111111"), "Olympique Lyonnais": ("#ffffff", "#0b3d91"),
    "Olympique de Marseille": ("#ffffff", "#2faee0"), "Paris FC": ("#1e3c78", "#ffffff"),
    "Paris Saint-Germain FC": ("#004170", "#da291c"), "RC Strasbourg Alsace": ("#009fe3", "#ffffff"),
    "Racing Club de Lens": ("#ffe500", "#ec1c24"), "Stade Brestois 29": ("#e2001a", "#ffffff"),
    "Stade Rennais FC 1901": ("#e13327", "#111111"), "Toulouse FC": ("#6a2c91", "#ffffff"),
    "FC Nantes": ("#fcd405", "#00843d"), "Montpellier HSC": ("#00205b", "#f37021"),
    "AS Saint-Étienne": ("#009639", "#ffffff"), "Stade de Reims": ("#e2001a", "#ffffff"),
    "FC Metz": ("#7a1e3a", "#ffffff"),
}
NEUTRAL = ("#8b97a8", "#ffffff")


def colors(club: str) -> tuple[str, str]:
    return COLORS.get(club, NEUTRAL)
