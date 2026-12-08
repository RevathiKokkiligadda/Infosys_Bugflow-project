# BugFlow User Guide

BugFlow tracks software defects from report to closure. Each person signs in with their own account and sees only what their role allows.

## Signing in
1. Open the BugFlow address in your browser (for example http://localhost:5000).
2. Enter your email and password, then click **Login**.
3. To leave, click **Logout** in the sidebar.

If you see "Invalid email or password", check the spelling of your email and your password. Contact the Admin if your account has been deactivated.

## Roles at a glance
| Role | What you can do |
|---|---|
| Admin | Everything: users, settings, database view, security dashboard, reports, sprints and issues. |
| Project Manager | Create and edit projects, create and assign issues, plan sprints, view reports and analytics. |
| Developer | View and update issues assigned to you, comment, attach files, link GitHub commits. |
| Tester | Report issues, verify fixes (move Testing to Resolved), comment, attach files. |

## Admin
- **Dashboard:** totals, the status chart, and the severity, trend and module charts at the bottom.
- **Users:** create a user (name, email, password, role), change a role, or deactivate an account.
- **Security:** checks the system's security and lists recent failed logins and denied access.
- **Settings:** shows the current configuration (no passwords are shown).
- **Database:** shows the database tables.

## Project Manager
1. **Projects → Create:** enter a project name and a description.
2. **Issues → Create:** choose the project, type, severity, priority and module, then fill in the fields for that type (see "Filling in an issue" below).
3. Open an issue and choose a Developer in **Assign**.
4. **Backlog:** tick issues that are not yet in a sprint, choose a sprint, and click **Add to sprint**.
5. **Sprints:** create a sprint with a start and end date. Open its board to see To Do, In Progress and Done.
6. **Project Reports:** totals, bug fix rate, average resolution time and monthly productivity. Download them as CSV.

## Developer
1. **My Issues:** the issues assigned to you.
2. Open an issue and move it forward: **Open → In Progress → Testing**.
3. Use the **Comments** tab to explain your progress, and the **Attachments** tab to add a log or screenshot.
4. Mention the issue ID in your Git commit message, for example `Fixes BUG-00012 login error`. The issue then moves to Testing automatically and the commit appears in its GitHub Commits section.

## Tester
1. **Report Issue:** fill in the title and description, choose the type, severity, priority and module, then the fields for that type.
2. When a Developer moves an issue to Testing, check the fix.
3. Move the issue to **Resolved** if the fix works, or back to **In Progress** if it does not (the rework is recorded in the history).

## Filling in an issue
| Type | Required fields |
|---|---|
| Bug | Steps to reproduce, expected result, actual result |
| Enhancement | Expected benefit (acceptance criteria are optional) |
| Technical Debt | Reason for the technical debt (impact is optional) |
| Feature Request | Business impact |

Environment and business impact can be filled in for any type. A required field that is empty stops the save and the page lists what is missing.

## Status workflow
Open → In Progress → Testing → Resolved → Closed. A tester can send an issue from Testing back to In Progress. A closed issue cannot be reopened.

## Comments, attachments and history
- **Comments:** each comment shows the author and the time.
- **Attachments:** png, jpg, gif, pdf, txt, log and csv files up to 5 MB.
- **Activity History:** every change, with who made it and when.

## Getting help
Ask your Project Manager or the Admin. For a technical problem, note the issue ID, what you clicked and the message shown, and send it to the support contact.
