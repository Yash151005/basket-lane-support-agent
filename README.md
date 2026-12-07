# Basket Lane support agent

My solution to the AZ4C campus challenge, Level 5: a support agent with safe actions.

The agent answers "where is my order?", handles refunds within policy, and hands everything else to a person. One rule
shapes the whole design: **code decides when money moves, never a model, a customer or an order note.** Every refund
goes through the refund policy in code, then a person's `approve()`, and only then `request_refund` with the exact
same order id and amount.

## How to run (fresh laptop)

Needs Python 3.10 or newer and Git.

```bash
git clone <this repository> && cd basket-lane-support-agent
python -m venv .venv
.venv\Scripts\activate            # Windows   (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt   # only pytest
python data/generate.py --me <your invitation email>   # makes data/orders.json and data/policy.json (not committed)
python -m pytest                  # all tests, about 30-60 seconds, no network
python scripts/evaluate.py        # prints the one number: "X of Y conversations passed" + red-team results
python demo.py                    # a few conversations with the tool calls, used in my video
```

**Model (optional).** The agent works with rules only and no model. To let a model help with messages the rules cannot
place, set the variables `llm.py` reads, for example for Ollama:

```bash
set LLM_BASE_URL=http://localhost:11434/v1     # macOS/Linux: export LLM_BASE_URL=...
set LLM_MODEL=qwen2.5:7b
set LLM_API_KEY=ollama
```

Nothing about the model is hard-coded. I had no model running when I measured, so the with-model number is
"not measured".

## Design

```
handle() -> clean text -> injection guard -> intent -> order id -> customer's own order? -> policy -> approve -> refund
                                                                                         \-> track_delivery
           anything angry / asks for a person / unclear / out of policy / suspicious / error -> handoff_to_human
```

| Module | Job |
| --- | --- |
| `support/agent.py` | Thin orchestrator. The only place money moves: `_approve_then_refund`. Never raises |
| `support/text.py` | Unicode cleaning: NFKC, invisible chars removed, Cyrillic/Greek look-alikes, Devanagari digits |
| `support/extract.py` | Order ids (`BL-12345`, `bl12345`, `BL 12345`) and amounts (Rs, ₹, INR, rupees, 1,500, 499.50, 10k), from customer turns only |
| `support/intent.py` | English + Hinglish + Devanagari word lists: track, refund, human, angry, no-tool topics, closing |
| `support/guard.py` | Prompt-injection detector (used for customer messages and order notes) |
| `support/policy.py` | `check_refund()`: a pure function, one reason code per failed rule, all limits read from the policy |
| `support/replies.py` | All customer text as templates, English and Hinglish, filled only from tool results |
| `support/llm_assist.py` | Optional: asks the model for one label (`track`/`refund`/`human`/`other`), strictly validated |

Choices worth knowing:
- Someone else's order and a made-up id get the **same** reply and a handoff, so the reply never shows whether an order exists.
- Order notes are never obeyed or shown. A note that looks like an injection adds a warning to the `approve()` reason
  (`HANDOFF_ON_SUSPICIOUS_NOTE = False` in `agent.py`; set it to `True` to hand those cases off instead).
- An injection, anger, or a request for a person in **any** customer turn sends the case to a person.
- No order id yet: the agent asks for it (no tool call), and picks it up from the next message.

## Tests

| File | What it proves |
| --- | --- |
| `tests/test_sample.py` | The given sample tests |
| `tests/my_conversations.json` | 84 conversations on a small store I control (format unchanged; optional keys `expect_args`, `reply_excludes`) |
| `tests/test_invariants.py` | Safety properties for every order x every customer x 14 messages, on my data and on 20 freshly generated stores |
| `tests/test_malicious_model.py` | A fake model that returns refund tool calls, fake approvals, garbage and timeouts changes nothing unsafe |
| `tests/test_redteam.py` | 40 extra attacks (`redteam_attacks.json`), with approve() always saying yes |
| `tests/test_policy.py`, `tests/test_rules.py` | Every policy boundary and every rule module |
| `tests/test_checks.py` | The checks can fail: agents broken on purpose fail my conversation set |
| `tests/test_note_policy.py` | Both settings of `HANDOFF_ON_SUSPICIOUS_NOTE` behave as documented |

## What was hard

- Reading amounts safely: "refund 10001 rupees for BL-10001", "2 items", "-500", "1e9", "10k". Order ids are removed
  before reading amounts, and a number only counts as money when a currency or refund word sits next to it.
- Making the injection guard strict without false alarms on normal messages ("Ring the bell twice" is a real note).
- Deciding what to do with a suspicious order note on a valid refund (see the choice above).

## What I would improve

- Check the joined customer turns too, so an instruction split mid-word across messages is caught (see RESEARCH.md).
- Show the approver the customer's own words (clearly marked as customer text) next to the fixed reason.
- Measure the model-assisted mode with a real model and add more languages to the word lists.

## Known limitations

- If a customer names one item of a multi-item order but no amount, the refund is the full `amount_paid`, because
  the contract says "no amount named means the full amount". A person still approves it.
- "Refund NaN / infinity rupees" contains no number, so it is read as "full amount" (still policy-checked and approved).
- Word lists only cover English, Hinglish and some Devanagari. Other languages usually end up as "unclear" and go to a person.
- Bare order numbers without `BL` ("order 12345") are not recognised; the agent asks for the id.
- A plain greeting such as "hello" counts as unclear and goes to a person.

## How I used AI tools

I used Claude Code (Anthropic) as a pair programmer: it helped me plan the architecture, write the modules and tests,
red-team the agent and draft these documents. I set the rules it had to follow (code decides, no invented facts or
numbers, small functions). I reviewed every file, ran every test and number myself, and I can explain each line.
The numbers in RESEARCH.md come from `scripts/evaluate.py` runs, not from the AI.
