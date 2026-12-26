-- Run in MySQL Command Line Client after completing the browser workflow.
USE placement_crm;
SHOW TABLES;
SELECT id, role, email, created FROM accounts ORDER BY created;
SELECT registration, firstName, lastName, approval, placement FROM students;
SELECT s.registration, q.level, q.degree, q.type, q.score FROM qualifications q JOIN students s ON s.id=q.student_id;
SELECT s.registration, h.type, h.status, h.reviewer_name, h.date, h.remarks
FROM approval_history h JOIN students s ON s.id=h.student_id ORDER BY h.date;
SELECT j.code,c.name AS company,j.role,j.vacancies,j.status FROM jobs j JOIN companies c ON c.id=j.companyId;
SELECT a.id AS application_id,s.registration,c.name AS company,j.code,j.role,a.status,a.date
FROM applications a JOIN students s ON s.id=a.studentId JOIN jobs j ON j.id=a.jobId JOIN companies c ON c.id=j.companyId;
SELECT a.id AS application_id,i.round,i.`when`,i.location,i.attendance,i.feedback
FROM interviews i JOIN applications a ON a.id=i.applicationId;
SELECT kind,name,size,created FROM files; -- metadata only (not binary file contents)
SELECT status,COUNT(*) AS applications FROM applications GROUP BY status;
SELECT COUNT(DISTINCT studentId) AS selected_students FROM applications WHERE status='Selected';
