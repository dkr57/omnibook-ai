"""Language difficulty gate — Agentic QA test #4."""

from __future__ import annotations

from app.nlp import LinguisticQACritic, QAReport, evaluate_text
from app.nlp.critic import LinguisticQACritic as CriticCls


GRE_HEAVY_TEXT = (
    "The perspicacious scholar endeavored to obfuscate the esoteric paradigm "
    "while scrutinizing the ubiquitous yet ephemeral ramifications of the "
    "abstruse conjecture; her laconic diatribe elucidated the inscrutable "
    "vicissitudes that permeate contemporary epistemological discourse."
)

SIMPLE_A2_TEXT = (
    "The boy has a small red bike. He rides to school every morning with his sister. "
    "They like to play in the park after class and eat apples."
)


def test_gre_heavy_text_fails_a2_gate():
    critic = LinguisticQACritic()
    report = critic.evaluate(
        GRE_HEAVY_TEXT,
        target_cefr="A2",
        target_lexile=400,
    )

    assert isinstance(report, QAReport)
    assert report.passed is False
    assert report.status == "QA_FAILED"
    assert len(report.out_of_level_words) > 0
    # Expect classic GRE / advanced lemmas to surface
    ool = set(report.out_of_level_words)
    hard_hits = ool & {
        "perspicacious",
        "obfuscate",
        "esoteric",
        "paradigm",
        "scrutinizing",
        "scrutinize",
        "ubiquitous",
        "ephemeral",
        "abstruse",
        "conjecture",
        "laconic",
        "diatribe",
        "elucidated",
        "inscrutable",
        "vicissitudes",
        "epistemological",
    }
    assert hard_hits, f"expected GRE lemmas in OOL, got: {report.out_of_level_words}"
    assert report.cefr_match_rate < 0.85
    assert report.lexile > 500
    assert "QA_FAILED" in report.rewrite_instructions
    assert report.rewrite_instructions


def test_simple_a2_text_can_pass():
    report = evaluate_text(SIMPLE_A2_TEXT, target_cefr="A2", target_lexile=500)
    assert report.passed is True
    assert report.status == "APPROVED"
    assert report.cefr_match_rate >= 0.85
    assert report.out_of_level_words == []


def test_rewrite_loop_interface_exists():
    critic = CriticCls()
    assert hasattr(critic, "rewrite_loop_interface")
    assert callable(critic.rewrite_loop_interface)

    # Without rewriter: returns first evaluation (still failed for GRE text)
    report = critic.rewrite_loop_interface(
        GRE_HEAVY_TEXT, target_cefr="A2", target_lexile=400, max_attempts=3
    )
    assert report.passed is False

    # With rewriter that swaps in simple text: should approve
    def rewriter(_text, _report):
        return SIMPLE_A2_TEXT

    fixed = critic.rewrite_loop_interface(
        GRE_HEAVY_TEXT,
        target_cefr="A2",
        target_lexile=500,
        max_attempts=3,
        rewriter=rewriter,
    )
    assert fixed.passed is True
    assert fixed.status == "APPROVED"


def test_qareport_structure_fields():
    report = evaluate_text(GRE_HEAVY_TEXT, target_cefr="A2")
    data = report.model_dump()
    for key in (
        "passed",
        "lexile",
        "cefr_match_rate",
        "out_of_level_words",
        "rewrite_instructions",
    ):
        assert key in data
