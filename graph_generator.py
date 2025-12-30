import json
import re
import ast
import os
import argparse
from collections import defaultdict

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

ANSWERS_PATH = ""
QUESTIONS_TS_PATH = ""


DOMAIN_NAMES = {
    "N": "Neuroticism",
    "E": "Extraversion",
    "O": "Openness to Experience",
    "A": "Agreeableness",
    "C": "Conscientiousness",
}

FACET_NAMES = {
    "N": {
        1: "Anxiety",
        2: "Anger",
        3: "Depression",
        4: "Self-Consciousness",
        5: "Immoderation",
        6: "Vulnerability",
    },
    "E": {
        1: "Friendliness",
        2: "Gregariousness",
        3: "Assertiveness",
        4: "Activity Level",
        5: "Excitement-Seeking",
        6: "Cheerfulness",
    },
    "O": {
        1: "Imagination",
        2: "Artistic Interests",
        3: "Emotionality",
        4: "Adventurousness",
        5: "Intellect",
        6: "Liberalism",
    },
    "A": {
        1: "Trust",
        2: "Morality",
        3: "Altruism",
        4: "Cooperation",
        5: "Modesty",
        6: "Sympathy",
    },
    "C": {
        1: "Self-Efficacy",
        2: "Orderliness",
        3: "Dutifulness",
        4: "Achievement-Striving",
        5: "Self-Discipline",
        6: "Cautiousness",
    },
}


def load_questions_from_ts(path: str):
    """
    Parses a questions.ts file that contains:
      const questions = [ { id: "...", domain: "N", facet: 1, keyed: "minus", ... }, ... ]
      export default questions
    Returns list[dict].
    """
    ts = open(path, "r", encoding="utf-8").read()

    m = re.search(
        r"const\s+questions\s*=\s*(\[\s*[\s\S]*?\]\s*)\s*export\s+default",
        ts,
    )
    if not m:
        raise ValueError("Could not find `const questions = [...] export default` block in questions.ts")

    arr = m.group(1)

    # Convert TS/JS object literal array -> Python literal
    arr_py = re.sub(r"(\b[a-zA-Z_]\w*\b)\s*:", r"'\1':", arr)
    arr_py = arr_py.replace("true", "True").replace("false", "False").replace("null", "None")
    arr_py = re.sub(r",\s*([}\]])", r"\1", arr_py)

    questions = ast.literal_eval(arr_py)
    if not isinstance(questions, list) or not questions:
        raise ValueError("Parsed questions is empty or not a list")

    need = {"id", "domain", "facet"}
    for q in questions:
        if not isinstance(q, dict) or not need.issubset(q.keys()):
            raise ValueError(f"Question missing required fields {need}: {q}")

    # keyed is optional for pre-reversed mode, but required for raw mode
    return questions


def recode_if_needed(score_1_to_5: int, keyed: str, answers_pre_reversed: bool) -> int:
    """
    If answers are pre-reversed (direction-correct), return score as-is.
    If answers are raw, apply keyed reversal on minus items.
    """
    if answers_pre_reversed:
        return score_1_to_5
    # raw answers -> apply keyed
    if keyed not in ("plus", "minus"):
        raise ValueError(f"Invalid keyed value: {keyed!r} (expected 'plus' or 'minus')")
    return (6 - score_1_to_5) if keyed == "minus" else score_1_to_5


def pct_from_mean(mean_1_to_5: float) -> float:
    return (mean_1_to_5 - 1.0) / 4.0 * 100.0


def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)


def plot_domains_bar(domains_df: pd.DataFrame, out_path: str):
    order_map = {"N": 0, "E": 1, "O": 2, "A": 3, "C": 4}
    df = domains_df.sort_values("domain_code", key=lambda s: s.map(order_map)).reset_index(drop=True)

    x = np.arange(len(df))
    y = df["pct_0_to_100"].to_numpy()

    plt.figure(figsize=(10, 5))
    plt.bar(x, y)
    plt.xticks(x, [f"{c}\n{n}" for c, n in zip(df["domain_code"], df["domain_name"])])
    plt.ylim(0, 100)
    plt.ylabel("Score (0–100)")
    plt.title("Big Five Domain Profile")
    for i, val in enumerate(y):
        plt.text(i, min(100, val + 2), f"{val:.1f}", ha="center", va="bottom", fontsize=9)
    plt.tight_layout()
    plt.savefig(out_path, dpi=200)
    plt.close()


def plot_domains_radar(domains_df: pd.DataFrame, out_path: str):
    order = ["N", "E", "O", "A", "C"]
    df = domains_df.set_index("domain_code").loc[order].reset_index()

    labels = [f"{row.domain_code} ({row.domain_name})" for row in df.itertuples(index=False)]
    values = df["pct_0_to_100"].to_numpy()

    angles = np.linspace(0, 2 * np.pi, len(labels), endpoint=False)
    values_loop = np.concatenate([values, [values[0]]])
    angles_loop = np.concatenate([angles, [angles[0]]])

    plt.figure(figsize=(7.5, 7.5))
    ax = plt.subplot(111, polar=True)
    ax.plot(angles_loop, values_loop, linewidth=2)
    ax.fill(angles_loop, values_loop, alpha=0.15)
    ax.set_thetagrids(angles * 180 / np.pi, labels, fontsize=9)
    ax.set_ylim(0, 100)
    ax.set_rgrids([20, 40, 60, 80, 100], angle=90, fontsize=8)
    ax.set_title("Big Five Radar Profile (0–100)", va="bottom")
    plt.tight_layout()
    plt.savefig(out_path, dpi=200)
    plt.close()


def plot_facets_heatmap(facets_df: pd.DataFrame, out_path: str):
    domain_order = ["N", "E", "O", "A", "C"]
    facet_order = [1, 2, 3, 4, 5, 6]

    pivot = facets_df.pivot_table(
        index="domain_code",
        columns="facet_number",
        values="pct_0_to_100",
        aggfunc="first"
    ).reindex(index=domain_order, columns=facet_order)

    data = pivot.to_numpy()

    plt.figure(figsize=(11, 5.5))
    ax = plt.gca()
    im = ax.imshow(data, aspect="auto")

    ax.set_yticks(np.arange(len(domain_order)))
    ax.set_yticklabels([f"{d} {DOMAIN_NAMES[d]}" for d in domain_order], fontsize=10)

    ax.set_xticks(np.arange(len(facet_order)))
    ax.set_xticklabels([str(i) for i in facet_order], fontsize=10)
    ax.set_xlabel("Facet number (1–6)")
    ax.set_title("Facet Heatmap (0–100)")

    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            v = data[i, j]
            if np.isfinite(v):
                ax.text(j, i, f"{v:.0f}", ha="center", va="center", fontsize=9)

    plt.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    plt.tight_layout()
    plt.savefig(out_path, dpi=200)
    plt.close()


def plot_facets_by_domain(facets_df: pd.DataFrame, out_dir: str):
    for d in ["N", "E", "O", "A", "C"]:
        sub = facets_df[facets_df["domain_code"] == d].sort_values("facet_number").reset_index(drop=True)
        x = np.arange(len(sub))
        y = sub["pct_0_to_100"].to_numpy()

        labels = [f"{d}{int(fn)}\n{nm}" for fn, nm in zip(sub["facet_number"], sub["facet_name"])]

        plt.figure(figsize=(10, 5))
        plt.bar(x, y)
        plt.xticks(x, labels)
        plt.ylim(0, 100)
        plt.ylabel("Score (0–100)")
        plt.title(f"{d} {DOMAIN_NAMES[d]} — Facet Profile")
        for i, val in enumerate(y):
            plt.text(i, min(100, val + 2), f"{val:.1f}", ha="center", va="bottom", fontsize=9)
        plt.tight_layout()
        plt.savefig(os.path.join(out_dir, f"facets_{d}_bars.png"), dpi=200)
        plt.close()


def compute_scores(answers_path: str, questions_ts_path: str, answers_pre_reversed: bool):
    answers_payload = json.load(open(answers_path, "r", encoding="utf-8"))
    answers = answers_payload.get("answers", [])
    if not isinstance(answers, list):
        raise ValueError("Input JSON must contain an 'answers' list")

    questions = load_questions_from_ts(questions_ts_path)
    q_by_id = {q["id"]: q for q in questions}

    # Validate IDs match
    answer_ids = {a["id"] for a in answers}
    question_ids = set(q_by_id.keys())
    missing_in_questions = answer_ids - question_ids
    missing_in_answers = question_ids - answer_ids
    if missing_in_questions:
        raise ValueError(f"Answer IDs not found in questions.ts (up to 10): {sorted(missing_in_questions)[:10]}")
    if missing_in_answers:
        raise ValueError(f"Question IDs missing in answers file (up to 10): {sorted(missing_in_answers)[:10]}")

    # Accumulators
    domain_sum = defaultdict(int)
    domain_count = defaultdict(int)
    facet_sum = defaultdict(int)
    facet_count = defaultdict(int)

    for a in answers:
        q = q_by_id[a["id"]]
        raw = int(a["score"])
        if raw < 1 or raw > 5:
            raise ValueError(f"Invalid score {raw} for id={a['id']} (expected 1..5)")

        keyed = str(q.get("keyed", "plus"))
        scored = recode_if_needed(raw, keyed, answers_pre_reversed)

        d = str(q["domain"])
        f = int(q["facet"])

        domain_sum[d] += scored
        domain_count[d] += 1
        facet_sum[(d, f)] += scored
        facet_count[(d, f)] += 1

    domain_order = ["N", "E", "O", "A", "C"]

    domains_rows = []
    for d in domain_order:
        n = domain_count[d]
        total = domain_sum[d]
        mean = total / n
        domains_rows.append({
            "domain_code": d,
            "domain_name": DOMAIN_NAMES.get(d, d),
            "count": n,
            "sum": total,
            "mean_1_to_5": mean,
            "pct_0_to_100": pct_from_mean(mean),
        })
    domains_df = pd.DataFrame(domains_rows)

    facets_rows = []
    for d in domain_order:
        for f in range(1, 7):
            n = facet_count[(d, f)]
            total = facet_sum[(d, f)]
            mean = total / n
            facets_rows.append({
                "domain_code": d,
                "domain_name": DOMAIN_NAMES.get(d, d),
                "facet_number": f,
                "facet_code": f"{d}{f}",
                "facet_name": FACET_NAMES.get(d, {}).get(f, f"{d}{f}"),
                "count": n,
                "sum": total,
                "mean_1_to_5": mean,
                "pct_0_to_100": pct_from_mean(mean),
            })
    facets_df = pd.DataFrame(facets_rows)

    meta = {
        "answers_count": len(answers),
        "currentQuestionIndex": answers_payload.get("currentQuestionIndex"),
        "scale": "1..5",
        "answers_pre_reversed": bool(answers_pre_reversed),
        "scoring_note": (
            "Scores used as-is (pre-reversed)."
            if answers_pre_reversed
            else "Reverse-scored minus-keyed items as (6 - raw_score)."
        ),
    }

    return meta, domains_df, facets_df


def main():
    parser = argparse.ArgumentParser(
        description="Score IPIP-NEO-120 answers and generate visualizations (bar/radar/heatmap)."
    )
    parser.add_argument(
        "--answers",
        default=ANSWERS_PATH,
        help="Path to answers JSON (default: /mnt/data/2025-12-29_Five-factor.json)",
    )
    parser.add_argument(
        "--questions-ts",
        default=QUESTIONS_TS_PATH,
        help="Path to questions.ts (default: /mnt/data/questions.ts)",
    )
    parser.add_argument(
        "--out-dir",
        default="./bigfive_output",
        help="Output directory for CSV + PNG charts (default: ./bigfive_output)",
    )

    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--answers-pre-reversed",
        action="store_true",
        help="Treat answers.json scores as already reversed for minus items (DEFAULT).",
    )
    mode.add_argument(
        "--answers-raw",
        action="store_true",
        help="Treat answers.json scores as raw and apply keyed reversal for minus items.",
    )

    parser.add_argument(
        "--show",
        action="store_true",
        help="Show plots interactively (also saves PNGs).",
    )
    args = parser.parse_args()

    # Default behavior: pre-reversed
    answers_pre_reversed = True
    if args.answers_raw:
        answers_pre_reversed = False

    ensure_dir(args.out_dir)

    meta, domains_df, facets_df = compute_scores(args.answers, args.questions_ts, answers_pre_reversed)

    # Save outputs
    meta_path = os.path.join(args.out_dir, "meta.json")
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    domains_csv = os.path.join(args.out_dir, "domains.csv")
    facets_csv = os.path.join(args.out_dir, "facets.csv")

    domains_df.assign(
        mean_1_to_5=lambda df: df["mean_1_to_5"].round(6),
        pct_0_to_100=lambda df: df["pct_0_to_100"].round(6),
    ).to_csv(domains_csv, index=False)

    facets_df.assign(
        mean_1_to_5=lambda df: df["mean_1_to_5"].round(6),
        pct_0_to_100=lambda df: df["pct_0_to_100"].round(6),
    ).to_csv(facets_csv, index=False)

    # Plots
    domains_bar_path = os.path.join(args.out_dir, "domains_bar.png")
    domains_radar_path = os.path.join(args.out_dir, "domains_radar.png")
    facets_heatmap_path = os.path.join(args.out_dir, "facets_heatmap.png")

    plot_domains_bar(domains_df, domains_bar_path)
    plot_domains_radar(domains_df, domains_radar_path)
    plot_facets_heatmap(facets_df, facets_heatmap_path)
    plot_facets_by_domain(facets_df, args.out_dir)

    if args.show:
        for p in [domains_bar_path, domains_radar_path, facets_heatmap_path]:
            img = plt.imread(p)
            plt.figure(figsize=(10, 6))
            plt.imshow(img)
            plt.axis("off")
            plt.title(os.path.basename(p))
        plt.show()

    print("Done.")
    print(f"Meta:   {meta_path}")
    print(f"CSV:    {domains_csv}")
    print(f"CSV:    {facets_csv}")
    print(f"Charts: {domains_bar_path}")
    print(f"Charts: {domains_radar_path}")
    print(f"Charts: {facets_heatmap_path}")
    print("Charts: facets_<DomainCode>_bars.png (in the same output folder)")


if __name__ == "__main__":
    main()
