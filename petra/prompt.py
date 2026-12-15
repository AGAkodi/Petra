"""THE shared prompt, passage format and context cap. Every system imports these; nothing else
defines a prompt. Changing anything here changes every system the same way."""
from __future__ import annotations

from functools import lru_cache

from petra.config import CONTEXT_TOKEN_CAP, NULL_ANSWER

SYSTEM_PROMPT = f"""You answer questions about news articles using only the passages given.
Each passage starts with a header: [publisher | date | title].

Reply with the answer only, on one line, with no explanation:
- A yes/no question: Yes or No.
- A question that asks who, which or what: the name or short phrase only.
- A question that offers options (for example before or after, consistent or inconsistent, agree or disagree): the chosen option only.
- If the passages do not contain enough information to answer: {NULL_ANSWER}"""

USER_TEMPLATE = """Passages:
{context}

Question: {question}
Answer:"""


@lru_cache(maxsize=1)
def _encoder():
    import tiktoken

    return tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    return len(_encoder().encode(text, disallowed_special=()))


def passage_header(publisher: str, date: str, title: str) -> str:
    """Shared header for both systems' passages; date is YYYY-MM-DD."""
    return f"[{publisher} | {date[:10]} | {title}]"


def format_passage(publisher: str, date: str, title: str, text: str) -> str:
    return f"{passage_header(publisher, date, title)}\n{text.strip()}"


def build_context(passages: list[str], cap: int = CONTEXT_TOKEN_CAP) -> tuple[str, int]:
    """Join formatted passages in the given order until the token cap; truncate the last one to fit.

    Returns (context, n_passages_used). The same cap applies to every system.
    """
    out: list[str] = []
    used = 0
    sep = count_tokens("\n\n")
    for p in passages:
        n = count_tokens(p) + (sep if out else 0)
        if used + n <= cap:
            out.append(p)
            used += n
            continue
        room = cap - used - (sep if out else 0)
        if room > 20:
            enc = _encoder()
            out.append(enc.decode(enc.encode(p, disallowed_special=())[:room]))
        break
    return "\n\n".join(out), len(out)


def messages(question: str, context: str) -> list[dict]:
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": USER_TEMPLATE.format(context=context, question=question)},
    ]


def is_abstention(text: str) -> bool:
    """True when an answer is the shared null answer (with or without its full stop). Same rule for every system."""
    return (text or "").strip().rstrip(".").lower() == NULL_ANSWER.rstrip(".").lower()


def clean_answer(text: str) -> str:
    """First non-empty line of the model output (the format asks for one line)."""
    for line in (text or "").splitlines():
        line = line.strip()
        if line:
            return line.removeprefix("Answer:").strip()
    return ""
