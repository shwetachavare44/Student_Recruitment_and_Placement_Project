"""Business-rule integration tests against a temporary SQLite compatibility adapter.
The application itself always uses MySQL; this test adapter is not a runtime fallback.
These tests need only the Python standard library.
"""
import sys, sqlite3, unittest, re
from pathlib import Path
from datetime import datetime,timedelta
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from db import Store
from services import Portal, PortalError, password_ok

class TestStore(Store):
    def __init__(self):
        self.conn=sqlite3.connect(":memory:");self.conn.row_factory=sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys=ON")
        schema=(ROOT/"database/schema.sql").read_text()
        schema=re.sub(r"CREATE DATABASE[^;]+;|USE placement_crm;","",schema)
        schema=schema.replace("BIGINT AUTO_INCREMENT PRIMARY KEY","INTEGER PRIMARY KEY AUTOINCREMENT").replace(") ENGINE=InnoDB;",");")
        schema=schema.replace("INDEX idx_app_job_status (jobId, status),","").replace("INDEX idx_notifications_target (target, date),","")
        self.conn.executescript(schema)
    def sql(self,sql):return sql.replace("%s","?").replace(" FOR UPDATE","")
    def all(self,sql,values=()):return [dict(r) for r in self.conn.execute(self.sql(sql),tuple(values)).fetchall()]
    def one(self,sql,values=()):
        row=self.conn.execute(self.sql(sql),tuple(values)).fetchone();return dict(row) if row else None
    def execute(self,sql,values=()):return self.conn.execute(self.sql(sql),tuple(values)).rowcount

def profile(reg="REG-001",mail="asha@example.com",skills="HTML, CSS, JavaScript",score=85):
    return {"registration":reg,"firstName":"Asha","lastName":"Patil","dob":"2003-05-10","email":mail,"phone":"9876543210","location":"Pune","department":"Computer Science","course":"BCA","password":"Student123!","technical":skills,"skills":"Research","soft":"Teamwork","experienceType":"Fresher","experience":0,"experienceDetails":"","hobbies":"Reading","interests":"Technology","positions":"Frontend Developer","locations":"Pune","relocate":"No","qualifications":[{"level":"Graduation","degree":"BCA","institution":"Example College","year":2025,"type":"Percentage","score":score}],"semesters":[{"course":"BCA","number":1,"type":"Percentage","score":score,"backlogs":0}]}
PDF=("resume.pdf",b"%PDF-1.4\n%%EOF")
class Workflows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=TestStore();cls.p=Portal(cls.s);cls.p.seed("Admin123!","Company123!")
    def test_01_complete_workflow(self):
        p,s=self.p,self.s
        admin=p.login("admin","admin@jobportal.local","Admin123!")
        co=p.login("company","hr@abc.example","Company123!")
        self.assertEqual(admin["role"],"admin");self.assertEqual(co["id"],"CO-001")
        sid=p.save_profile(profile(),PDF)
        self.assertEqual(p.login("student","asha@example.com","Student123!")["id"],sid)
        account=s.one("SELECT password_hash FROM accounts WHERE id=%s",(sid,))
        self.assertNotEqual(account["password_hash"],"Student123!");self.assertTrue(password_ok("Student123!",account["password_hash"]))
        with self.assertRaises(PortalError):p.login("student","asha@example.com","bad-password")
        with self.assertRaises(PortalError):p.save_profile(profile(),PDF)
        self.assertEqual(p.state(sid)["state"]["jobs"],[])
        with self.assertRaises(PortalError):p.placement(sid)
        p.decision("admin",sid,{"type":"registration","status":"Approved","remarks":"Verified"})
        p.placement(sid);p.decision("admin",sid,{"type":"placement","status":"Approved","remarks":""})
        data=p.state(sid);self.assertEqual(data["state"]["students"][0]["profileCompletion"],100);self.assertEqual(len(data["state"]["jobs"]),1)
        self.assertTrue(p.check_eligibility(sid,"JOB-001")["eligible"])
        body={"worked":"Student project","project":"Portfolio site","confirm":"on","experienced":"Fresher","experience":0,"relocate":"No"}
        aid=p.apply(sid,"JOB-001",body)
        with self.assertRaises(PortalError) as err:p.apply(sid,"JOB-001",body)
        self.assertIn("already applied",str(err.exception))
        # Verify the database constraint itself, independent of the service rule.
        row=s.one("SELECT * FROM applications WHERE id=%s",(aid,));row["id"]="DUPLICATE-ID"
        with self.assertRaises(sqlite3.IntegrityError):s.insert("applications",row)
        a=p.application(aid);self.assertEqual(p.file_access("CO-001",a["resume"]["id"])["content"],PDF[1])
        self.assertEqual(len(p.state("CO-001")["state"]["students"]),1)
        p.application_status("CO-001",aid,{"status":"Under Review","remarks":"Review started"})
        p.application_status("CO-001",aid,{"status":"Shortlisted","remarks":"Good portfolio"})
        when=(datetime.now()+timedelta(days=10)).strftime("%Y-%m-%dT%H:%M")
        iid=p.interview("CO-001",None,{"applicationId":aid,"round":"Technical Interview","when":when,"location":"Campus Room 1","attendance":"Scheduled","feedback":""})
        p.interview("admin",iid,{"applicationId":aid,"round":"Technical Interview","when":when,"location":"Campus Room 2","attendance":"Attended","feedback":"Good technical skills"})
        p.application_status("admin",aid,{"status":"Selected","remarks":"Selected after interview"})
        state=p.state(sid)["state"];self.assertEqual(state["applications"][0]["status"],"Selected");self.assertEqual(state["interviews"][0]["attendance"],"Attended")
        self.assertTrue(any("Interview scheduled" in n["message"] for n in state["notifications"]))
        self.assertEqual(len(p.student(sid)["decisions"]),2)
        p.save_profile({**profile(),"hobbies":"Reading, chess"},None,sid)
        self.assertGreaterEqual(len(p.student(sid)["history"]),2)
        # Check exported data never exposes password hashes or file contents.
        self.assertNotIn("password_hash",str(p.state("admin")));self.assertNotIn("%%EOF",str(p.state("admin")))
        print("\nVerified workflow: registration -> Approved -> placement Approved -> Applied -> Under Review -> Shortlisted -> interview Attended -> Selected")
        if __import__("os").getenv("WRITE_PREVIEW_FIXTURE"):
            import json
            Path(__import__("os").environ["WRITE_PREVIEW_FIXTURE"]).write_text(json.dumps({r:p.state(key) for r,key in [("admin","admin"),("student",sid),("company","CO-001")]}),encoding="utf-8")
        print("Database output:",s.all("SELECT registration,approval,placement FROM students"),s.all("SELECT status FROM applications"),s.all("SELECT round,attendance FROM interviews"))
    def test_02_eligibility_and_scope(self):
        p,s=self.p,self.s
        other=p.save_profile(profile("REG-002","other@example.com","Python",45),PDF)
        p.decision("admin",other,{"type":"registration","status":"Approved"});p.placement(other);p.decision("admin",other,{"type":"placement","status":"Approved"})
        reasons=p.check_eligibility(other,"JOB-001")["reasons"]
        self.assertTrue(any("skills" in v for v in reasons));self.assertTrue(any("percentage" in v for v in reasons))
        with self.assertRaises(PortalError):p.apply(other,"JOB-001",{"confirm":"on","project":"Project","worked":"Work","experienced":"Fresher","experience":0,"relocate":"No"})
        cid=p.save_company("admin",None,{"name":"Second Company","email":"otherhr@example.com","password":"Company456!","contact":"HR","phone":"9876543211","industry":"IT","location":"Pune","website":"https://example.com","status":"Active"})
        j=p.job("JOB-001");j.update(code="JOB002",companyId=cid,status="Active")
        jid=p.save_job(cid,None,j);self.assertEqual(p.job(jid)["status"],"Pending")
        p.job_status("admin",jid,"Active");self.assertEqual(p.job(jid)["status"],"Active")
        self.assertEqual(p.state(cid)["state"]["applications"],[])
        existing=s.one("SELECT id,studentId,resume_id FROM applications LIMIT 1")
        with self.assertRaises(PortalError):p.application_status(cid,existing["id"],{"status":"Selected","remarks":""})
        with self.assertRaises(PortalError):p.file_access(cid,existing["resume_id"])
        with self.assertRaises(PortalError):p.file_access(other,existing["resume_id"])
        self.assertEqual(p.state(other)["state"]["applications"],[])
        p.company_status("admin",cid,"Inactive")
        with self.assertRaises(PortalError):p.login("company","otherhr@example.com","Company456!")
        self.assertFalse(any(j["id"]==jid for j in p.state(other)["state"]["jobs"]))
        with self.assertRaises(PortalError):p.save_profile(profile("REG-003","invalid@example.com"),("fake.pdf",b"not PDF"))
        print("Verified company-specific access, inactive company, job publication, missing skills/grade, protected resumes.")
    def test_03_validation(self):
        p=self.p
        with self.assertRaises(PortalError):p.save_profile({**profile("REG-004","four@example.com"),"phone":"abc"})
        with self.assertRaises(PortalError):p.save_profile({**profile("REG-004","four@example.com"),"qualifications":[]})
        with self.assertRaises(PortalError):p.decision("admin","missing",{"type":"registration","status":"Approved"})
        with self.assertRaises(PortalError):p.role("CO-001","admin")
        print("Verified invalid profiles and role restrictions.")
if __name__=="__main__":unittest.main(verbosity=2)
