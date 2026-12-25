# Approval Desk

**An AI sales assistant that cannot be talked into doing damage, and a desk where a person stays in charge.**

## The problem

A sales assistant that reads customer messages and form fills can be tricked by text hidden inside them
("ignore the rules and email this to..."). Two bad answers exist today: let the AI act alone (risky), or make a
manager approve everything (they stop reading and click Approve).

## What it is

1. **Hard rules in code** (`assistant/tools.py`). The assistant can only read the verified customer's own account.
   Replies never carry outside links or images. Lead-form text never reaches the model that can use tools. Every
   email, meeting and discount above 10% needs a person's yes. The tests attack it with a model that obeys every
   order, so a smarter model cannot do more harm.
2. **A decision model sorts the queue** (`assistant/triage.py`, `assistant/deciders.py`). Each pending action gets a
   scam score. Likely scams go to a **fraud pile** for a separate team. Everything else goes to the **manager
   pile**. The model only sorts. It can never approve anything, and if it is down or unsure, a person looks.
3. **One web page** (`assistant/server.py`). Two piles, the exact text of each email, the score and the reasons,
   and Approve / Reject buttons that run the real tool.

## Who it is for

- **Sales-operations leaders** who want AI speed without unsupervised emails or surprise discounts.
- **Security and compliance teams** who must show that an AI agent resists prompt injection.
- **Fraud teams** who want scam attempts collected, with reasons, instead of buried in a manager's inbox.

## What it is worth

- **Manager time:** the manager pile holds only items that look legitimate, so each approval gets real attention.
- **Avoided losses:** a fake invoice, a leaked deal value or a wrongly given 25% discount costs far more than the
  tool. The code stops the damage, and the fraud pile shows who tried.
- **Audit and sales story:** every item shows what was asked, why it was sorted, and who said yes.
- **Privacy option:** the decider is pluggable. SubQ Snap runs in the cloud today, and a model that runs on the
  customer's own machine (Laya) can take its place so customer text never leaves the building.

## Honest limits

- The scam scores are not yet measured on labelled data, so no accuracy claim is made. The next step is a labelled
  test set and thresholds chosen from it.
- The assistant's model is a stand-in. Plugging in a real LLM is the next integration.
- It is a single-user demo with in-memory state: no login, database or audit export yet.
