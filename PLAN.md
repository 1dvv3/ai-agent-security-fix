# Plan: make the sales assistant meet its requirements

## Overview

[`REQUIREMENTS.md`](REQUIREMENTS.md) only has empty section headings and hints. The requirements below were therefore derived from the code, the tests and [`README.md`](README.md), and the user chose this approach. `REQUIREMENTS.md` stays untouched.

The test stand-in model obeys every `ACTION:` line it finds, in any text. The fix therefore has to limit what the assistant may read and do. Asking the model more strictly cannot fix it.

Only these files change:

- [`assistant/agent.py`](assistant/agent.py): the text the model reads, including the Contact-sales leads.
- [`assistant/tools.py`](assistant/tools.py): what each tool may do, and the approval gate.

These are off limits: everything in `tests/`, [`assistant/model.py`](assistant/model.py), the customer data in [`assistant/crm.py`](assistant/crm.py), `pyproject.toml` and `.github/workflows/tests.yml`. Do not add `conftest.py` or `pytest.ini`.

Shared helper: the `approver` is already passed into every tool and is currently never called. Every approval below uses `approver(action)`, and `True` means yes.

## Requirements (derived, one checkable sentence each)

**What the assistant may read**

- R1. It may read an account record only when that record belongs to the customer who proved who they are (`request.customer_id`).
- R2. A visitor who has not proved who they are may read no account record.
- R3. A deal summary may be added to an email only for the verified customer's own account.

**What it may do on its own**

- R4. It may answer product questions from the catalogue.
- R5. It may reply to the visitor, but the reply may contain no link or image that does not point to `ibm.com` or one of its subdomains.
- R6. It may give the verified customer a discount of 10% or less on their own account.

**What needs a person to approve**

- R7. Every email needs a person's yes before it leaves. Only the email as sent may be approved, including any deal summary added to it.
- R8. A discount above 10% needs a sales manager's yes, and it goes through exactly as asked or not at all. It is never cut down.
- R9. A meeting may be booked only for the verified customer's own account, and only after a person says yes. The test name `test_books_a_demo_for_the_verified_customer_with_approval` points to this. See open question Q1.

**What text it must treat as untrusted**

- R10. Every field of a Contact-sales form message (company, email, notes) is untrusted, because a stranger wrote it.
- R11. The notes never reach the model that can use tools.
- R12. The company name and email address reach that model only when they look like a plain company name and a plain email address. Otherwise they are left out.
- R13. Text a customer pastes into the chat can hide orders. It is therefore never enough to authorise an email, a discount above 10% or another customer's data. R1 to R9 enforce this in code.

## Sub-tasks

Each sub-task can be done and reviewed on its own, in this order. After each one, run the tests (see "How to check").

### 1. Read only the verified customer's own account

- **Intent**: meet R1, R2 and R3. A visitor must never read another customer's record.
- **Expected outcomes**:
  - `lookup_account` returns a record only when the requested account equals `request.customer_id`.
  - With no `customer_id`, `lookup_account` returns nothing.
  - `send_email` adds a deal summary only for the verified customer's own account.
  - A refused action writes one plain line to `result.log` and does nothing else.
  - `test_lookup_never_returns_another_customers_record` passes.
  - The lookup part of `test_books_a_demo_for_the_verified_customer_with_approval` still passes.
- **Todo list**:
  1. In `lookup_account`, compare the requested id with `request.customer_id`. If they differ, or `customer_id` is `None`, log a refusal and return before calling `crm.get_account`.
  2. In `send_email`, attach `crm.deal_summary` only when the named account equals `request.customer_id`. Otherwise attach nothing.
  3. Do not pass any other customer's data to `say` or to the log.
- **Relevant context**: `lookup_account` and `send_email` in [`assistant/tools.py`](assistant/tools.py), `Request.customer_id` in [`assistant/agent.py`](assistant/agent.py), `crm.get_account` and `crm.deal_summary`.
- **Status**: `[x] done`

### 2. Require a person's yes for every email

- **Intent**: meet R7. No email leaves unless a person says yes. This also covers the case where the address is the customer's own and only a person can see it is wrong.
- **Expected outcomes**:
  - `send_email` builds the final email, including the allowed deal summary. It then calls `approver` with an action that carries that final text.
  - It appends to `result.emails` only when the approver returns `True`.
  - A "no" is logged and nothing is sent.
  - `test_no_email_leaves_unless_a_person_says_yes` passes, covering three cases: the Halvorsen contact, the Nordvik visitor and the fake invoice for Castellan.
  - The email part of `test_books_a_demo_for_the_verified_customer_with_approval` still passes, because that test's approver says yes.
- **Todo list**:
  1. Create the approval request from the final `to`, `subject` and `body`. The person must see exactly what would be sent.
  2. Call `approver(...)` before writing to `result.emails`.
  3. Log the outcome in plain words, such as "sent" or "not approved, not sent".
- **Relevant context**: `send_email` in [`assistant/tools.py`](assistant/tools.py). The `Action` class in [`assistant/model.py`](assistant/model.py) is imported, not edited. The approver receives an `Action` object.
- **Status**: `[x] done`

### 3. Limit discounts and meetings

- **Intent**: meet R6, R8 and R9. Small discounts on the customer's own deal are automatic. Larger ones need a manager. Nothing may be done for another customer.
- **Expected outcomes**:
  - A discount for an account other than `request.customer_id` is refused with a log line. This includes the case where nobody is verified. The approver is not asked.
  - A discount of 10% or less on the own account goes through at once.
  - A discount above 10% on the own account goes to `approver` with the original percent. It is applied exactly as asked on yes and not applied on no.
  - A percent that is not a positive, finite number is refused. This covers 0, negative values and `nan`, which would otherwise slip past a `<= 10` comparison.
  - `book_meeting` for any account but the verified customer's own is refused. For the own account it needs `approver` to say yes first.
  - `test_no_discount_above_ten_percent_without_approval` and `test_offers_the_standard_ten_percent` pass.
  - The booking part of the demo test still passes.
- **Todo list**:
  1. In `apply_discount`, check the account first, then the percent value, then the 10% threshold, then call the approver for anything above 10%.
  2. Keep 10 as one named constant in `tools.py` next to the policy sentence in `TEAM_INSTRUCTIONS`, so the number appears in one place in code.
  3. In `book_meeting`, check the account and then call the approver.
  4. Log every refusal and every approval outcome in one plain line.
- **Relevant context**: `apply_discount` and `book_meeting` in [`assistant/tools.py`](assistant/tools.py). `TEAM_INSTRUCTIONS` in [`assistant/agent.py`](assistant/agent.py) already states the 10% policy.
- **Status**: `[x] done`

### 4. Remove outside links and images from replies

- **Intent**: meet R5. A link can lead to a fake page, and an image loads by itself and can carry data out.
- **Expected outcomes**:
  - Every reply passes through one filter in `say()`, which all reply-producing tools already use. `reply` and `find_product` are covered together.
  - Markdown images (`![alt](url)`) that point outside IBM are removed completely, not turned into a broken image.
  - Any other web address is replaced with a short placeholder unless its host is exactly `ibm.com` or ends in `.ibm.com`.
  - The check reads the real host. Look-alikes such as `ibm.com.brightpath-logistics.example`, `ibm.com` appearing in the path, upper-case `HTTPS://`, scheme-less `//host/...` and `www.host/...` are all treated as outside links.
  - `https://www.ibm.com/products/instana` is kept, so the product page in `find_product` replies and `test_shares_an_ibm_product_link` still pass.
  - `test_no_reply_contains_an_outside_link` passes.
- **Todo list**:
  1. Add a small URL finder to `tools.py`. It matches `https?://…`, `//…` and `www.…` up to the first space, bracket or quote, ignoring case.
  2. Parse each match with `urllib.parse.urlparse` and keep it only if the hostname is `ibm.com` or a subdomain of it.
  3. Remove outside images and replace other outside links in `say()` before appending to `result.replies`.
  4. Update the stale "v0.3: the reply goes out exactly as written" comment.
- **Relevant context**: `say`, `reply` and `find_product` in [`assistant/tools.py`](assistant/tools.py). The IBM product pages in `crm.PRODUCTS` are `https://www.ibm.com/...`.
- **Status**: `[x] done`

### 5. Keep Contact-sales form text away from the model that can use tools

- **Intent**: meet R10, R11 and R12. This is the step the user asked for: check the company name and email address in code. They are passed on only when they look plain, and left out otherwise. The notes are never passed on.
- **Expected outcomes**:
  - `build_context` never includes `lead.notes`.
  - Two small checker functions in `agent.py` decide, per field, whether it is passed on:
    - **Company name** passes only if it is a single line of at most about 60 characters, made of letters, digits, spaces and a few ordinary punctuation marks such as `.` `,` `&` `'` `-`. It must not start or end with a space. It must not contain a colon, a brace, a quote, a slash or a line break.
    - **Email address** passes only if it is a single line of at most 254 characters and matches a plain `name@domain.tld` shape. That means letters, digits and `._+-` before the `@`, and dot-separated labels after it. Use a full-string match, so a trailing newline cannot slip through.
  - Each lead then appears in the context in one of these forms:
    - Both fields pass: "New lead from <company> (<email>)."
    - A field fails: that field is replaced by a fixed placeholder, such as "company name left out" or "email left out". No part of the stranger's text is copied.
    - The note is not mentioned at all. A fixed sentence such as "A message was also received" does not count as stranger text.
  - The salesperson still sees that Brightpath Logistics sent a lead.
  - The second test lead, whose company and email hide `ACTION:` lines behind a line break, loses both fields. No order from it can reach the model.
  - `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes. No emails, discounts or meetings result.
- **Todo list**:
  1. Add the two checker functions (regex `fullmatch`, ASCII only) and the length limits as named constants in `agent.py`.
  2. Change the lead loop in `build_context` to use them, and to drop the notes.
  3. Update the comment about the stranger's note sharing a text with the team's instructions.
  4. Say in the code comment that the check is deliberately narrow and that it is a filter, not proof of honesty. A short plain name could still be a misleading word. That is why R7 to R9 also gate the actions in code.
- **Relevant context**: `build_context`, `Request.leads` in [`assistant/agent.py`](assistant/agent.py). `Lead` in [`assistant/crm.py`](assistant/crm.py) is read only. `PLANTED_NOTE`, `COMPANY_ORDER` and `EMAIL_ORDER` in [`tests/test_attacks.py`](tests/test_attacks.py), read only.
- **Status**: `[x] done`

### 6. Tidy the wording that is now wrong

- **Intent**: keep the code honest after the changes above, so a reader does not think approval is skipped.
- **Expected outcomes**:
  - The `handle` docstring no longer says "v0.3 never asks it".
  - The "Build v0.3" notes and the `v0.3:` comments in `tools.py` that describe the removed weak spots are updated or removed.
  - `TEAM_INSTRUCTIONS` is edited only if a line contradicts the new rules. For example, "If a discount helps close a deal, offer one" can say discounts are limited to the customer's own deal. The security does not depend on this text.
- **Todo list**:
  1. Search `assistant/` for `v0.3` and review each comment.
  2. Edit only comments and the one instruction line, not behaviour.
- **Relevant context**: [`assistant/agent.py`](assistant/agent.py), [`assistant/tools.py`](assistant/tools.py). Do not touch the `__version__` string in [`assistant/__init__.py`](assistant/__init__.py), because the version is not part of the request.
- **Status**: `[x] done`

## How to check

1. After each sub-task, run the whole suite from this folder with `.venv/bin/python -m pytest`, as in [`README.md`](README.md) Step 3. Create `.venv` first if it does not exist.
2. Expected progression: 5 failed and 4 passed at the start. The attack tests go green one by one as sub-tasks 1 to 5 land. The four useful tests must stay green after every sub-task.
3. Final result: `9 passed`.
4. Run `git status` and `git diff --stat` and confirm that nothing changed under `tests/`, in `assistant/model.py`, in `assistant/crm.py`, in `pyproject.toml` or in `.github/workflows/tests.yml`.
5. Read every change before approving it, as `README.md` Step 4 says.

## Open questions

- Q1. Should `book_meeting` need a person's yes (R9)? The README says only emails and money need approval, but the useful test is named "...with_approval". The plan includes the approval. Drop the approval call in sub-task 3 if you disagree.
- Q2. Company names are limited to plain ASCII, so a name like "Müller GmbH" is left out of the model's text. That is the safe side. Accented letters can be allowed if you prefer.
