#!/usr/bin/env python3
"""
app.py — Creative Automation CLI orchestrator.

Reads a campaign brief (YAML) and, for every
(product × aspect ratio × market) combination:
  1. generates a base image via the configured provider
     (with an automatic placeholder fallback on any error),
  2. composites the localized brand message + logo (layout.render_creative),
  3. runs legal + brand compliance checks,
  4. saves the creative and appends a row to the CSV run report.

Usage:
    python app.py [briefs/sample_brief.yaml]

The provider is taken from the brief's `generator.provider` (overridable via
the GEN_PROVIDER env var). With no API keys configured, the default
`placeholder` provider produces images locally with no network or heavy deps.
"""
import os
import sys
import yaml

from pipeline.generators import generate_image
from pipeline.layout import render_creative
from pipeline.legal_checks import run_legal_checks
from pipeline.brand_checks import run_brand_checks
from pipeline.reporting import Reporter

# Aspect ratio -> output canvas (SDXL-friendly dimensions).
ASPECT_SIZES = {
    "1:1": (1024, 1024),
    "9:16": (768, 1344),
    "16:9": (1344, 768),
}

# Target market -> campaign_message language key.
MARKET_LANG = {
    "US": "en", "GB": "en", "CA": "en", "AU": "en",
    "DE": "de", "AT": "de", "CH": "de",
    "JP": "ja",
}


def _size_for(aspect: str):
    if aspect not in ASPECT_SIZES:
        raise ValueError(
            f"Unsupported aspect_ratio '{aspect}'. Known: {sorted(ASPECT_SIZES)}"
        )
    return ASPECT_SIZES[aspect]


def _message_for(brief: dict, market: str) -> str:
    """Pick the localized headline for a market, falling back to English."""
    messages = brief.get("campaign_message", {}) or {}
    lang = MARKET_LANG.get(market.upper(), "en")
    return messages.get(lang) or messages.get("en") or next(iter(messages.values()), "")


def _apply_product_image(base, source_image: str):
    """Composite a product's source asset onto the generated background.

    The providers are prompt-based, so a product's declared ``input_image``
    would otherwise be recorded in the report but never appear in the creative.
    When the asset exists, scale it to ~70% of the canvas and center it over the
    upper half; when it's missing we already warned, so just return the base.
    """
    if not source_image or not os.path.exists(source_image):
        return base
    from PIL import Image
    bg = base.convert("RGBA")
    prod = Image.open(source_image).convert("RGBA")
    bw, bh = bg.size
    scale = (min(bw, bh) * 0.70) / max(prod.width, prod.height)
    prod = prod.resize((max(1, int(prod.width * scale)), max(1, int(prod.height * scale))))
    x = (bw - prod.width) // 2
    y = max(0, int(bh * 0.42) - prod.height // 2)
    bg.alpha_composite(prod, (x, y))
    return bg.convert("RGB")


def load_brief(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def run(brief_path: str) -> int:
    brief = load_brief(brief_path)

    # YAML scalars can parse as ints (e.g. a numeric id:) — coerce anything that
    # will end up in a file path or f-string to str so os.path.join never raises.
    campaign = str(brief.get("campaign_name", "campaign"))
    palette = brief.get("brand_palette", {}) or {}
    logo_path = brief.get("brand_logo_path")
    logo_present = bool(logo_path and os.path.exists(logo_path))
    markets = [str(m) for m in (brief.get("target_markets", ["US"]) or ["US"])]
    audience = brief.get("target_audience", "") or ""
    aspects = brief.get("aspect_ratios", ["1:1"]) or ["1:1"]
    prohibited = brief.get("legal_prohibited_words", []) or []
    output_root = brief.get("output_dir", "output")
    products = brief.get("products", []) or []

    generator = brief.get("generator", {}) or {}
    # GEN_PROVIDER is documented as an override, so it must win over the brief's
    # provider when set; fall back to the brief, then to the built-in default.
    provider_name = os.environ.get("GEN_PROVIDER") or generator.get("provider")
    provider_params = generator.get("params", {}) or {}

    campaign_dir = os.path.join(output_root, campaign)
    os.makedirs(campaign_dir, exist_ok=True)
    reporter = Reporter(os.path.join(campaign_dir, "run_report.csv"))

    if not logo_present and logo_path:
        print(f"[warn] brand_logo_path not found: {logo_path} (logo_missing will flag)")

    total = 0
    flagged = 0
    for product in products:
        pid = str(product.get("id", "sku"))
        pname = str(product.get("name", pid))
        source_image = product.get("input_image", "") or ""
        if source_image and not os.path.exists(source_image):
            print(f"[warn] input_image not found for {pid}: {source_image} "
                  f"(background will be generated from the prompt only)")

        for aspect in aspects:
            w, h = _size_for(aspect)
            for market in markets:
                message = _message_for(brief, market)

                # 1) Base image (provider or graceful placeholder fallback).
                base = generate_image(
                    w, h, pname, audience,
                    provider_name=provider_name,
                    params=provider_params,
                )

                # 1b) Composite the product's own asset onto the background so
                #     the declared input_image actually drives the creative
                #     (providers are prompt-based and would otherwise ignore it).
                base = _apply_product_image(base, source_image)

                # 2) Brand-safe composition.
                creative = render_creative(base, message, logo_path, palette)

                # 3) Persist.
                out_dir = os.path.join(campaign_dir, pid, aspect, market)
                os.makedirs(out_dir, exist_ok=True)
                out_path = os.path.join(out_dir, f"{pid}_{aspect}_{market}.png")
                creative.save(out_path)

                # 4) Compliance checks + report row.
                legal_flags = run_legal_checks(message, prohibited)
                brand_flags = run_brand_checks(out_path, logo_present, (w, h), palette)
                if legal_flags or brand_flags:
                    flagged += 1

                reporter.write({
                    "campaign": campaign,
                    "product_id": pid,
                    "product_name": pname,
                    "market": market,
                    "aspect_ratio": aspect,
                    "source_image": source_image,
                    "output_path": out_path,
                    "legal_flags": ";".join(legal_flags),
                    "brand_flags": ";".join(brand_flags),
                })
                total += 1
                suffix = f"  ⚑ {legal_flags + brand_flags}" if (legal_flags or brand_flags) else ""
                print(f"[ok] {out_path}{suffix}")

    print(f"\n[done] {total} creative(s) generated, {flagged} with QA flags.")
    print(f"[report] {os.path.join(campaign_dir, 'run_report.csv')}")
    return 0


def main(argv) -> int:
    brief_path = argv[1] if len(argv) > 1 else "briefs/sample_brief.yaml"
    if not os.path.exists(brief_path):
        print(f"Brief not found: {brief_path}", file=sys.stderr)
        return 2
    return run(brief_path)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
