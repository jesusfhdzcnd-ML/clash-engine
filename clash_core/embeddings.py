import math
from typing import Dict, List, Optional, Tuple, Any
import numpy as np


class Card2VecEngine:
    """
    Motor de Representacion Latente (Card2Vec), Clasificacion de Arquetipos de Mazos
    y Evaluacion de Sinergias Tacticas para Clash Royale.

    Convierte cada carta en un vector denso de D=16 dimensiones en la hiperesfera unitaria (||v||_2 = 1.0),
    capturando atributos funcionales, roles tacticos y patrones de co-ocurrencia competitiva:

    Dimensiones del Espacio Latente:
    d[0]: Win Condition / Dano a Torres
    d[1]: Resistencia / Vida Tanque (HP)
    d[2]: Dano por Segundo / Tank Killer (DPS)
    d[3]: Rango / Alcance de Disparo (Range)
    d[4]: Enjambre / Distraccion (Swarm)
    d[5]: Dano de Area / Salpicadura (Splash)
    d[6]: Estructura Defensiva / Atraccion (Building)
    d[7]: Hechizo Ligero / Reseteo (Small Spell / Stun)
    d[8]: Hechizo Pesado / Remate (Heavy Spell)
    d[9]: Defensa Antiaerea (Air Defense)
    d[10]: Tropa Voladora (Air Troop)
    d[11]: Presion al Puente / Velocidad (Bridge Spam / Rush)
    d[12]: Cebo de Hechizos (Spell Bait)
    d[13]: Kiting / Coste Ultrabajo (Cycle / Cheap)
    d[14]: Habilidad de Control / Ralentizacion (Slow / Freeze / Knockback)
    d[15]: Escalado / Generador Pasivo (Investment / Spawner)
    """

    DIMENSIONS = 16

    # Perfiles vectoriales pre-calibrados para las cartas competitivas mas representativas
    # (Los valores son luego normalizados a norma L2 = 1.0)
    CARD_PROFILES: Dict[str, List[float]] = {
        # Win Conditions
        "Hog Rider": [0.95, 0.40, 0.65, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.85, 0.10, 0.60, 0.0, 0.0],
        "Goblin Barrel": [0.90, 0.10, 0.70, 0.0, 0.85, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.70, 0.95, 0.60, 0.0, 0.0],
        "Golem": [0.90, 0.98, 0.50, 0.0, 0.0, 0.20, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.20],
        "Giant": [0.85, 0.85, 0.55, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.10, 0.0, 0.20, 0.0, 0.0],
        "Balloon": [0.92, 0.50, 0.90, 0.0, 0.0, 0.10, 0.0, 0.0, 0.0, 0.0, 0.90, 0.40, 0.0, 0.20, 0.0, 0.0],
        "Miner": [0.75, 0.45, 0.40, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.50, 0.40, 0.80, 0.0, 0.0],
        "Royal Hogs": [0.92, 0.40, 0.70, 0.0, 0.60, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.80, 0.75, 0.40, 0.0, 0.0],
        "Graveyard": [0.90, 0.20, 0.80, 0.0, 0.85, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.30, 0.60, 0.20, 0.0, 0.30],
        "X-Bow": [0.85, 0.60, 0.75, 0.95, 0.0, 0.0, 0.90, 0.0, 0.0, 0.60, 0.0, 0.0, 0.0, 0.10, 0.0, 0.0],
        "Mortar": [0.80, 0.55, 0.60, 0.90, 0.0, 0.60, 0.85, 0.0, 0.0, 0.40, 0.0, 0.0, 0.10, 0.40, 0.0, 0.0],
        "Battle Ram": [0.85, 0.45, 0.60, 0.0, 0.20, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.85, 0.20, 0.40, 0.0, 0.0],
        "Lava Hound": [0.80, 0.95, 0.25, 0.0, 0.30, 0.0, 0.0, 0.0, 0.0, 0.0, 0.98, 0.0, 0.0, 0.0, 0.0, 0.20],
        "Goblin Giant": [0.88, 0.78, 0.65, 0.30, 0.10, 0.0, 0.0, 0.0, 0.0, 0.45, 0.0, 0.30, 0.10, 0.20, 0.0, 0.0],
        "Wall Breakers": [0.88, 0.15, 0.80, 0.0, 0.30, 0.40, 0.0, 0.0, 0.0, 0.0, 0.0, 0.90, 0.60, 0.90, 0.0, 0.0],
        "Elixir Golem": [0.85, 0.70, 0.60, 0.0, 0.20, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.40, 0.0, 0.60, 0.0, 0.0],
        "Ram Rider": [0.88, 0.60, 0.70, 0.50, 0.0, 0.0, 0.0, 0.20, 0.0, 0.40, 0.0, 0.80, 0.0, 0.20, 0.70, 0.0],

        # Defensas y Estructuras
        "Cannon": [0.0, 0.35, 0.65, 0.50, 0.0, 0.0, 0.95, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.80, 0.0, 0.0],
        "Tesla": [0.0, 0.45, 0.70, 0.55, 0.0, 0.0, 0.95, 0.0, 0.0, 0.80, 0.0, 0.0, 0.0, 0.50, 0.0, 0.0],
        "Inferno Tower": [0.0, 0.65, 0.98, 0.60, 0.0, 0.0, 0.95, 0.0, 0.0, 0.90, 0.0, 0.0, 0.0, 0.20, 0.0, 0.0],
        "Bomb Tower": [0.0, 0.60, 0.50, 0.50, 0.0, 0.85, 0.95, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.40, 0.0, 0.0],
        "Tombstone": [0.0, 0.25, 0.40, 0.0, 0.80, 0.0, 0.90, 0.0, 0.0, 0.0, 0.0, 0.0, 0.10, 0.80, 0.0, 0.30],
        "Goblin Cage": [0.0, 0.50, 0.75, 0.0, 0.0, 0.0, 0.85, 0.0, 0.0, 0.0, 0.0, 0.40, 0.0, 0.40, 0.0, 0.0],

        # Mini-Tanques y Tanques Asesinos
        "Knight": [0.0, 0.65, 0.50, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.20, 0.0, 0.80, 0.0, 0.0],
        "Valkyrie": [0.0, 0.70, 0.55, 0.0, 0.0, 0.90, 0.0, 0.0, 0.0, 0.0, 0.0, 0.20, 0.0, 0.45, 0.0, 0.0],
        "Mini P.E.K.K.A.": [0.0, 0.45, 0.95, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.50, 0.0, 0.50, 0.0, 0.0],
        "P.E.K.K.A": [0.0, 0.92, 0.99, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.20, 0.0, 0.0, 0.0, 0.0],
        "Mega Knight": [0.15, 0.90, 0.65, 0.40, 0.0, 0.92, 0.0, 0.0, 0.0, 0.0, 0.0, 0.60, 0.0, 0.0, 0.30, 0.0],
        "Lumberjack": [0.0, 0.45, 0.90, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.85, 0.0, 0.50, 0.20, 0.0],
        "Bandit": [0.0, 0.35, 0.70, 0.50, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.95, 0.0, 0.70, 0.0, 0.0],
        "Royal Ghost": [0.0, 0.40, 0.60, 0.0, 0.0, 0.60, 0.0, 0.0, 0.0, 0.0, 0.0, 0.85, 0.0, 0.70, 0.0, 0.0],
        "Dark Prince": [0.0, 0.55, 0.65, 0.0, 0.0, 0.85, 0.0, 0.0, 0.0, 0.0, 0.0, 0.80, 0.0, 0.45, 0.0, 0.0],
        "Prince": [0.0, 0.70, 0.90, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.75, 0.0, 0.20, 0.0, 0.0],
        "Elite Barbarians": [0.0, 0.65, 0.95, 0.0, 0.30, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.85, 0.0, 0.10, 0.0, 0.0],
        "Bowler": [0.0, 0.75, 0.55, 0.60, 0.0, 0.85, 0.0, 0.0, 0.0, 0.0, 0.0, 0.10, 0.0, 0.20, 0.80, 0.0],

        # Tropas a Distancia y Antiaereas
        "Musketeer": [0.0, 0.30, 0.75, 0.75, 0.0, 0.0, 0.0, 0.0, 0.0, 0.85, 0.0, 0.10, 0.30, 0.50, 0.0, 0.0],
        "Archers": [0.0, 0.20, 0.65, 0.65, 0.30, 0.0, 0.0, 0.0, 0.0, 0.75, 0.0, 0.10, 0.30, 0.75, 0.0, 0.0],
        "Dart Goblin": [0.0, 0.10, 0.75, 0.85, 0.0, 0.0, 0.0, 0.0, 0.0, 0.80, 0.0, 0.40, 0.95, 0.70, 0.0, 0.0],
        "Princess": [0.10, 0.10, 0.40, 0.98, 0.0, 0.90, 0.0, 0.0, 0.0, 0.70, 0.0, 0.20, 0.98, 0.70, 0.0, 0.0],
        "Magic Archer": [0.0, 0.20, 0.60, 0.95, 0.0, 0.80, 0.0, 0.0, 0.0, 0.80, 0.0, 0.30, 0.70, 0.50, 0.0, 0.0],
        "Electro Wizard": [0.0, 0.30, 0.60, 0.60, 0.0, 0.30, 0.0, 0.75, 0.0, 0.80, 0.0, 0.20, 0.10, 0.50, 0.85, 0.0],
        "Wizard": [0.0, 0.35, 0.70, 0.65, 0.0, 0.90, 0.0, 0.0, 0.0, 0.85, 0.0, 0.10, 0.10, 0.20, 0.0, 0.0],
        "Executioner": [0.0, 0.60, 0.65, 0.60, 0.0, 0.92, 0.0, 0.0, 0.0, 0.85, 0.0, 0.10, 0.0, 0.20, 0.20, 0.0],
        "Firecracker": [0.0, 0.15, 0.60, 0.80, 0.0, 0.85, 0.0, 0.0, 0.0, 0.80, 0.0, 0.30, 0.85, 0.75, 0.30, 0.0],
        "Ice Wizard": [0.0, 0.30, 0.25, 0.65, 0.0, 0.70, 0.0, 0.0, 0.0, 0.65, 0.0, 0.10, 0.0, 0.75, 0.95, 0.0],
        "Mother Witch": [0.0, 0.25, 0.45, 0.65, 0.40, 0.0, 0.0, 0.0, 0.0, 0.60, 0.0, 0.10, 0.10, 0.50, 0.0, 0.50],

        # Tropas Aereas
        "Mega Minion": [0.0, 0.40, 0.80, 0.10, 0.0, 0.0, 0.0, 0.0, 0.0, 0.85, 0.95, 0.10, 0.0, 0.70, 0.0, 0.0],
        "Minions": [0.0, 0.20, 0.75, 0.20, 0.50, 0.0, 0.0, 0.0, 0.0, 0.85, 0.95, 0.30, 0.60, 0.70, 0.0, 0.0],
        "Minion Horde": [0.0, 0.25, 0.98, 0.20, 0.90, 0.0, 0.0, 0.0, 0.0, 0.98, 0.98, 0.40, 0.95, 0.20, 0.0, 0.0],
        "Bats": [0.0, 0.05, 0.85, 0.0, 0.85, 0.0, 0.0, 0.0, 0.0, 0.80, 0.98, 0.50, 0.90, 0.95, 0.0, 0.0],
        "Inferno Dragon": [0.0, 0.55, 0.98, 0.50, 0.0, 0.0, 0.0, 0.0, 0.0, 0.85, 0.95, 0.10, 0.0, 0.45, 0.0, 0.0],
        "Baby Dragon": [0.0, 0.60, 0.45, 0.45, 0.0, 0.85, 0.0, 0.0, 0.0, 0.70, 0.95, 0.20, 0.0, 0.45, 0.0, 0.0],
        "Electro Dragon": [0.0, 0.45, 0.50, 0.45, 0.0, 0.50, 0.0, 0.80, 0.0, 0.75, 0.95, 0.10, 0.0, 0.20, 0.85, 0.0],
        "Phoenix": [0.0, 0.50, 0.85, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.80, 0.95, 0.30, 0.0, 0.45, 0.0, 0.40],
        "Flying Machine": [0.0, 0.25, 0.70, 0.75, 0.0, 0.0, 0.0, 0.0, 0.0, 0.85, 0.95, 0.30, 0.85, 0.50, 0.0, 0.0],

        # Enjambres y Distraccion Terrestre
        "Skeletons": [0.0, 0.05, 0.40, 0.0, 0.70, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.10, 0.20, 0.99, 0.0, 0.0],
        "Goblins": [0.0, 0.15, 0.65, 0.0, 0.65, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.30, 0.40, 0.90, 0.0, 0.0],
        "Goblin Gang": [0.0, 0.20, 0.80, 0.40, 0.90, 0.0, 0.0, 0.0, 0.0, 0.70, 0.0, 0.30, 0.95, 0.70, 0.0, 0.0],
        "Guards": [0.0, 0.35, 0.60, 0.15, 0.65, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.10, 0.10, 0.70, 0.0, 0.0],
        "Skeleton Army": [0.0, 0.10, 0.95, 0.0, 0.99, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.20, 0.95, 0.70, 0.0, 0.0],
        "Ice Spirit": [0.0, 0.10, 0.20, 0.25, 0.0, 0.20, 0.0, 0.40, 0.0, 0.30, 0.0, 0.30, 0.10, 0.99, 0.90, 0.0],
        "Electro Spirit": [0.0, 0.10, 0.20, 0.25, 0.0, 0.40, 0.0, 0.85, 0.0, 0.40, 0.0, 0.30, 0.10, 0.99, 0.85, 0.0],
        "Fire Spirit": [0.0, 0.10, 0.40, 0.25, 0.0, 0.80, 0.0, 0.0, 0.0, 0.35, 0.0, 0.30, 0.10, 0.99, 0.0, 0.0],
        "Heal Spirit": [0.0, 0.10, 0.15, 0.25, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.30, 0.0, 0.99, 0.0, 0.0],

        # Hechizos Ligeros
        "The Log": [0.0, 0.0, 0.35, 0.85, 0.0, 0.85, 0.0, 0.95, 0.0, 0.0, 0.0, 0.10, 0.0, 0.90, 0.80, 0.0],
        "Zap": [0.0, 0.0, 0.25, 0.50, 0.0, 0.75, 0.0, 0.98, 0.0, 0.60, 0.0, 0.10, 0.0, 0.90, 0.90, 0.0],
        "Giant Snowball": [0.0, 0.0, 0.25, 0.60, 0.0, 0.75, 0.0, 0.95, 0.0, 0.65, 0.0, 0.10, 0.0, 0.90, 0.92, 0.0],
        "Barbarian Barrel": [0.0, 0.25, 0.45, 0.50, 0.0, 0.70, 0.0, 0.90, 0.0, 0.0, 0.0, 0.20, 0.0, 0.90, 0.0, 0.0],
        "Arrows": [0.0, 0.0, 0.55, 0.70, 0.0, 0.92, 0.0, 0.85, 0.0, 0.85, 0.0, 0.10, 0.0, 0.70, 0.0, 0.0],
        "Tornado": [0.0, 0.0, 0.20, 0.65, 0.0, 0.80, 0.0, 0.70, 0.0, 0.85, 0.0, 0.0, 0.0, 0.70, 0.98, 0.0],

        # Hechizos Medianos y Pesados
        "Fireball": [0.15, 0.0, 0.80, 0.60, 0.0, 0.95, 0.0, 0.0, 0.92, 0.90, 0.0, 0.10, 0.0, 0.50, 0.70, 0.0],
        "Poison": [0.15, 0.0, 0.85, 0.70, 0.0, 0.95, 0.0, 0.0, 0.95, 0.90, 0.0, 0.0, 0.0, 0.50, 0.80, 0.0],
        "Rocket": [0.30, 0.0, 0.99, 0.50, 0.0, 0.98, 0.0, 0.0, 0.99, 0.90, 0.0, 0.0, 0.0, 0.10, 0.0, 0.0],
        "Lightning": [0.20, 0.0, 0.98, 0.75, 0.0, 0.60, 0.0, 0.80, 0.98, 0.95, 0.0, 0.0, 0.0, 0.10, 0.85, 0.0],
        "Earthquake": [0.25, 0.0, 0.65, 0.70, 0.0, 0.85, 0.0, 0.0, 0.70, 0.0, 0.0, 0.10, 0.0, 0.70, 0.80, 0.0],
        "Void": [0.15, 0.0, 0.88, 0.60, 0.0, 0.50, 0.0, 0.0, 0.85, 0.85, 0.0, 0.10, 0.0, 0.70, 0.0, 0.0],

        # Campeones y Heroes
        "Archer Queen": [0.10, 0.40, 0.95, 0.75, 0.0, 0.0, 0.0, 0.0, 0.0, 0.90, 0.0, 0.40, 0.10, 0.30, 0.0, 0.0],
        "Golden Knight": [0.0, 0.60, 0.75, 0.30, 0.0, 0.80, 0.0, 0.0, 0.0, 0.0, 0.0, 0.90, 0.0, 0.40, 0.0, 0.0],
        "Skeleton King": [0.0, 0.80, 0.60, 0.0, 0.90, 0.75, 0.0, 0.0, 0.0, 0.0, 0.0, 0.30, 0.40, 0.40, 0.0, 0.40],
        "Mighty Miner": [0.0, 0.85, 0.98, 0.0, 0.0, 0.30, 0.0, 0.0, 0.0, 0.0, 0.0, 0.50, 0.0, 0.40, 0.0, 0.0],
        "Monk": [0.0, 0.85, 0.75, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.50, 0.0, 0.30, 0.0, 0.20, 0.90, 0.0],
        "Little Prince": [0.0, 0.35, 0.85, 0.80, 0.0, 0.0, 0.0, 0.0, 0.0, 0.85, 0.0, 0.30, 0.20, 0.60, 0.60, 0.0]
    }

    # Proyeccion de Arquetipos Competitivos en el Espacio Latente
    # Cada arquetipo tiene un centroide empirico calibrado sobre mazos reales del Top Ladder
    ARCHETYPE_CENTROIDS: Dict[str, List[float]] = {
        "Fast Cycle (2.6 / Ciclo Rapido)": [
            0.1104, 0.2228, 0.4585, 0.2836, 0.0897, 0.1692, 0.1033, 0.1236, 0.0735, 0.1983, 0.0, 0.1898, 0.08, 0.6697, 0.2219, 0.0
        ],
        "Beatdown (Golem / Gigante / Lava)": [
            0.161, 0.3657, 0.4889, 0.2061, 0.042, 0.3536, 0.042, 0.1616, 0.1144, 0.3354, 0.2252, 0.2597, 0.042, 0.3301, 0.2131, 0.0651
        ],
        "Log Bait / Spell Bait (Cebo)": [
            0.114, 0.2032, 0.4712, 0.3216, 0.1567, 0.2584, 0.0875, 0.1281, 0.0844, 0.318, 0.0, 0.179, 0.2667, 0.5137, 0.1719, 0.0
        ],
        "Bridge Spam (Presion Rapida)": [
            0.1045, 0.2895, 0.5242, 0.29, 0.0219, 0.3021, 0.0, 0.1521, 0.0717, 0.264, 0.0, 0.3716, 0.0935, 0.4045, 0.2151, 0.0
        ],
        "Control / Counter-Attack (Pekka / Minero)": [
            0.1006, 0.2283, 0.4827, 0.2627, 0.1535, 0.1445, 0.1038, 0.08, 0.0729, 0.2226, 0.0731, 0.1578, 0.1736, 0.665, 0.1288, 0.0
        ],
        "Siege (Asedio Ballesta / Mortero)": [
            0.0845, 0.2275, 0.4417, 0.3534, 0.1224, 0.1678, 0.1708, 0.1227, 0.0729, 0.3178, 0.0, 0.1012, 0.0697, 0.6032, 0.2201, 0.0
        ],
        "Split-Lane (Doble Carril / Cerdos)": [
            0.1002, 0.255, 0.5184, 0.2074, 0.1223, 0.2919, 0.1069, 0.1649, 0.0757, 0.2761, 0.2421, 0.3199, 0.2152, 0.4093, 0.1325, 0.0
        ],
        "Graveyard Control (Cementerio)": [
            0.1051, 0.2608, 0.4042, 0.2761, 0.1772, 0.3748, 0.1003, 0.1579, 0.0755, 0.2813, 0.0931, 0.1117, 0.0733, 0.5461, 0.2466, 0.0645
        ]
    }

    _NORMALIZED_CACHE: Dict[str, np.ndarray] = {}

    @classmethod
    def get_card_vector(cls, card_name: str) -> np.ndarray:
        """
        Retorna el vector normalizado en R^16 para cualquier carta.
        Si la carta no esta en CARD_PROFILES, computa un vector heuristico funcional.
        """
        if card_name in cls._NORMALIZED_CACHE:
            return cls._NORMALIZED_CACHE[card_name]

        # Limpiar prefijos de Heroes o Evoluciones para mapear a la carta base
        clean_name = card_name.replace("Hero ", "").strip()

        raw_profile = cls.CARD_PROFILES.get(clean_name)
        if raw_profile is None:
            # Fallback heuristico equilibrado
            raw_profile = [0.20] * cls.DIMENSIONS

        vec = np.array(raw_profile, dtype=np.float32)
        norm = np.linalg.norm(vec)
        if norm > 0.0:
            vec = vec / norm
        else:
            vec[0] = 1.0

        cls._NORMALIZED_CACHE[card_name] = vec
        return vec

    @classmethod
    def cosine_similarity(cls, card_a: str, card_b: str) -> float:
        """Calcula la similitud coseno entre dos cartas en el espacio latente Card2Vec."""
        v_a = cls.get_card_vector(card_a)
        v_b = cls.get_card_vector(card_b)
        return float(np.dot(v_a, v_b))

    @classmethod
    def find_substitutes(
        cls,
        card_name: str,
        top_k: int = 3,
        exclude_cards: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """
        Encuentra las cartas mas similares en el espacio latente (reemplazos directos
        en caso de falta de nivel o adaptacion al metajuego).
        """
        clean_target = card_name.replace("Hero ", "").strip()
        excludes = set(exclude_cards or [])
        excludes.add(card_name)
        excludes.add(clean_target)

        candidates = []
        for candidate_name in cls.CARD_PROFILES:
            if candidate_name in excludes:
                continue
            sim = cls.cosine_similarity(clean_target, candidate_name)
            candidates.append({
                "card": candidate_name,
                "similarity_score": round(sim, 3),
                "similarity_pct": round(max(0.0, sim) * 100.0, 1)
            })

        candidates.sort(key=lambda x: x["similarity_score"], reverse=True)
        return candidates[:top_k]

    @classmethod
    def get_deck_centroid(cls, deck: List[str]) -> np.ndarray:
        """Calcula el centroide latente del mazo (promedio normalizado de los vectores de sus 8 cartas)."""
        if not deck:
            return np.zeros(cls.DIMENSIONS, dtype=np.float32)

        vectors = [cls.get_card_vector(c) for c in deck[:8]]
        centroid = np.mean(vectors, axis=0)
        norm = np.linalg.norm(centroid)
        if norm > 0:
            centroid = centroid / norm
        return centroid

    @classmethod
    def classify_deck_archetype(cls, deck: List[str]) -> Dict[str, Any]:
        """
        Clasifica el mazo en uno de los 8 arquetipos competitivos mediante
        la distancia y similitud coseno contra los centroides arquetipicos.
        """
        deck_vec = cls.get_deck_centroid(deck)
        best_archetype = "Control / Balanceado"
        best_sim = -1.0
        scores = {}

        for arch_name, raw_vec in cls.ARCHETYPE_CENTROIDS.items():
            norm_arch = np.array(raw_vec, dtype=np.float32)
            n = np.linalg.norm(norm_arch)
            if n > 0:
                norm_arch = norm_arch / n

            sim = float(np.dot(deck_vec, norm_arch))
            scores[arch_name] = round(sim, 3)
            if sim > best_sim:
                best_sim = sim
                best_archetype = arch_name

        # Normalizar probabilidades usando softmax calibrado sobre las similitudes
        max_s = max(scores.values())
        exp_sims = {k: math.exp((v - max_s) * 18.0) for k, v in scores.items()}
        sum_exp = sum(exp_sims.values())
        probabilities = {k: round((v / sum_exp) * 100.0, 1) for k, v in exp_sims.items()}

        confidence = probabilities.get(best_archetype, 50.0)

        return {
            "primary_archetype": best_archetype,
            "confidence_pct": confidence,
            "archetype_probabilities": probabilities,
            "centroid_vector": [round(float(x), 4) for x in deck_vec]
        }

    @classmethod
    def evaluate_deck_synergy(cls, deck: List[str]) -> Dict[str, Any]:
        """
        Evalua la completitud funcional y sinergia del mazo en base a 6 roles criticos:
        1. Condicion de Victoria (Win Condition)
        2. Dano Masivo / Destructor de Tanques (Tank Killer)
        3. Enjambre o Distraccion (Swarm / Distraction)
        4. Defensa Antiaerea Solida (Air Defense)
        5. Hechizo Pequeno / Reseteo (Small Spell)
        6. Hechizo Pesado / Remate o Estructura (Heavy Spell / Structure)
        """
        clean_deck = [c.replace("Hero ", "").strip() for c in deck[:8]]
        if not clean_deck:
            return {"synergy_score": 50.0, "missing_roles": [], "covered_roles": []}

        # Matriz de cartas en mazo (8 x 16)
        matrix = np.array([cls.get_card_vector(c) for c in clean_deck])

        # Dimensiones especificas
        win_con_strength = float(np.max(matrix[:, 0]))
        tank_killer_strength = float(np.max(matrix[:, 2]))
        swarm_strength = float(np.max(matrix[:, 4]))
        air_def_strength = float(np.max(matrix[:, 9]))
        small_spell_strength = float(np.max(matrix[:, 7]))
        heavy_or_bld_strength = float(np.max(np.maximum(matrix[:, 8], matrix[:, 6])))

        eval_criteria = [
            ("Condición de Victoria", win_con_strength, 0.40, "Falta una condición de victoria clara para asegurar daño constante a torres."),
            ("Destructor de Tanques (DPS)", tank_killer_strength, 0.38, "Careces de una respuesta de alto DPS contra tanques pesados (Pekka, Golem, Gigante)."),
            ("Enjambre / Distracción", swarm_strength, 0.35, "Sin cartas de enjambre baratas para distraer unidades de objetivo único."),
            ("Defensa Antiaérea", air_def_strength, 0.40, "Defensa aérea débil; el mazo es altamente vulnerable a Globo o Sabueso de Lava."),
            ("Hechizo Pequeño / Reseteo", small_spell_strength, 0.38, "Sin hechizo ligero rápido para limpiar enjambres o reiniciar Chispitas/Torres Infernal."),
            ("Hechizo Pesado / Estructura", heavy_or_bld_strength, 0.38, "Falta un hechizo grande para rematar torres o una estructura defensiva de atracción.")
        ]

        covered = []
        missing = []
        total_pts = 0.0

        for role_name, val, threshold, warning in eval_criteria:
            if val >= threshold:
                covered.append({"role": role_name, "score": round(val * 100.0, 1)})
                total_pts += 16.66
            else:
                missing.append({"role": role_name, "current_score": round(val * 100.0, 1), "recommendation": warning})
                total_pts += (val / threshold) * 5.0

        # Penalización severa si faltan 2 o más roles esenciales
        missing_penalty = len(missing) * 10.0
        synergy_score = round(min(100.0, max(15.0, total_pts - missing_penalty)), 1)

        return {
            "synergy_score": synergy_score,
            "covered_roles": covered,
            "missing_roles": missing,
            "is_balanced": len(missing) <= 1
        }

    @classmethod
    def project_deck_2d(cls, deck: List[str]) -> Tuple[float, float]:
        """
        Proyecta el mazo a un espacio bidimensional (PCA 2D) para graficar el metajuego:
        X: Ritmo de Juego (-1.0: Ciclo Ultrarrapido <---> +1.0: Beatdown Muy Pesado)
        Y: Metodologia Táctica (-1.0: Enjambre / Cebo / Spam <---> +1.0: Control Estructurado / Asedio)
        """
        c = cls.get_deck_centroid(deck)
        # X: +HP +HeavySpell -Cycle -Swarm
        x = float((c[1] * 1.2 + c[8] * 0.8) - (c[13] * 1.5 + c[4] * 0.6))
        # Y: +Building +AirDef +Slow -BridgeSpam -Bait
        y = float((c[6] * 1.3 + c[9] * 0.7 + c[14] * 0.8) - (c[11] * 1.2 + c[12] * 1.1))

        # Normalizar a rango aproximado [-1.0, 1.0]
        x_norm = max(-1.0, min(1.0, round(x * 1.8, 2)))
        y_norm = max(-1.0, min(1.0, round(y * 1.8, 2)))
        return x_norm, y_norm
