SELECT
    df.tablespace_name,
    ROUND(df.max_mb, 2) AS max_mb,
    ROUND(df.alloc_mb - NVL(fs.free_mb, 0), 2) AS used_mb,
    ROUND((df.alloc_mb - NVL(fs.free_mb, 0)) / df.max_mb * 100, 2) AS used_pct
FROM
    (
        SELECT
            tablespace_name,
            SUM(bytes) / 1024 / 1024 AS alloc_mb,
            SUM(
                CASE
                    WHEN autoextensible = 'YES' THEN GREATEST(bytes, maxbytes)
                    ELSE bytes
                END
            ) / 1024 / 1024 AS max_mb
        FROM
            dba_data_files
        GROUP BY
            tablespace_name
    ) df
LEFT JOIN
    (
        SELECT
            tablespace_name,
            SUM(bytes) / 1024 / 1024 AS free_mb
        FROM
            dba_free_space
        GROUP BY
            tablespace_name
    ) fs
    ON df.tablespace_name = fs.tablespace_name
ORDER BY
    used_pct DESC;