$cr = "D:\cockroach\cockroach.exe"
& $cr sql --insecure --host=localhost:26257 -e "DROP DATABASE IF EXISTS ticket_booking CASCADE;"
& $cr sql --insecure --host=localhost:26257 -f database\schema.sql
& $cr sql --insecure --host=localhost:26257 -d ticket_booking -f database\indexes.sql
& $cr sql --insecure --host=localhost:26257 -d ticket_booking -f database\seed.sql
& $cr sql --insecure --host=localhost:26257 -d ticket_booking -f transactions\extra_indexes.sql
Write-Host "Database reset done."