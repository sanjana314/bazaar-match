# Roadmap

## v0.2: Language coverage
- [ ] Devanagari → Latin transliteration (`नया` → `naya` → `new`)
- [ ] Tamil, Telugu, Bengali and Marathi condition and price vocabulary
- [ ] Spelling-variant handling (`samsang`, `iphon`, `activa`/`activaa`)

## v0.3: Matching quality
- [ ] Optional embedding matcher (`pip install bazaar-match[embeddings]`) using multilingual sentence models
- [ ] MinHash/LSH backend for million-listing de-duplication
- [ ] Image-hash duplicate detection hook

## v0.4: Taxonomy and benchmarks
- [ ] Open category taxonomy for Indian C2C (phones → brand → model)
- [ ] Public labelled benchmark: duplicate pairs and query–listing relevance
- [ ] Time-series supply–demand (weekly trends, seasonality around Diwali and the academic year)

## Integrations
- [ ] dbt package version of the metrics
- [ ] Streamlit dashboard example
