https://github.com/rubynor/bigfive-web converted to python and reduced to CLI interface

# Five Factor CLI

Python 3 CLI for taking the IPIP-NEO-120 survey, scoring it, and generating charts/result text.

## Requirements

- Python 3.10+
- Dependencies in `requirements.txt` installed (`pip install -r requirements.txt`)
- Node/TS question source is already checked in under `questions/src/data/<lang>/`; the CLI reads the `.ts` files directly (no build step needed).

## Commands (five_factor_cli.py)

### 1) Take the survey interactively

Stores direction-correct scores by default (recommended):
```
python five_factor_cli.py take --lang en --out answers.json
```

Store raw scores instead (then use `--answers-raw` when scoring):
```
python five_factor_cli.py take --lang en --out answers_raw.json --raw
```

### 2) Export questions + choices to JSON scaffold
```
python five_factor_cli.py questions --lang en --out questions_en.json
```

### 3) Score answers, emit CSV, charts, and scores.json

Using pre-reversed answers (default from `take`):
```
python five_factor_cli.py score \
  --answers answers.json \
  --questions-ts questions/src/data/en/questions.ts \
  --out-dir ./bigfive_output
```

Using raw answers (collected with `--raw`):
```
python five_factor_cli.py score \
  --answers answers_raw.json \
  --questions-ts questions/src/data/en/questions.ts \
  --out-dir ./bigfive_output \
  --answers-raw
```

Outputs: `meta.json`, `domains.csv`, `facets.csv`, `scores.json`, and PNG charts (`domains_bar.png`, `domains_radar.png`, `facets_heatmap.png`, `facets_<DomainCode>_bars.png`).

### 4) Generate result text from scores.json
```
python five_factor_cli.py results --scores ./bigfive_output/scores.json --lang en --out results_text.json
```

## Notes

- Language support: currently wired for English (`en`). Add other languages by pointing `--questions-ts` to the respective TS file and adding templates to `result_templates_en.py` or a sibling file.
- Keyed reversal is handled automatically when taking the survey (direction-correct storage). If you store raw scores, pass `--answers-raw` to scoring.

## License

[MIT](LICENSE)
