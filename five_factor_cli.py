import argparse
import json
import os
from typing import Dict

from graph_generator import (
    compute_scores,
    ensure_dir,
    plot_domains_bar,
    plot_domains_radar,
    plot_facets_by_domain,
    plot_facets_heatmap,
)
from questions_loader import get_info as get_questions_info, get_items as get_questions
from result_templates_en import generate_result


def bucket_from_pct(pct: float) -> str:
    """
    Map 0-100 percentile to result bucket used by templates.
    Simple thresholds: <34 = low, 34-66 = neutral, >66 = high.
    """
    if pct < 34:
        return "low"
    if pct <= 66:
        return "neutral"
    return "high"


def build_scores(domains_df, facets_df) -> Dict[str, Dict]:
    """
    Convert domain/facet aggregates into the Scores structure expected by generate_result.
    """
    scores: Dict[str, Dict] = {}
    for row in domains_df.itertuples(index=False):
        scores[row.domain_code] = {
            "score": int(row.sum),
            "count": int(row.count),
            "result": bucket_from_pct(float(row.pct_0_to_100)),
            "facet": {},
        }
    for row in facets_df.itertuples(index=False):
        scores[row.domain_code]["facet"][str(row.facet_number)] = {
            "score": int(row.sum),
            "count": int(row.count),
            "result": bucket_from_pct(float(row.pct_0_to_100)),
        }
    return scores


def cmd_questions(args):
    items = get_questions(language=args.lang)
    payload = {
        "info": get_questions_info(),
        "language": args.lang,
        "questions": items,
    }
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print(f"Wrote questions to {args.out}")


def cmd_score(args):
    ensure_dir(args.out_dir)
    meta, domains_df, facets_df = compute_scores(args.answers, args.questions_ts, answers_pre_reversed=not args.answers_raw)

    # CSVs
    domains_csv = os.path.join(args.out_dir, "domains.csv")
    facets_csv = os.path.join(args.out_dir, "facets.csv")
    domains_df.to_csv(domains_csv, index=False)
    facets_df.to_csv(facets_csv, index=False)

    # Charts
    domains_bar_path = os.path.join(args.out_dir, "domains_bar.png")
    domains_radar_path = os.path.join(args.out_dir, "domains_radar.png")
    facets_heatmap_path = os.path.join(args.out_dir, "facets_heatmap.png")
    plot_domains_bar(domains_df, domains_bar_path)
    plot_domains_radar(domains_df, domains_radar_path)
    plot_facets_heatmap(facets_df, facets_heatmap_path)
    plot_facets_by_domain(facets_df, args.out_dir)

    scores = build_scores(domains_df, facets_df)
    scores_path = os.path.join(args.out_dir, "scores.json")
    with open(scores_path, "w", encoding="utf-8") as fh:
        json.dump(scores, fh, ensure_ascii=False, indent=2)

    meta_path = os.path.join(args.out_dir, "meta.json")
    with open(meta_path, "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=2)

    print("Scoring complete.")
    print(f"Meta:   {meta_path}")
    print(f"Scores: {scores_path}")
    print(f"CSV:    {domains_csv}")
    print(f"CSV:    {facets_csv}")
    print(f"Charts: {domains_bar_path}")
    print(f"Charts: {domains_radar_path}")
    print(f"Charts: {facets_heatmap_path}")
    print("Charts: facets_<DomainCode>_bars.png in the same folder")


def cmd_results(args):
    scores = json.load(open(args.scores, "r", encoding="utf-8"))
    results = generate_result(scores, language=args.lang)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(results, fh, ensure_ascii=False, indent=2)
    print(f"Wrote result text to {args.out}")


def prompt_answer(question: dict, store_raw: bool) -> int:
    """
    Ask the user for a 1-5 response on a single line. If store_raw is False, apply keyed reversal
    so the stored score is direction-correct.
    """
    while True:
        val = input(f"Q{question['num']:03d} {question['text']} (1-5): ").strip()
        if val in {"1", "2", "3", "4", "5"}:
            raw = int(val)
            if store_raw:
                return raw
            # pre-reversed storage
            return (6 - raw) if question["keyed"] == "minus" else raw
        print("Please enter a number from 1 to 5.")


def cmd_take(args):
    items = get_questions(language=args.lang)
    print("\nAnswer each statement with a number 1-5 using the scale below:")
    print(" 1 Very Inaccurate | 2 Moderately Inaccurate | 3 Neither | 4 Moderately Accurate | 5 Very Accurate")
    print("(Direction for minus-keyed items is handled automatically.)\n\n")
    answers = []
    for q in items:
        score = prompt_answer(q, store_raw=args.raw)
        answers.append({"id": q["id"], "score": score})

    payload = {
        "answers": answers,
        "language": args.lang,
        "currentQuestionIndex": len(answers),
        "answers_pre_reversed": not args.raw,
    }
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, indent=2)
    print(f"Wrote answers to {args.out}")


def build_parser():
    parser = argparse.ArgumentParser(description="Big Five CLI (questions, scoring, result text, charts)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_q = sub.add_parser("questions", help="Export questions + choices to JSON scaffold")
    p_q.add_argument("--lang", default="en", help="Language code (default: en)")
    p_q.add_argument("--out", default="questions_en.json", help="Output JSON path")
    p_q.set_defaults(func=cmd_questions)

    p_s = sub.add_parser("score", help="Score answers JSON and emit CSV + scores JSON")
    p_s.add_argument("--answers", required=True, help="Path to answers JSON (with 'answers' array)")
    p_s.add_argument("--questions-ts", required=True, help="Path to questions.ts for the same language")
    p_s.add_argument("--out-dir", default="./bigfive_output", help="Output directory")
    mode = p_s.add_mutually_exclusive_group()
    mode.add_argument("--answers-raw", action="store_true", help="Answers are raw; apply keyed reversal")
    mode.add_argument("--answers-pre-reversed", action="store_true", help="Answers already reversed (default)")
    p_s.set_defaults(func=cmd_score)

    p_r = sub.add_parser("results", help="Generate result text from scores.json")
    p_r.add_argument("--scores", required=True, help="Path to scores.json")
    p_r.add_argument("--lang", default="en", help="Language code (default: en)")
    p_r.add_argument("--out", default="results_text.json", help="Output JSON path")
    p_r.set_defaults(func=cmd_results)

    p_t = sub.add_parser("take", help="Run the survey interactively and write answers.json")
    p_t.add_argument("--lang", default="en", help="Language code (default: en)")
    p_t.add_argument("--out", default="answers.json", help="Output answers JSON path")
    mode = p_t.add_mutually_exclusive_group()
    mode.add_argument("--raw", action="store_true", help="Store raw 1-5 scores (use --answers-raw when scoring)")
    mode.add_argument("--pre-reversed", action="store_true", help="Store direction-correct scores (DEFAULT)")
    p_t.set_defaults(func=cmd_take)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "score" and not args.answers_pre_reversed:
        # Default behavior: pre-reversed unless --answers-raw is set
        args.answers_pre_reversed = not args.answers_raw
    args.func(args)


if __name__ == "__main__":
    main()
