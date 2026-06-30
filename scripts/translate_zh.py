#!/usr/bin/env python3
"""
Generate Chinese translations for translations.csv.
Usage: python3 scripts/translate_zh.py
Requires: pip install anthropic
Set: ANTHROPIC_API_KEY env var
"""

import csv
import json
import os
import re
import sys
import time

import anthropic

INPUT_CSV = "web-ui/src/locales/translations.csv"
OUTPUT_CSV = "web-ui/src/locales/translations.csv"
BATCH_SIZE = 50

# Support both ANTHROPIC_API_KEY and ANTHROPIC_AUTH_TOKEN (used in some proxy setups)
_api_key = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
_base_url = os.environ.get("ANTHROPIC_BASE_URL")
_model = os.environ.get("ANTHROPIC_DEFAULT_OPUS_MODEL", "claude-opus-4-7")

if not _api_key:
    print("Error: Neither ANTHROPIC_API_KEY nor ANTHROPIC_AUTH_TOKEN is set.", file=sys.stderr)
    sys.exit(1)

client = anthropic.Anthropic(api_key=_api_key, base_url=_base_url) if _base_url else anthropic.Anthropic(api_key=_api_key)

PLACEHOLDER_RE = re.compile(r'\{[^}]+\}')


def translate_batch(items):
    """items: list of (key, en_text). Returns dict key->zh_text."""
    entries = []
    for key, en in items:
        if not en.strip():
            entries.append({"key": key, "en": "", "zh": ""})
            continue
        entries.append({"key": key, "en": en})

    prompt_items = [e for e in entries if e.get("en")]
    if not prompt_items:
        return {e["key"]: "" for e in entries}

    payload = json.dumps(prompt_items, ensure_ascii=False, indent=2)

    message = client.messages.create(
        model=_model,
        max_tokens=4096,
        messages=[{
            "role": "user",
            "content": f"""You are a professional translator for a medical image analysis platform called Cytomine.
Translate the English UI strings to Simplified Chinese (zh-CN).

Rules:
1. Keep all placeholders like {{date}}, {{count}}, {{name}}, {{username}} exactly as-is (curly braces included)
2. Use standard Chinese UI terminology (e.g., annotation→标注, ontology→本体, project→项目, image→图像, layer→图层, review→审核, tag→标签, track→轨迹)
3. Keep technical terms in English when there is no standard Chinese equivalent (e.g., ZIP, URL, TIFF, VMS, MRXS)
4. Keep brand names as-is (Cytomine, Keycloak)
5. Return ONLY a JSON array with the same structure, adding a "zh" field to each object

Input:
{payload}

Return only valid JSON array, no markdown fences."""
        }]
    )

    try:
        result = json.loads(message.content[0].text)
        translated = {}
        for item in result:
            translated[item["key"]] = item.get("zh", "")
        for e in entries:
            if e["key"] not in translated:
                translated[e["key"]] = ""
        return translated
    except Exception as exc:
        print(f"  Parse error: {exc}", file=sys.stderr)
        print(f"  Raw response: {message.content[0].text[:500]}", file=sys.stderr)
        return {e["key"]: "" for e in entries}


def main():
    with open(INPUT_CSV, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        rows = list(reader)

    header = rows[0]
    if "zh" in header:
        print("'zh' column already exists. Aborting.")
        sys.exit(1)

    data_rows = rows[1:]
    print(f"Translating {len(data_rows)} rows in batches of {BATCH_SIZE}...")

    translations = {}
    for i in range(0, len(data_rows), BATCH_SIZE):
        batch = data_rows[i:i + BATCH_SIZE]
        items = [(r[0], r[1] if len(r) > 1 else "") for r in batch]
        print(f"  Batch {i // BATCH_SIZE + 1}/{(len(data_rows) + BATCH_SIZE - 1) // BATCH_SIZE}: keys {i+1}-{min(i+BATCH_SIZE, len(data_rows))}")
        batch_result = translate_batch(items)
        translations.update(batch_result)
        time.sleep(0.5)

    new_header = header + ["zh"]
    new_rows = [new_header]
    for row in data_rows:
        key = row[0]
        zh = translations.get(key, "")
        new_rows.append(row + [zh])

    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
        writer.writerows(new_rows)

    print(f"Done. Written to {OUTPUT_CSV}")
    missing = sum(1 for r in new_rows[1:] if not r[-1] and r[1])
    print(f"Missing translations (en non-empty but zh empty): {missing}")


if __name__ == "__main__":
    main()
