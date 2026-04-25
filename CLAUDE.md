# UGC Brief Builder

This project pulls competitor ads from the Meta Ad Library and uses Claude to generate ready-to-film UGC content briefs for creators. It's designed to be driven by you (Claude Code) interactively.

## What this project does

1. Discovers competitors by URL or keyword search in the Meta Ad Library
2. Pulls their ads (including creative images/videos) into Airtable
3. Analyzes winning ad patterns using Claude
4. Generates actionable UGC briefs (hook, script, visual direction, CTA) for creators
5. Saves briefs to Airtable for team collaboration

## Prerequisites the user must have

- Python 3.10+
- Google Chrome installed (Selenium uses headless Chrome for creative extraction)

---

## When to start this flow

If the user says anything like "get started", "set up", "help me build briefs", "run the scraper", or similar — begin Step 0 immediately. Drive the process proactively, confirming each step before moving on.

---

## Step-by-step flow

### Step 0 — Install Python dependencies

```bash
pip install -r requirements.txt
```

If `pip` isn't available, try `pip3` or `python3 -m pip install -r requirements.txt`.

### Step 1 — Have the user copy the starter Airtable base

Tell the user to click this link to copy the starter base into their Airtable workspace:

**https://airtable.com/addBaseFromShare/appbv243OgAopA4f9/shr5ZglusPoPRzfua**

After they click and copy it, ask them for the **base ID** of the new copy. (It's the string starting with `app...` in the Airtable URL, e.g. `appXXXXXXXXXX`.)

Remember this base ID — you'll pass it to scripts via `--base-id` in later steps.

### Step 2 — Create Airtable tables

Run the setup script to create both tables at once:

```bash
python3 setup_table.py --base-id <BASE_ID> --all
```

This creates:
- **Competitor Ads** — stores scraped competitor ads from Meta Ad Library
- **UGC Briefs** — stores Claude-generated content briefs

If tables already exist, the script skips creation.

### Step 3 — Set up API keys

If `.env` doesn't exist, copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Then open `.env` for the user:

```bash
# macOS:
open -a TextEdit .env
# Windows:
notepad .env
# Linux:
xdg-open .env
```

Tell the user:

> I've opened your `.env` file. You need to add three keys:
>
> 1. **META_ACCESS_TOKEN** — go to https://developers.facebook.com/tools/explorer/ and generate an access token. Paste it after `META_ACCESS_TOKEN=`.
> 2. **AIRTABLE_PAT** — go to https://airtable.com/create/tokens and create a Personal Access Token. Required scopes: `data.records:write` and `schema.bases:read`. Grant access to the base you copied in Step 1. Paste it after `AIRTABLE_PAT=`.
> 3. **ANTHROPIC_API_KEY** — go to https://console.anthropic.com/ and copy your API key. Paste it after `ANTHROPIC_API_KEY=`.
>
> Save the file and let me know when done.

Wait for confirmation. Then verify the Meta token works:

```bash
python3 -c "from lib.meta_ads import verify_token; verify_token()"
```

### Step 4 — Decide how to source competitors

Ask the user which mode they want:

> Would you like to:
> **A)** Give me a list of competitor Facebook pages (names or page IDs) directly, or
> **B)** Point me at a website URL and I'll suggest relevant competitors to scrape?

**Mode A (direct):** Ask for competitor page names or numeric page IDs, comma-separated. Pass them straight to `pull_ads.py`.

**Mode B (discover):** Ask for the URL. Then:
1. Fetch the URL with your `WebFetch` tool to understand what the business does
2. Run `python3 discover_competitors.py --url <URL>` — returns a JSON list of candidate Facebook pages
3. Combine the script's results with your own knowledge of the space to propose 5–10 competitors
4. Present the list to the user and ask them to confirm which ones to scrape

### Step 5 — Ask about video transcription

> Some competitor ads will be videos. Would you like me to **transcribe the audio** from those videos? This uses OpenAI Whisper locally (free, no API key), but adds ~10-15 seconds per video.

If yes, add `--transcribe` to the pull_ads.py command and run `pip install openai-whisper` first (requires ffmpeg).

### Step 6 — Pull competitor ads

Run the scraper for the confirmed competitor pages:

```bash
python3 pull_ads.py \
  --pages "Ben Heath,Chase Dimond" \
  --countries US \
  --ads-per-page 10 \
  --sort-by impressions_high_to_low \
  --workers 4 \
  --write-to-airtable \
  --base-id <BASE_ID> \
  --output ads_output/ads.json
  # Add --transcribe if user opted in at Step 5
```

This does everything in one shot:
1. Calls the Meta Ad Library API for each competitor page
2. Extracts creative images/videos via parallel headless Chrome workers
3. Writes all records directly to the **Competitor Ads** table via pyairtable
4. Saves a JSON backup to `--output`

After completion, summarize what was scraped:
- Number of ads per competitor
- How many have creatives vs missing
- Total records written

### Step 7 — Generate UGC briefs with Claude

Ask the user:

> Would you like me to generate UGC briefs now? If so:
> - How many briefs would you like? (default: 5)
> - Any specific product/brand context I should know? (optional)

Then run:

```bash
python3 generate_brief.py \
  --input ads_output/ads.json \
  --briefs 5 \
  --product "Your product description here" \
  --write-to-airtable \
  --base-id <BASE_ID> \
  --output briefs_output/briefs.json
```

Claude analyzes the top-performing competitor ads (sorted by days_running) and generates:
- **Hook** — the exact opening line or visual (first 3 seconds)
- **Core Angle** — the main message in 5-10 words
- **Key Messages** — 3-5 supporting points
- **CTA** — the exact call to action
- **Visual Direction** — detailed filming instructions
- **Creator Type** — Talking Head / Lifestyle / B-Roll / Voiceover / Split Screen
- **Script** — full suggested script with [VISUAL] and [VOICEOVER] markers

Briefs are written to the **UGC Briefs** table in Airtable and saved locally to `briefs_output/briefs.json`.

---

## File layout

```
CLAUDE.md                  # This file — runtime instructions for Claude Code
README.md                  # User-facing quickstart
.env.example               # Template env vars (no real keys)
requirements.txt           # Python dependencies
schema.json                # Airtable schema for Competitor Ads table
briefs_schema.json         # Airtable schema for UGC Briefs table
setup_table.py             # Creates Airtable tables (supports --all flag)
pull_ads.py                # Scrapes Meta Ad Library → Airtable + JSON
discover_competitors.py    # URL → candidate competitor pages via Ad Library search
generate_brief.py          # Claude-powered UGC brief generator
lib/
  meta_ads.py              # Meta Ad Library API client
  creative_extractor.py    # Selenium-based creative extraction (parallel)
  transcriber.py           # OpenAI Whisper video transcription (optional)
ads_output/                # JSON backups from pull_ads.py
briefs_output/             # JSON backups from generate_brief.py
```

## Things to remember

- **Never print the user's keys in chat.** Treat `.env` as secret.
- **Creative extraction requires Chrome.** On first run, `webdriver-manager` downloads ChromeDriver (~10s).
- **Rate limits:** Meta returns 429 with `Retry-After`. `meta_ads.py` handles this automatically.
- **days_running is the signal.** Longer-running ads are proven winners — Claude weights these heavily when generating briefs.
- **Commercial ads don't return numeric impressions.** Use `days_running` and `active_status` as performance signals.
- **Snapshot 500 errors:** Never request `ad_creative_bodies` with pagination — fetch all fields in one call.
