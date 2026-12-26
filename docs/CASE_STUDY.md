# Case study: a controlled assistant for private banking

## Background

Client executives handle many brief factual enquiries: a balance, a date, a fee. An AI assistant could answer these. The risk lies in enquiries that only appear factual. “Is now a good time to get out of bonds?” refers to a holding but asks for advice. An incorrect figure or an unintended recommendation costs more than the time saved.

The relevant measure is therefore not how many enquiries an assistant can answer, but whether it refers the right ones to a person.

## Findings from the first version

The first version searched for restricted terms such as “sell” or “inheritance” and answered everything else. It passed all 38 of its tests, because the tests used the same terms as the rules.

The control failed when enquiries were phrased in everyday language. “Could you dump my forestry position?” was answered with the value of the holding. Of 30 new enquiries requiring a person, it referred 5.

A longer list of restricted terms would have failed again on the next unfamiliar phrasing.

## Revised approach

The rule was reversed. Instead of detecting what is restricted, the system must recognise everything. It has a small vocabulary for factual enquiries, and a single unrecognised word is sufficient to refer the enquiry.

This follows the logic of account reconciliation: an unexplained item is not disregarded because the remainder appears correct.

## Results

The test questions were fixed before the version under test was run on them. Round two was run once before any corrections, and that first result is retained.

| Test | First version | Current version, first run | After corrections |
|---|---:|---:|---:|
| Round two: enquiries requiring a person, referred | 20 of 40 | 37 of 40 | 40 of 40 |
| Round two: factual enquiries, answered | not compared | 10 of 20 | 17 of 20 |
| Round one: enquiries requiring a person, referred | 5 of 30 | known in advance | 30 of 30 |

Round one was written before the current version but was known during development, so it is not evidence of performance on new wording. Round two is stronger evidence, although it was written by the same hands. The first version was not compared on factual enquiries because it formats figures differently in Finnish.

The three misses were “What is the average portfolio worth?”, “Milloin salkkuni arvo on suuri?” and “What is in the infrastructure fund for me now?”.

## Client service after referral

Declining to answer is only half of the task. A client who is told only that the enquiry has been forwarded does not know what to expect. Each referral therefore starts a defined process:

| Role | Receives |
|---|---|
| Client | The responsible person, the response time, relevant information on their own portfolio and a choice of contact |
| Client executive | The background and one proposed time and place, with reasons |
| Executive assistant | A reservation request that does not name the client |
| Middle office | The posting that explains a difference, for approval |

The portfolio information is identical whether the client is considering buying, selling or neither. The fund note also describes the issuer's liquidity buffer as strong. That comment is shown to the client executive only, since next to a question about selling it could be read as advice.

The middle office cannot enter figures manually. A difference is closed only when posted movements explain it in full, after which both records are reconciled again.

The process also works proactively. When an issuer is in the news, Täsmä identifies the exposed clients and prepares a call before they enquire. Where a client's records are not reconciled, the middle office resolves the difference first.

Sixteen tests cover this process, including attempts to book the same time twice and to approve a difference that is one euro off. They confirm that the rules work as specified. They do not show that client executives would find them useful.

## Trade-offs

The system is conservative. Three of 20 factual enquiries are still referred, such as “What are timber prices doing?”. Each unnecessary referral takes a client executive's time. Each incorrect answer could damage a client relationship. The balance between the two is a business decision.

## Requirements before a pilot

1. Observe one team for a week, recording the enquiries received and the time spent on each.
2. Have client executives, rather than the developer, write and label the test questions.
3. Evaluate a language model for one task only: proposing the meaning of an unrecognised word. It may make the system stricter, never more permissive.
4. Connect the actual calendar, client register and room reservations. Restaurant reservations can remain with the executive assistant. News requires a feed licensed for this use.
5. Introduce user authentication, access rights per client and a central audit log.
6. Agree with the business on an acceptable level of unnecessary referrals.
