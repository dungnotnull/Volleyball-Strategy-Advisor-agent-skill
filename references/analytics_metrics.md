# Performance-Analytics Metrics Reference

> Methodology: Side-out and point-scoring efficiency analytics (volleyball sabermetrics)
> Supports tool: `analytics`

## Operational principles (extracted from knowledge base)
- Match analytics rely on **notational analysis** to extract repeatable,
  position-aware performance indicators (Hughes & Franks 2004).
- Winning sides consistently show higher **side-out percentage**, higher
  **hitting (attack) efficiency**, and higher **reception quality**; Complex I
  skill effectiveness predicts match outcomes (Zetou et al. 2007; Castro, Souza
  & Mesquita 2011; Mesquita & Cesar 2007).
- **Hitting efficiency** = (kills - errors) / attempts; it is the single most
  diagnostic attack KPI and is improved by raising kills and reducing errors
  (Fellingham et al. 2004).
- **Team level** materially shifts skill-performance distributions; normalise
  KPIs against tier-appropriate anchors before comparing (Palao, Santos & Urena
  2004; Sheppard, Gabbett & Stanganelli 2009).
- Combine aggregate KPIs with positional context (setter, pin, middle) before
  over-reading any single number (Hughes & Franks 2004).

## Normalisation anchors (elite men, per match)
| Metric | low | mid | high |
|---|---|---|---|
| side_out_percentage (%) | 45 | 58 | 68 |
| hitting_efficiency | 0.15 | 0.32 | 0.45 |
| reception_quality (%) | 45 | 62 | 75 |

> Anchors are heuristic elite-level references from the cited literature and are
> tier-specific (competitive / womens_elite / youth have lower anchors; the
> tool recalibrates by `tier`).

## Selection criteria (used by the `analytics` tool MCDA model)
- `side_out_percentage` (normalised), `hitting_efficiency` (normalised),
  `reception_quality` (normalised).
- Default weights: side-out 0.35, hitting efficiency 0.35, reception 0.30 -
  user-overridable.

## Checklist
1. Capture side-out %, hitting efficiency, reception quality (positive %).
2. Optionally capture kill %, ace-error differential, block stuff rate.
3. Select the competition tier to set normalisation anchors.
4. Score composite with weighted MCDA.
5. Surface findings per under-band metric with an action.
6. Evaluate trends over multiple matches; avoid single-match over-reading.

## Citations
- Palao, Santos & Urena 2004 (Effect of Team Level on Skill Performance in Volleyball)
- Zetou, Moustakidis, Tsigilis & Komninakidou 2007 (Does Effectiveness of Skill in Complex I Predict Win in Men's Olympic Volleyball Games?)
- Fellingham, Vaughan & Vaughan 2004 (Volleyball Attack and Set Efficiency Statistical Analysis)
- Castro, Souza & Mesquita 2011 (Attack Efficacy in Volleyball: Elite Male Teams)
- Mesquita & Cesar 2007 (Attack Efficacy in Volleyball: Elite Male Teams)
- Sheppard, Gabbett & Stanganelli 2009 (An Analysis of Playing Positions in Elite Men's Volleyball: Competition Demands and Physiologic Characteristics)
- Hughes & Franks 2004 (Notational Analysis of Sport)