# Design decisions

## Answering enquiries

**Every word must be recognised.** A list of restricted terms fails on the first unfamiliar phrasing. A list of recognised terms fails safely. The cost is unnecessary referrals.

**Warning signs only make the system stricter.** Words such as “sell” or “divorce” affect how an enquiry is referred. They never permit an answer.

**No language model takes decisions.** Decisions must be consistent and easy to explain. A model may rephrase an approved answer with the figures masked. If the placeholders are not returned intact, the original text is used.

**Only the current fund note is used.** Earlier notes are shown as replaced. An enquiry about a previous quarter is referred rather than answered with current terms.

**No search engine or vector database.** There are five fund notes, and a direct lookup is easier to verify. This would change with hundreds of documents.

## Reconciliation

**Positions, not totals.** Two errors can offset each other. Values, names, asset classes and weights are compared for each position.

**Any difference suspends the whole portfolio.** Answering from the positions that match would be possible, but the cause of a difference is unknown until it has been reviewed.

## Client communication

**A referred enquiry still provides information.** It is labelled as portfolio information, not investment advice, and never answers the question itself. Commentary from fund notes is omitted because it could influence the client.

**Internal guidance remains internal.** Fund notes can contain guidance for client executives. It is read separately and cannot appear in a client answer.

**News concerns clients, not markets.** Banks already have market data. What takes time is establishing which clients are affected and whether their figures are reliable. There are no prices, charts or alerts. The issuer must match the current fund note exactly.

**The client executive decides who is contacted.** A message prompted by news remains a draft until approved, and does not characterise the news as positive or negative.

## Approvals and reservations

**The system prepares, people approve.** The client executive approves a meeting. The middle office approves the explanation of a difference.

**Internal rooms are confirmed directly, restaurants are not.** The calendar is part of the system, so the database can prevent a double booking. Restaurant reservations are confirmed by the executive assistant, because no restaurant is connected.

**Hospitality follows house policy.** Foundations are not offered meals. This is an example; an actual rule would come from the firm's own policy.

**Only completed actions are shown as completed.** A restaurant is shown to the client as confirmed only once a booking reference has been recorded. No messages are sent.
