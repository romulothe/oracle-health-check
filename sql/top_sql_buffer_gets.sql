SELECT * FROM (
  SELECT sql_id, executions, buffer_gets,
         ROUND(elapsed_time/1000000, 2) AS elapsed_s,
         SUBSTR(sql_text, 1, 80) AS sql_text
  FROM v$sql
  WHERE executions > 0
  ORDER BY buffer_gets DESC
) 
WHERE ROWNUM <= 10;