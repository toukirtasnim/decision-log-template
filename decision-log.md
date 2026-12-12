# Decision log — [Project name]

One row per decision. Never delete a row: mark it `superseded` and name the
decision that replaced it, so the history stays readable.

| ID | Date | Decision | Decided by | Status | Reason | Options considered | Source | Superseded by | Review by |
|---|---|---|---|---|---|---|---|---|---|
| DEC-001 | 2026-09-14 | Launch the customer portal without single sign-on | Head of Product | superseded | SSO vendor contract was not signed and the launch date was committed to partners | Delay launch by six weeks; build a temporary password login | Steering meeting notes 2026-09-14 | DEC-004 | |
| DEC-004 | 2026-11-25 | Add single sign-on before onboarding enterprise customers | Head of Product | accepted | Two enterprise prospects require SSO in their security review | Keep password login; SAML only without OIDC | Security review checklist | | 2027-05-25 |

Statuses: `proposed` · `accepted` · `superseded` · `rejected`.
The CSV version (`decision-log.csv`) is the one the checker validates.
