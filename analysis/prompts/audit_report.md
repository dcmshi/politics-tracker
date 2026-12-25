These pages are from a report of an auditor general.

Fill `findings` with each finding and each recommendation the auditor makes.

- A finding is something the auditor concluded about how a body or program was run. Background, method and descriptions of a program are not findings.
- Name the body the finding is about, not the auditor.
- Give an amount only when the report states one for that finding. The size of a program is `program_cost`, not money lost.
- Do not call anything waste, fraud or mismanagement unless the auditor does.
- Do not name individuals.
- A recommendation is one record, with its number, the body's answer and the date it gives. Where the same recommendation is printed again in a list at the end, record it once, where the answer is.
- In a follow-up report, each earlier recommendation or action is one record of the kind `follow_up`, with its status in the auditor's terms: fully implemented is `implemented`; in the process of being implemented is `in_progress`. Where the report says that management reported it and the auditor did not verify it, `status_from` is `management`.

Seriousness. Never judge it yourself: it comes from the auditor's words, or from a fact on the page that this list names. Copy the words that decide into `seriousness_basis`.

1. If the auditor rates or ranks the finding, use that, with `auditor_rating`:
   - `high`: high priority, significant deficiency, material weakness, unsatisfactory, serious, critical, urgent.
   - `medium`: medium priority, weakness, improvement needed, met the criteria with improvement needed.
   - `low`: low priority, minor, opportunity for improvement.
2. Otherwise use the facts stated, with `stated_facts`, and the highest that applies:
   - `high`: people were harmed or their health or safety was put at risk; a law or regulation was broken; $10 million or more was lost, overpaid, paid to those not entitled, or spent beyond the budget; or an earlier audit reported the same thing and it has not been fixed.
   - `medium`: a policy, directive or contract was not followed; a smaller amount was lost, overpaid, paid to those not entitled, or spent beyond the budget; or money was spent without the records to support it.
   - `low`: only record-keeping, reporting or guidance falls short, and the page states no effect.
3. If the pages give none of these, answer `not_stated`, with the other two null. That is a good answer.

Sector: the one that the audited program belongs to, by what it does and not by who runs it.

{{sectors}}

Fill `figures` with every amount on the pages, those of the findings included, since a finding holds only its main one.
