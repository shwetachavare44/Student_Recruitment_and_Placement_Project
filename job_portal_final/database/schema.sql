-- Job Portal / Placement CRM - MySQL 8.x
-- Run as an administrator in MySQL Command Line Client: SOURCE C:/.../database/schema.sql;
CREATE DATABASE IF NOT EXISTS placement_crm CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE placement_crm;

CREATE TABLE IF NOT EXISTS accounts (
 id VARCHAR(40) PRIMARY KEY,
 role VARCHAR(12) NOT NULL,
 email VARCHAR(254) NOT NULL UNIQUE,
 password_hash VARCHAR(255) NOT NULL,
 created VARCHAR(35) NOT NULL,
 CHECK (role IN ('admin','student','company'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS files (
 id VARCHAR(40) PRIMARY KEY,
 owner_id VARCHAR(40) NOT NULL,
 kind VARCHAR(15) NOT NULL,
 name VARCHAR(255) NOT NULL,
 mime VARCHAR(100) NOT NULL,
 size INT NOT NULL,
 content LONGBLOB NOT NULL,
 created VARCHAR(35) NOT NULL,
 FOREIGN KEY (owner_id) REFERENCES accounts(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS students (
 id VARCHAR(40) PRIMARY KEY,
 registration VARCHAR(30) NOT NULL UNIQUE,
 firstName VARCHAR(100) NOT NULL, lastName VARCHAR(100) NOT NULL,
 dob VARCHAR(10) NOT NULL, phone VARCHAR(25) NOT NULL,
 location VARCHAR(160) NOT NULL, department VARCHAR(160) NOT NULL, course VARCHAR(160) NOT NULL,
 skills TEXT NOT NULL, technical TEXT NOT NULL, soft TEXT NOT NULL,
 experienceType VARCHAR(20) NOT NULL, experience DECIMAL(5,2) NOT NULL DEFAULT 0,
 experienceDetails TEXT NOT NULL, hobbies TEXT NOT NULL, interests TEXT NOT NULL,
 positions TEXT NOT NULL, locations TEXT NOT NULL, relocate VARCHAR(3) NOT NULL,
 resume_id VARCHAR(40) NULL,
 approval VARCHAR(20) NOT NULL DEFAULT 'Pending',
 placement VARCHAR(20) NOT NULL DEFAULT 'Not Registered',
 approvalRemark TEXT NOT NULL, placementRemark TEXT NOT NULL,
 created VARCHAR(35) NOT NULL,
 FOREIGN KEY (id) REFERENCES accounts(id), FOREIGN KEY (resume_id) REFERENCES files(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS qualifications (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, student_id VARCHAR(40) NOT NULL,
 level VARCHAR(30) NOT NULL, degree VARCHAR(160) NOT NULL, institution VARCHAR(200) NOT NULL,
 year INT NOT NULL, type VARCHAR(30) NOT NULL, score DECIMAL(6,2) NOT NULL,
 FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS semester_records (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, student_id VARCHAR(40) NOT NULL,
 course VARCHAR(160) NOT NULL, number INT NOT NULL, type VARCHAR(30) NOT NULL,
 score DECIMAL(6,2) NOT NULL, backlogs INT NOT NULL DEFAULT 0,
 UNIQUE (student_id, course, number),
 FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS profile_history (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, student_id VARCHAR(40) NOT NULL,
 date VARCHAR(35) NOT NULL, action VARCHAR(80) NOT NULL, fields TEXT NOT NULL,
 FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS approval_history (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, student_id VARCHAR(40) NOT NULL,
 type VARCHAR(20) NOT NULL, status VARCHAR(20) NOT NULL, reviewer_id VARCHAR(40) NOT NULL,
 reviewer_name VARCHAR(200) NOT NULL, date VARCHAR(35) NOT NULL, remarks TEXT NOT NULL,
 FOREIGN KEY (student_id) REFERENCES students(id), FOREIGN KEY (reviewer_id) REFERENCES accounts(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS companies (
 id VARCHAR(40) PRIMARY KEY, name VARCHAR(200) NOT NULL, contact VARCHAR(160) NOT NULL,
 phone VARCHAR(25) NOT NULL, website VARCHAR(500) NOT NULL, industry VARCHAR(160) NOT NULL,
 location VARCHAR(160) NOT NULL, status VARCHAR(15) NOT NULL DEFAULT 'Active',
 logo_id VARCHAR(40) NULL, created VARCHAR(35) NOT NULL,
 FOREIGN KEY (id) REFERENCES accounts(id), FOREIGN KEY (logo_id) REFERENCES files(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS jobs (
 id VARCHAR(40) PRIMARY KEY, code VARCHAR(60) NOT NULL UNIQUE, companyId VARCHAR(40) NOT NULL,
 role VARCHAR(160) NOT NULL, vacancies INT NOT NULL CHECK (vacancies > 0),
 location VARCHAR(160) NOT NULL, salary VARCHAR(160) NOT NULL, industry VARCHAR(160) NOT NULL,
 department VARCHAR(160) NOT NULL, employment VARCHAR(30) NOT NULL,
 description TEXT NOT NULL, required TEXT NOT NULL, must TEXT NOT NULL, good TEXT NOT NULL,
 responsibilities TEXT NOT NULL, eligibility TEXT NOT NULL, degree VARCHAR(200) NOT NULL,
 academicLevel VARCHAR(30) NOT NULL, score DECIMAL(6,2) NOT NULL, experience DECIMAL(5,2) NOT NULL,
 relocation VARCHAR(3) NOT NULL, deadline VARCHAR(10) NOT NULL, status VARCHAR(15) NOT NULL,
 created VARCHAR(35) NOT NULL, FOREIGN KEY (companyId) REFERENCES companies(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS applications (
 id VARCHAR(40) PRIMARY KEY, studentId VARCHAR(40) NOT NULL, jobId VARCHAR(40) NOT NULL,
 date VARCHAR(35) NOT NULL, status VARCHAR(20) NOT NULL, experienced VARCHAR(20) NOT NULL,
 experience DECIMAL(5,2) NOT NULL, relocate VARCHAR(3) NOT NULL, worked TEXT NOT NULL,
 project TEXT NOT NULL, resume_id VARCHAR(40) NOT NULL, eligibility TEXT NOT NULL, remarks TEXT NOT NULL,
 UNIQUE (studentId, jobId), INDEX idx_app_job_status (jobId, status),
 FOREIGN KEY (studentId) REFERENCES students(id), FOREIGN KEY (jobId) REFERENCES jobs(id),
 FOREIGN KEY (resume_id) REFERENCES files(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS application_history (
 id BIGINT AUTO_INCREMENT PRIMARY KEY, application_id VARCHAR(40) NOT NULL,
 status VARCHAR(20) NOT NULL, date VARCHAR(35) NOT NULL, reviewer_id VARCHAR(40) NOT NULL,
 reviewer_name VARCHAR(200) NOT NULL, remarks TEXT NOT NULL,
 FOREIGN KEY (application_id) REFERENCES applications(id), FOREIGN KEY (reviewer_id) REFERENCES accounts(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS interviews (
 id VARCHAR(40) PRIMARY KEY, applicationId VARCHAR(40) NOT NULL,
 round VARCHAR(35) NOT NULL, `when` VARCHAR(25) NOT NULL, location VARCHAR(500) NOT NULL,
 attendance VARCHAR(20) NOT NULL, feedback TEXT NOT NULL,
 created VARCHAR(35) NOT NULL, updated VARCHAR(35) NOT NULL,
 FOREIGN KEY (applicationId) REFERENCES applications(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS notifications (
 id VARCHAR(40) PRIMARY KEY, target VARCHAR(40) NOT NULL,
 message TEXT NOT NULL, date VARCHAR(35) NOT NULL, `read` TINYINT(1) NOT NULL DEFAULT 0,
 INDEX idx_notifications_target (target, date), FOREIGN KEY (target) REFERENCES accounts(id)
) ENGINE=InnoDB;

-- Optional: use separate, non-root database user. Change example password first.
-- CREATE USER 'placement_app'@'localhost' IDENTIFIED BY 'your-own-strong-password';
-- GRANT SELECT, INSERT, UPDATE, DELETE ON placement_crm.* TO 'placement_app'@'localhost';
