SELECT owner, object_type, COUNT(*) AS qty
FROM dba_objects
WHERE status = 'INVALID'
GROUP BY owner, object_type
ORDER BY qty DESC;