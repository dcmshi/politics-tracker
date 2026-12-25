-- TEMP MACRO vendor_key(name): the name in capitals without accents, punctuation or legal
-- suffixes, so "Vancouver Shipyards Co Ltd" and "VANCOUVER SHIPYARDS CO. LTD." are one vendor.
-- Different subsidiaries, and names spelled differently in other ways, stay separate. A name with nothing
-- left, such as one in Japanese, is its own key. NULL only where there is no name.
CREATE OR REPLACE TEMP MACRO vendor_key(name) AS
    coalesce(nullif(array_to_string(list_filter(
        string_split_regex(trim(regexp_replace(upper(strip_accents(name)), '[^A-Z0-9& ]', '', 'g')), ' +'),
        lambda word: word NOT IN ('THE', 'INC', 'INCORPORATED', 'LTD', 'LIMITED', 'LTEE', 'LIMITEE', 'CORP', 'CORPORATION',
                                  'CO', 'COMPANY', 'LLP', 'LP', 'ULC', 'PARTNERSHIP')), ' '), ''), upper(trim(name)));
