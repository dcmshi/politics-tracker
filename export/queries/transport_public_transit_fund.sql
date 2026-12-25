-- The Canada Public Transit Fund's baseline money for ten years, by transit service.
SELECT recipient, province, ten_year_amount AS amount, published FROM raw.public_transit_fund
ORDER BY amount DESC, recipient;
