SELECT COUNT(*) AS inactive_sessions
FROM v$session
WHERE status = 'INACTIVE' AND type = 'USER';