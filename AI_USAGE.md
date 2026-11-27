# AI Usage

## Tools used and what for
- **Gemini**: Used to scaffold the PSI and categorical PSI calculations in `nour/drift.py`, build the Egyptian National ID and mobile phone redaction logic in `nour/guards.py`, and wire the FastAPI service, Pydantic validation, and fallback metrics in `nour/service.py`.

## PII cases the AI-written regex missed at first (and how I found them)
- The initial regex only matched ASCII digits (`\d`) with contiguous formatting, which missed mixed Arabic-Indic/Persian numerals (`٠١٠...` / `۰۱۰...`), spaces/dashes inside the `+2` / `002` country prefix, and invalid calendar dates inside 14-digit National IDs (such as February 29 on a non-leap year or day 31 in a 30-day month).
- I caught these by testing against the spec's boundary requirements (mixed scripts, leap-year dates, unknown governorate codes, and overlapping phone/ID spans), then switched to `str.maketrans` digit normalization (preserving original offsets), added `datetime.date` and governorate validation, and enforced National ID precedence over overlapping phone matches.

## What the service does when the model is down (for a pharmacist)
If the AI prediction model is unavailable or receives unusual numbers outside its normal range, the system automatically switches to our standard pharmacy safety rules so you still get an immediate shortage risk rating without any delay or interruption.