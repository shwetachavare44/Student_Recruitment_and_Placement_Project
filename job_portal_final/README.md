# Job Portal — Placement Management System (Final full-stack edition)

A complete local placement CRM project for a classroom/manager demonstration, based on the previous fourth-meeting frontend. No React, Node.js, Express or external frontend framework is used.

**Frontend:** HTML, CSS, vanilla JavaScript  
**Backend:** Python Flask (REST APIs, server-side validation and session authentication)  
**Database:** MySQL 8.x (use MySQL Command Line Client for setup and query demonstrations)

Live records, credentials (hashed), resumes and logos, educational records, approvals, jobs, applications, interviews and notifications are stored in MySQL. The frontend does not use localStorage or IndexedDB as its database.

## 1. First-time setup on Windows

### A. Install software

- Python 3.11 or 3.12 (select **Add Python to PATH** in the installer).
- MySQL Community Server 8.x and its Command Line Client. Start the MySQL Windows service (often named MySQL80 or MySQL84). MySQL Workbench is optional and not required.
- A modern browser.

Extract the ZIP to a short path with no spaces, e.g. `C:\JobPortal\job_portal_final`.
In File Explorer, open the folder **containing app.py**, click the address bar, type `cmd` and press Enter.

### B. Create the MySQL database

Open **MySQL Command Line Client** from the Windows Start menu. Enter the root password set when MySQL was installed. At the `mysql>` prompt run (change the path to your actual extracted folder):

```sql
SOURCE C:/JobPortal/job_portal_final/database/schema.sql;
USE placement_crm;
SHOW TABLES;
```

You should see 13 tables, including accounts, students, qualifications, semester_records, companies, jobs, applications, interviews and notifications. The schema is written for MySQL 8.x; the command line client is simply how you execute it.

Use an application-specific account rather than root. Choose your own password and substitute it in BOTH commands (the example below is a placeholder, not a real password):

```sql
CREATE USER IF NOT EXISTS 'placement_app'@'localhost' IDENTIFIED BY 'REPLACE_WITH_YOUR_PASSWORD';
CREATE USER IF NOT EXISTS 'placement_app'@'127.0.0.1' IDENTIFIED BY 'REPLACE_WITH_YOUR_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON placement_crm.* TO 'placement_app'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE ON placement_crm.* TO 'placement_app'@'127.0.0.1';
EXIT;
```

If that application user already exists, use its current password; CREATE USER IF NOT EXISTS does not change an existing password. Do not reset another user's account. The setup can be repeated without dropping data.

### C. Set up Python (Command Prompt, not mysql>)

Run the following **from the extracted project folder**:

```bat
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe configure.py
```

If Windows uses the `python` command instead of `py`, replace only the first command with `python -m venv .venv`.

When configure.py asks:
- MySQL user: press Enter for placement_app.
- MySQL password: enter the password you created in step B (**the characters will not display while you type**).
- MySQL host: press Enter for 127.0.0.1.
- MySQL port: press Enter for 3306 (use your actual port if different).

configure.py creates a private .env with your MySQL settings and a randomly generated secret key. Keep it private. If .env already exists, edit it manually rather than rerunning configure.py.

### D. Create demo accounts and launch Flask

```bat
.venv\Scripts\python.exe app.py init-demo
.venv\Scripts\python.exe app.py
```

The terminal should report the Flask local server at:

**http://127.0.0.1:5000**

Keep the terminal open and open the address in Chrome or Edge. **Do not double-click templates/index.html.** Its JavaScript communicates with Flask using API requests; opening it directly can cause NetworkError.

The demo seeder inserts an admin account, ABC Ltd company account and one example job when missing. It does not reset passwords for existing accounts.

## 2. Demo login accounts

| Role | Email | Default demo password |
| --- | --- | --- |
| Admin | admin@jobportal.local | Admin123! |
| Company | hr@abc.example | Company123! |
| Student | Register a fictional student in the website | Your chosen password |

To choose different demo account passwords before initialization, append DEMO_ADMIN_PASSWORD and DEMO_COMPANY_PASSWORD to your private .env before running init-demo. The standard default accounts are only for this local demonstration.

## 3. Demonstration for your manager

1. Open the website and select Student Login > Create an account. Enter fictional details:
   - Registration: REG-1001 (choose a new value if already used).
   - Student name: Asha Patil; valid example email, valid mobile number, DOB.
   - Location: Pune; department: Computer Science; course: BCA.
   - Qualification: Graduation, BCA, institution, 2025, Percentage, 85.
   - Semester record: BCA, semester 1, Percentage, 85, 0 backlogs.
   - Technical skills: **HTML, CSS, JavaScript**.
   - Experience: Fresher, 0; preferred position: Frontend Developer; preferred location: Pune.
   - Fill other profile fields and upload a small fictional PDF resume.
2. Admin Login > Student Approvals > View profile; view or download resume, verify and Approve. Show the approval date and reviewer in profile history.
3. Sign in as the new student. My Profile > Edit profile: add education/semester, skills, update details; show completion and history. Placement Registration > Register for placement.
4. Admin > Placement Approvals > Approve. Student opens Job Openings and can now access active postings.
5. Student > Frontend Developer (JOB001) > Apply now. The backend checks qualifications, score, skills, experience, location and relocation. Fill work/project description, confirm, submit. Show generated Application ID. Try applying again; the system blocks duplicates. A student missing required skills or minimum marks is also blocked.
6. Company Login > Applications > View details, review and download resume; update status to Under Review then Shortlisted. Other companies' applications are inaccessible.
7. Company > Interviews > Schedule interview: choose application, Technical Interview, a future date/time, campus room or meeting link. Student sees notification. Edit attendance/feedback after the interview.
8. Company/Admin > Applications > select candidate. The vacancy count is enforced for Selected status. Student can view updated status and notices.
9. Admin > Dashboard: show dynamic aggregate counts, approved students, placement percentage, department/course/company graphs and recent activity.
10. Admin > Companies: add a company with logo/contact/login credentials. Sign in as that company, create a job, which is Pending until admin publishes it. Show activation/deactivation.
11. Admin > Applications: filter by company/job/status/text, then Export to Excel. Open the generated placement-applications.xlsx in Excel.
12. Open MySQL Command Line Client, sign in as root or app user and run:

```sql
USE placement_crm;
SOURCE C:/JobPortal/job_portal_final/database/demo_queries.sql;
```

The queries show persisted student records, approval history, jobs, applications and interview results. They never display passwords or binary resume content. Stop Flask and restart it; data remains in MySQL.

## 4. Code and database structure

```text
job_portal_final/
  app.py                      Flask routes, session and CSRF, export and file delivery
  services.py                 Business rules, validation, roles, eligibility, workflow transitions
  db.py                       MySQL connector and parameterized SQL repository
  configure.py                Interactive .env setup
  requirements.txt            Python dependencies
  .env.example                Environment variable reference (no real credentials)
  templates/index.html        HTML page shell
  static/style.css            Responsive CSS and dashboard design
  static/app.js               Vanilla JavaScript forms, navigation, rendering and API calls
  database/schema.sql         MySQL tables, foreign keys, unique constraints
  database/demo_queries.sql   Queries to demonstrate persisted records
  output_preview/             Read-only dashboard HTML output from fictional service test data
  tests/test_workflows.py     Standard-library automated service tests (test adapter)
  tests/smoke_mysql.py        Optional real Flask/MySQL HTTP integration smoke test
  tests/TEST_RESULTS.txt      Actual service test output from the build environment
```

### Database relationships

- accounts 1:1 students or companies; passwords are PBKDF2-SHA256 salted hashes.
- students 1:N qualifications, semester_records, profile_history, approval_history.
- companies 1:N jobs.
- students N:M jobs through applications. UNIQUE(studentId, jobId) prevents duplicates.
- applications 1:N application_history and interviews.
- accounts 1:N notifications and files. Resume files are linked from students and applications; logos from companies.
- Approval and application histories retain reviewer identifiers, dates, status and remarks.
- The placement percentage is selected students among currently placement-approved students / currently placement-approved students.
- Dates and times are stored as ISO strings, enabling readable MySQL CLI output. Interview date/time is entered and shown as local wall time; agree on a common time zone for the local demo.

### Key API routes (all same-origin)

| Method / endpoint | Purpose |
| --- | --- |
| GET /api/session | Establish CSRF token and restore logged-in session |
| POST /api/register, /api/login, /api/logout | Account lifecycle |
| GET /api/state | Role-scoped data for frontend dashboards |
| PUT /api/profile | Update profile + file upload |
| POST /api/placement | Student placement request |
| POST /api/admin/students/:id/decision | Separate registration and placement decision |
| POST /api/companies, PUT /api/companies/:id | Company CRUD |
| PATCH /api/companies/:id/status | Activation/deactivation |
| POST /api/jobs, PUT /api/jobs/:id | Job creation/editing |
| PATCH /api/jobs/:id/status, DELETE /api/jobs/:id | Publish/close/deactivate (soft close) |
| GET /api/jobs/:id/eligibility | Server-side check and reasons |
| POST /api/jobs/:id/apply | Save eligible job application + resume |
| PATCH /api/applications/:id/status | Candidate review decisions |
| POST /api/interviews, PUT /api/interviews/:id | Interview schedule/update |
| GET /api/files/:id | Protected resume/logo access |
| GET /api/applications/export | Role-scoped .xlsx export |
| POST /api/notifications/read | Mark current user's notices read |

## 5. Test, verify and view the output

### Read-only sample dashboard output (no Flask/MySQL required)

Open `output_preview/admin_dashboard.html` in the browser; switch to student or company snapshots using the top links. These are real static HTML renderings from the same frontend dashboard functions using fictional test records. They are intentionally read-only, not live screenshots or a replacement for running the project.

### Automated service tests (no installed MySQL required)

```bat
.venv\Scripts\python.exe tests\test_workflows.py
```

Actual build tests passed against a temporary SQLite compatibility adapter solely for testing the shared Python service logic. The delivered Flask runtime always uses MySQL. The test adapter does not pretend to be a live MySQL run.

### Optional real MySQL/Flask integration smoke test

After steps A–D (database configured and demo accounts seeded), open another Command Prompt in the project folder. Run:

```bat
.venv\Scripts\python.exe tests\smoke_mysql.py
```

This test creates uniquely named FICTIONAL student/job/application records in your configured demo database (do not run against real recruitment data). It uses Flask's test client with the actual MySQL connector, so you can run it with or without the browser server running. It exercises real HTTP routes, CSRF, both approvals, eligibility, duplicate prevention, file access, company status update, interview notification, and Excel export. On success it prints LIVE MYSQL / FLASK SMOKE TEST PASSED and generated identifiers. You may then query the data in MySQL Command Line Client.

Build-environment verification: JavaScript syntax, Python compilation, service tests and sample dashboard render were checked; MySQL Server, Flask and the connector could not be installed/run in the build environment. The live MySQL smoke test and interactive browser UI require validation on your machine before presentation.

## 6. Troubleshooting

| Symptom | Fix |
| --- | --- |
| NetworkError / Failed to fetch | Start app.py and use http://127.0.0.1:5000, not file:///... |
| No module named flask / mysql | Install dependencies using the SAME .venv Python used to start app.py. |
| Access denied for user | Verify .env user/password/host and the MySQL grants in step B. |
| Unknown database / table | Run database/schema.sql in MySQL Command Line Client. |
| Can't connect to MySQL | Start MySQL service; verify host and port (usually 3306). |
| Admin login invalid | Run app.py init-demo once. If already seeded, use the original password. |
| Session token expired | Refresh the page and sign in again. |
| Port 5000 already in use | Change PORT=5001 in .env and open http://127.0.0.1:5001. |
| New data not visible | Press Refresh in the website header or navigate to another page. |
| File type/size error | PDF/DOC/DOCX resume <=5 MB; PNG/JPG/GIF/WEBP logo <=2 MB. Use genuine files. |

## 7. Scope and security notes

The project is a local full-stack demonstration, not a production-audited recruitment platform. The backend enforces roles, CSRF protection, password hashing, parameterized queries, protected upload/download, duplicate constraint, transaction isolation and vacancy checks. Add HTTPS/secure cookies, rate limits, password reset, email verification, malware scanning, full audit/retention policy, backups and a production WSGI server before public deployment. Use fictional data for your manager demonstration.

In-app notifications persist in MySQL, but no SMTP/SMS integration is configured. Companies created by admin use real role-scoped login and recruitment records in the same MySQL database; external companies are not contacted automatically. Written company-specific eligibility criteria are confirmed by the student and can be checked by the recruiter; automated rules cover structured criteria. CGPA x 10 is only the demo conversion; replace it with your university's approved conversion rule.

Job deactivation closes the position without deleting application history. Pending/rejected students can sign in to read status and update profile, but cannot access new jobs or request placement unless approved. The frontend remains close to the previous purple-and-white dashboard; admin analytics includes graphs as the fourth meeting specified.
