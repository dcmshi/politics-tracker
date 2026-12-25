-- Measures on public money, newest first, with who brought in the ones that are bills.
SELECT m.*, b.sponsor FROM core.money_items m
LEFT JOIN core.bills b ON b.level = m.level AND b.bill_id = m.item_id
WHERE m.level = $level ORDER BY m.fiscal_year DESC NULLS LAST, m.introduced_date DESC NULLS LAST, m.item_id;
