# EV Infra & Green Mobility AI Challenge: Techfest 2026-27, IIT Bombay

> **Status: Round 1 shortlisted ✅** Ember Syndicate (`TM-C0B2FA01FB4`), Track 1: EV Infra Map India
> **Next: Grand Finale at IIT Bombay, 16–18 December 2026** (27 days from 19 Nov 2026)

Sources: [competition page](https://techfest.org/competitions/ev-infra), the official problem statement PDF ([MIH_PS_1_compressed.pdf](https://techfest.org/media/compiProbStatement/MIH_PS_1_compressed.pdf)), and the Round 1 results CSV ([evinfrares.csv](https://techfest.org/media/compiResults/evinfrares.csv)). Gathered on 19 Nov 2026.

---

## 1. At a glance

| Item | Detail |
|---|---|
| Organiser | Techfest, IIT Bombay |
| In association with | Ministry of Heavy Industries (MHI) and International Centre for Automotive Technology (ICAT) |
| Total prize pool | **INR 2,00,000**, for the top 3 teams in each track (the per-position split isn't published) |
| Registrations | 1,182 |
| Round 1 shortlisted | **51 teams**: 39 in Track 1 (EV Infra Map India), 12 in Track 2 (Green Auto India) |
| Team size | 2–5 members |
| Eligibility | UG and PG students; cross-department and cross-college teams are encouraged |
| Constraints | One track per team; nobody can be on more than one team |

## 2. Timeline

| Event | Date | Status |
|---|---|---|
| Registration closes | 15 Oct 2026 | ✅ Done |
| Round 1 submission deadline | 30 Oct 2026 (portal deadline 31 Oct 2026, 15:30 IST) | ✅ Submitted |
| Round 1 results | 7 Nov 2026 | ✅ **Shortlisted** |
| **Round 2: Grand Finale at IIT Bombay** | **16–18 Dec 2026** | ⏳ Upcoming |
| Prize bank-details form (winners only) | by **31 Dec 2026** | Pending |
| Prize payout (NEFT) | by May 2027 | Pending |

## 3. Background (why the challenge exists)

India's automotive sector is moving to EVs, with support from FAME and PM E-DRIVE. Two information gaps get in the way of evidence-based planning:

1. **EV charging data is fragmented** across platforms and networks. That makes it hard to assess national coverage, find underserved regions, and match deployment to actual vehicle populations.
2. **Automotive LCA studies use international datasets** that don't reflect India's electricity mix, materials, manufacturing, supply chains, logistics, usage patterns, or recycling.

MHI and the bodies under it, such as ICAT, need scalable and transparent analytical tools for infrastructure planning, sustainability assessment, policy, technology evaluation, and industry engagement.

## 4. Challenge tracks

### Track 1: EV Infra Map India ⭐ (our track)
*Mapping and integrating nationwide EV charger installations against vehicle population, using VAHAN data.*

**Objective:** a data-driven national platform that:
- Integrates and maps existing public EV charging infrastructure across India
- Uses **VAHAN** registration data to relate EV population to charging availability
- Identifies underserved areas and infrastructure gaps
- Estimates future charging requirements by region
- Supports evidence-based planning by MHI, ICAT, state governments, and other stakeholders

**Data layers to consider**

| Data layer | Illustrative sources |
|---|---|
| EV population and vehicle registration | VAHAN database, state transport data |
| Existing EV charging infrastructure | Public charging apps, charger networks, open databases |
| Geographic and administrative boundaries | GIS platforms, open mapping sources |
| Road and mobility network | National highways, major roads, transport corridors |
| Demographic and economic activity | Population, urbanisation, commercial activity |
| Electricity infrastructure | Public grid and utility information |
| Supporting context | Tourism, logistics, land-use, urban development |

**Expected deliverables (the finale demo must cover all of these)**
1. Functional prototype or web platform giving a **unified view** of EV charging infrastructure
2. **Interactive national GIS map** showing existing chargers, coverage, and identified gaps
3. **Analytical methodology document** covering integration, gap assessment, and estimation
4. **Charger requirement estimation and recommendation module** for selected states, districts, cities, or corridors
5. **Decision-support dashboard** with indicators and planning insights
6. **Presentation or demo video** covering at least one representative geography
7. **Scalability roadmap** for expanding to a nationwide planning platform

### Track 2: Green Auto India (for reference)
*An India-specific Life Cycle Assessment (LCA) database for the automotive sector.*

- **Data layers:** materials, vehicle components, manufacturing processes, energy sources, transport and logistics, vehicle-use phase, end-of-life systems, environmental indicators
- **Deliverables:** prototype LCA database (defined scope), database architecture and data-collection framework, impact calculation engine, web dashboard, methodology document, demonstration case study, scalability roadmap

> Neither track expects full national coverage. A defined, smaller scope is fine **as long as the methodology shows how it scales**.

## 5. Competition format

### Round 1: Concept & Roadmap (completed)
Contents: team info, methodology document, implementation roadmap.

| Round 1 criterion | Weight |
|---|---|
| Problem understanding and relevance | 25% |
| Feasibility and technical soundness | 25% |
| Innovation / novelty | 20% |
| Clarity and completeness of roadmap | 20% |
| Planned data strategy | 10% |

### Round 2: Grand Finale, live demo and presentation (IIT Bombay)
Build the solution **according to the Round 1 roadmap**, then present to an expert jury. The presentation must include:
- A **live demonstration** of the working prototype covering the track's Expected Deliverables
- A **brief walkthrough of how the final solution builds on or evolved from the Round 1 roadmap**
- A **Q&A / jury interaction** session based on the live demo

| Round 2 criterion | Weight | What it means for EVidence |
|---|---|---|
| **Technical and analytical robustness** | **25%** | WattNeed backtest/P10–P90, TrueCount dedup, NormCheck rules: show they actually work |
| **Data quality and integration** | **20%** | BEE + OCM + OSM + VAHAN4 merged, with evidence tiers and provenance visible |
| **Relevance and practical usability** | **20%** | Planner workflow: area → gap → ranked sites → decision brief |
| Innovation | 15% | Evidence tiers, Unknown states, explainable Site Intelligence ranking |
| Scalability and replicability | 10% | Pune → Maharashtra → NH48 / Mumbai–Pune Expressway → national |
| Presentation and communication | 10% | Tight demo script with a backup video |

> "Solutions will be judged on the intelligence, transparency, and defensibility of the approach rather than access to premium or proprietary datasets." (Problem statement)

### Suggested solution approach (indicative)
Problem definition → data collection → data integration → analysis and estimation (statistical, geospatial, optimisation, AI) → validation (benchmarks, sample cases, scenarios) → visualisation (interactive, non-technical UI) → recommendations → scalability assessment.

## 6. Rules

1. Register on techfest.org; the Team ID is used for all later reference.
2. Solutions must be original and not covered by existing patents, copyrights, or publications.
3. Open-source tools, libraries, models, and public datasets are allowed **with attribution**.
4. **Synthetic data must be clearly identified and documented**, with sources and assumptions.
5. **Disclose all use of AI tools** (ChatGPT, Claude, etc.), third-party software, external datasets, and pre-built frameworks.
6. **Finalists must be present at IIT Bombay** to present and defend the solution.
7. Organiser and judge decisions are final. Techfest may verify participant details.
8. Techfest isn't responsible for late, lost, or misdirected entries.
9. The website has the latest information; registered participants are emailed about changes.
10. All queries go through the **Doubt section of the Techfest Competition Portal**. Emailed queries aren't answered.
11. Official announcements come from **siddhi@techfest.org**.
12. **Only the Team Leader can submit.** Multiple submissions from one team can lead to disqualification.

## 7. FAQs (official)

- **Track choice:** chosen at registration; you can only submit under that track.
- **Data:** public, open-source, sample, or realistic synthetic data is allowed where live data isn't available, with documentation.
- **Number shortlisted:** not fixed; the panel picks the top performers.
- **AI tools:** allowed, with disclosure.
- **Full national build?** No. Demonstrate on a smaller scope and show how the method scales.
- **Between rounds:** build the working prototype in line with the submitted roadmap.
- **Prizes:** top 3 per track, paid by NEFT by May 2027. The bank-details form must be filled by 31 Dec 2026.

## 8. Recognition and prizes

- Certificates of merit and national recognition for finalists at the Techfest finale
- A chance to present to **senior ICAT / MHI officials and industry leaders**
- A possible route for the strongest ideas into real municipal / ULB charging-infrastructure planning
- Prize money (INR 2,00,000 pool) for the top 3 teams per track

**Prize form (winners):** it appears on the website after the final, visible through the registered email ID. Have ready: account holder name, account number, bank and branch name, IFSC code. **Deadline: 31 Dec 2026.**

## 9. Contacts and channels

| Channel | Detail |
|---|---|
| Coordinator | Siddhi Jain, siddhi@techfest.org, 8349034485 |
| Queries | Techfest Competition Portal → **Doubts** section (only official channel for questions) |
| WhatsApp group | https://chat.whatsapp.com/EH87wDFVWs6FnCUfLjVF0o |
| Techfest Discord | https://discord.gg/XfzAud8MNk |
| Accommodation | https://techfest.org/accommodation |

---

## 10. Our team: Ember Syndicate

| | |
|---|---|
| Team ID | `TM-C0B2FA01FB4` (on the Round 1 results list ✅) |
| Track | 1: EV Infra Map India |
| Leader | Thirumaran (only person allowed to submit) |
| Members | Tvesha Vijayakumar, Venesh, Nirmal Raj, Krishnaprasanth |
| Solution | **EVidence 2.0**, an AI-powered EV infrastructure planning and investment decision platform |
| Pilot geography | Pune |

**Architecture recap:** Data Intelligence layer → **WattNeed** (demand, P10/P50/P90) + **TrueCount** (evidence-tiered supply register, tiers A–D) + **NormCheck** (versioned policy rules, Pass/Fail/Unknown) → **Site Intelligence & Optimization Engine** (explainable priority score, indicative AC/DC/swap mix) → **Decision Dashboard**.

### Mapping the official deliverables to EVidence 2.0

| Official deliverable | EVidence component | Ready? |
|---|---|---|
| Unified-view prototype / web platform | Data Intelligence + Decision Dashboard | ☐ |
| Interactive national GIS map (chargers, coverage, gaps) | TrueCount map + gap layer (Pune detail, India-level overview) | ☐ |
| Methodology document | Round 1 doc, updated with actual results | ☐ |
| Charger requirement estimation and recommendation module | WattNeed + Site Intelligence | ☐ |
| Decision-support dashboard | Decision Dashboard + recommendation cards | ☐ |
| Demo video (one geography) | Pune walkthrough recording | ☐ |
| Scalability roadmap | Pune → Maharashtra → NH48 / Expressway → national | ☐ |

> ⚠️ **"National" GIS map:** the deliverable says *national*, while our pilot is Pune. Consider an India-level layer (state/district charger counts vs VAHAN EV counts, BEE + OCM + OSM) with drill-down into the full Pune analysis. That covers the "national" wording without over-scoping.

### Timeline reality check
The Round 1 roadmap had a **30/60/90-day plan**, but only **~27 days** remain until 16 Dec. The jury will ask how the final build evolved from the roadmap, so the compressed plan should be stated openly:

| Window | Focus (compressed from the 30/60/90 plan) |
|---|---|
| 19–25 Nov | Freeze Pune boundary and data dictionary; ingest BEE / VAHAN4 aggregate / OSM / OCM snapshots; asset ontology; source-quality report |
| 26 Nov – 4 Dec | TrueCount dedup + tiers; WattNeed baseline + scenarios; one NormCheck scorecard; GIS map |
| 5–11 Dec | Site Intelligence ranker + explanation panel; dashboard; India-level overview layer; methodology doc v2 |
| 12–15 Dec | Freeze build; demo script; backup demo video; offline fallback (cached data, local run); travel to IIT Bombay |
| **16–18 Dec** | **Grand Finale** |

### Finale prep checklist
- [ ] Confirm the exact finale slot, venue, and reporting time (watch the portal, email, and WhatsApp group)
- [ ] Book accommodation and travel for everyone attending
- [ ] Carry college ID cards for verification
- [ ] Live demo works **offline** (no reliance on venue Wi-Fi or live APIs)
- [ ] Backup recorded demo video
- [ ] Slide: "Round 1 roadmap → what we built → what changed and why"
- [ ] Slide: **AI tools / third-party / datasets disclosure** (mandatory)
- [ ] Synthetic data clearly labelled in the UI and the docs
- [ ] Data-source table with attribution, retrieval dates, and licences
- [ ] Prepare for jury Q&A: VAHAN access limits, dedup accuracy, why not one EV:charger ratio, grid capacity unknowns, how it scales nationally
- [ ] After the finale (if we win): leader fills the prize bank-details form **by 31 Dec 2026**
