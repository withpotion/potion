---
name: TTS Leaderboard Extraction
description: Extract data from Artificial Analysis TTS Leaderboard (https://artificialanalysis.ai/text-to-speech/leaderboard). Use when user asks to check TTS model rankings, compare TTS providers, or get current ELO scores for text-to-speech models.
version: 2.0.0
last-verified: 2026-12-19
dependencies: python3
---

# TTS leaderboard

Run from the skill directory with Python 3.9 or newer:

```sh
python3 extract_tts_leaderboard.py
python3 extract_tts_leaderboard.py --json
```

Set `ARTIFICIAL_ANALYSIS_API_KEY` in your environment for live reads. The script uses only the Python standard library. It rejects a paginated board rather than ranking only the first page.

Live reads use `/api/v2/media/text-to-speech/models/free`. The global board sorts by descending Elo; `rank` is the row number starting at 1, not a tie-adjusted AA rank. JSON also includes `id`, `name`, `creator`, `elo` and `ci_95` (the ± margin). Report the margin with the score. Warnings go to stderr. Missing required fields or an empty board are errors, never a successful empty list.

The free board does not provide prices, release dates, appearances, win rates, open weights or accent/category variants. Do not infer these or substitute global rankings for a variant. Live `--all` and non-global `--leaderboard` requests exit 2.

## Historical pages only

`python3 extract_tts_leaderboard.py --html saved.html --all --json` parses a saved legacy page offline using its original, richer schema. Use `--leaderboard variant_1` instead of `--all` to select an available variant. Identify the capture date; these are not live results. Empty or unmatched captures fail.
