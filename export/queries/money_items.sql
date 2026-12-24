SELECT * FROM core.money_items WHERE level = $level ORDER BY fiscal_year DESC NULLS LAST, introduced_date DESC NULLS LAST, item_id;
