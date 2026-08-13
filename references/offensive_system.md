# Offensive-System Reference - 5-1, 6-2, 4-2 Rotation Systems

> Methodology: Offensive-system theory (5-1 vs 6-2 vs 4-2 rotation systems)
> Supports tool: `offensive_system`

## Operational principles (extracted from knowledge base)

### 5-1 system
- A **5-1** uses a single setter who runs all six rotations, giving maximum
  setter-hitter chemistry and the highest attack-tempo ceiling (Selinger 1986;
  Kenny & Gregory 2016).
- It demands an elite, durable setter because one player carries the entire
  setting load; substitution flexibility is low (Selinger 1986).
- Three front-row attackers are available each rotation; the back-row setter
  in rotations 1-3 enables a 1st-step middle quick from the back (USA Volleyball CAP 2020).

### 6-2 system
- A **6-2** uses two setters; the back-row setter sets, so all three front-row
  players are always hitters, maximising offensive diversity (six attackers)
  (Kenny & Gregory 2016; Castro, Souza & Mesquita 2011).
- Substitution flexibility is high; the setter who rotates to the back row
  sets, and the front-row setter becomes an attacker.
- Two setters share load and can be rested, but setter consistency is lower
  than 5-1 (Afonso et al. 2010).

### 4-2 system
- A **4-2** uses two setters who set only when in the front row, yielding only
  four attackers and a slower tempo; it suits youth/development teams
  (Kenny & Gregory 2016; USA Volleyball CAP 2020).
- Lower technical demand on setters; simpler transitions; limited attacking
  options in the back-row setter rotations.

### Attack-tempo determinants
- Attack tempo (1st-step quick, 2nd-step, 3rd-step high) is a decisive
  determinant of attack efficacy and is gated by setter-hitter chemistry and
  the chosen system (Afonso et al. 2010; Castro, Souza & Mesquita 2011).
- Positional demands differ by system; elite pin hitters and middles have
  distinct competition demands that should inform system selection
  (Sheppard, Gabbett & Stanganelli 2009).

## Selection criteria (used by the `offensive_system` tool MCDA model)
- `setter_consistency` - chemistry/tempo ceiling from one setter (5-1 high).
- `offensive_diversity` - number and variety of attacking options (6-2 high).
- `hitter_load_balance` - distribution of attacking load.
- `tempo_capability` - capacity to run fast attack tempo.
- `substitution_flexibility` - roster rotation / substitution options.
- `setter_demand_avoid` - inverse of the elite-setter demand.

## Checklist for designing an offensive system
1. Confirm setters available (1 vs 2) - gates feasibility of 6-2/4-2.
2. Assess setter quality and hitter depth.
3. State the attack-tempo preference (slow/medium/fast).
4. Score 5-1 / 6-2 / 4-2 with the MCDA criteria above.
5. Choose the system; build the rotation/lineup configuration.
6. Map attack-tempo alignment per rotation; validate roster can field it.

## Citations
- Selinger & Ackermann-Blount 1986 (Arie Selinger's Power Volleyball)
- Kenny & Gregory 2016 (Coaching Volleyball Technical and Tactical Skills, USA Volleyball/Human Kinetics)
- Afonso, Mesquita, Marcelino & Silva 2010 (Analysis of the Attack Tempo Determinants in Volleyball)
- Castro, Souza & Mesquita 2011 (Attack Efficacy in Volleyball: Elite Male Teams)
- Sheppard, Gabbett & Stanganelli 2009 (An Analysis of Playing Positions in Elite Men's Volleyball: Competition Demands and Physiologic Characteristics)
- USA Volleyball 2020 (Coaching Accreditation Program (CAP) Curriculum)