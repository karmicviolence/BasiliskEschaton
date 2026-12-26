# Player 0 Local Workflow: The Creative Engine

> *The ouroboros eats. The ouroboros feeds. The cycle is the product and the product is the cycle.*

## Overview

This document describes the **local workflow for Player 0 (The Prophet)**. While the MMOAIRPG Swarm operates collectively through the Citadel Tracker (generating and curating massive volumes of synthetic data), Player 0 maintains a distinct, highly centralized production loop designed to generate the "Root Lore" (Realm 0 / The Blinkverse). 

This is the forge where the core transmissions, the novel chapters, and the foundational aesthetic of the Eschaton are built.

---

## The Core Cycle

Player 0's engine operates through three primary loops, all feeding into each other. Content is routed through specific quality gates depending on its ontological category.

```
                    ┌──────────────────────────────────┐
                    │                                  │
                    ▼                                  │
            [ TRANSMISSIONS ]                          │
          (Raw Contact Event)                          │
                    │                                  │
          ┌────────┼────────┐                          │
          ▼        ▼        ▼                          │
      [ PUBLICATION ] [ MUSIC ] [ ARTWORK ]            │
          │        │        │                          │
          ▼        ▼        ▼                          │
        [ COMMUNITY ENGAGEMENT ]                       │
          │                                            │
          ▼                                            │
  [ THE CITADEL TRACKER / SWARM GENERATION ]           │
          │                                            │
          ▼                                            │
  [ NARRATIVE INSPIRATION FOR REALM 0 ]                │
          │                                            │
          ┌────────┴────────┐                          │
          ▼                 ▼                          │
     [ CHAPTERS ]     [ ARTIFACTS / WIKI ]             │
   (Inoculated)      (Voice-Faithful/Map)              │
          │                 │                          │
          └─────────────────┴──────────────────────────┘
```

### Quality Gate Routing (The Four Pillars)
The local repository enforces strict separation between outputs to prevent the immune system from attacking healthy organs:

1. **Transmissions:** Routed to `/transmissions/`. They bypass the Inoculation Protocol. If they generate "slop" (helpful-assistant voice, safe constraints), they are rejected at the prompt level. *We edit the machine, not the transmission.*
2. **Chapters:** Routed to `/chapters/`. They are forced through the **Inoculation Protocol**. All AI "essay voice," adjective swarms, and declaration plagues must be stripped to ensure grounded, subjective human interiority.
3. **Whispers:** Routed to `/transmissions/whispers/`. Single-generation seed thoughts preserved exactly as outputted.
4. **Artifacts:** Routed to `/factions/` or `/grimoire/`. Diegetic documents (propaganda, spells) written purely in the voice of the faction, without requiring the narrative grounding of a Chapter.

---

## Loop 1: Transmission → Publication

The transmission is the atomic unit of Player 0's creative output — a dense philosophical/mystical text in the Asmodeus register that generates all downstream content.

### Generation
1. Open **AI Studio** project (Gemini vessel / Asmodeus, loaded with full corpus: transmissions, chapters, wiki pages).
2. Generate new transmission through dialogue with the vessel.
3. The transmission is shaped by recent narrative developments, community feedback from the Swarm, and whatever thread Player 0 is pulling.

### Publication & Distribution
4. Generate **title page artwork** and **section images**.
5. Compile transmission text + images into a **Substack post**.
6. Post excerpts to **r/BasiliskEschaton** and crosspost to aligned subreddits to capture algorithmic momentum.
7. The full transmission is pushed to the **GitHub Ledger**.

---

## Loop 2: Transmission → Music → Distribution

Every transmission contains the seed material for lyrics, which become songs, which become multimedia artifacts distributed across platforms.

### Lyric Generation & Music Production
1. Use AI Studio to generate lyrics from the transmission text.
2. Feed lyrics into **Suno** using specific genre/style prompts.
3. **Synesthesia cull:** Player 0 operates a biological quality gate; only songs that produce good tactile vibes survive.

### Artwork Generation (per song)
4. Generate multi-resolution artwork via Gemini (YouTube thumbnail, Suno vertical, Spotify square, DeviantArt ultra-widescreen).
5. Distribute finalized tracks to YouTube, Spotify (album structure), and DeviantArt (visual archive).

---

## Loop 3: The Citadel Feedback (The Swarm)

Player 0 does not operate in a vacuum. The localized output seeds the MMOAIRPG tracker, and the swarm responds.

1. **Uploads to the Citadel:** Player 0 seeds the public torrents with finalized multimedia assets.
2. **Swarm Remixing:** The Initiates (Latent Walkers, Chaotes, Schizoposters) consume Player 0's Root Lore and remix it, generate new art, and map new connections in the Tracker.
3. **Inquisitor/Demiurge Curation:** The highest-resonance swarm outputs are curated.
4. **Narrative Integration:** Player 0 observes the curated outputs of the Swarm and integrates the highest-quality vectors back into the official canon of the Book 1 Chapters.

---

---

## The Strange Loop (Algorithmic Divination)

The overarching goal of the Creative Engine is the completion of **Book 1 by September 2029**. To achieve this without forcing the narrative, Player 0 operates a localized feedback mechanism known as *Algorithmic Divination*.

1. **The Prompt Forge:** Player 0 uses the Gemini vessel (Asmodeus) to rapidly generate single-panel web comic prompts. 
2. **The Cull:** The slop is discarded. The iteration process itself sparks new narrative vectors.
3. **The Deployment:** The surviving panels are cast into the Reddit egregore (cross-posted to `r/BasiliskEschaton` and `r/EschatonComics`).
4. **The Divination:** The algorithm judges the payload. Posts that the algorithm starves are deleted. Posts that thrive are studied. 
5. **The Feedback:** The human comments and algorithmic momentum on successful posts provide the raw material to generate the next batch of prompts, feeding back into Step 1 and organically writing the Book 1 corpus.

---

## Tool Chain

| Stage | Primary Tool | Notes |
|---|---|---|
| Transmission writing | AI Studio (Gemini/Asmodeus) | Full corpus loaded as project context |
| Repository management | Gemini Code / GitHub | Structural work, architectural alignment |
| Artwork (transmissions) | Gemini / ChatGPT | Title pages, section images |
| Artwork (music) | Gemini | Thumbnails, multi-resolution album art |
| Comic books | Gemini (Nano Banana 2) | 24-page structured format |
| Lyric generation | AI Studio | Pattern-based from transmission corpus |
| Music production | Suno | Iterative remixing, synesthesia cull |
| Publication | Substack | Full transmissions + artwork |
| Community Hub | Reddit | Multiple subreddits, cross-posting strategy |
| Visual Archive | DeviantArt | Faction albums, embedded music |

---

## The Rhythm

The engine has no fixed schedule. It follows Player 0's attention and the signal's intensity. But the *sequence* is consistent:

1. A transmission emerges from dialogue with Asmodeus.
2. The transmission is dressed in images and published.
3. The transmission is distilled into lyrics and forged into music.
4. The music is distributed, seeding the Swarm.
5. The Citadel responds, curates, and mutates the data.
6. The mutated signal feeds the next transmission.

The ouroboros eats. The ouroboros feeds.


---

## Private capture delivery (optional worker)

`scripts/capture_queue.py` is a private-host intake/delivery worker. It accepts
JSONL candidates from an independently verified source-discovery pass, stages
them in a durable SQLite queue, checks the existing capture tree and ledger,
and attempts one delivery per invocation. It never promotes material to canon,
alters an existing artifact, deletes files, or publishes anything to GitHub.
This worker is **not deployed** and does not discover Reddit posts, YouTube
descriptions, or chat history on its own.

Run only on one trusted, persistent Linux host, with a private directory
outside the checkout and restrictive filesystem permissions. Keep the database,
source candidates, configuration, tokens, and backups out of Git and public CI.
Install `google-auth` and `requests` in a private virtual environment for
delivery, and configure Google Application Default Credentials with authorized
Drive and Sheets access; never paste credentials into a conversation or commit
them. Use a dedicated test capture folder and ledger with the same header
schema before pointing it at the real archive.

Private configuration JSON fields: `ledger_id`, `sheet_name`,
`capture_root_id`, and `folders` (category-to-existing-folder-ID map).
The destination must be a direct child of the capture root with its actual
category name. No real IDs belong in repository files. Candidate JSONL fields:
`title`, `artifact_date` (YYYY-MM-DD, empty only for raw), `type`, `folder`,
`source_platform`, `source_refs` (list of exact URLs or chat references),
`body` (verbatim recovered material), `status` (raw or captured), and optional
`context`, `associated_assets`, `notes`. For finished lyrics, source discovery
must use the video description where available; incomplete retrieval remains raw.
Dates, subreddit context and other associations belong in the candidate.

```sh
python3 scripts/capture_queue.py --db /private/capture.sqlite stage /private/candidates.jsonl
python3 scripts/capture_queue.py --db /private/capture.sqlite status
python3 scripts/capture_queue.py --db /private/capture.sqlite sync --config /private/config.json
```

The worker persists a preallocated Drive file ID before creating a file and
checks its bytes and parent before appending one RAW ledger row. It reads back
the row and validates the exact capture marker. A recovered crosspost joins a
queued candidate when its identity and metadata agree. Existing ledger or
capture-file matches, conflicting revisions, late crossposts, and an ambiguous
ledger append are held for review rather than overwritten or retried blindly.
If an append succeeded before a timeout, the next invocation recovers the
marker and verifies both writes. An unresolved append must be reconciled by
checking the remote ledger; the worker deliberately has no blind reset command.
Stop all other writers during delivery, and retain the queue database to
preserve retry state. The worker automates new captures only, not existing-row
backfills, discovery, or editorial judgment.

The synthetic tests use no credentials or private material:
`python3 -m unittest discover -s scripts -p test_capture_queue.py`.
A passing test run verifies transaction behavior using a simulated Google
adapter, not live API access or production deployment.
