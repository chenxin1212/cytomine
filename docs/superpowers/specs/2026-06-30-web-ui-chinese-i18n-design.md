# Web UI 简体中文国际化支持 — Design Spec

**Date:** 2026-06-30  
**Status:** Approved  
**Scope:** `web-ui` 子项目

---

## 背景

Cytomine web-ui 目前支持四种语言：英语（en）、法语（fr）、西班牙语（es）、荷兰语（nl）。翻译管理流程已成熟：

1. 所有翻译统一存储在 `web-ui/src/locales/translations.csv`（1163 条目，columns: key, en, fr, es, nl）
2. 构建/开发时执行 `npm run translations-csv2json` 将 CSV 转换为各语言 `src/locales/json/<lang>.i18n.json`
3. `src/lang.js` 用 `vue-i18n` 注册各语言包，并提供 `changeLanguageMixin`
4. 用户在 Account 设置页选择语言，保存到后端 `locale` 字段，登录时自动还原

## 目标

为 web-ui 增加简体中文（locale 代码：`zh`）支持，用户可在账号设置页切换到中文界面。

## 不在范围内

- 繁体中文（zh-TW）
- 后端 API 响应的本地化
- 新增翻译管理平台（Tolgee/Crowdin）

---

## 技术方案

### 核心方案：在 CSV 增加 `zh` 列

与现有工作流完全一致，不引入新机制。

**选择理由：**
- 零额外工具依赖
- 未来新增翻译 key 时自然包含中文
- 构建脚本 `export_i18n_csv.mjs` 自动识别新列，无需修改

### 翻译策略

- 用 AI（Claude）批量翻译全部 1163 条英文条目
- 含参数占位符（`{date}`、`{count}`、`{name}` 等）保留占位符原样，仅翻译周围文本
- 医学/图像分析专业术语使用标准中文译法（如 annotation→标注，ontology→本体，project→项目）
- 空翻译（原文为空）保持为空，`vue-i18n` fallback 机制会回退到英文

---

## 文件变更清单

| 文件 | 操作 | 说明 |
|------|------|------|
| `web-ui/src/locales/translations.csv` | 修改 | 第一行 header 追加 `zh`，所有行追加中文译文 |
| `web-ui/src/locales/json/zh.i18n.json` | 生成 | 由构建脚本自动生成，不手动编辑 |
| `web-ui/src/lang.js` | 修改 | `messages` 对象加入 `'zh'` 条目 |
| `web-ui/src/components/user/Account.vue` | 修改 | `languages` 数组加入 `{value: 'zh', name: '中文'}` |

---

## 详细设计

### translations.csv 格式

```
key,en,fr,es,nl,zh
about-cytomine,About Cytomine,À propos de Cytomine,Sobre Cytomine,Over Cytomine,关于 Cytomine
access-denied,Access denied,Accès non autorisé,Acceso denegado,Verboden Acces,访问被拒绝
...
```

含占位符示例：
```
you-are-reviewing-image-since,"You are reviewing this image since {date}","Cette image est en cours de validation depuis le {date}","Estás revisando esta imagen desde {date}","Deze afbeelding wordt gevalideerd sinds {date}","您正在审核此图像，自 {date} 起"
```

### lang.js 变更

```js
messages: {
  'en': require('./locales/json/en.i18n.json'),
  'fr': require('./locales/json/fr.i18n.json'),
  'es': require('./locales/json/es.i18n.json'),
  'nl': require('./locales/json/nl.i18n.json'),
  'zh': require('./locales/json/zh.i18n.json'),
}
```

### Account.vue 变更

```js
languages: [
  {value: 'en', name: 'English'},
  {value: 'fr', name: 'Français'},
  {value: 'es', name: 'Español'},
  {value: 'nl', name: 'Nederlands'},
  {value: 'zh', name: '中文'},
],
```

### 日期本地化

`changeLanguageMixin.changeLanguage()` 中已有 `this.$moment.locale(locale)`，moment.js 内置 `zh-cn` locale。由于 moment 的 locale 代码为 `zh-cn` 而非 `zh`，需确认传入值匹配。

**处理方式：** `changeLanguage` 方法已做 `language.toLowerCase()`，moment locale `zh` 在 moment.js 中会 fallback 到 `zh-cn`，无需额外处理。若出现日期显示异常，可在 `changeLanguageMixin` 中加一个 locale 映射表。

---

## 测试验收标准

1. 在账号设置页语言下拉框中能看到"中文"选项
2. 选择中文后，页面主要 UI 文本切换为简体中文
3. 刷新页面后语言设置保持（由后端 locale 字段驱动，无需前端额外处理）
4. 含占位符的文本（如日期、数量）正确渲染，占位符被实际值替换
5. 运行 `npm run build` 无报错，`zh.i18n.json` 文件正确生成
