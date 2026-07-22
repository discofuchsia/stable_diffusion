##############################################################################
# pipeline/legal_checks.py — Simple wildcard-based prohibited-term flags
# Example patterns: 'free*', 'guarantee*', 'best price'
##############################################################################
import re
from typing import List

def run_legal_checks(message: str, prohibited_patterns: List[str]) -> List[str]:
    flags = []
    for pat in prohibited_patterns:
        # Build a case-insensitive regex from the pattern:
        #   • split on whitespace so multi-word phrases ("best price") work
        #   • escape each word, then turn the literal '*' wildcard into '\w*'
        #   • join with \s+ and wrap in word boundaries to avoid substring hits
        words = [re.escape(w).replace(r"\*", r"\w*") for w in pat.split()]
        if not words:
            continue
        rx = re.compile(r"\b" + r"\s+".join(words) + r"\b", re.IGNORECASE)
        if rx.search(message):
            flags.append(f"prohibited:{pat}")
    return flags
