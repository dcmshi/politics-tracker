-- The largest expense lines: $each for every member, and $overall of all MPs. An order of purchases, not of people.
WITH ranked AS (
    SELECT role, name, name_key, period_start, kind, purpose, supplier, day, amount,
        row_number() OVER (PARTITION BY role, name_key ORDER BY amount DESC, period_start DESC, day, purpose, supplier) AS place,
        row_number() OVER (PARTITION BY role ORDER BY amount DESC, period_start DESC, name_key, day, purpose, supplier) AS place_of_all
    FROM office_purchases
)
SELECT *, count(*) OVER (PARTITION BY role) AS shown
FROM ranked WHERE place <= $each OR (role = 'mp' AND place_of_all <= $overall)
ORDER BY role, amount DESC, period_start DESC, name_key, day, purpose, supplier;
