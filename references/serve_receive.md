# Serve-Receive Formation & Passing-Efficiency Reference

> Methodology: Serve-receive formation and passing-efficiency analytics
> Supports tool: `serve_receive`

## Operational principles (extracted from knowledge base)

### Formation options
- The **W formation** (five passers) maximises coverage and is the safest
  response to aggressive jump serves, but yields the weakest attack transition
  (Kenny & Gregory 2016; USA Volleyball CAP 2020).
- The **U formation** (four passers) balances coverage and transition and is
  the default for most competitive teams (Selinger 1986).
- **Three-person** and **two-person (overlap)** receives trade coverage for
  fast transition; they demand elite passers and are used by advanced teams
  against float serves (Laios & Kioumourtzoglou 2010).

### Passing efficiency and offence continuation
- Reception quality directly drives offence continuation: excellent/positive
  reception enables first-tempo attack, while poor reception forces
  out-of-system high balls (Papadimitriou et al. 2004).
- The opponent's serve type (float vs jump topspin vs short) materially shifts
  the optimal formation and the pass-to-target zone (Papadimitriou et al. 2004).
- A motor-learning approach (repetition, focused platform technique, reading
  the server) improves serve-receive skill and should anchor passing training
  (Laios & Kioumourtzoglou 2010).

### Libero and transition
- The libero is the primary passer; routing the libero to the most-attacked
  serve zone lifts reception quality (Kenny & Gregory 2016).
- Transition priority should match passer quality: secure the pass first,
  then pursue first-tempo transition only when passing is genuinely elite.

## Selection criteria (used by the `serve_receive` tool MCDA model)
- `coverage` - area covered by the formation.
- `transition_speed` - speed of the dig-to-attack transition.
- `passing_accuracy` - intrinsic passing accuracy of the formation.
- `seam_risk_avoid` - inverse of the seam-collision risk.
- `serve_match` - fit to the opponent serve type.
- `capability_match` - fit to the team's passer quality.

## Checklist
1. Assess team passer quality and the libero's receiving role.
2. Profile the opponent serve type (float / jump topspin / short / hybrid).
3. Score formations with the MCDA criteria above.
4. Select a formation; assign passer zones and the libero position.
5. Define the pass-to-target zone and transition priority.
6. Rehearse formation transitions in practice; confirm against serve scouting.

## Citations
- Papadimitriou, Pashali, Sermaki, Mellas & Papas 2004 (The Effect of the Opponents' Serve on the Offence Continuation in Volleyball)
- Laios & Kioumourtzoglou 2010 (Motor Learning Approach to Volleyball Serve-Receive)
- Kenny & Gregory 2016 (Coaching Volleyball Technical and Tactical Skills, USA Volleyball/Human Kinetics)
- Selinger & Ackermann-Blount 1986 (Arie Selinger's Power Volleyball)
- USA Volleyball 2020 (Coaching Accreditation Program (CAP) Curriculum)