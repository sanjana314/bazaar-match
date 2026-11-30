# Contributing to bazaar-match

Thanks for helping! This project welcomes first-time contributors.

## Setup
```bash
git clone https://github.com/sanjana314/bazaar-match
cd bazaar-match
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
```

## Easy ways to contribute
- **Add brand aliases** in `normalize.BRAND_ALIASES` (regional and Indian brands especially)
- **Add Hinglish or regional words** to `HINGLISH_MAP` / `CONDITION_WORDS`, with a test
- **Report a mis-parsed title**: open an issue with the raw text and what you expected
- Improve docs and examples

## Pull request checklist
- [ ] Tests added or updated (`pytest` passes)
- [ ] `ruff check .` and `ruff format --check .` pass
- [ ] No real user data. Use `synth` or hand-written examples only.
- [ ] One logical change per PR

## Privacy
Never commit real listings, phone numbers, names or other marketplace data. All examples must be synthetic.
