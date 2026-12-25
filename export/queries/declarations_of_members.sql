-- Every declaration of someone elected or in cabinet, newest first. No free text: it often names private people.
SELECT name_key, person_name AS name, kind, status, forfeited, counterpart, place, start_date, end_date, disclosed_date, value
FROM declarations WHERE is_elected ORDER BY name_key, disclosed_date DESC, kind, declaration_id;
