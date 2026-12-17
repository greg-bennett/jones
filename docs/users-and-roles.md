# Users and roles

The groundwork is built and switched off. With it off, everything runs as one
built-in admin called `me` and there is no sign-in.

## Roles

| Role | Own deals and sub-tasks | Other people's | Manage users | Reset demo data |
|---|---|---|---|---|
| `architect` | View and edit | Hidden | No | No |
| `manager` | View and edit | View only | No | No |
| `admin` | View and edit | View and edit | Yes | Yes |

My day only ever shows your own work, whatever your role.

## Where things live

- `app/auth.py`: roles, permissions, and `current_user()`
- `app/users.py`: add users, change roles, deactivate
- `app/service.py`: every query takes the user and filters by `owner`
- `/api/users`: admin API, returns 404 while the feature is off

## To switch it on later

1. Choose a sign-in method (local passwords, or Microsoft Entra ID once it is on Azure).
2. Implement it in `current_user()`, including rejecting users with `active = 0`.
3. Add the sign-in page, a Users screen for admins, and hide actions a role can't use.
4. Decide how the team views should look for managers (filter by person, reassigning deals).
5. Set `JONES_AUTH=on` in the environment (in `docker-compose.yml` when running on Docker). Until step 2 is done, this locks the API rather than opening it.

New API routes must depend on `current_user`. A test fails if one doesn't.
