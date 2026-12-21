SELECT blocking_session, session_id, serial#, username, event, seconds_in_wait
FROM v$session
WHERE blocking_session IS NOT NULL;