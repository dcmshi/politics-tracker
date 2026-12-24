-- Contracts of the central buying department above $above that state no award date.
SELECT count(*) AS contracts FROM central_contracts WHERE award_date IS NULL AND value > $above;
