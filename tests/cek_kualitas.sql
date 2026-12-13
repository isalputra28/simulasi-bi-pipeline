-- Each target must have no duplicate transaction IDs and no negative fare.
SELECT 'duplikat trx_id' AS pemeriksaan, COUNT(*) AS jumlah
FROM (
    SELECT trx_id
    FROM fakta
    GROUP BY trx_id
    HAVING COUNT(*) > 1
)
UNION ALL
SELECT 'tarif negatif' AS pemeriksaan, COUNT(*) AS jumlah
FROM fakta
WHERE tarif < 0;
