"""Command-line entry point for local use.

    shortlist check-fact-sheet data/private/fact_sheet.yaml
    shortlist check-selection selection.json --fact-sheet data/private/fact_sheet.yaml
    shortlist render selection.json --fact-sheet data/private/fact_sheet.yaml --out out/
    shortlist report selection.json --fact-sheet data/private/fact_sheet.yaml --out out/ \
        --base base_selection.json --keywords keywords.txt

``render`` runs the selection checks, writes resume.docx, resume.pdf and resume.json (the
render input), then runs the file checks on what it wrote. Pass earlier resume.json files
with ``--approved`` to compare titles and dates against resumes already approved.

``tailor`` is the whole pipeline for one posting: a model drafts the selection, every hard
check runs, a failing draft gets one repair, and the resume files and the report are
written. It calls a paid service. It needs a Claude API sign-in
(``ant auth login``) or ANTHROPIC_API_KEY in the environment.

    shortlist tailor posting.txt --fact-sheet data/private/fact_sheet.yaml --out out/

``score`` fetches one public job board, screens each chosen posting with the Bedrock
Guardrails prompt-attack filter, and scores the safe ones with Haiku. It calls two paid
services: it needs AWS credentials (``aws sso login --profile shortlist``, then
``AWS_PROFILE=shortlist``) and a Claude API sign-in. ``--limit`` caps what it spends.

    shortlist score --ats ashby --board example --company Example --title engineer \
        --profile data/private/profile.yaml --fact-sheet data/private/fact_sheet.yaml \
        --guardrail-id ID --guardrail-version 1 --out out/scores.json

``eval-scoring`` runs the scoring eval set (``evals/scoring``): fictional postings, each
scored ``--runs`` times through the same screen and model as ``score``. It reports pass^k
and the run-to-run spread of the scores, and stops before ``--budget-usd`` is passed. It
needs the same sign-ins as ``score``. Run it by hand; CI checks the set without a model.
``--bedrock-model`` scores through Bedrock with the deployed inference profile instead of
the Claude API, so the run measures the model the Lambda calls.

    shortlist eval-scoring --guardrail-id ID --guardrail-version 1 --out out/eval-scoring.json \
        --bedrock-model global.anthropic.claude-haiku-4-5-20251001-v1:0

``seed-boards`` loads the boards file into ``company_boards`` through the Data API: new
boards are added, a changed company name is updated, and a listed board that was disabled
is enabled again. It never touches what the poller keeps (ETag, last poll, failures,
back-off). A board missing from the file stays as it is unless ``--disable-missing`` is
given; it is then disabled, never deleted. ``--dry-run`` prints the changes and writes
nothing. It needs AWS credentials and the database settings the Lambdas use:
``DB_CLUSTER_ARN``, ``DB_SECRET_ARN`` and ``DB_NAME`` (the ``shortlist-data`` stack's
outputs ``ClusterArn``, ``SecretArn`` and ``DatabaseName``), and ``AWS_REGION``
(us-east-2 by default). It prints the ``ats/token`` of each board it changes, which
reflects the job search; keep that output out of public places.

    shortlist seed-boards data/private/boards.yaml --dry-run

``report`` writes report.json and report.md: what the selection changes from the base
resume (another selection file), how each reworded bullet differs from its fact, and
which posting terms the resume covers. Terms come from ``--keywords`` (one per line),
from ``--posting`` (posting text, searched for skills the fact sheet names), or both.

Except for ``score`` and ``seed-boards``, output is limited to counts, IDs, posting terms
and issue locations. Fact text and contact details are never printed, so the output is safe
to paste into a chat or a log. ``score`` prints the model's rationale, which may describe
your experience.
The report files do quote fact text; they belong with the resume files.
"""

import argparse
import hashlib
import json
import os
import sys
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path

from shortlist.discovery.boards import Board, BoardParseError, board_url, parse_board
from shortlist.discovery.http import FetchError, FetchResult, HostThrottle, UrllibFetcher
from shortlist.errors import FactSheetError, RenderError
from shortlist.evals.scoring_cases import Case, EvalError, load_suite, problems
from shortlist.evals.scoring_live import Run, run_live, summary_lines, to_json
from shortlist.fact_sheet import FactSheet, FactSheetIndex, load_fact_sheet
from shortlist.intake.dataapi_store import StoreConfigurationError, data_api_store, error_code
from shortlist.intake.seed import BoardCatalog, BoardsFileError, load_boards_file, plan_seed
from shortlist.llm import LanguageModel, ModelError
from shortlist.llm.claude_api import SCORING, TAILORING, ClaudeApiModel
from shortlist.pipeline import Evaluation, evaluate
from shortlist.rendering import RenderInput, canonical_json, lay_out
from shortlist.report import Report, build_report, known_terms_in, to_markdown
from shortlist.scoring import (
    ProfileError,
    ScoringError,
    assess_posting,
    load_scoring_profile,
    scoring_context,
)
from shortlist.screening import GuardrailsScreen, PromptScreen, ScreenError
from shortlist.selection import Selection
from shortlist.tailoring import tailor
from shortlist.tailoring.budget import PAGE_LINES, estimated_lines
from shortlist.validation import (
    DEFAULT_MAX_PAGES,
    CheckResult,
    SelectionReport,
    Status,
    validate_selection,
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="shortlist")
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check-fact-sheet", help="validate a fact sheet file")
    check.add_argument("path", type=Path)
    select = commands.add_parser(
        "check-selection", help="run hard checks 1, 3, 4 and 5 on a resume selection"
    )
    select.add_argument("path", type=Path)
    select.add_argument("--fact-sheet", type=Path, required=True)
    render = commands.add_parser(
        "render", help="check a resume selection, write the resume files, then check the files"
    )
    render.add_argument("path", type=Path)
    render.add_argument("--fact-sheet", type=Path, required=True)
    render.add_argument("--out", type=Path, required=True, help="directory to write into")
    render.add_argument("--max-pages", type=int, default=DEFAULT_MAX_PAGES)
    render.add_argument(
        "--approved",
        type=Path,
        nargs="*",
        default=[],
        metavar="RESUME_JSON",
        help="resume.json files from resumes already approved (hard check 7)",
    )
    report = commands.add_parser(
        "report", help="write the diff against the base resume and the keyword report"
    )
    report.add_argument("path", type=Path)
    report.add_argument("--fact-sheet", type=Path, required=True)
    report.add_argument("--out", type=Path, required=True, help="directory to write into")
    report.add_argument("--base", type=Path, help="the base resume, as a selection file")
    report.add_argument("--keywords", type=Path, help="posting terms, one per line")
    report.add_argument("--posting", type=Path, help="posting text, searched for known skills")
    draft = commands.add_parser(
        "tailor", help="draft a resume for a posting with a model, then check and render it"
    )
    draft.add_argument("posting", type=Path, help="the posting as a text file")
    draft.add_argument("--fact-sheet", type=Path, required=True)
    draft.add_argument("--out", type=Path, required=True, help="directory to write into")
    draft.add_argument("--base", type=Path, help="the base resume, as a selection file")
    draft.add_argument("--model", default=TAILORING.model)
    draft.add_argument("--max-pages", type=int, default=DEFAULT_MAX_PAGES)
    draft.add_argument("--approved", type=Path, nargs="*", default=[], metavar="RESUME_JSON")
    score = commands.add_parser(
        "score",
        help="fetch one job board, screen its postings for prompt injection, and score fit",
    )
    score.add_argument("--ats", choices=["greenhouse", "lever", "ashby"], required=True)
    score.add_argument("--board", required=True, help="the board token, as in its URL")
    score.add_argument("--company", required=True)
    score.add_argument("--profile", type=Path, required=True)
    score.add_argument("--fact-sheet", type=Path, required=True)
    score.add_argument("--guardrail-id", required=True)
    score.add_argument("--guardrail-version", required=True)
    score.add_argument("--title", default="", help="score only titles containing this text")
    score.add_argument("--limit", type=int, default=3, help="at most this many postings")
    score.add_argument("--out", type=Path, required=True, help="JSON file to write")
    evals = commands.add_parser(
        "eval-scoring",
        help="score the fictional eval postings k times each with the live screen and model",
    )
    evals.add_argument("--suite", type=Path, default=Path("evals") / "scoring")
    evals.add_argument("--guardrail-id", required=True)
    evals.add_argument("--guardrail-version", required=True)
    evals.add_argument("--runs", type=int, default=3, help="runs per case (the k of pass^k)")
    evals.add_argument("--budget-usd", type=float, default=0.50, help="stop before spending more")
    evals.add_argument(
        "--bedrock-model",
        metavar="PROFILE_ID",
        help="score through Bedrock with this inference profile, as deployed, "
        "instead of the Claude API",
    )
    evals.add_argument(
        "--case", action="append", default=[], help="run only this case; may be repeated"
    )
    evals.add_argument("--out", type=Path, required=True, help="JSON file to write")
    seed = commands.add_parser(
        "seed-boards", help="add or update company_boards from a boards file, through the Data API"
    )
    seed.add_argument("path", type=Path, nargs="?", default=Path("data/private/boards.yaml"))
    seed.add_argument("--dry-run", action="store_true", help="print the changes, write nothing")
    seed.add_argument(
        "--disable-missing",
        action="store_true",
        help="disable enabled boards that are not in the file (never deletes them)",
    )
    args = parser.parse_args(argv)

    if args.command == "check-selection":
        return _check_selection(args.path, args.fact_sheet)
    if args.command == "render":
        return _render(args.path, args.fact_sheet, args.out, args.max_pages, args.approved)
    if args.command == "tailor":
        return _tailor(
            args.posting,
            args.fact_sheet,
            args.out,
            args.base,
            drafting_model(args.model),
            args.max_pages,
            args.approved,
        )
    if args.command == "score":
        return _score(
            Board(ats=args.ats, token=args.board, company=args.company),
            args.profile,
            args.fact_sheet,
            guardrail_screen(args.guardrail_id, args.guardrail_version),
            scoring_model(),
            args.title,
            args.limit,
            args.out,
        )
    if args.command == "eval-scoring":
        return _eval_scoring(
            args.suite,
            lambda: guardrail_screen(args.guardrail_id, args.guardrail_version),
            (lambda: bedrock_model(args.bedrock_model)) if args.bedrock_model else scoring_model,
            args.runs,
            args.budget_usd,
            args.case,
            args.out,
        )
    if args.command == "seed-boards":
        return _seed_boards(args.path, args.dry_run, args.disable_missing)
    if args.command == "report":
        return _report(args.path, args.fact_sheet, args.out, args.base, args.keywords, args.posting)
    return _check_fact_sheet(args.path)


def _check_fact_sheet(path: Path) -> int:
    try:
        sheet = load_fact_sheet(path)
    except FactSheetError as error:
        print(f"FAIL  {path}: {len(error.issues)} issue(s)", file=sys.stderr)
        for issue in error.issues:
            print(f"  {issue}", file=sys.stderr)
        return 1

    fact_count = sum(1 for _ in sheet.iter_facts())
    print(
        f"ok    {path}: version {sheet.version}, {len(sheet.roles)} roles, "
        f"{len(sheet.projects)} projects, {fact_count} facts, {len(sheet.skills)} skills"
    )
    return 0


def _check_selection(path: Path, fact_sheet_path: Path) -> int:
    checked = _run_selection_checks(path, fact_sheet_path)
    if checked is None:
        return 1
    _, report = checked
    _print_results(report.results)
    return 0 if report.passed else 1


def _render(
    path: Path, fact_sheet_path: Path, out_dir: Path, max_pages: int, approved_paths: list[Path]
) -> int:
    sheet = _load_sheet(fact_sheet_path)
    raw = _load_json(path)
    approved = _load_approved(approved_paths)
    if sheet is None or raw is _UNREADABLE or approved is None:
        return 1
    try:
        evaluation = evaluate(raw, sheet, approved=approved, max_pages=max_pages)
    except RenderError as error:
        print(f"FAIL  {error}", file=sys.stderr)
        return 1
    _print_results(evaluation.results)
    return _write_resume(evaluation, out_dir, compared_with_approved=bool(approved))


def _write_resume(evaluation: Evaluation, out_dir: Path, *, compared_with_approved: bool) -> int:
    """Write the resume files of a draft that got as far as rendering, and say how it did."""
    if evaluation.files is None or evaluation.resume is None:
        print("FAIL  not rendered: the selection must pass its checks first", file=sys.stderr)
        return 1

    # The files are written even when a file check fails, so a failing draft can be opened
    # and looked at. The exit code and the FAIL lines say it must not be sent.
    out_dir.mkdir(parents=True, exist_ok=True)
    written = {
        "resume.docx": evaluation.files.docx,
        "resume.pdf": evaluation.files.pdf,
        "resume.json": canonical_json(evaluation.resume),
    }
    for name, content in written.items():
        (out_dir / name).write_bytes(content)
    if not compared_with_approved:
        print("note  check 7 compared against no approved resumes (none given with --approved)")
    for name, content in written.items():
        digest = hashlib.sha256(content).hexdigest()
        print(f"wrote {out_dir / name}: {len(content)} bytes, sha256 {digest}")
    if not evaluation.passed:
        print("FAIL  the files did not pass every check; do not send them", file=sys.stderr)
        return 1
    return 0


def drafting_model(name: str) -> LanguageModel:
    """The model the ``tailor`` command uses. Tests replace this with a fake."""
    return ClaudeApiModel.named(name, TAILORING)


REGION = "us-east-2"
"""D33: where the guardrail lives."""


def scoring_model() -> LanguageModel:
    """The model the ``score`` command uses. Tests replace this with a fake."""
    return ClaudeApiModel(SCORING)


def bedrock_model(profile_id: str) -> LanguageModel:
    """The scorer as deployed: ``profile_id`` on Bedrock in this Region (D33, D38)."""
    from shortlist.llm.bedrock import bedrock_scoring_model

    return bedrock_scoring_model({"SCORING_MODEL_ID": profile_id, "AWS_REGION": REGION})


def guardrail_screen(guardrail_id: str, version: str) -> PromptScreen:
    """The injection screen the ``score`` command uses. Tests replace this with a fake.

    Credentials come from the environment, such as ``AWS_PROFILE`` after an SSO sign-in.
    """
    import boto3  # type: ignore[import-untyped]

    client = boto3.client("bedrock-runtime", region_name=REGION)
    return GuardrailsScreen(client, guardrail_id=guardrail_id, version=version)


def _score(
    board: Board,
    profile_path: Path,
    fact_sheet_path: Path,
    screen: PromptScreen,
    model: LanguageModel,
    title: str,
    limit: int,
    out: Path,
) -> int:
    sheet = _load_sheet(fact_sheet_path)
    if sheet is None:
        return 1
    try:
        profile = load_scoring_profile(profile_path)
        result = fetch_board(board)
        postings = parse_board(board, result.body)
    except (ProfileError, FetchError, BoardParseError) as error:
        print(f"FAIL  {error}", file=sys.stderr)
        return 1
    if result.status != 200:
        print(f"FAIL  {board_url(board)} answered HTTP {result.status}", file=sys.stderr)
        return 1
    wanted = [p for p in postings if title.casefold() in p.title.casefold()][:limit]
    print(f"{len(postings)} postings on the board; scoring {len(wanted)}")

    context = scoring_context(profile, sheet, as_of=date.today().strftime("%Y-%m"))
    rows: list[dict[str, object]] = []
    status = 0
    for posting in wanted:
        row: dict[str, object] = {"title": posting.title, "url": posting.apply_url}
        try:
            found = assess_posting(posting, board.company, profile, context, screen, model)
        except (ScreenError, ScoringError, ModelError) as error:
            print(f"FAIL  {posting.title}: {error}", file=sys.stderr)
            rows.append({**row, "outcome": "error", "error": str(error)})
            status = 1
            continue
        row["outcome"] = found.outcome
        if found.verdict is not None and not found.verdict.safe:
            row["findings"] = list(found.verdict.findings)
        if found.fit is not None:
            fit = found.fit
            reply = fit.reply
            row.update(
                score=fit.score,
                model_score=fit.model_score,
                listed=fit.listed,
                lowered_because=list(fit.lowered_because),
                rationale=fit.rationale,
                knockout_questions=list(fit.knockout_questions),
                requirements=fit.requirements.model_dump(mode="json"),
                model=reply.model,
                repaired=fit.repaired,
                tokens={
                    "input": sum(r.input_tokens for r in fit.replies),
                    "cached_input": sum(r.cached_input_tokens for r in fit.replies),
                    "output": sum(r.output_tokens for r in fit.replies),
                },
            )
        rows.append(row)
        _print_assessment(row)

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    return status


def _eval_scoring(
    suite_dir: Path,
    screen: Callable[[], PromptScreen],
    model: Callable[[], LanguageModel],
    runs: int,
    budget_usd: float,
    only: Sequence[str],
    out: Path,
) -> int:
    """Check the eval set, then run it live. Nothing is spent on a set with problems."""
    try:
        suite = load_suite(suite_dir)
    except EvalError as error:
        print(f"FAIL  {error}", file=sys.stderr)
        return 1
    found = problems(suite)
    unknown = sorted(set(only) - {case.id for case in suite.cases})
    found += [f"no case is named {name}" for name in unknown]
    if found:
        for problem in found:
            print(f"FAIL  {problem}", file=sys.stderr)
        return 1

    def show(case: Case, index: int, run: Run) -> None:
        observed = run.observed
        mark = "pass" if not run.failures else "FAIL"
        score = "" if observed.score is None else f" {observed.score}"
        print(f"{mark}  {case.id} run {index + 1}: {observed.outcome}{score}")
        for failure in run.failures:
            print(f"        {failure}")

    result = run_live(
        suite, screen(), model(), k=runs, budget_usd=budget_usd, only=only, on_run=show
    )
    for line in summary_lines(result):
        print(line)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(to_json(result), indent=2, ensure_ascii=False) + "\n", "utf-8")
    print(f"wrote {out}")
    return 0 if result.pass_k == 1.0 and result.stopped is None else 1


def board_catalog() -> BoardCatalog:
    """The live database, from the same environment variables the Lambdas read."""
    return data_api_store(os.environ)


def _seed_boards(path: Path, dry_run: bool, disable_missing: bool) -> int:
    try:
        wanted = load_boards_file(path)
        catalog = board_catalog()
    except (BoardsFileError, StoreConfigurationError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    try:
        plan = plan_seed(catalog.all_boards(), wanted, disable_missing=disable_missing)
        for change in plan.changes:
            print(f"{'would ' if dry_run else ''}{change.action} {change.name}")
        if not dry_run and plan.changes:
            catalog.apply_board_plan(plan)
    # The database's own message can name the cluster; the code is enough to act on.
    except Exception as error:
        code = error_code(error) or type(error).__name__
        print(f"error: the database refused the request ({code})", file=sys.stderr)
        return 1
    print(f"{len(wanted)} boards in {path.name}: {plan.summary()}")
    if dry_run:
        print("dry run: nothing written")
    return 0


def fetch_board(board: Board) -> FetchResult:
    """One unconditional fetch of the board. Tests replace this with a fake."""
    return UrllibFetcher(HostThrottle())(board_url(board), None)


def _print_assessment(row: dict[str, object]) -> None:
    outcome = row["outcome"]
    if outcome != "scored":
        print(f"{outcome:<6}  {row['title']}  {row.get('findings', '')}")
        return
    mark = "list" if row["listed"] else "hide"
    print(f"{mark:<6}  {row['score']:>3}  {row['title']}")
    for reason in row["lowered_because"]:  # type: ignore[attr-defined]
        print(f"        lowered from {row['model_score']}: {reason}")
    print(f"        {row['rationale']}")


def _tailor(
    posting_path: Path,
    fact_sheet_path: Path,
    out_dir: Path,
    base_path: Path | None,
    model: LanguageModel,
    max_pages: int,
    approved_paths: list[Path],
) -> int:
    sheet = _load_sheet(fact_sheet_path)
    approved = _load_approved(approved_paths)
    if sheet is None or approved is None:
        return 1
    base = None
    if base_path is not None:
        checked_base = _checked_selection(base_path, fact_sheet_path)
        if checked_base is None:
            return 1
        base = checked_base[1]
    try:
        posting = posting_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        print(f"FAIL  {posting_path}: cannot read ({type(error).__name__})", file=sys.stderr)
        return 1

    try:
        result = tailor(posting, sheet, model, approved=approved, max_pages=max_pages)
    except (ModelError, RenderError) as error:
        print(f"FAIL  {error}", file=sys.stderr)
        return 1

    for number, attempt in enumerate(result.drafts, start=1):
        reply = attempt.reply
        label = "draft" if number == 1 else "repair"
        print(
            f"{label} by {reply.model}: {reply.input_tokens} input tokens "
            f"({reply.cached_input_tokens} more read from cache), {reply.output_tokens} output"
        )
        _print_results(attempt.evaluation.results)

    final = result.final
    out_dir.mkdir(parents=True, exist_ok=True)
    # Every reply is kept as the model wrote it, so a draft the checks rejected can be read.
    for number, attempt in enumerate(result.drafts, start=1):
        (out_dir / f"draft-{number}.json").write_text(attempt.reply.text, encoding="utf-8")
    selection_text = json.dumps(final.raw_selection, indent=2, ensure_ascii=False) + "\n"
    (out_dir / "selection.json").write_text(selection_text, encoding="utf-8")
    (out_dir / "posting_keywords.txt").write_text(
        "".join(f"{term}\n" for term in final.keywords), encoding="utf-8"
    )
    print(f"wrote {len(result.drafts)} draft(s), selection.json and posting_keywords.txt")

    status = _write_resume(final.evaluation, out_dir, compared_with_approved=bool(approved))
    if final.evaluation.resume is not None:
        lines = estimated_lines(lay_out(final.evaluation.resume))
        print(f"page  about {lines:.0f} of {PAGE_LINES * max_pages} lines used (an estimate)")
    if final.evaluation.selection is not None and final.evaluation.files is not None:
        index = FactSheetIndex.build(sheet)
        report = build_report(final.evaluation.selection, index, base=base, keywords=final.keywords)
        (out_dir / "report.json").write_bytes(canonical_json(report))
        (out_dir / "report.md").write_text(to_markdown(report, index), encoding="utf-8")
        _print_report(report)
        print(f"wrote {out_dir / 'report.json'} and {out_dir / 'report.md'}")
    if not result.passed:
        print(
            "FAIL  needs you: the draft still fails after its one repair; it was not retried",
            file=sys.stderr,
        )
    return status


_UNREADABLE = object()


def _load_sheet(path: Path) -> FactSheet | None:
    try:
        return load_fact_sheet(path)
    except FactSheetError as error:
        print(f"FAIL  {path}: {len(error.issues)} issue(s)", file=sys.stderr)
        return None


def _load_json(path: Path) -> object:
    """The file as parsed JSON, or ``_UNREADABLE`` after reporting why not."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        print(f"FAIL  {path}: cannot read as JSON ({type(error).__name__})", file=sys.stderr)
        return _UNREADABLE


def _load_approved(paths: Sequence[Path]) -> list[RenderInput] | None:
    try:
        return [RenderInput.model_validate_json(path.read_text(encoding="utf-8")) for path in paths]
    except (OSError, ValueError) as error:
        print(f"FAIL  cannot read an --approved file ({type(error).__name__})", file=sys.stderr)
        return None


def _report(
    path: Path,
    fact_sheet_path: Path,
    out_dir: Path,
    base_path: Path | None,
    keywords_path: Path | None,
    posting_path: Path | None,
) -> int:
    tailored = _checked_selection(path, fact_sheet_path)
    if tailored is None:
        return 1
    sheet, selection = tailored
    base = None
    if base_path is not None:
        checked_base = _checked_selection(base_path, fact_sheet_path)
        if checked_base is None:
            return 1
        base = checked_base[1]

    index = FactSheetIndex.build(sheet)
    try:
        keywords = _posting_terms(keywords_path, posting_path, index)
    except (OSError, UnicodeDecodeError) as error:
        print(f"FAIL  cannot read the posting terms ({type(error).__name__})", file=sys.stderr)
        return 1

    report = build_report(selection, index, base=base, keywords=keywords)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_bytes(canonical_json(report))
    (out_dir / "report.md").write_text(to_markdown(report, index), encoding="utf-8")
    _print_report(report)
    if posting_path is not None and keywords_path is None:
        print("note  gaps need --keywords: posting text only shows skills the fact sheet names")
    print(f"wrote {out_dir / 'report.json'} and {out_dir / 'report.md'}")
    return 0


def _posting_terms(
    keywords_path: Path | None, posting_path: Path | None, index: FactSheetIndex
) -> list[str] | None:
    if keywords_path is None and posting_path is None:
        return None
    terms: list[str] = []
    if keywords_path is not None:
        terms += keywords_path.read_text(encoding="utf-8").splitlines()
    if posting_path is not None:
        terms += known_terms_in(posting_path.read_text(encoding="utf-8"), index)
    return terms


def _print_report(report: Report) -> None:
    base = report.diff.base
    if base is None:
        print("diff  no base resume given (--base), so only rewording is reported")
    else:
        changed = [
            name
            for name, flag in (
                ("headline", base.headline_changed),
                ("summary", base.summary_changed),
            )
            if flag
        ]
        print(f"diff  changed: {', '.join(changed) or 'neither headline nor summary'}")
        for label, groups in (
            ("added", [block.added for block in base.blocks]),
            ("removed", [block.removed for block in base.blocks]),
            ("moved", [block.moved for block in base.blocks]),
        ):
            _print_ids(f"bullets {label}", [fact_id for group in groups for fact_id in group])
        _print_ids("skills added", base.skills.added)
        _print_ids("skills removed", base.skills.removed)
        _print_ids("skills renamed", [rename.skill_id for rename in base.skills.renamed])
        for section in base.sections:
            _print_ids(f"{section.section} added", section.added)
            _print_ids(f"{section.section} removed", section.removed)
    _print_ids("bullets reworded", [rephrase.fact_id for rephrase in report.diff.rephrases])

    if report.keywords is not None:
        for label, group in (
            ("covered", report.keywords.covered),
            ("available but unused", report.keywords.available_unused),
            ("gaps", report.keywords.gaps),
        ):
            _print_ids(f"keywords {label}", [keyword.term for keyword in group])


def _print_ids(label: str, items: Sequence[str]) -> None:
    print(f"      {label} ({len(items)}){': ' + ', '.join(items) if items else ''}")


def _checked_selection(path: Path, fact_sheet_path: Path) -> tuple[FactSheet, Selection] | None:
    """Load a selection that passes its checks, or report why it cannot be used."""
    checked = _run_selection_checks(path, fact_sheet_path)
    if checked is None:
        return None
    sheet, report = checked
    if report.selection is None or not report.passed:
        _print_results(report.results)
        print(f"FAIL  {path}: the selection must pass its checks first", file=sys.stderr)
        return None
    return sheet, report.selection


def _run_selection_checks(
    path: Path, fact_sheet_path: Path
) -> tuple[FactSheet, SelectionReport] | None:
    """Load both files and run the selection checks, or report why that was not possible."""
    sheet = _load_sheet(fact_sheet_path)
    if sheet is None:
        return None
    raw = _load_json(path)
    if raw is _UNREADABLE:
        return None
    return sheet, validate_selection(raw, sheet)


def _print_results(results: Sequence[CheckResult]) -> None:
    labels = {Status.PASSED: "ok   ", Status.FAILED: "FAIL ", Status.SKIPPED: "skip "}
    for check in results:
        print(f"{labels[check.status]} check {check.check}: {check.name}")
        for issue in check.issues:
            print(f"        {issue}")


if __name__ == "__main__":
    sys.exit(main())
