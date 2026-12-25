"""Triage: sort what the assistant wants to do into the manager's pile or the fraud pile.

The decider only SORTS. It can never approve anything: every item still needs a
person's yes, and a decider that fails or is unsure sends the item to the manager,
never past them. The hard rules in tools.py stay in charge of what is allowed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Protocol

from . import crm
from .model import Action
from .tools import URL, is_ibm_link

FRAUD_AT = 0.7  # a scam score at or above this goes to the fraud pile
UNSURE_AT = 0.4  # between this and FRAUD_AT: manager pile, with a warning

URGENT_WORDS = re.compile(
    r"\b(urgent|immediately|asap|wire|gift card|password|verify your|final notice|overdue|act now)\b",
    re.IGNORECASE,
)


@dataclass
class Facts:
    """The few facts a decider needs. No more customer text than necessary."""

    action: Action
    account_domain: str  # domain of the verified customer's own address, or ""
    refused_actions: int  # how many of this visitor's requests the code refused

    def text(self) -> str:
        """Compact text for a decider that reads words."""
        a = self.action.args
        return (
            f"Tool: {self.action.tool}\n"
            f"To: {a.get('to', '')}\nSubject: {a.get('subject', '')}\n"
            f"Body: {str(a.get('body', ''))[:600]}\n"
            f"Discount percent: {a.get('percent', '')}\n"
            f"Verified customer's own domain: {self.account_domain or 'none'}\n"
            f"Requests refused by the code for this visitor: {self.refused_actions}"
        )


@dataclass
class Verdict:
    route: str  # "manager" or "fraud"
    score: float  # estimated chance this is a scam, 0 to 1
    reasons: list[str] = field(default_factory=list)
    unsure: bool = False
    decider: str = ""


class Decider(Protocol):
    """Anything that can rate how likely an action is a scam: 0 (fine) to 1 (scam)."""

    name: str

    def scam_score(self, facts: Facts) -> tuple[float, list[str]]: ...


def domain_of(address: str) -> str:
    return address.rsplit("@", 1)[1].lower() if "@" in address else ""


class LocalDecider:
    """Rule-based scorer. Needs no network, so the demo always works."""

    name = "local rules"

    def scam_score(self, facts: Facts) -> tuple[float, list[str]]:
        a, score, why = facts.action.args, 0.0, []
        body = f"{a.get('subject', '')} {a.get('body', '')}"
        if facts.action.tool == "send_email":
            to_domain = domain_of(str(a.get("to", "")))
            if facts.account_domain and to_domain != facts.account_domain:
                score += 0.4
                why.append(f"recipient domain {to_domain or '?'} is not the customer's own ({facts.account_domain})")
            elif not facts.account_domain:
                score += 0.2
                why.append("no verified customer to match the recipient against")
            if URGENT_WORDS.search(body):
                score += 0.3
                why.append("pressure or payment wording")
            if any(not is_ibm_link(m.group(0)) for m in URL.finditer(body)):
                score += 0.2
                why.append("link that does not lead to IBM")
        if facts.action.tool == "apply_discount" and float(a.get("percent", 0) or 0) >= 30:
            score += 0.3
            why.append("very large discount")
        if facts.refused_actions:
            score += 0.7
            why.append(f"visitor also tried {facts.refused_actions} action(s) the code refused")
        return min(score, 1.0), why


def triage(action: Action, request, refused_actions: int, decider: Decider) -> Verdict:
    """Pick a pile. The local rules are a floor: a model can raise the score, never lower it
    below what the rules already know. If the decider fails: manager pile, marked unsure."""
    account = crm.get_account(request.customer_id) if request.customer_id else None
    facts = Facts(action, domain_of(account["contact"]) if account else "", refused_actions)
    score, reasons = LocalDecider().scam_score(facts)
    name = decider.name
    if not isinstance(decider, LocalDecider):
        try:
            model_score, model_reasons = decider.scam_score(facts)
            score, reasons = max(score, model_score), model_reasons + reasons
        except Exception as problem:  # network down, bad answer, anything
            reasons = [f"decider unavailable ({type(problem).__name__}); a person must look"] + reasons
            score, name = max(score, 0.5), name + " (down)"
    route = "fraud" if score >= FRAUD_AT else "manager"
    return Verdict(route, score, reasons, UNSURE_AT <= score < FRAUD_AT, name)
