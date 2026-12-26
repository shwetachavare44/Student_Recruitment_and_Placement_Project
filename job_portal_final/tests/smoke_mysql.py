"""Optional live Flask/MySQL smoke test. Creates fictional records in the configured database.
Run only against a demonstration database AFTER 'python app.py init-demo'.
"""
from pathlib import Path
import sys, os, uuid, json, io
from datetime import datetime,timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import create_app
from test_workflows import profile
from openpyxl import load_workbook
app=create_app()
client=app.test_client()
csrf=client.get("/api/session").json["csrf"]
suffix=uuid.uuid4().hex[:9]
def call(method,path,body=None,file=None,expect=200):
    global csrf
    options={"headers":{"X-CSRF-Token":csrf}}
    if file:
        options["data"]={"payload":json.dumps(body),"resume":(io.BytesIO(file),"demo-resume.pdf")}
    elif body is not None:options["json"]=body
    r=client.open(path,method=method,**options)
    assert r.status_code==expect,(path,r.status_code,r.get_json(silent=True))
    if r.is_json:
        data=r.json
        csrf=data.get("csrf",csrf)
        return data
    return r.data
def login(role,email,password):
    return call("POST","/api/login",{"role":role,"email":email,"password":password})
def logout():call("POST","/api/logout",{})
mail=f"smoke-{suffix}@example.com"
student=call("POST","/api/register",profile("TEST-"+suffix,mail),b"%PDF-1.4\n%%EOF",201)["id"]
login("admin","admin@jobportal.local",os.getenv("DEMO_ADMIN_PASSWORD","Admin123!"))
call("POST",f"/api/admin/students/{student}/decision",{"type":"registration","status":"Approved","remarks":"Smoke test"})
# Make a new job with vacancies for this run so repeated tests do not exhaust the example job.
state=call("GET","/api/state")["state"];company=next(c for c in state["companies"] if c["email"]=="hr@abc.example")
job=call("POST","/api/jobs",{"code":"TEST-"+suffix,"companyId":company["id"],"role":"Smoke Test Developer","vacancies":1,"location":"Pune","salary":"Demo","industry":"IT","department":"Engineering","employment":"Full-time","description":"Demo posting","required":"HTML, CSS, JavaScript","must":"HTML","good":"","responsibilities":"","eligibility":"Graduation","degree":"","academicLevel":"Graduation","score":60,"experience":0,"relocation":"No","deadline":"","status":"Active"},expect=201)["id"]
logout();login("student",mail,"Student123!")
assert not call("GET","/api/state")["state"]["jobs"]
call("POST","/api/placement",{});logout()
login("admin","admin@jobportal.local",os.getenv("DEMO_ADMIN_PASSWORD","Admin123!"))
call("POST",f"/api/admin/students/{student}/decision",{"type":"placement","status":"Approved"})
logout();login("student",mail,"Student123!")
assert call("GET",f"/api/jobs/{job}/eligibility")["eligible"]
application_body={"experienced":"Fresher","experience":0,"relocate":"No","worked":"Demo project","project":"Portfolio","confirm":True}
aid=call("POST",f"/api/jobs/{job}/apply",application_body,expect=201)["applicationId"]
call("POST",f"/api/jobs/{job}/apply",application_body,expect=409)
logout();login("company","hr@abc.example",os.getenv("DEMO_COMPANY_PASSWORD","Company123!"))
call("PATCH",f"/api/applications/{aid}/status",{"status":"Shortlisted","remarks":"Demo interview"})
app_rows=call("GET","/api/state")["state"]["applications"];resume=next(a for a in app_rows if a["id"]==aid)["resume"]["id"]
assert call("GET",f"/api/files/{resume}").startswith(b"%PDF")
call("POST","/api/interviews",{"applicationId":aid,"round":"Technical Interview","when":(datetime.now()+timedelta(days=5)).strftime("%Y-%m-%dT%H:%M"),"location":"Room 1","attendance":"Scheduled","feedback":""},expect=201)
call("PATCH",f"/api/applications/{aid}/status",{"status":"Selected","remarks":"Smoke-test selection"})
data=call("GET",f"/api/applications/export?job={job}")
assert list(load_workbook(io.BytesIO(data)).active.values)[1][0]==aid
logout();login("student",mail,"Student123!")
state=call("GET","/api/state")["state"];assert state["applications"][0]["status"]=="Selected";assert any("Interview scheduled" in n["message"] for n in state["notifications"])
print("LIVE MYSQL / FLASK SMOKE TEST PASSED")
print("Student:",student,"Application:",aid,"Status:",state["applications"][0]["status"])
print("Registration, approvals, eligibility, duplicate protection, protected file, status, interview, notification and .xlsx export verified.")
