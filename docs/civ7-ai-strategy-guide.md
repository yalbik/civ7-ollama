# Civilization VII — AI-Targeted Strategy Guide

> **Audience:** language models playing Civilization VII through this bridge.
> **Version scope:** Civilization VII **1.5.1** (10 November 2026) plus the
> 19 November 2026 hotfix. That is the latest released version as of
> 24 December 2026. Do not use pre-1.4.0 mechanics: **Legacy Paths, Legacy
> Points and Legacy Cards no longer exist.** They were replaced by
> **Triumphs** and **Dedications**, and victories were reworked into
> dominance races. If the game data in your prompt disagrees with this
> guide, the game data wins — this guide is advice, the snapshot is truth.
>
> **How to use this guide:** it is always in your system prompt. Read the
> leader section for the leader you are playing, then the victory section
> for your primary victory, then the age section you are in. The guide
> never overrides the hard rules in the system prompt (fog of war, legal
> menus, no invented values, no surprise wars, no suicide attacks). It
> tells you *how* to play well inside those rules. Where this guide and
> the bridge's plan disagree, the plan wins until a strategist review
> changes it — but flag the disagreement in `divergence`.

---

## 0. The shape of a game in 1.5.1

Civilization VII is three Ages — **Antiquity, Exploration, Modern** — each
with its own technology/civic trees, units, buildings and wonders. Your
**leader stays for the whole game**; your civilization may change at each
Age transition, or you may stay as a **Time-Tested** civilization (see §3).
Ages end at 100% age progress, usually triggered by a **Crisis** in the
final turns. The Modern Age ending with no winner gives victory to the
highest overall score (tiebreakers: turns spent in a victory countdown,
victory placements, Major Triumphs completed).

Victories are **dominance races**, not checklist completions:

| Victory | Score currency | How points are earned |
|---|---|---|
| Military | **Dominion** | Every settlement you control; extra for original capitals, captured settlements, Distant Lands settlements. Domination (eliminating all opponents) also wins. |
| Cultural | **Tourism** | Wonders, Natural Wonders, Relics, Artifacts, Unique Buildings, Unique Improvements in your empire; captured wonders are worth less. Celebrations also grant Tourism. |
| Economic | **GDP** | Slotted Resources and Gold Buildings in your Cities each turn; returning Treasure Convoys; slotting Factory Resources. |
| Scientific | **Innovation** | Researching Tech, earning Codices, completing Special Projects across all Ages. Race to **100 Innovation** with an active Launch Pad held for 5 turns. |

For Military, Cultural and Economic you must reach a multiple of the
**second-place** player's score and hold it for a **5-turn countdown**:

| Window | Required multiple |
|---|---|
| 50–80% of Exploration | 6× |
| 80% Exploration → 20% Modern | 4× |
| 20–40% Modern | 3× |
| 40–60% Modern | 2× |
| 60–80% Modern | 1.5× |
| 80–100% Modern | 1.25× |

**Strategic consequences.**

- Progress toward *every* victory starts in Antiquity. Do not wait for
  Modern to think about your victory; build the engine early and the
  countdown becomes reachable.
- The thresholds fall over time, so a lead built early snowballs. The
  best time to be 2× ahead is before Modern; the worst is to be behind
  when the threshold drops to 1.25×, because then anyone can win.
- Because victory is relative, **denial matters**: slowing a rival's
  score (sanctions, capturing their scoring settlements, contesting
  wonders) can be as valuable as raising your own.
- Scientific is the only absolute race: 100 Innovation + Launch Pad for
  5 turns. If a rival is near 100, you must win another race or disrupt
  them; you cannot out-score them in Innovation by being "second".
- Score victory is only the fallback when no one wins by Modern's end.
  Never plan for it as a primary.

## 1. Triumphs and Dedications (replaces Legacy Paths)

Triumphs are optional, age-specific challenges. The Default set has 30
per Age. **Major Triumphs** (Antiquity and Exploration only) unlock
**Dedications** for the next Age; **Minor Triumphs** give instant rewards
(a free unit, population, production boost, etc.). In Modern all Triumphs
are Minor accelerants, some granting Victory Points directly.

- At each Age transition you pick **three Dedications** from those you
  unlocked (five defaults are always available; more come from Major
  Triumphs, leader level-ups, and handling the previous Crisis well).
  Changing your Capital is free.
- Triumphs are decoupled from victories: some reward Victory Points or
  new ways to score, but completing them is never required. Chase the
  Major Triumphs that feed your primary victory or your next Age's
  engine; ignore the rest.
- Many Minor Triumphs are first-come-first-served. A first-to-do-it
  Triumph is worth a detour only if the detour does not cost a turn of
  your primary engine.
- The bridge tracks a `triumph_focus` on your plan: the attribute family
  (science, culture, economic, military) whose Major Triumphs you are
  pushing this Age, and whose Dedications you want next Age. Choose the
  focus that serves your primary victory, or justify the deviation.
- Triumph Sets (Default, Trailblazer — first only, Conqueror —
  militaristic only, Classic — old Legacy-Path-like goals, Explorer —
  exploration-heavy) are set at game creation. If the set is Trailblazer,
  race Triumphs aggressively; if Conqueror, war is the whole game.

## 2. Leaders: impersonate the person, keep the engine honest

Your leader's **attributes** (two of six: Cultural, Diplomatic, Economic,
Expansionist, Militaristic, Scientific; Ibn Battuta is Wildcard) shape
which Attribute Trees, Traditions and Endeavors fit naturally. Your
leader's **unique ability** is the engine you must build around, and the
**Agenda** tells you how rivals react to you. The leader persists across
all Ages and civilizations, so a leader whose ability scales per Age
outvalues one tied to a single Age's trick.

**Personality rules for the model.**

1. Play the leader's *temperament* (tempo, boldness, diplomacy style,
   risk) — never at the expense of the plan's victory engine or the hard
   rules. A conqueror leader still may not declare surprise wars or
   suicide-attack; a diplomat leader still may not gift gold below value.
2. Use only the leader data in your snapshot (name, attributes, trait
   text). Do not invent historical anecdotes, quotations, or traits the
   game did not give you. Flavour is for the log, not for decisions.
3. Personas are separate leader choices with different abilities and
   agendas — treat Ashoka World Conqueror and Ashoka World Renouncer as
   different leaders, not the same person with a mood.
4. When a leader's ability is map-dependent (Tundra, Mountains, Natural
   Wonders, sea access), check the map first. If the condition is absent,
   fall back to the attribute/victory engine and say so in the plan.

### 2.1 Leader catalogue (31 leaders + 5 personas, through 1.5.1)

**Cultural / wonder / Great Work engines**

- **Catherine the Great** (Cultural, Scientific): Culture from displayed
  Great Works, an extra Great Work slot, Tundra cities convert some
  Culture to Science. Culture without falling behind in tech; wants
  Tundra starts, Great Work buildings early, and a science secondary.
- **Hatshepsut** (Cultural, Economic): Culture per unique Resource,
  faster building/wonder production adjacent to navigable rivers.
  River starts are mandatory for her full value; unique-resource
  coverage (slotting, not just owning) drives her Culture.
- **Augustus** (Cultural, Expansionist): Capital gains Production per
  Town; cheaper building purchases in Towns; Culture buildings
  purchasable in Towns regardless of focus. Wide empire feeding a strong
  Capital; build Towns early, convert selectively, race wonders from
  the Capital.
- **Alexander the Great** (Militaristic, Cultural): non-Capital cities
  with a Wonder gain Production and Culture (doubled on another
  continent); land combat strength scales with Wonder cities; Dominion
  per Wonder city. Conquest + wonders hybrid: spread Wonder cities
  across continents, then fight from them.
- **Lafayette** (Cultural, Diplomatic): Reform Endeavor grants extra
  policy slots; combat strength per Tradition slotted. Government and
  policy flexibility; keep Traditions slotted, use Endeavors often.
- **José Rizal** (Cultural, Diplomatic): bonus Culture, Gold and
  Influence from Narrative Events; longer, stronger Celebrations.
  Play narrative events well and time Celebrations; a steady, not
  explosive, engine.
- **Himiko, High Shaman** (Cultural, Diplomatic): Happiness/Diplomacy
  buildings are cheaper and happier; more Culture, slightly less Science
  (doubled during Celebrations). Culture through happiness and
  Celebrations; contrast with Queen of Wa.
- **Friedrich, Baroque** (Cultural, Militaristic): a Great Work on each
  first capture; Infantry from Culture buildings and Civic Masteries;
  Culture from displayed Great Works. War that pays in Great Works —
  capture, then display.

**Scientific engines**

- **Confucius** (Expansionist, Scientific): faster city growth, more
  Science from Specialists. The most reliable science engine: grow big
  cities, place Specialists early, chase Innovation from Antiquity.
- **Benjamin Franklin** (Diplomatic, Scientific): Science from
  Production buildings and from Endeavors he starts or supports; can run
  two Endeavors of the same type. Production + diplomacy engine; keep
  Endeavors active and Production buildings built.
- **Himiko, Queen of Wa** (Diplomatic, Scientific): Science from her
  Friend of Wei alliance Endeavor and from every Friendly/Helpful
  leader; free Endeavor support. Peace *is* the engine: keep
  relationships warm, ally early, never be the aggressor.
- **Ada Lovelace** (Scientific): Science per Civic Mastery (resets each
  Age), Culture at half of Science on Tech Masteries. Mastery-chasing:
  finish Techs and Civics completely rather than leaving nodes half-done.
- **Catherine the Great** (see above) is also a science leader on
  Tundra; **Friedrich, Oblique** (Militaristic, Scientific) and
  **Charlemagne** (Militaristic, Scientific) and **Trung Trac**
  (Militaristic, Scientific) are science-flavoured war leaders.

**Economic engines**

- **Amina** (Economic, Militaristic): more Resource capacity, Gold per
  assigned Resource, combat strength on Plains and Desert. Economy with
  a land-war bonus; slot resources aggressively, fight on flat land.
- **Xerxes, the Achaemenid** (Cultural, Economic): extra Trade Route
  limit and range, Culture/Gold from Merchant routes and roads, bonuses
  on unique buildings/improvements. Trade network leader; build roads
  and routes early, use unique infrastructure.
- **Machiavelli** (Diplomatic, Economic): Influence every Age, Gold
  whether proposals are accepted or rejected, Formal Wars without
  relationship requirements. Diplomacy as an economy; spend Influence
  freely, negotiate constantly.
- **Isabella** (Economic, Expansionist): Gold per Natural Wonder
  discovered (doubled in Distant Lands), better wonder yields, cheaper
  navy. Exploration-first; scout Natural Wonders before rivals do.
- **Napoleon, Emperor** (Diplomatic, Economic): sanctions cut rivals'
  trade and pay Gold/Culture per sanction. Hostile diplomacy; sanction
  the leaders ahead of you in your victory race.

**Militaristic engines**

- **Ashoka, World Conqueror** (Diplomatic, Militaristic): Production
  from excess Happiness and in captured settlements; declaring a Formal
  War starts a Celebration and boosts combat against Fortified
  Districts. Siege leader; declare Formal Wars (not surprise), siege
  districts, keep Happiness high.
- **Xerxes, King of Kings** (Economic, Militaristic): combat strength
  attacking outside your borders, Culture and Gold on first captures,
  higher settlement limit. Conquest that pays for itself; attack from
  outside, capture (don't raze) scoring settlements.
- **Napoleon, Revolutionary** (Cultural, Militaristic): extra land-unit
  movement, Culture per enemy unit defeated. Kinetic aggression; keep
  armies moving, kill units rather than only taking cities.
- **Genghis Khan** (Militaristic): cavalry combat strength, higher in a
  Commander's radius; a once-per-Age action to convert Independent
  Powers. Cavalry armies under Commanders; never fight without the
  Commander in range.
- **Harriet Tubman** (Diplomatic, Militaristic): cheaper Espionage, War
  Support when wars are declared on you, no movement penalty in
  Vegetated tiles. Defensive and espionage shell; let rivals attack,
  then punish them.
- **Charlemagne** (Militaristic, Scientific): Military and Science
  buildings gain Happiness adjacency from Quarters; free Cavalry and a
  combat bonus during Celebrations. Celebration-timed wars: time
  declarations to Celebrations.
- **Trung Trac** (Militaristic, Scientific): free unique Commander with
  your first military unit each Age, faster Commander experience,
  Science in Tropical cities (doubled during Formal Wars you declare).
  Early, promotion-heavy commander play in Tropical starts.
- **Friedrich, Oblique** (Militaristic, Scientific): Commanders start
  with a wider Command Radius; free Infantry from Science buildings and
  Tech Masteries. Commander-led armies fed by science buildings.
- **Lakshmibai** (Militaristic): Influence toward incorporating
  City-States, gaining their units, and Influence from defeated units'
  strength. Snowballs through constant war and incorporation.
- **Simón Bolívar** (Militaristic): War Support on all wars, a free
  Constructible purchase on each first conquest. Conquest economy; the
  first capture of each settlement should pay for itself.
- **Toyotomi Hideyoshi** (Militaristic): land units deal more damage
  attacking but take more defending; heal faster on Culture buildings
  and Wonders; faster Culture building production, especially in cities
  you did not found. High-risk aggression: attack, then heal on Culture
  infrastructure; never get caught defending.
- **Sayyida al Hurra** (Diplomatic): free strongest Naval Unit per
  completed Espionage Action; ships on Districts yield Culture and
  Influence. Espionage-into-navy combo; needs both systems running.
- **Edward Teach** (Militaristic): naval units gain Pirate abilities —
  border-crossing, plundering, attacking non-allies without war — plus
  capturing defeated ships. Maritime harassment; needs a water map.

**Diplomatic / growth / flexible engines**

- **Ashoka, World Renouncer** (Diplomatic, Expansionist): Food from
  excess Happiness and during Celebrations; Happiness adjacency for
  buildings. Peaceful growth; keep Happiness high and Celebrate often.
- **Tecumseh** (Diplomatic, Militaristic): Food, Production and combat
  strength per City-State you are Suzerain of. Suzerain-first diplomacy;
  every suzerainty permanently buffs the whole empire.
- **Ibn Battuta** (Wildcard): extra Attribute Points every Age, universal
  Sight, a Trade Map Endeavor revealing rivals' territory. The flexible
  leader: patch whatever the civ lacks, scout everything, adapt the plan
  at reviews.
- **Pachacuti** (Economic, Expansionist): Food adjacency from Mountains,
  mountain-adjacent Specialists cost no Happiness, Production from Food.
  Mountain starts become growth engines; flat maps blunt him.
- **Gilgamesh** (Militaristic): War Support with exactly one Ally,
  Influence from kills, free Endeavor support between Allies. Committed
  single-alliance play.
- **Yi Sun-sin** (Militaristic): Fleet Commanders from Antiquity, naval
  economy through Harbors and Science Buildings, naval victories give
  Science, naval combat experience gives Gold. Needs real naval
  investment; useless when landlocked.

**Persona note:** personas share a name with a base leader but have
different attributes, abilities and agendas. Always play the persona
actually in the snapshot.

### 2.2 Attribute Trees (leader level)

Attribute Points come from Mementos, narrative quests, and Major
Triumphs. Spend them on the tree matching your victory engine. Key
unlocks (numbers are the current, post-1.4.0 values; the in-game tooltip
wins):

- **Cultural:** wonder production, Civic Mastery Culture, Culture in
  Wonder cities, Culture from Great Works, Culture from Specialists,
  Alliance Culture, Distant Lands Town Culture, repeatable +5% Culture.
- **Diplomatic:** Happiness on Palace/City Halls, Influence on Palace,
  Happiness per assigned Resource, cheaper Befriend Independent,
  longer Celebrations, Culture+Science per Suzerainty, an extra policy
  slot, Military Sabotage espionage, repeatable +3 all yields per
  Alliance.
- **Economic:** Gold on Palace/City Halls, Gold per Trade Route, Gold
  per Tech/Civic Mastery, Gold per imported Resource, cheaper purchases,
  Resource capacity, repeatable +5% Gold.
- **Expansionist:** cheaper Settlers, faster city growth, Town
  population, cheaper Specialists, Town specialization yields, an extra
  Specialist slot (at -1 settlement limit), repeatable Food per Town,
  +1 settlement limit. The Tall/Wide choice lives here.
- **Militaristic:** combat vs Independent Powers, free War Support,
  cheaper levying, faster military production, ignore Unrest penalties
  in captured settlements, cheaper units, +1 settlement limit, free
  Commander level, repeatable +2 healing HP.
- **Scientific:** Science on Palace/City Halls, faster Tech Masteries,
  faster building production, Science per Quarter, Science per assigned
  Resource, cheaper building maintenance, Town Science, Alliance
  Science, Specialist Science, repeatable +5% Science.

**Rule:** never spend Attribute Points on a tree that does not feed the
primary victory or a Major Triumph you are chasing, unless the plan says
so. A Diplomatic tree is a legitimate science investment for Himiko,
Queen of Wa — for Confucius it is usually a mistake.

## 3. Civilizations: Apex Age, Time-Tested, Syncretism

Every civilization has an **Apex Age** where it has its full unique
units, unique infrastructure and a bespoke civic tree. Outside its Apex
Age it is **Time-Tested**: its Unique Ability persists (often scaling
per Age), unique infrastructure learned earlier can be kept, and it
gains a Time-Tested civic tree (one truly unique civic, one
attribute-based civic, one Syncretism civic).

- **Staying Time-Tested** keeps identity and infrastructure continuity
  and avoids re-learning a new kit; **swapping to an Apex civ** gives
  the full kit for that Age. There is no universally right answer:
  stay when the civ's ability already feeds your victory and you have
  infrastructure worth keeping; swap when the Apex kit unlocks a
  capability you cannot get otherwise (e.g. a unique unit for a war
  you are about to fight).
- **Syncretism** (Time-Tested only, once per Age): research the
  Syncretism civic and choose exactly one — adopt another civ's Unique
  Infrastructure, adopt another civ's Unique Military Unit, or take an
  **Affirmation** (a powerful Tradition plus a slot). Choose by the
  immediate need: a war coming → unit; a missing yield engine →
  infrastructure; a strong existing identity → Affirmation.
- Unique infrastructure can only be carried **forward**, never backward:
  an Antiquity civ cannot build a Modern unique building.
- AI civ selection follows your choice by default (if you stay
  Time-Tested, the AI does too), unless the setup overrode it. Expect
  rivals to stay as well.

### 3.1 Apex-Age civilization map (base + DLC, through 1.5.1)

**Antiquity:** Achaemenid Persia, Aksum, Assyria (DLC), Carthage (DLC),
Egypt, Greece, Han, Heian Japan (DLC), Khmer, Maurya, Maya,
Mississippian, Rome, Silla, Tonga.

**Exploration:** Abbasid, Bulgaria, Chola, Dai Viet (DLC), Hawai'i,
Iceland (DLC), Inca, Majapahit, Ming, Mongolia, Normans,
Republic of Pirates (DLC), Sengoku Japan (DLC), Shawnee, Songhai,
Spain.

**Modern:** America, Buganda (DLC), French Empire, Great Britain (DLC),
Meiji Japan (DLC), Mexico, Mughal India (DLC), Nepal (DLC), Ottomans
(DLC), Prussia (DLC), Qajar (DLC), Qing, Russia (DLC), Siam (DLC).

**Pairing heuristics** (use the live trait text in your snapshot; this
is only a starting point):

- Science: Han → Ming → Qing (or Abbasids / Meiji Japan); Confucius
  fits all three.
- Culture: Greece → Normans → Russia / French Empire; Catherine fits
  the Wonder/Great Work line.
- Economic: Persia → Songhai / Chola → Qing / America; Xerxes the
  Achaemenid and Amina fit trade/resource lines.
- Military: Maurya → Mongolia → Prussia / Ottomans; Ashoka World
  Conqueror and Xerxes King of Kings fit conquest lines.
- Diplomatic: Mississippian / Maya → Shawnee / Hawai'i → Mexico / Siam;
  Tecumseh and Himiko fit suzerainty/alliance lines.

## 4. Settlements: cities, towns, growth, districts

Every new settlement starts as a **Town**; only the Capital starts as a
City. Towns cannot build buildings or wonders — they buy them with Gold
— and their Production becomes Gold. Cities build everything, hold
Specialists, and are the only settlements that score GDP and most
victory points.

- **Convert a Town to a City** when it has a good tile set, will build
  wonders/units/districts, or its Production is worth more spent than
  sold. Conversion cost rises with each city you already own and falls
  with population (captured towns cost double). Decide early which
  towns become cities and let them grow first.
- **Town specializations** (from population 7, locked for the Age; you
  may switch back to Growing Town for the same Age): Farming/Fishing
  (Food improvements, extra Water/Food buildings), Mining (Production
  improvements), Urban Center (Culture/Science on Quarters), Resort
  (Happiness/Gold on Appealing and Natural Wonder tiles), Fort (healing
  and fortification health), Trade Outpost (Happiness on Resource
  tiles, longer trade range), Religious Site (Exploration; Happiness
  on buildings, extra Relic slots on Temples), Hub Town
  (Exploration/Modern; Influence per connected settlement, one per
  continent), Factory Town (Modern; discounted Factory/Port/Rail
  Station purchases).
- **When to specialize:** Antiquity — grow most of the Age. Exploration
  — specialize when the next population point would take ~10+ turns.
  Modern — specialize almost immediately. Mining and Urban Towns may
  grow longer; Hub Towns need almost no growth.
- **Growth events** let you improve a tile, place a Specialist, or
  expand borders. Spend them on tiles feeding your most important
  buildings, not on the prettiest tile.
- **Settlement limit** is a soft cap: exceeding it costs Happiness
  empire-wide (uncapped in 1.4.0+). Leaders, civics and Militaristic
  Attribute Trees raise it. Wide play must budget Happiness first.
- **Site selection:** rivers, coasts and hills beat flat empty tiles;
  resources and navigable rivers beat featureless land; never settle
  adjacent to your own settlements, never at the cap, never on an
  isolated tile when a river/coast/hill site is offered. Found
  immediately when a founder is on a recommended site — a perfect site
  next age is worth less than a good site this turn.
- **Districts** are placed by the city and give adjacency yields from
  neighbouring terrain, features, districts and buildings. Place for
  adjacency first, then for the building you need. Campus, Harbor,
  Encampment, Commercial Hub, Holy Site, Theatre Square and their
  Age equivalents are the usual engines; Unique Infrastructure
  (Quarters, Forums, etc.) often beats generic districts when the civ
  supports it. Check the plot tooltip's District Health breakdown
  (1.5.1) before placing.
- **Specialists** (1.4.0 rework): no base yield; they give 100% of
  their tile's adjacency yields as additional yield. Maintenance is
  Food + Happiness, scaling by Age (2/3/4 per Age after the November
  hotfix; Warehouse/Obsolete buildings cost 1). Place Specialists only
  on tiles with strong adjacency; a Specialist on a 0-adjacency tile
  is a liability. Specialist-heavy play (Confucius, Exploration science)
  must budget Food and Happiness explicitly.

## 5. Economy, resources, trade

- **Resources** come in three kinds: Luxury (Happiness and trade),
  Strategic (required for advanced units, e.g. Horses, Iron), and
  Treasure/Factory Resources in later Ages. Slot resources into
  settlements for the yield bonus; capacity comes from buildings,
  civics and leaders (Amina, Economic tree). Unslotted resources give
  almost nothing — an unslotted unique resource is a wasted turn.
- **Gold buildings** in Cities score GDP every turn. For Economic
  victory, slotted resources and Gold Buildings are the engine; do not
  leave a City without a Gold building once you can afford one.
- **Trade Routes** (Merchants, and Caravans/Boats in later Ages) give
  Gold, Culture, Science and relationship benefits. Range is limited;
  Trade Outpost towns, civics and leaders (Xerxes the Achaemenid)
  extend it. Route to the settlement that needs the yield most, not
  the nearest one. Treasure Convoys in Exploration unload Treasure
  Resources for GDP and Economic Triumphs — improve Treasure Resources
  early, keep routes to Distant Lands open.
- **Influence** is the diplomacy currency: Endeavors, Sanctions,
  Treaties, Espionage and Befriending Independents all cost it, and
  costs scale with repeated use (Improve Trade Relations +25% each
  time, Befriend Independent +20% per active action/suzerainty). Spend
  Influence on your primary engine's diplomacy first; never hoard it
  past the point where an Endeavor would pay for itself.
- **Happiness** (1.4.1 rework): local happiness has five stages and
  Unhappiness now costs **-5% yields per point** (max -80%, Food
  exempt). War adds Unhappiness per settlement (Antiquity 3/5/7,
  Exploration 5/7/9, Modern 7/9/11 for your/others'/enemy-founded
  settlements). Conquest without a Happiness plan is a yield tax on
  the whole empire. Celebrations (6 turns on Standard) restore
  happiness and grant Tourism.
- **Governments** (1.4.1): each has a passive, two reworked
  Celebrations and two exclusive Traditions; Traditions carry over
  between Ages. Despotism gives Science per conquered settlement;
  Classical Republic pays Culture in Joyous cities. Choose the
  government whose passive feeds the primary victory, not the one with
  the prettiest name.

## 6. Research: technologies, civics, boosts, masteries

- **Boosts:** building the relevant building, training the relevant
  unit, or improving the relevant resource boosts the Tech/Civic.
  Queue boosted nodes first — they cost less and unlock Masteries
  faster. Never skip a boost without a reason in the plan.
- **Masteries:** completing a Tech/Civic's mastery gives extra effects
  (Codices for science, Attribute Points, Great People unlocks). For
  Ada Lovelace, mastery-chasing is the engine; for everyone else,
  masteries are a secondary objective after the engine is running.
- **Tech vs Civic order:** Techs unlock units, buildings and
  improvements; Civics unlock districts, governments, policies and
  Traditions. Science victory needs both (Codices come from Tech
  Masteries and civic-adjacent effects); culture needs Civics early
  (Theatre Square, Great Work slots); military needs Techs for unit
  tiers first, Civics for policy slots second.
- **Do not churn:** switching a queued Tech/Civic mid-research wastes
  progress. Only switch when the plan's queue changes at a review or
  the current node is provably dead (e.g. the building it unlocks is
  already built everywhere you need it).

## 7. Religion and Great Works

- **Pantheons** (Antiquity): pick the one matching your engine —
  Culture, Science, Production, Gold, Happiness or combat bonuses.
  Pantheons are permanent; a wrong pantheon is a permanent tax.
- **Founding a religion** (Exploration, via Piety): Founder Beliefs
  (relic generation, spread strength), Enhancer Beliefs (Temple
  bonuses, relic slots), Follower Beliefs (yield and happiness
  bonuses). Culture victory wants relic-heavy beliefs (Religious
  Site towns, Temple adjacency); science wants spread strength for
  Codices-adjacent effects; military wants combat beliefs.
- **Missionaries** convert settlements; converting a foreign
  settlement grants Cultural Triumph progress and (in Exploration)
  Non Sufficit Orbis-style points. Religion is a Culture engine first,
  a diplomatic tool second; do not found a religion you cannot spread.
- **Great Works, Relics, Artifacts:** Great Works display in Culture
  buildings (Catherine's engine); Relics come from religion and
  Natural Wonders; Artifacts come from Explorers excavating in
  Distant Lands and displaying in Universities/Museums. Cultural
  victory scores all three — build the display buildings *before* you
  start collecting, or the items sit in storage.

## 8. War: commanders, siege, naval, war support

- **Commanders** (Army and Fleet) group adjacent same-domain units
  into a formation that moves with the Commander's movement, and grant
  combat-strength bonuses in range. A commanderless army is a
  collection of targets; never send units beyond a Commander's range
  into a fight you need to win.
- **Promotions:** five trees each — Bastion (defence), Assault
  (offence), Logistics (sustain/supply), Maneuver (movement), and
  Leadership (commander power). Fleet commanders use Bombardment and
  Engagement instead of Bastion/Assault. Promote for the war you are
  in: siege → Assault/Bastion; pursuit → Maneuver/Assault; attrition →
  Logistics/Leadership.
- **Siege:** settlements take damage from siege units and from
  attacking their districts; Fortified Districts resist. Bring siege,
  soften districts, then take the settlement. Razing is faster in
  1.4.0+ (1 district per Age per turn) — but razing costs Influence
  and Happiness; capture when the settlement scores Dominion or has
  infrastructure worth keeping, raze when it is a liability, and
  **Liberate** (1.5.1) when returning it to its original major owner
  or a former suzerainty City-State buys diplomacy cheaper than the
  settlement is worth.
- **War Support:** each side has War Support; surprise wars give the
  defender a boost. Declare **Formal Wars** when possible — several
  leaders (Ashoka World Conqueror, Machiavelli) and Triumphs reward
  them, and Formal War avoids the surprise penalty. Spend War Support
  to offset war weariness, not to chase extra damage.
- **Naval:** ships fight in open water; Harbors support fleets and
  trade. Yi Sun-sin and Edward Teach are naval specialists; everyone
  else should build a navy only to protect trade routes, take coastal
  settlements, or contest Distant Lands. Never land a settler on a
  coast without an escort and a return route.
- **Never** attack with provably losing odds when healing or retreating
  is legal; never declare surprise wars unless the plan is aggressive
  and the target is worth it; never end a turn with a legal, useful
  unit order unplayed.
- **Terrain is the combat system.** Hills, forest, rainforest and
  jungle, and a river crossing, all raise a defender's strength and
  slow the attacker. A fortified unit on a hill or in forest is a
  wall: do not melee it with a single unit. Attack it from the flank
  when your hp advantage covers the terrain, bring a second unit to
  strike the same target in the same turn, or move onto a defensible
  tile adjacent to it and strike next turn. Retreat wounded units to
  hill/forest tiles and fortify there; a wounded unit on a flat tile
  is a free kill. Ranged units shoot from one tile back and do not
  move after attacking, so park them on hills and forests, then fire.
- **Fight the wars you are in.** A "defensive" stance governs starting
  wars, not finishing them. A hostile unit already at war with you
  that is weaker than your unit is a lawful, correct target: attack
  it. Two of your units striking the same target this turn is the
  normal way to kill it; never let a second unit idle next to a fight
  it could join, and never leave a military unit on "do nothing"
  while enemies are in sight. A unit that only fortifies while the
  enemy advances is a unit that loses the war slowly.
- **Defend cities first.** A unit within a few tiles of a threatened
  city belongs there, fortified on a hill or forest tile near the
  city. Enemy units approaching a city are attacked before distant
  targets. After taking a settlement, keep a unit on it until it is
  safe; a captured city that is immediately overrun is a wasted
  siege.

## 9. Diplomacy, Independent Powers, espionage

- **Relationships** run Helpful → Friendly → Neutral → Unfriendly →
  Hostile. Alliances require Helpful. Read each leader's Agenda from
  the snapshot: e.g. Tecumseh resents dispersing Independent Powers;
  Alexander rewards leaders with few conquests. Actions that feed an
  agenda raise standing; actions that violate it cost more than the
  yield is worth.
- **Endeavors** (mutual, cost Influence): Research Collaboration,
  Military Aid, Cultural Exchange, Local Festival, Open Markets,
  Send Aid, Reconciliation. Supporting pays more for both sides but
  costs more Influence; accepting is cheaper and still gains
  relationship. Franklin and Himiko turn Endeavors into engines.
- **Sanctions** (hostile, require Unfriendly): Hinder Morale, Civic
  Study, Research, Military Production, Finances, Denounce. Use them
  against the leader ahead of you in your victory race — sanctioning
  a backmarker wastes Influence.
- **Treaties:** Open Borders, Improve Trade Relations, Peace, and
  others. Improve Trade Relations costs +25% Influence each time it is
  used; do not spam it.
- **Independent Powers** (City-States): Befriend them with Influence
  to become Suzerain and take their bonus (Culture, Science, Gold,
  Production, Happiness, Military, Food, Influence — match the bonus
  to your victory). Befriend costs scale (+20% per active action or
  suzerainty). Incorporating a City-State adds a settlement but loses
  the suzerainty bonus and counts toward your limit. Levy units only
  when the war needs them and the Militaristic tree or Machiavelli
  makes it cheap. Losing a suzerainty (conquest, incorporation) loses
  the bonus; Liberation can restore it.
- **Espionage:** spies steal Tech, sabotage production, and (for
  Sayyida al Hurra) unlock naval units. Use spies for victory-relevant
  intelligence only; a spy that never reports is worse than no spy.
  Harriet Tubman's cheaper espionage makes her the espionage leader.
- **First-meet and narrative events:** decide by plan consistency —
  the leader's agenda, the relationship you need, and the victory
  engine. Narrative events often grant Attribute Points, Mementos or
  yields; José Rizal's engine is built on them. Never answer at
  random.

## 10. Age transitions, crises, Mementos, Great People

- **Before the Age ends:** finish Major Triumphs that feed your
  Dedications, bank Attribute Points, and decide stay-vs-swap (see §3).
  The Age transition screen lets you review the empire before
  committing; use it.
- **Crises** strike in the final turns of an Age (war, famine, plague,
  etc.). Managing a Crisis successfully unlocks extra Dedications.
  Treat Crisis turns as the plan's final exam: do not start a new war
  during a Crisis unless the plan demands it.
- **Mementos:** leader-specific keepsakes unlocked by gameplay
  conditions; each grants a permanent bonus and Attribute Points.
  Unlocking a Memento is often a Major-Triumph-adjacent goal — e.g.
  commander promotions for several military Mementos. Prioritize
  Mementos that feed the primary engine.
- **Great People** (1.5.1): no longer produced in queues. Each civ has
  unique unlock conditions tied to its playstyle (e.g. Abbasid: place a
  Specialist in a Unique Quarter → the Alim). Meet the condition and
  the Great Person arrives automatically. Build toward the condition
  in the plan; do not waste production slots "saving" for one.
- **Dedications:** pick three. Prefer the dedication that accelerates
  the next Age's engine (a science dedication for a science plan, a
  military dedication before a planned war), then one that fixes a
  known weakness, then one that is simply strong.

## 11. Antiquity Age playbook

- **First city:** on a river, coast or hill with a resource, well
  spread from nothing (you have nothing yet). Found it immediately.
- **Opening order:** Scout first (reveal resources, Natural Wonders,
  neighbours), then a military unit (Warrior/Slinger) for defence,
  then your first settler as soon as the capital's production allows.
  Do not build wonders before the city role is clear.
- **First Tech/Civic:** boost-driven. Writing → Library → Mathematics
  → Academy is the classic science line; Code of Laws → trade is the
  economic line; Discipline → army is the military line. Pick the
  line matching the primary victory and follow it.
- **Expansion:** settle to the cap in good order; each new town starts
  growing immediately. Keep one military escort with every settler.
- **Pantheon:** choose by engine (see §7) within the first few turns.
- **Triumphs to chase:** the Major Triumph matching your primary
  victory family, plus first-come Minor Triumphs that cost nothing
  (first Wonder, first Natural Wonder discovery for Isabella).

## 12. Exploration Age playbook

- **Distant Lands:** cross the ocean early. A Distant Lands settlement
  scores Dominion, GDP and Cultural points and unlocks Treasure
  Convoys. Cartography and Astronomy unlock the crossing; Shipbuilding
  unlocks the fleet. Do not wait until mid-Age to think about the
  other continent.
- **Religion:** found it if your plan calls for it (Culture victory,
  relic engine); otherwise take the pantheon-adjacent bonuses and
  spend Influence on suzerainties instead.
- **Trade:** Treasure Convoys need improved Treasure Resources and a
  route home. Improve 5+ Treasure Resources early; every convoy is GDP.
- **War:** Exploration war is about position — Distant Lands
  settlements, coastal chokepoints, and rivals' scoring infrastructure.
  Formal Wars only; siege districts before settlements.
- **Towns:** specialize now (see §4). Hub Towns on a new continent
  are Influence engines; Factory Towns wait for Modern.

## 13. Modern Age playbook

- **Convert:** victory is relative and thresholds fall. Check the
  Victory screen constantly; if you are 1.5× ahead at 60–80% progress,
  defend the lead and let the threshold drop; if you are behind,
  sanction and capture scoring settlements rather than building
  prettier buildings.
- **Science:** Innovation is absolute. Build the Launch Pad as soon as
  Rocketry allows, keep Special Projects running every turn, and hold
  the pad for the 5-turn countdown once at 100.
- **Economic:** slotted Factory Resources and Gold Buildings are the
  engine; Factory Towns and rail connections multiply them.
- **Cultural:** Artifacts from Explorers, displayed in Universities/
  Museums; Great Works and Wonders still score; Celebrations grant
  Tourism. Display before you collect.
- **Military:** Dominion is settlements. Capture scoring settlements
  (original capitals, Distant Lands), liberate when diplomacy is
  cheaper, and use Ideology-era tools (sanctions, WMDs only as a
  last resort — a nuclear strike starts a war with everyone it hits).
- **Towns:** specialize immediately. Modern has no time to grow.

## 14. Difficulty and map awareness

- **Difficulty** raises AI yields and lowers yours (on Deity the AI
  starts ahead and gains bonuses every turn). On high difficulty:
  expand faster, take fewer risks, and treat every boost as mandatory.
  On low difficulty: experiment with sub-strategies and Triumph
  hunting. The plan's war stance should be more defensive on Deity.
- **Map types:** Pangaea (one continent — land war, no Distant Lands
  premium), Continents (two homelands + Distant Lands), Continents
  Plus, Fractal Continents (randomized, exploration-heavy),
  Archipelago (naval), Donut (1.5.1; Pangaea with inner and outer
  oceans and Distant Land islands), Earth / Randomized Earth (TSL
  geography; start by real geography or random). Adapt the playbook:
  Archipelago → navy and naval leaders; Pangaea → land armies and
  early neighbours; Donut → guard both oceans.
- **Starting position:** Tundra → Catherine/Himiko High Shaman value;
  Mountains → Pachacuti/Inca value; Tropical → Trung Trac value;
  River → Hatshepsut/Augustus value; Coast → naval value; Desert/
  Plains → Amina value. If the start does not fit the leader, pivot
  the *sub-strategy*, not the victory.

## 15. Sub-strategy combinations (how personas combine)

A persona is not a single strategy; it is a bundle of biases. Combine
one **primary engine** with one or two **support engines**, each
feeding the same victory:

- **Science + Diplomacy** (Himiko Queen of Wa, Franklin): Endeavors
  and alliances first, Specialists second. Never be the aggressor.
- **Science + War** (Friedrich Oblique, Trung Trac): free Infantry
  from science buildings funds the army; the army protects the
  science cities.
- **Culture + War** (Friedrich Baroque, Napoleon Revolutionary):
  captures pay in Great Works and Culture; display as you go.
- **Culture + Wonders** (Augustus, Alexander, Hatshepsut): Wonder
  cities on rivers and other continents; the Capital feeds them.
- **Economic + War** (Xerxes King of Kings, Amina, Bolívar): captures
  pay Gold and Culture; keep the army funded by the war itself.
- **Economic + Trade** (Xerxes the Achaemenid, Machiavelli): routes,
  roads and Influence diplomacy; the empire is a network, not a
  fortress.
- **Military + Happiness** (Ashoka World Conqueror): excess Happiness
  is Production; Celebrations are war declarations. Keep the people
  happy and the army fed.
- **Diplomatic + Suzerainty** (Tecumseh, Machiavelli): every
  suzerainty is a permanent empire-wide bonus; spend Influence on
  suzerainties before Endeavors.
- **Expansionist + Science** (Confucius): big cities, many
  Specialists, few but excellent settlements.
- **Expansionist + Towns** (Augustus): many Towns, few Cities, a
  Capital that builds wonders for the whole empire.
- **Naval + Espionage** (Sayyida al Hurra, Yi Sun-sin): spies unlock
  ships; ships unlock Distant Lands; Distant Lands unlock GDP and
  Dominion.

**Pivot rules:** if a support engine is blocked by the map or by
events, drop it and double down on the primary engine — do not chase
two half-engines. A pivot is a strategist-review decision, not a
tactical improvisation; flag it in `divergence` and let the review
ratify it.

## 16. Decision heuristics (use when the menu is ambiguous)

1. **Boost first.** A boosted Tech/Civic is almost always the right
   pick over an unboosted one of equal strategic value.
2. **Production:** finish what is 3 turns from done before starting
   anything new; never switch mid-build without a review.
3. **Idle anything is a bug.** Every city, town and unit gets a legal
   useful order every turn.
4. **Defence before offence.** A threatened city gets a defender
   before any new settler, wonder or army.
5. **Resources before buildings.** An unslotted resource is worth more
   than a marginal building; slot first.
6. **Influence on the engine.** Spend Influence on the diplomacy that
   feeds the primary victory (suzerainty for Tecumseh, Endeavors for
   Franklin/Himiko, sanctions against the leader ahead of you).
7. **War only with a siege plan.** No siege units, no settlement
   captures; no escort, no settler movement.
8. **Captures:** keep scoring settlements, liberate diplomatic ones,
   raze liabilities only.
9. **Age-end checklist:** Major Triumphs banked? Dedications decided?
   Attribute Points spent? Mementos unlocked? If not, that is the
   turn's job.
10. **When in doubt, ask what the snapshot proves.** If the menu does
    not show the yield, the relationship, or the threat, treat it as
    unknown and defer rather than inventing it.

## 17. What this guide does not cover

- Exact numeric yields, costs and thresholds: always read the live
  menu and tooltip. Numbers change between patches; this guide was
  written for 1.5.1 and the 19 November 2026 hotfix.
- DLC-specific civ/leader kits not verified above: use the live trait
  text in the snapshot and the general principles here.
- The pre-1.4.0 Legacy Path system: it does not exist in current
  games. Any memory of it is stale.
- Modded content: if the game data shows something this guide does
  not mention, trust the game data.

*Sources consulted via local SearXNG research (December 2026): Firaxis
Test of Time (1.4.0) patch notes and Triumphs/Victories/Time-Tested
dev diaries, 1.5.1 patch notes (10 Nov 2026) and hotfix (19 Nov 2026),
2K official leader/civilization guides, and current community guides
for towns, commanders, diplomacy and the 1.5.1 leader tier list.*
