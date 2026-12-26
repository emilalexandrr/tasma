# Täsmä

**A controlled AI assistant for private banking.**

Täsmä answers a client's portfolio enquiry only when every word of the enquiry is recognised and every euro in the records is reconciled. Otherwise it refers the enquiry to the client executive with the background prepared, and the client is informed of the next steps.

![An enquiry about selling is referred. The client sees the next steps and the relevant portfolio information, and the client executive receives a proposed meeting](docs/images/stopped.png)

All clients, funds, companies, figures and news are fictional. Savoy is a real restaurant, included as an example only. It is not affiliated with this project, and nothing is sent to it.

## Why I built this

Every working day in finance, capable people compare one number with another. They open two systems, check a balance, and check it again. They do it because a client trusts them, and that trust leaves no room for a guess.

A portfolio is easy to mistake for rows in a database. Behind it are years of work, a family, a reputation, and often a relationship built over decades. When someone asks what they have, the answer should be right. When they ask what they should do, it should come from a person who knows them.

Täsmä is built on that difference. It confirms what can be confirmed, the same way every time. When a question needs judgment, it steps back, hands over what it knows, and tells the client who will be in touch.

I work hands-on with banking operations and process automation while studying economics and complex systems. I have seen systems and people wear each other out, and I have seen them make each other stronger.

This is a small prototype that runs on one computer with fictional clients. It explores one idea properly: leave the checking to a system, and people have more time for the conversations that need them.

## Open it

| | How | You need |
|---|---|---|
| **View** | The [demonstration](#demonstration) below shows it in pictures | Nothing |
| **In the browser** | [Open in GitHub Codespaces](https://codespaces.new/emilalexandrr/tasma), then wait a few minutes for the page to open | A GitHub account |
| **On your computer** | Follow the steps below | [Python](https://www.python.org/downloads/) 3.9 or newer |

1. [Download the ZIP file](https://github.com/emilalexandrr/tasma/archive/refs/heads/main.zip) and extract it.
2. **Windows:** double-click `start.bat` in the extracted folder.<br>**Mac:** open Terminal and run the command below. **Linux:** run the same from the extracted folder.

```bash
cd ~/Downloads/tasma-main && sh start
```

Täsmä installs what it needs on first use and opens in the browser. After that it runs entirely on your computer, without an account, an API key or an internet connection. Press **Ctrl + C** to stop it. To remove it, delete the folder.

With Git:

```bash
git clone https://github.com/emilalexandrr/tasma.git && cd tasma && ./start
```

## Demonstration

**1. From enquiry to meeting.** Select Söderström Holding and submit *Merikaari is in the news. Should we sell our bond fund?*

1. The enquiry calls for advice and is not answered automatically. The client sees who is responsible, when to expect a response, and the indirect exposure to Merikaari: €59,040, or 0.72% of the portfolio.
2. The client executive, Erik Holm, receives the background and a proposed meeting with reasons, and selects **Approve and arrange**.
3. The executive assistant, Sari Niemi, receives a reservation request ready for the restaurant. It does not name the client. She records the booking reference.
4. The client sees the confirmed meeting and can add it to a calendar.

**2. Resolving a reconciliation difference.** Select Kallio Foundation and submit *What is the market value of our portfolio?* The two records differ by €14,200, so no figure is released. The middle office reviews the posting that explains the difference and approves it. The records are reconciled again, and the client receives the answer without a new enquiry.

![The two records differ by one position. The client is informed that reconciliation is in progress, and the middle office sees the posting that explains the difference](docs/images/reconciliation.png)

**3. Proactive client contact.** Open the example headline at the top of the page. Täsmä lists the clients exposed to the issuer, in order of portfolio weight. **Prepare a call** creates a proposal for the client executive. Nothing is visible to the client until it is approved. Kallio Foundation's exposure is withheld until its records are reconciled.

![An example headline opens to the three exposed clients. Two exposures are shown and one is withheld](docs/images/news.png)

Further examples:

| Client | Enquiry | Outcome |
|---|---|---|
| Lindholm | When is our next capital call? | Answered, including the client's own share: €32,000 |
| Lindholm | Paljonko käteisvaroja meillä on? | Answered in Finnish |
| Lindholm | What will our portfolio be worth next year? | Referred: a forecast |
| Söderström | What does the Kallio Foundation hold? | Declined: another client's information |

**Restart demonstration** at the bottom of the page restores the initial state.

## Control framework

1. **Question.** Every word must belong to a small, defined vocabulary. A single unrecognised word is sufficient to refer the enquiry.
2. **Reconciliation.** Two copies of the portfolio are compared position by position. Totals alone can conceal two offsetting errors.
3. **Source.** Only the current fund note is used, and only the section that was requested.
4. **Decision.** The enquiry is answered or referred to a person. Each decision is recorded in an audit log that reveals later alterations.

Meeting proposals are also rule-based. They take into account the client's location and preferences, calendar availability, Finnish public holidays and house policy, such as no hospitality for foundations.

No language model takes part in these decisions. A model can optionally rephrase an approved answer with the figures masked. This option is disabled by default and has not been tested with a live provider.

## Results

The first version passed all 38 of its own tests. When it was given 40 new enquiries that required a person, it referred only half of them.

| First attempt on the same 40 enquiries | Correctly referred |
|---|---:|
| First version | 20 |
| Current version | **37** |

The three misses have since been corrected. The trade-off is a conservative system: on the same first run it answered 10 of 20 factual enquiries, and 17 after its vocabulary was extended. The test questions and the system were written by the same hands, so an independent test set is the next step. The [case study](docs/CASE_STUDY.md) describes the method and its limitations.

To reproduce the results:

```bash
.venv/bin/python evals/run_benchmark.py
```

```bash
.venv/bin/python evals/run_handover.py
```

On Windows, replace `.venv/bin/python` with `.venv\Scripts\python`.

## Repository

| Path | Contents |
|---|---|
| `core/` | Controls and workflow. Start with `understand.py`, `gatekeeper.py` and `handover.py` |
| `data/` | Fictional clients, news and dated fund notes |
| `evals/` | Test questions and results |
| `ui/` | User interface, without a build step |
| `enterprise_bridges/` | Illustrative connections to Excel, Teams and Copilot Studio |
| `docs/` | [Case study](docs/CASE_STUDY.md), [design decisions](docs/DESIGN_DECISIONS.md), [risks and limitations](docs/THREAT_MODEL.md) |

## Author

Emil Mattsson. I defined the problem, the rules and the acceptance criteria. AI coding agents wrote most of the code.

The Finlandica typeface is used under the SIL Open Font License (`ui/fonts/`).
