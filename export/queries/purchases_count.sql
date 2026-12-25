-- How many expense lines one chamber has published.
SELECT count(*) AS lines FROM office_purchases WHERE role = $role;
