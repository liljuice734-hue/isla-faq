# Isla FAQ Assistant

A customer question assistant that answers only from approved documents and hands anything else to a person. Built by IslaTech.

**Demo project.** The store, its rules and its customers are invented. It has not been used by a real business.

## How it works

1. A small language model (all-MiniLM-L6-v2) compares the meaning of a question with the headings, example questions and answers in the approved documents. It runs offline on an ordinary PC.
2. A clear match shows the approved answer **word for word**, with the document and review date.
3. An unclear match offers up to three topics to choose from.
4. No match, a request for a person, or a question about someone's own order goes to staff. The customer leaves a phone number and it appears on the staff page.

The model never writes text. It cannot invent a price or be talked into a promise. The cost is that it cannot join facts from different topics or hold a flowing conversation.

## Measured results

37 questions were written before any tuning and kept apart from it. Settings were chosen with 36 other practice questions.

| Questions the documents can answer (22) | |
| --- | --- |
| Right answer shown | 11 |
| Right topic offered as a choice | 7 |
| Not answered or offered | 3 |
| Wrong topic shown | 1 |

| Questions that should go to a person (15) | |
| --- | --- |
| Handed to a person | 13 |
| Offered topics to choose from, with "None of these" | 2 |
| Answered anyway | 0 |

This is a small test. The same developer wrote the documents and the questions, so real customers will be harder. Run the final set for the wording of each question.

## Run it (Windows PowerShell, from this folder)

Needs Python 3.12 and a processor with AVX2 (most PCs since 2015).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe get_model.py
.\.venv\Scripts\python.exe run_demo.py
```

Open http://127.0.0.1:8030. The first run makes a random staff password in `.env` (never committed). If a download hangs, run `$env:FORCE_IPV4 = "1"` before `get_model.py`.

## Change the answers

Edit or add a file in `documents`, then restart. Only files with `Status: approved` and a `Reviewed` date are used; `holiday-offers.md` is a draft and shows this.

```text
# Delivery
Status: approved
Reviewed: 2026-12-10

## Where we deliver
Also asked: do you deliver to my area | can you bring it to my house

We deliver within Lusaka, Chongwe and Kafue.
```

## Test it

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe evaluation\run.py final --show
```

## Known limits

- English only. Questions in Bemba, Nyanja or other languages should be expected to go to staff
- A wrong match is possible: the text shown is always approved, but it may answer a different question
- Not connected to WhatsApp, SMS or an order system. Staff check their page for new requests
- One shared staff password. Requests stay in the local database until someone deletes the file
- Limits on repeated messages are kept in memory, for one server process

Model: sentence-transformers/all-MiniLM-L6-v2, Apache 2.0. Font: Figtree, SIL Open Font License (`app/web/figtree-LICENSE.txt`).
