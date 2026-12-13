---
name: social-publisher
description: Official-API trilingual social publishing skill for E:\doordie. Routes localized English, Hindi, and Telugu YouTube Shorts (3 separate channels) and Instagram Reels (3 separate Business accounts) via E:\doordie\Workspace\publish_social.py with strict language-channel safety, native SEO metadata, and mandatory --dry-run preflight checks.
---

# Social Publisher (`/social-publisher`)

Automated, official-API publishing engine (`E:\doordie\Workspace\publish_social.py`) delivering finished trilingual MP4s from `E:\doordie\Exports\` to **3 YouTube Shorts channels** (`en`, `hi`, `te`) and **3 Instagram Business Reels accounts** (`en`, `hi`, `te`).

---

## 1. Strict Channel Routing & Security Safety
- **Zero Cross-Posting:** Every upload checks both `metadata_<lang>.json` (`"lang": "<lang>"`) and `social_config.json` (`default_audio_language == "<lang>"`). A Telugu video can NEVER accidentally upload to an English or Hindi channel.
- **No Committed Credentials:** All real tokens and config (`Workspace/secrets/social_config.json`, `youtube_client_secret.json`, `token_yt_*.json`) are strictly excluded by `.gitignore`. Only `Workspace/secrets/social_config.example.json` is committed.
- **Safe Privacy Default:** Default YouTube `privacyStatus` is `"private"` unless `--privacy unlisted|public` is explicitly supplied.

---

## 2. Localized Metadata Schema (`Workspace/<slug>/metadata_<lang>.json`)
Create one JSON file per language (`metadata_en.json`, `metadata_hi.json`, `metadata_te.json`):
- `"lang"`: `"en"` | `"hi"` | `"te"` (must match export suffix).
- `"title"`: Native-script SEO hook **`<= 100` characters**, MUST contain **`#Shorts`**.
- `"description"`: Native-language 2–3 line hook + science explanation + 3–5 hashtags (`#Shorts`, topic tags).
- `"tags"`: 6–10 localized & English discovery keywords.
- `"instagram_caption"`: Native-language Reel caption + call-to-action + 6–10 targeted hashtags.
- `"drive_url"` *(optional)*: HTTPS Google Drive link (`publish_social.py` also falls back to `Workspace/automation_log.md` and converts `/file/d/<ID>/view` -> `https://drive.google.com/uc?export=download&id=<ID>`).

---

## 3. One-Time Setup & CLI Usage
1. Copy `E:\doordie\Workspace\secrets\social_config.example.json` -> `E:\doordie\Workspace\secrets\social_config.json` and place your Google Cloud OAuth Desktop `youtube_client_secret.json` in `Workspace/secrets/`.
2. Authenticate each YouTube channel once (sign in under the matching `en`, `hi`, or `te` brand/channel account in browser):
   ```powershell
   python E:\doordie\Workspace\publish_social.py --auth-yt en
   python E:\doordie\Workspace\publish_social.py --auth-yt hi
   python E:\doordie\Workspace\publish_social.py --auth-yt te
   ```
3. Fill in each Instagram Business `ig_user_id` and long-lived Meta Graph API `access_token` (`instagram_content_publish` permission) in `social_config.json`. *(Note: Meta Graph API fetches `video_url` from a public HTTPS URL; ensure uploaded Drive MP4s used for IG Reels are accessible via public HTTPS or `gdrive mutate share --type anyone --role reader` if requested.)*
4. **Always run `--dry-run` first** before publishing:
   ```powershell
   python E:\doordie\Workspace\publish_social.py --publish <slug> --langs en,hi,te --platforms youtube,instagram --dry-run
   ```
5. Publish live (logs all YouTube Shorts URLs & IG Reel IDs to `E:\doordie\Workspace\automation_log.md`):
   ```powershell
   python E:\doordie\Workspace\publish_social.py --publish <slug> --langs en,hi,te --platforms youtube,instagram --privacy private
   ```
