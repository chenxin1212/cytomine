#!/usr/bin/env python3
"""Retry missing zh translations in translations.csv."""

import csv
import json
import os
import re
import sys
import time

import anthropic

CSV_PATH = "web-ui/src/locales/translations.csv"
BATCH_SIZE = 20

api_key = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN")
base_url = os.environ.get("ANTHROPIC_BASE_URL")
model = os.environ.get("ANTHROPIC_DEFAULT_OPUS_MODEL", "claude-opus-4-7")

if not api_key:
    print("Error: No API key found.", file=sys.stderr)
    sys.exit(1)

client = anthropic.Anthropic(api_key=api_key, base_url=base_url)

FENCE_RE = re.compile(r"^```[a-z]*\s*|\s*```$", re.MULTILINE)


def strip_fences(text):
    return FENCE_RE.sub("", text).strip()


def translate_batch(items):
    """items: list of (key, en_text). Returns dict key->zh_text."""
    payload = json.dumps(
        [{"key": k, "en": en} for k, en in items],
        ensure_ascii=False,
        indent=2,
    )
    msg = client.messages.create(
        model=model,
        max_tokens=8192,
        messages=[
            {
                "role": "user",
                "content": (
                    "Translate English UI strings to Simplified Chinese (zh-CN) for "
                    "medical image analysis platform Cytomine.\n"
                    "Rules:\n"
                    "1. Keep placeholders like {date}, {count}, {name} exactly as-is\n"
                    "2. Keep HTML tags like <br>, <b>, </b> exactly as-is\n"
                    "3. Keep technical terms: ZIP, URL, TIFF, VMS, MRXS\n"
                    "4. Keep brand names: Cytomine, Keycloak\n"
                    '5. Return ONLY a JSON array adding a "zh" field\n\n'
                    f"Input:\n{payload}\n\n"
                    "Return only valid JSON array, no markdown."
                ),
            }
        ],
    )
    raw = strip_fences(msg.content[0].text)
    try:
        result = json.loads(raw)
        return {item["key"]: item.get("zh", "") for item in result}
    except Exception as exc:
        print(f"  Parse error: {exc}", file=sys.stderr)
        print(f"  Raw[:300]: {raw[:300]}", file=sys.stderr)
        return {}


def main():
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))

    header = rows[0]
    data_rows = rows[1:]

    missing = [
        (r[0], r[1])
        for r in data_rows
        if not r[-1] and len(r) > 1 and r[1]
    ]
    print(f"Missing zh translations: {len(missing)}")
    if not missing:
        print("Nothing to do.")
        return

    translations = {}
    total_batches = (len(missing) + BATCH_SIZE - 1) // BATCH_SIZE
    for i in range(0, len(missing), BATCH_SIZE):
        batch = missing[i : i + BATCH_SIZE]
        print(
            f"  Batch {i // BATCH_SIZE + 1}/{total_batches}: "
            f"keys {i + 1}-{min(i + BATCH_SIZE, len(missing))}"
        )
        result = translate_batch(batch)
        print(f"    Got {len(result)} translations")
        translations.update(result)
        time.sleep(0.5)

    # Apply translations back
    new_rows = [header]
    for row in data_rows:
        key = row[0]
        if not row[-1] and key in translations:
            row = row[:-1] + [translations[key]]
        new_rows.append(row)

    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, quoting=csv.QUOTE_MINIMAL)
        writer.writerows(new_rows)

    still_missing = sum(
        1 for r in new_rows[1:] if not r[-1] and len(r) > 1 and r[1]
    )
    print(f"Still missing after retry: {still_missing}")
    print("Done.")


if __name__ == "__main__":
    main()
