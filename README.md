# UGC Brief Builder

Pull competitor ads from the Meta Ad Library and turn them into ready-to-film UGC content briefs using Claude AI.

## What it does

1. **Discovers competitors** — point it at a website URL or give it page names directly
2. **Scrapes their ads** — pulls copy, headlines, creatives, and performance signals from Meta Ad Library
3. **Stores in Airtable** — writes all competitor ads to a structured Airtable base
4. **Generates UGC briefs** — Claude analyzes the winning ads and produces detailed creator briefs with hooks, scripts, visual direction, and CTAs
5. **Saves briefs to Airtable** — team can review, approve, and track brief status

## Quick start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Copy env template and fill in your keys
cp .env.example .env

# 3. Create Airtable tables
python3 setup_table.py --base-id appXXXXXXXXXXXXXX --all

# 4. Pull competitor ads
python3 pull_ads.py \
  --pages "Competitor Page 1,Competitor Page 2" \
  --ads-per-page 10 \
  --write-to-airtable \
  --base-id appXXXXXXXXXXXXXX

# 5. Generate UGC briefs
python3 generate_brief.py \
  --input ads_output/ads.json \
  --briefs 5 \
  --product "My product description" \
  --write-to-airtable \
  --base-id appXXXXXXXXXXXXXX
```

## API keys required

| Key | Where to get it |
|-----|----------------|
| `META_ACCESS_TOKEN` | https://developers.facebook.com/tools/explorer/ |
| `AIRTABLE_PAT` | https://airtable.com/create/tokens (scopes: `data.records:write`, `schema.bases:read`) |
| `ANTHROPIC_API_KEY` | https://console.anthropic.com/ |

## Scripts

| Script | What it does |
|--------|-------------|
| `pull_ads.py` | Scrapes Meta Ad Library and writes competitor ads to Airtable |
| `discover_competitors.py` | Finds competitor Facebook pages from a website URL or keywords |
| `generate_brief.py` | Uses Claude to generate UGC briefs from scraped ad data |
| `setup_table.py` | Creates Airtable tables from schema files |

## Options

```bash
# Discover competitors from a URL
python3 discover_competitors.py --url https://yourcompetitor.com

# Pull only active ads, sorted by longest running
python3 pull_ads.py --pages "Page Name" --active-only --sort-by longest_running

# Transcribe video ads (requires ffmpeg + openai-whisper)
python3 pull_ads.py --pages "Page Name" --transcribe

# Generate more briefs with brand context
python3 generate_brief.py --briefs 10 --product "Facebook ads coaching program for ecommerce brands"
```
