# B4-Fixtures (Planfenster gegen das Helper-Modell)

s01–s14 stammen aus dem unabhängigen Audit (`docs/handoffs/audit-p0b-dash-evidence/auditchecks/b4mpd`, Auditcommit
82ffe8c), unverändert übernommen. s15 ist neu (NO-GO-Korrektur): dieselbe Adresse `q/<n>.m4s` gehört unter zwei
zulässigen BaseURL-Projektionen zu verschiedenen Darstellungen (Video mit `q/`, Ton mit `r/` bzw. Video mit `p/`, Ton mit
`q/`) – mehrdeutig, darf nie zugeordnet werden; `p/<n>` und `r/<n>` sind eindeutig. Alle Adressen sind fiktiv
(`cdn*.example`). Verwendet von `tests/dash_plan_helper_check.py`.
