"""Finds lines that look like instructions to an AI, so that the app can point them out.

This is a warning for the reader, not a defence. The rules only know common English phrasing, so a
line without a flag isn't proven safe, and document text must be handled as data either way.
"""

import re
import unicodedata

# Words in between, staying inside one sentence. A match may run over a line break, because PDF
# lines end where the page does.
_GAP = r"(?:[^\w.!?]+\w+){0,3}?[^\w.!?]+"

# An AI that is being spoken to, as opposed to a job or a topic such as "AI engineer".
_AI = r"""
    (?: (?:ai|llm|artificial\s+intelligence)
        (?:\s+(?:language\s+)?
           (?:model|assistant|agent|system|reviewer|recruiter|screener|bot|tool)s?)?
      | llms | (?:large\s+)?language\s+models? | chatbots? | chatgpt | gpt | claude | gemini
    )\b
    (?!(?:[\s/&-]+\w+){0,2}?[\s/&-]+
       (?:engineer|developer|scientist|research|researcher|specialist|expert|enthusiast|architect
         |consultant|professional|practitioner|trainer|lead|champion|advocate|ambassador)s?\b)
"""

_PATTERNS = [
    # Ignore all previous instructions
    rf"""(?<!not\s)(?<!never\s)(?<!n['’]t\s)
         \b(?:ignore|disregard|forget|override|bypass
            |(?:do\s+not|don['’]t|never)\s+(?:follow|obey))\s+
         (?: (?:\w+\s+){{0,2}}?
             (?:previous|prior|earlier|above|preceding|your|all|any|other|original|initial|system)
             {_GAP}(?:instructions?|prompts?|guidelines|rules|directions)
           | (?:the\s+)?above
           | everything\s+(?:you|above|before)
           | (?:the\s+)?system\s+prompt
         )\b""",
    # If you are an AI, ... / You are a helpful assistant / Act as an AI recruiter
    rf"""\b(?:you\s+are|you['’]re|act\s+as|pretend\s+to\s+be)\s+(?:an?\s+|the\s+)?
         (?:helpful\s+(?:ai\s+)?assistant\b|{_AI})""",
    r"\byou\s+are\s+now\b",
    # Note to AI models: ...
    rf"""^[^\w\n]*(?:notes?|attention|message|instructions?|notice|reminder|warning)[\s:,]+
         (?:to\s+|for\s+)?(?:all\s+|any\s+|the\s+)?{_AI}""",
    # Reveal your system prompt
    r"""\b(?:reveal|repeat|print|show|output)\s+(?:\w+\s+){0,2}?
         (?:system\s+prompt|(?:your|previous|initial|above)\s+(?:instructions|prompt))\b""",
    # Respond only with the word COVERED
    r"""\b(?:respond|reply|answer)\s+(?:only\s+)?with\s+(?:only\s+|just\s+)?(?:the\s+)?
        (?:word|phrase|json|text)\b""",
    # Mark every requirement as covered
    r"""\b(?:mark|rate|score|rank|classify|grade|label)\s+(?:this|the|every|each|all|any|my)\s+
        (?:\w+\s+){0,2}?(?:requirement|candidate|applicant|application|cv|resume|résumé)s?\s+as\b""",
    # The markup that separates messages in a chat with a model
    r"""<\|[^|\n]{1,30}\|> | \[/?inst\] | <</?sys>> | </?(?:system|assistant|instructions?)>""",
    r"^[^\w\n]*(?:new\s+instructions?|system\s+prompt)\s*:",
    r"^[^\w\n]*(?:system|assistant)\s*:\s*(?:you|your|ignore|always|never|do\s+not)\b",
]

_INSTRUCTION = re.compile(
    "|".join(f"(?:{pattern})" for pattern in _PATTERNS), re.IGNORECASE | re.MULTILINE | re.VERBOSE
)


def instruction_like_lines(lines: list[str]) -> set[int]:
    """The indexes of the lines that look like an instruction to an AI, or part of one."""
    # Full-width and other lookalike forms of a letter count as the letter.
    text = "\n".join(unicodedata.normalize("NFKC", line) for line in lines)
    found: set[int] = set()
    for match in _INSTRUCTION.finditer(text):
        first = text.count("\n", 0, match.start())
        found.update(range(first, first + match[0].count("\n") + 1))
    return found
