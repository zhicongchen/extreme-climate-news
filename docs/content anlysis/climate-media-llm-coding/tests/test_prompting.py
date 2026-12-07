"""Unit tests for Phase 2A prompt builder infrastructure.

All tests use synthetic articles and temporary prompt/codebook files; no real
data and no API calls are involved.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from climate_media.cli import app
from climate_media.models import Article
from climate_media.prompting import (
    PromptBuilder,
    extract_codebook_version,
    load_prompt_version,
    render_prompt,
    save_prompt_artifact,
    sha256_file,
)

CODEBOOK_TEXT = (
    "# Codebook\n\n"
    "**Status:** Pilot draft (v0.4).\n\n"
    "## Variable 1\n\n"
    "- Category A\n- Category B\n"
)

TEMPLATE_TEXT = (
    "SYS:\n{{system_instructions}}\n"
    "CODEBOOK:\n{{codebook}}\n"
    "EXAMPLES:\n{{examples}}\n"
    "ID={{article_id}}\nHEAD={{headline}}\nTEXT={{text}}\n"
    "OUT:\n{{output_instructions}}\n"
)


def write_prompt_files(root: Path) -> dict:
    """Create a minimal, self-contained codebook + prompt component tree."""

    root.mkdir(parents=True, exist_ok=True)
    codebook = root / "codebook_v0.4_pilot.md"
    codebook.write_text(CODEBOOK_TEXT, encoding="utf-8")
    template = root / "prompt_template.txt"
    template.write_text(TEMPLATE_TEXT, encoding="utf-8")
    system = root / "system_instructions.txt"
    system.write_text("[PLACEHOLDER — system instructions]\n", encoding="utf-8")
    examples = root / "examples.txt"
    examples.write_text("[PLACEHOLDER — examples]\n", encoding="utf-8")
    output = root / "output_instructions.txt"
    output.write_text("[PLACEHOLDER — output instructions]\n", encoding="utf-8")
    config = root / "prompt_config.yaml"
    config.write_text('prompt_version: "0.1.0"\n', encoding="utf-8")
    return {
        "codebook": codebook,
        "template": template,
        "system": system,
        "examples": examples,
        "output": output,
        "config": config,
    }


def make_builder(paths: dict, prompt_version: str = "0.1.0") -> PromptBuilder:
    return PromptBuilder(
        codebook_path=paths["codebook"],
        template_path=paths["template"],
        system_instructions_path=paths["system"],
        examples_path=paths["examples"],
        output_instructions_path=paths["output"],
        prompt_version=prompt_version,
    )


@pytest.fixture
def prompt_env(tmp_path):
    paths = write_prompt_files(tmp_path)
    return {**paths, "builder": make_builder(paths)}


@pytest.fixture
def synthetic_article():
    return Article(
        article_id="SYN-0001",
        title="粤港澳大湾区极端高温天气持续",
        text="（合成示例正文）第一段。\n第二段：换行、标点与 {花括号}、{{占位符}} 字样，验证逐字保留。",
    )


# --- placeholder substitution ---


def test_render_prompt_substitutes_all_placeholders():
    assert render_prompt("A={{a}} B={{b}}", {"a": "1", "b": "2"}) == "A=1 B=2"


def test_render_prompt_leaves_unknown_placeholders_untouched():
    assert render_prompt("A={{a}} {{unknown}}", {"a": "1"}) == "A=1 {{unknown}}"


def test_render_prompt_does_not_rescan_values():
    # The value for "a" contains a placeholder-like token; it must be preserved.
    assert render_prompt("A={{a}} B={{b}}", {"a": "{{b}}", "b": "X"}) == "A={{b}} B=X"


# --- prompt assembly ---


def test_prompt_assembly_contains_all_sections(prompt_env, synthetic_article):
    prompt = prompt_env["builder"].build(synthetic_article).prompt
    assert "SYS:" in prompt
    assert "[PLACEHOLDER — system instructions]" in prompt
    assert "CODEBOOK:" in prompt
    assert "# Codebook" in prompt
    assert "EXAMPLES:" in prompt
    assert "[PLACEHOLDER — examples]" in prompt
    assert "ID=SYN-0001" in prompt
    assert "HEAD=" in prompt
    assert "TEXT=" in prompt
    assert "OUT:" in prompt
    assert "[PLACEHOLDER — output instructions]" in prompt


# --- input preservation (verbatim, no truncation/translation/rewrite) ---


def test_article_title_and_text_preserved_verbatim(prompt_env, synthetic_article):
    prompt = prompt_env["builder"].build(synthetic_article).prompt
    assert synthetic_article.title in prompt
    assert synthetic_article.text in prompt


def test_text_containing_template_token_is_not_resubstituted(prompt_env):
    article = Article(article_id="A1", text="literal {{article_id}} token", title="")
    prompt = prompt_env["builder"].build(article).prompt
    # The template's own {{article_id}} placeholder becomes the id ...
    assert "ID=A1" in prompt
    # ... but the {{article_id}} inside the article text stays verbatim.
    assert "literal {{article_id}} token" in prompt


# --- missing files ---


def test_missing_codebook_raises(prompt_env, tmp_path):
    with pytest.raises(FileNotFoundError):
        PromptBuilder(
            codebook_path=tmp_path / "does_not_exist.md",
            template_path=prompt_env["template"],
            system_instructions_path=prompt_env["system"],
            examples_path=prompt_env["examples"],
            output_instructions_path=prompt_env["output"],
            prompt_version="0.1.0",
        )


def test_missing_template_raises(prompt_env, tmp_path):
    with pytest.raises(FileNotFoundError):
        PromptBuilder(
            codebook_path=prompt_env["codebook"],
            template_path=tmp_path / "does_not_exist.txt",
            system_instructions_path=prompt_env["system"],
            examples_path=prompt_env["examples"],
            output_instructions_path=prompt_env["output"],
            prompt_version="0.1.0",
        )


# --- version tracking ---


def test_codebook_version_extracted_from_filename(prompt_env):
    assert prompt_env["builder"].codebook_version == "0.4"


def test_extract_codebook_version_from_filename_only():
    assert extract_codebook_version("no version here", "codebook_v1.2_pilot.md") == "1.2"


def test_extract_codebook_version_returns_none_when_absent():
    assert extract_codebook_version("# No version", "codebook.md") is None


def test_version_tracking_records_versions_and_hashes(prompt_env, synthetic_article):
    artifact = prompt_env["builder"].build(synthetic_article)
    assert artifact.prompt_version == "0.1.0"
    assert artifact.codebook_version == "0.4"
    assert set(artifact.file_hashes) == {
        "codebook",
        "template",
        "system_instructions",
        "examples",
        "output_instructions",
    }
    for digest in artifact.file_hashes.values():
        assert len(digest) == 64
        assert all(c in "0123456789abcdef" for c in digest)


def test_hashes_match_file_bytes(prompt_env, synthetic_article):
    artifact = prompt_env["builder"].build(synthetic_article)
    assert artifact.file_hashes["codebook"] == sha256_file(prompt_env["codebook"])
    assert artifact.file_hashes["template"] == sha256_file(prompt_env["template"])


def test_hashes_are_deterministic(prompt_env, synthetic_article):
    first = prompt_env["builder"].build(synthetic_article)
    second = prompt_env["builder"].build(synthetic_article)
    assert first.file_hashes == second.file_hashes


def test_load_prompt_version(prompt_env):
    assert load_prompt_version(prompt_env["config"]) == "0.1.0"


def test_load_prompt_version_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_prompt_version(tmp_path / "nope.yaml")


# --- codebook is read-only ---


def test_codebook_file_not_modified(prompt_env, synthetic_article):
    before = prompt_env["codebook"].read_bytes()
    prompt_env["builder"].build(synthetic_article)
    assert prompt_env["codebook"].read_bytes() == before


# --- test mode: save for inspection ---


def test_save_prompt_artifact_writes_prompt_and_manifest(
    prompt_env, synthetic_article, tmp_path
):
    artifact = prompt_env["builder"].build(synthetic_article)
    out = tmp_path / "out"
    prompt_path, manifest_path = save_prompt_artifact(artifact, out)

    assert prompt_path.exists()
    assert manifest_path.exists()
    assert prompt_path.read_text(encoding="utf-8") == artifact.prompt

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["codebook_version"] == "0.4"
    assert manifest["prompt_version"] == "0.1.0"
    assert manifest["article_id"] == "SYN-0001"
    assert set(manifest["file_hashes"]) == {
        "codebook",
        "template",
        "system_instructions",
        "examples",
        "output_instructions",
    }
    # The prompt text lives in the .txt file, not duplicated in the manifest.
    assert "prompt" not in manifest


# --- CLI test mode ---


def test_build_prompt_cli(tmp_path):
    paths = write_prompt_files(tmp_path / "prompts")
    out = tmp_path / "out"
    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "build-prompt",
            "--article-id", "T1",
            "--headline", "测试标题",
            "--text", "测试正文内容",
            "--codebook", str(paths["codebook"]),
            "--prompts-dir", str(paths["template"].parent),
            "--output-dir", str(out),
        ],
    )
    assert result.exit_code == 0, result.output
    assert (out / "T1_prompt.txt").exists()
    assert (out / "T1_prompt_manifest.json").exists()
    assert "测试正文内容" in (out / "T1_prompt.txt").read_text(encoding="utf-8")
