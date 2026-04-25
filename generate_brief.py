#!/usr/bin/env python3
"""Generate UGC content briefs from competitor ads using Claude.

Reads competitor ads from JSON (output of pull_ads.py) and generates
structured UGC briefs per angle cluster.

Usage:
    python3 generate_brief.py --input ads_output/ads.json
    python3 generate_brief.py --input ads_output/ads.json --briefs 5 --product "Facebook Ads Course"
    python3 generate_brief.py --input ads_output/ads.json --write-to-airtable --base-id appXXX
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

REPO_ROOT = Path(__file__).parent

BRIEF_SYSTEM_PROMPT = """\
You are a UGC (User-Generated Content) brief specialist. Your job is to analyze \
competitor ads from Meta's Ad Library and generate actionable UGC content briefs \
for creators.

A UGC brief tells a creator exactly what to film, what to say, and how to say it. \
Great briefs are specific, actionable, and grounded in what's already working in \
the market.

When generating briefs:
1. Prioritize ads with high days_running — those are the proven winners.
2. Identify distinct angle clusters (e.g., social proof, pain point, transformation, curiosity hook).
3. Create briefs that adapt winning formulas for fresh, authentic UGC — never copy verbatim.
4. Be specific about visuals, hooks, and CTAs.
5. Each brief should be complete enough for a creator to film without further guidance.

Output valid JSON with this exact structure (no markdown, no explanation outside the JSON):
{
  "briefs": [
    {
      "brief_title": "string — descriptive name for this brief",
      "source_ads": ["ad_id1", "ad_id2"],
      "facebook_pages": ["Page Name 1", "Page Name 2"],
      "hook": "string — exact opening line or visual description (first 3 seconds)",
      "core_angle": "string — the main message angle in 5-10 words",
      "key_messages": "string — 3-5 bullet points of supporting messages, newline-separated",
      "cta": "string — the exact call to action",
      "visual_direction": "string — detailed filming direction (location, style, pacing, wardrobe)",
      "creator_type": "Talking Head|Lifestyle|B-Roll|Voiceover|Split Screen",
      "script": "string — suggested script with [VISUAL] and [VOICEOVER] markers, ~60-90 seconds"
    }
  ]
}"""


def _summarize_ad(ad: dict) -> dict:
    """Return a compact version of an ad for the Claude prompt."""
    return {
        "id": ad.get("ad_library_id", ""),
        "page": ad.get("facebook_page", ""),
        "hook": ad.get("headline") or (ad.get("ad_copy") or "")[:100],
        "copy": (ad.get("ad_copy") or "")[:300],
        "headline": ad.get("headline", ""),
        "cta_caption": ad.get("cta_caption", ""),
        "landing_url": ad.get("landing_page_url", ""),
        "creative_type": ad.get("creative_type", ""),
        "days_running": ad.get("days_running"),
        "active_status": ad.get("active_status", ""),
        "platforms": ad.get("platforms", []),
        "transcription": (ad.get("video_transcription") or "")[:500],
    }


def generate_briefs(
    ads: list[dict],
    num_briefs: int = 5,
    product_context: str = "",
) -> list[dict]:
    """Call Claude to generate UGC briefs from ad data."""
    try:
        import anthropic
    except ImportError:
        sys.exit("anthropic package not installed. Run: pip install anthropic")

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        sys.exit("ANTHROPIC_API_KEY not set in .env")

    client = anthropic.Anthropic(api_key=api_key)

    # Sort by days_running (winners first) and take top 50 for context window
    sorted_ads = sorted(ads, key=lambda x: x.get("days_running") or 0, reverse=True)
    top_ads = [_summarize_ad(a) for a in sorted_ads[:50]]

    user_content = []
    if product_context:
        user_content.append({
            "type": "text",
            "text": f"Product/Brand context: {product_context}\n\n",
        })

    user_content.append({
        "type": "text",
        "text": (
            f"Here are {len(top_ads)} competitor ads from Meta Ad Library "
            f"(sorted by days running, longest-running first):\n\n"
            f"{json.dumps(top_ads, indent=2)}\n\n"
            f"Generate {num_briefs} distinct UGC briefs based on the winning angles you identify."
        ),
    })

    print(f"  calling Claude to generate {num_briefs} UGC briefs...", flush=True)
    t0 = time.time()

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=8192,
        system=[
            {
                "type": "text",
                "text": BRIEF_SYSTEM_PROMPT,
                "cache_control": {"type": "ephemeral"},
            }
        ],
        messages=[{"role": "user", "content": user_content}],
    )

    elapsed = time.time() - t0
    usage = response.usage
    cache_info = ""
    if hasattr(usage, "cache_read_input_tokens") and usage.cache_read_input_tokens:
        cache_info = f", cache hit: {usage.cache_read_input_tokens} tokens"
    print(
        f"  done in {elapsed:.1f}s — "
        f"input: {usage.input_tokens} tokens, output: {usage.output_tokens} tokens{cache_info}",
        flush=True,
    )

    raw = response.content[0].text.strip()
    # Strip markdown code fences if Claude wraps the JSON
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()

    try:
        result = json.loads(raw)
        return result.get("briefs", [])
    except json.JSONDecodeError as e:
        sys.exit(f"Claude returned invalid JSON: {e}\n\nRaw response:\n{raw[:500]}")


# ── Airtable writer ──────────────────────────────────────────────

BRIEF_FIELD_MAP = {
    "brief_title": "Brief Title",
    "facebook_pages": "Facebook Pages",
    "source_ads": "Source Ads",
    "hook": "Hook",
    "core_angle": "Core Angle",
    "key_messages": "Key Messages",
    "cta": "CTA",
    "visual_direction": "Visual Direction",
    "creator_type": "Creator Type",
    "script": "Script",
}


def _brief_to_airtable_fields(brief: dict) -> dict:
    fields = {}
    for key, field_name in BRIEF_FIELD_MAP.items():
        val = brief.get(key)
        if val is None or val == "" or val == []:
            continue
        if isinstance(val, list):
            val = ", ".join(str(v) for v in val)
        fields[field_name] = val
    fields["Status"] = "Draft"
    return fields


def write_briefs_to_airtable(briefs: list[dict], base_id: str) -> None:
    from pyairtable import Api

    pat = os.getenv("AIRTABLE_PAT")
    if not pat:
        sys.exit("AIRTABLE_PAT not set in .env")

    api = Api(pat)
    table = api.table(base_id, "UGC Briefs")
    field_dicts = [_brief_to_airtable_fields(b) for b in briefs]

    print(f"\n  writing {len(field_dicts)} briefs to Airtable...", flush=True)
    created = table.batch_create(field_dicts, typecast=True)
    print(f"  done! {len(created)} briefs written.", flush=True)


# ── Main ──────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="Generate UGC briefs from competitor ads using Claude")
    parser.add_argument("--input", default="ads_output/ads.json", help="Path to ads JSON (from pull_ads.py)")
    parser.add_argument("--output", default="briefs_output/briefs.json", help="Where to save briefs JSON")
    parser.add_argument("--briefs", type=int, default=5, help="Number of briefs to generate (default 5)")
    parser.add_argument("--product", default="", help="Short product/brand context to give Claude")
    parser.add_argument("--write-to-airtable", action="store_true", help="Also write briefs to Airtable UGC Briefs table")
    parser.add_argument("--base-id", help="Airtable base ID (required with --write-to-airtable)")
    args = parser.parse_args()

    in_path = REPO_ROOT / args.input
    if not in_path.exists():
        sys.exit(f"Input file not found: {in_path}\nRun pull_ads.py first to generate competitor ads.")

    ads = json.loads(in_path.read_text())
    print(f"Loaded {len(ads)} ads from {in_path}", flush=True)
    if not ads:
        sys.exit("No ads to analyze. Run pull_ads.py first.")

    briefs = generate_briefs(ads, num_briefs=args.briefs, product_context=args.product)
    print(f"\nGenerated {len(briefs)} briefs.", flush=True)

    out_path = REPO_ROOT / args.output
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(briefs, indent=2, ensure_ascii=False))
    print(f"Wrote briefs to {out_path}", flush=True)

    if args.write_to_airtable:
        if not args.base_id:
            sys.exit("--base-id is required with --write-to-airtable")
        write_briefs_to_airtable(briefs, args.base_id)

    print("\n--- Briefs Preview ---")
    for i, b in enumerate(briefs, 1):
        print(f"\n[{i}] {b.get('brief_title')}")
        print(f"    Angle:  {b.get('core_angle')}")
        print(f"    Hook:   {(b.get('hook') or '')[:80]}")
        print(f"    Type:   {b.get('creator_type')}")
        print(f"    CTA:    {b.get('cta', '')[:60]}")


if __name__ == "__main__":
    main()
