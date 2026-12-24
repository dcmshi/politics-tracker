-- Ontario pay as its two Acts state it: percentages, not dollars.
SELECT act, section, position, kind, percent, percent_of FROM raw.ontario_pay_rules
ORDER BY kind = 'additional', percent DESC, position, act, section;
