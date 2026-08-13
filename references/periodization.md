# Periodization & Training-Design Reference

> Methodology: Periodization theory (Bondarchuk/Matveyev) applied to volleyball training design
> Supports tool: `training`

## Operational principles (extracted from knowledge base)
- **Matveyev (1981)** classical periodization: training cycles vary volume and
  intensity across accumulation -> intensification -> realization -> recovery
  phases to peak performance for competition.
- **Bondarchuk (2007)**: emphasises exercise specificity and transfer; tactical
  skill gains require consistent, match-specific reps rather than generic
  volume. Specificity governs transfer to competition.
- Volleyball-specific physiology: matches feature repeated high-intensity
  jumps, sprints, and dives; sessions must reproduce these demands without
  exceeding recovery capacity (Lidor & Ziv 2010; Sheppard, Gabbett &
  Stanganelli 2009).
- Skill acquisition (serve-receive, blocking footwork) follows motor-learning
  principles: quality reps, focused attention, progressive complexity
  (Laios & Kioumourtzoglou 2010).

## Phase intensity scaling (used by the `training` tool)
| Phase | Intensity scale | Emphasis |
|---|---|---|
| Accumulation | 0.8 | Build base volume, skill reps. |
| Intensification | 1.0 | Match-like intensity, tactical speed. |
| Realization | 0.6 | Sharpen, reduce load, activate. |
| Recovery | 0.4 | Regenerate, light skill, mobility. |

Cycled in ~4-week blocks (week-in-cycle mod 4).

## Microcycle design rules
- MD-1 (day before match): activation, low load (~0.4 RPE).
- MD-2: taper (~0.6 RPE), tactical walkthrough.
- MD (match day): light activation (~0.4 RPE).
- Earlier days: full tactical/skill sessions at phase-scaled intensity.
- Weekly jump/contact load tracked to protect knees/ankles and keep the
  acute:chronic workload ratio <= ~1.5.

## Template library (per tactical objective)
| Objective | Focus | Intensity | Contact | Skill |
|---|---|---|---|---|
| offensive_system_execution | rotation/lineup reps + setter-hitter tempo | 0.7 | 0.4 | 0.85 |
| serve_receive_passing | serve-receive formations + platform technique | 0.55 | 0.2 | 0.9 |
| blocking_scheme | read/commit blocking reps + footwork + penetration | 0.65 | 0.3 | 0.85 |
| defense_coverage | back-row formations + digging + block-defence alignment | 0.8 | 0.5 | 0.7 |
| transition_offense | dig-to-attack transition + repeated HI rallies | 0.9 | 0.45 | 0.65 |
| serving_accuracy | serve accuracy + location + serve-and-defend | 0.5 | 0.15 | 0.9 |
| skill_acquisition | individual & positional skill refinement | 0.45 | 0.2 | 1.0 |

## Checklist
1. Declare tactical objective and week-in-cycle.
2. Determine periodization phase -> intensity scale.
3. Choose days/week and match-day offset.
4. Build session rows: type, focus, target RPE, contact load, skill emphasis.
5. Compute weekly intensity average and contact load.
6. Apply fatigue/injury guardrails (ACWR, jump volume, soreness).

## Citations
- Bondarchuk 2007 (Transfer of Training in Sports)
- Matveyev 1981 (Fundamentals of Sports Training)
- Lidor & Ziv 2010 (Physical and Physiological Attributes of Female Volleyball Players: A Review)
- Sheppard, Gabbett & Stanganelli 2009 (An Analysis of Playing Positions in Elite Men's Volleyball: Competition Demands and Physiologic Characteristics)
- Laios & Kioumourtzoglou 2010 (Motor Learning Approach to Volleyball Serve-Receive)