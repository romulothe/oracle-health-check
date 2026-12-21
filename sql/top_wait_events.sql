SELECT * FROM (
  SELECT event, total_waits,
         ROUND(time_waited_micro/1000000, 2) AS time_waited_s
  FROM v$system_event
  WHERE wait_class != 'Idle'
  ORDER BY time_waited_micro DESC
) 
WHERE ROWNUM <= 10;