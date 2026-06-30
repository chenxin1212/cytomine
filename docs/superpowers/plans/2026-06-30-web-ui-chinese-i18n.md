# Web UI 简体中文国际化支持 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为 Cytomine web-ui 增加简体中文（zh）语言支持，用户可在账号设置页切换中文界面。

**Architecture:** 在现有 CSV-driven i18n 工作流中追加 `zh` 列，由构建脚本 `export_i18n_csv.mjs` 自动生成 `zh.i18n.json`，再注册到 `vue-i18n` 并暴露到语言选择器。整个流程不引入任何新工具或机制。

**Tech Stack:** Vue 2, vue-i18n, vue-moment, CSV→JSON build script (Node.js ESM)

---

## 文件变更清单

| 文件 | 操作 |
|------|------|
| `web-ui/src/locales/translations.csv` | 修改：追加 `zh` 列（1162 行翻译） |
| `web-ui/src/locales/json/zh.i18n.json` | 自动生成（构建脚本产物，不手动编辑） |
| `web-ui/src/lang.js` | 修改：注册 `zh` locale |
| `web-ui/src/components/user/Account.vue` | 修改：语言选择器追加中文选项 |

---

## Task 1: 生成带中文翻译的 translations.csv

**Files:**
- Modify: `web-ui/src/locales/translations.csv`

**背景：** CSV 当前有 1162 条翻译行（含 header 共 1163 行），columns 为 `key,en,fr,es,nl`。需要追加 `zh` 列并为每行填写简体中文翻译。

- [ ] **Step 1: 用 Python 脚本读取 CSV、调用翻译逻辑，输出新 CSV**

在项目根目录（或任何临时位置）创建并运行以下脚本。该脚本使用 Claude API 批量翻译，每批 50 条以控制 token 用量。

```python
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

client = anthropic.Anthropic()

PLACEHOLDER_RE = re.compile(r'\{[^}]+\}')

def extract_placeholders(text):
    return PLACEHOLDER_RE.findall(text)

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
        model="claude-opus-4-7",
        max_tokens=4096,
        messages=[{
            "role": "user",
            "content": f"""You are a professional translator for a medical image analysis platform called Cytomine.
Translate the English UI strings to Simplified Chinese (zh-CN).

Rules:
1. Keep all placeholders like {{date}}, {{count}}, {{name}}, {{username}} exactly as-is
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
        # fill empties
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
        time.sleep(0.5)  # gentle rate limiting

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
```

- [ ] **Step 2: 安装依赖并运行脚本**

```bash
cd web-ui && pip install anthropic && cd ..
export ANTHROPIC_API_KEY=<your-key>
python3 scripts/translate_zh.py
```

期望输出示例：
```
Translating 1162 rows in batches of 50...
  Batch 1/24: keys 1-50
  Batch 2/24: keys 51-100
  ...
  Batch 24/24: keys 1151-1162
Done. Written to web-ui/src/locales/translations.csv
Missing translations (en non-empty but zh empty): 0
```

- [ ] **Step 3: 验证 CSV 格式正确**

```bash
python3 -c "
import csv
with open('web-ui/src/locales/translations.csv') as f:
    rows = list(csv.reader(f))
header = rows[0]
print('Header:', header)
assert header[-1] == 'zh', 'zh column missing'
assert len(header) == 6, f'Expected 6 cols, got {len(header)}'
# check no row has fewer columns than header
bad = [r for r in rows[1:] if len(r) != len(header)]
print(f'Malformed rows: {len(bad)}')
# spot-check a placeholder row
for r in rows[1:]:
    if '{' in r[1]:
        print('Placeholder sample:', r[0], '|', r[1], '|', r[-1])
        break
print('Total rows:', len(rows))
"
```

期望输出：
```
Header: ['key', 'en', 'fr', 'es', 'nl', 'zh']
Malformed rows: 0
Placeholder sample: activity-of-user | Activity of {username} | {username} 的活动
Total rows: 1163
```

- [ ] **Step 4: 人工抽查 10 条翻译质量**

```bash
python3 -c "
import csv
with open('web-ui/src/locales/translations.csv') as f:
    rows = list(csv.reader(f))
keys_to_check = ['about-cytomine','access-denied','annotation','image','project','review','ontology','tag','upload','zoom']
lookup = {r[0]: r for r in rows[1:]}
for k in keys_to_check:
    if k in lookup:
        r = lookup[k]
        print(f'{r[0]:30s}  EN: {r[1]:30s}  ZH: {r[-1]}')
"
```

检查中文文本语义是否合理，占位符是否保留完整。

- [ ] **Step 5: Commit CSV**

```bash
git add web-ui/src/locales/translations.csv
git commit -m "i18n: add Simplified Chinese (zh) translations to CSV"
```

---

## Task 2: 生成 zh.i18n.json 并验证

**Files:**
- Generate: `web-ui/src/locales/json/zh.i18n.json`

- [ ] **Step 1: 运行构建脚本生成 JSON**

```bash
cd web-ui
npm run translations-csv2json
```

期望输出：
```
generate translations files for [...]
Found 1162 translations in 5 language(s): ["en","fr","es","nl","zh"]
```

- [ ] **Step 2: 验证 zh.i18n.json 存在且格式正确**

```bash
cd web-ui
node -e "
const zh = require('./src/locales/json/zh.i18n.json');
const en = require('./src/locales/json/en.i18n.json');
const zhKeys = Object.keys(zh).length;
const enKeys = Object.keys(en).length;
console.log('zh top-level keys:', zhKeys);
console.log('en top-level keys:', enKeys);
// spot check a nested key
console.log('zh about-cytomine:', zh['about-cytomine']);
console.log('zh access-denied:', zh['access-denied']);
"
```

期望输出中 `zh` 与 `en` top-level key 数量相同，且 `about-cytomine` 显示中文值。

- [ ] **Step 3: Commit generated JSON**

```bash
git add web-ui/src/locales/json/zh.i18n.json
git commit -m "i18n: generate zh.i18n.json from translations CSV"
```

---

## Task 3: 注册 zh locale 到 vue-i18n

**Files:**
- Modify: `web-ui/src/lang.js:23-29`

- [ ] **Step 1: 编辑 lang.js，在 messages 对象末尾追加 zh 条目**

将 `web-ui/src/lang.js` 中的 `messages` 块从：

```js
  messages: {
    'en': require('./locales/json/en.i18n.json'),
    'es': require('./locales/json/es.i18n.json'),
    'fr': require('./locales/json/fr.i18n.json'),
    'nl': require('./locales/json/nl.i18n.json')
  }
```

修改为：

```js
  messages: {
    'en': require('./locales/json/en.i18n.json'),
    'es': require('./locales/json/es.i18n.json'),
    'fr': require('./locales/json/fr.i18n.json'),
    'nl': require('./locales/json/nl.i18n.json'),
    'zh': require('./locales/json/zh.i18n.json')
  }
```

- [ ] **Step 2: 验证文件语法无误**

```bash
cd web-ui
node -e "require('./src/lang.js')" 2>&1
```

期望：无输出（无报错）。若报错，检查 JSON 文件路径是否正确。

- [ ] **Step 3: Commit**

```bash
git add web-ui/src/lang.js
git commit -m "i18n: register zh locale in vue-i18n"
```

---

## Task 4: 在语言选择器中追加中文选项

**Files:**
- Modify: `web-ui/src/components/user/Account.vue:185-190`

- [ ] **Step 1: 编辑 Account.vue，在 languages 数组末尾追加中文**

将 `Account.vue` 中第 185-190 行的 `languages` 数组从：

```js
      languages: [
        {value: 'en', name:'English'},
        {value: 'fr', name:'Français'},
        {value: 'es', name:'Español'},
        {value: 'nl', name:'Nederlands'},
      ],
```

修改为：

```js
      languages: [
        {value: 'en', name:'English'},
        {value: 'fr', name:'Français'},
        {value: 'es', name:'Español'},
        {value: 'nl', name:'Nederlands'},
        {value: 'zh', name:'中文'},
      ],
```

- [ ] **Step 2: Commit**

```bash
git add web-ui/src/components/user/Account.vue
git commit -m "i18n: add Chinese option to language selector"
```

---

## Task 5: 端到端手工验收测试

**Files:** 无代码变更，仅验证

- [ ] **Step 1: 启动开发服务器**

```bash
cd web-ui
npm run serve
```

等待编译完成，浏览器打开 `http://localhost:8080`（或终端显示的端口）。

- [ ] **Step 2: 切换到中文并验证 UI**

1. 登录后进入右上角用户菜单 → Account / 账号设置
2. 在 Language 下拉框中选择"中文"
3. 点击保存
4. 验证以下内容：
   - 导航栏文字切换为中文
   - 项目列表页标题/按钮显示中文
   - 表单字段 label 显示中文
   - 日期显示格式符合中文习惯（使用 moment.js zh-cn locale）

- [ ] **Step 3: 验证 fallback 机制**

打开浏览器控制台，确认无 `[vue-i18n] Cannot translate the value of keypath` 警告（或仅有极少数非关键 key 的警告）。

- [ ] **Step 4: 验证 build 无报错**

```bash
cd web-ui
npm run build
```

期望：build 成功，`dist/` 目录生成，无编译错误。

- [ ] **Step 5: 最终 commit（如有遗漏文件）**

```bash
git status
# 确认所有变更已提交
```

若有未提交文件：
```bash
git add <file>
git commit -m "i18n: finalize Chinese language support"
```

---

## 潜在问题与处理

**问题：翻译脚本 API 超时**  
处理：脚本已分批（50条/批），重新运行会覆盖已有文件。可在脚本中增加断点续传逻辑（保存已翻译的 key 到临时文件）。

**问题：moment.js 日期未显示中文**  
`this.$moment.locale('zh')` 在 moment.js 中需要 `zh-cn` locale 包。检查：
```bash
node -e "const m = require('moment'); m.locale('zh-cn'); console.log(m().format('LLLL'))"
```
若显示中文则正常。若 `zh` 不能识别，在 `changeLanguageMixin` 中加映射：
```js
const momentLocaleMap = { zh: 'zh-cn' };
this.$moment.locale(momentLocaleMap[locale] || locale);
```

**问题：CSV 中含换行符的翻译破坏解析**  
`export_i18n_csv.mjs` 使用带引号的字段解析，标准 CSV 引号处理，Python `csv.writer` 也自动处理。如有异常，检查生成脚本输出的 `zh.i18n.json` 是否有截断的字符串。
