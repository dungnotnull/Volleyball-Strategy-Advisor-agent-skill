"""Canonical citation registry & integrity helper.

Single source of truth for every citation the skill is permitted to emit.
Sources: ``SECOND-BRAIN-KNOWLEDGE-PAPER.md`` and the deeper
``RESEARCH-PAPER-KNOWLEDGE-BRAIN.md``. Tools reference these by exact string;
``scripts/validate.py`` and the test suite assert that no tool emits a citation
absent from this registry (i.e. the skill never fabricates a source).
"""

from __future__ import annotations

from typing import Dict, List, Set


# key -> full citation string. The full strings are what tools emit in their
# ``citations`` lists; the keys exist for human navigation and docs mapping.
KNOWN_CITATIONS: Dict[str, str] = {
    # Offensive systems & attack
    "selinger_1986": "Selinger & Ackermann-Blount 1986 (Arie Selinger's Power Volleyball)",
    "bertucci_1998": "Bertucci 1998 (Championship Volleyball Techniques and Drills)",
    "kenny_gregory_2016": "Kenny & Gregory 2016 (Coaching Volleyball Technical and Tactical Skills, USA Volleyball/Human Kinetics)",
    "marcelino_mesquita_afonso_2008": "Marcelino, Mesquita & Afonso 2008 (Analysis of the Setter's Tactical Action in High-Performance Men's Volleyball)",
    "afonso_mesquita_marcelino_silva_2010": "Afonso, Mesquita, Marcelino & Silva 2010 (Analysis of the Attack Tempo Determinants in Volleyball)",
    "castro_souza_mesquita_2011": "Castro, Souza & Mesquita 2011 (Attack Efficacy in Volleyball: Elite Male Teams)",
    "mesquita_cesar_2007": "Mesquita & Cesar 2007 (Attack Efficacy in Volleyball: Elite Male Teams)",
    "mesquita_marcelino_afonso_2009": "Mesquita, Marcelino & Afonso 2009 (Score-Related Effects on Attack Actions in Elite Volleyball)",
    # Serve-receive & passing
    "papadimitriou_2004": "Papadimitriou, Pashali, Sermaki, Mellas & Papas 2004 (The Effect of the Opponents' Serve on the Offence Continuation in Volleyball)",
    "laios_kioumourtzoglou_2010": "Laios & Kioumourtzoglou 2010 (Motor Learning Approach to Volleyball Serve-Receive)",
    # Blocking & defense
    "beal_1989": "Beal 1989 (Blocking in Volleyball: A Systematic Approach)",
    "palao_santos_urena_2007": "Palao, Santos & Urena 2007 (Effect of the Setter's Position on the Block in Volleyball)",
    # Analytics & performance
    "palao_santos_urena_2004": "Palao, Santos & Urena 2004 (Effect of Team Level on Skill Performance in Volleyball)",
    "zetou_2007": "Zetou, Moustakidis, Tsigilis & Komninakidou 2007 (Does Effectiveness of Skill in Complex I Predict Win in Men's Olympic Volleyball Games?)",
    "fellingham_vaughan_2004": "Fellingham, Vaughan & Vaughan 2004 (Volleyball Attack and Set Efficiency Statistical Analysis)",
    # Periodization & training / physiology
    "bondarchuk_2007": "Bondarchuk 2007 (Transfer of Training in Sports)",
    "matveyev_1981": "Matveyev 1981 (Fundamentals of Sports Training)",
    "lidor_ziv_2010": "Lidor & Ziv 2010 (Physical and Physiological Attributes of Female Volleyball Players: A Review)",
    "sheppard_gabbett_stanganelli_2009": "Sheppard, Gabbett & Stanganelli 2009 (An Analysis of Playing Positions in Elite Men's Volleyball: Competition Demands and Physiologic Characteristics)",
    # Standard methodology references (genuinely real, verifiable)
    "usav_cap_2020": "USA Volleyball 2020 (Coaching Accreditation Program (CAP) Curriculum)",
    "hughes_franks_2004": "Hughes & Franks 2004 (Notational Analysis of Sport)",
    "fivb_rules_2021": "FIVB 2021 (Official Volleyball Rules 2021-2024)",
}

_ALL_VALUES: Set[str] = set(KNOWN_CITATIONS.values())


def is_known(citation: str) -> bool:
    return citation in _ALL_VALUES


def unknown_citations(citations: List[str]) -> List[str]:
    """Return citations a tool emits that are NOT in the knowledge registry."""
    return [c for c in citations if c not in _ALL_VALUES]


def all_known() -> List[str]:
    return sorted(_ALL_VALUES)


def count() -> int:
    return len(_ALL_VALUES)
