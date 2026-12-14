from petra.baseline.chunk import CHUNK_TOKENS, chunk_article
from petra.config import CONTEXT_TOKEN_CAP, NULL_ANSWER
from petra.prompt import SYSTEM_PROMPT, build_context, clean_answer, count_tokens, format_passage

ART = {"title": "FTX trial day one", "source": "The Verge", "published_at": "2023-10-04T12:00:00+00:00",
       "url": "https://example.com/a", "body": " ".join(f"word{i} sentence." for i in range(2000))}


def test_chunks_have_header_and_size():
    chunks = chunk_article(ART, 7)
    assert len(chunks) > 5
    for c in chunks:
        assert c.passage.startswith("[The Verge | 2023-10-04 | FTX trial day one]\n")
        assert count_tokens(c.passage) <= CHUNK_TOKENS + 2
    assert chunks[0].id == "a007-c000"
    # overlap: consecutive chunks share text
    assert chunks[0].text.split()[-3] in chunks[1].text


def test_four_chunks_fit_the_cap():
    chunks = chunk_article(ART, 0)[:4]
    ctx, used = build_context([c.passage for c in chunks])
    assert used == 4
    assert count_tokens(ctx) <= CONTEXT_TOKEN_CAP


def test_context_cap_truncates():
    big = [format_passage("P", "2023-10-01", f"t{i}", "x " * 600) for i in range(5)]
    ctx, used = build_context(big)
    assert count_tokens(ctx) <= CONTEXT_TOKEN_CAP
    assert used < 5


def test_prompt_mentions_null_answer_and_format():
    assert NULL_ANSWER in SYSTEM_PROMPT
    assert "[publisher | date | title]" in SYSTEM_PROMPT


def test_clean_answer_takes_first_line():
    assert clean_answer("\n Yes\nbecause...") == "Yes"
    assert clean_answer("Answer: No") == "No"
    assert clean_answer("") == ""
