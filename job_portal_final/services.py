"""Placement business rules, independent of Flask. All persistent state is in MySQL."""
from datetime import datetime, date, timezone
from pathlib import PurePath
import hashlib, hmac, math, re, secrets, uuid, io, zipfile

LEVELS = ["10th","12th","Graduation","Post Graduation","Other"]
SCORES = ["Percentage","CGPA out of 10"]
STATUSES = ["Applied","Under Review","Shortlisted","Selected","Rejected"]
ROUNDS = ["Aptitude Test","Technical Interview","HR Interview","Final Selection"]
ATTENDANCE = ["Scheduled","Attended","Absent","Cancelled"]
class PortalError(Exception):
    def __init__(self,message,code=400):
        super().__init__(message); self.code=code
def require(ok,message,code=400):
    if not ok: raise PortalError(message,code)
def uid(prefix): return prefix+"-"+uuid.uuid4().hex[:20].upper()
def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
def clean(value,maxlen=8000):
    value=str(value if value is not None else "").strip()
    require(len(value)<=maxlen,"A value exceeds its maximum length.")
    return value
def text_fields(data,required,optional=()):
    result={}
    for k in required:
        v=clean(data.get(k));require(v,f"{k} is required.");result[k]=v
    for k in optional: result[k]=clean(data.get(k))
    return result
def enum(v,values,label):
    require(v in values,f"Invalid {label}.");return v
def number(v,lower,upper,label,integer=False):
    try: n=float(v)
    except (ValueError,TypeError): raise PortalError(f"Enter a valid {label}.")
    require(math.isfinite(n) and lower<=n<=upper and (not integer or n.is_integer()),f"{label} must be between {lower} and {upper}.")
    return int(n) if integer else round(n,2)
def email(v):
    v=clean(v,254).lower();require(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",v),"Enter a valid email address.");return v
def phone(v):
    v=clean(v,25);require(re.fullmatch(r"\+?[0-9]{10,15}",re.sub(r"[ ()-]","",v)),"Enter a valid mobile/contact number (10–15 digits).");return v
def date_value(v,label,optional=False):
    v=clean(v,10)
    if optional and not v: return ""
    try: return date.fromisoformat(v).isoformat()
    except ValueError: raise PortalError(f"Enter a valid {label}.")
def password_hash(password):
    require(isinstance(password,str) and 8<=len(password)<=128,"Password must contain 8–128 characters.")
    salt=secrets.token_hex(16)
    digest=hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),600000)
    return "pbkdf2_sha256$600000$"+salt+"$"+digest.hex()
def password_ok(password,encoded):
    try:
        method,it,salt,digest=encoded.split("$")
        if method!="pbkdf2_sha256" or not isinstance(password,str) or len(password)>128:return False
        check=hashlib.pbkdf2_hmac("sha256",password.encode(),bytes.fromhex(salt),int(it))
        return hmac.compare_digest(check.hex(),digest)
    except (ValueError,AttributeError): return False

def validate_profile(b):
    p=text_fields(b,["registration","firstName","lastName","dob","phone","location","department","course","technical","positions","locations"],
                  ["skills","soft","experienceDetails","hobbies","interests"])
    for k in ["firstName","lastName"]: p[k]=clean(p[k],100)
    for k in ["location","department","course"]: p[k]=clean(p[k],160)
    require(re.fullmatch(r"[A-Za-z0-9-]{3,30}",p["registration"]),"Registration number must contain 3–30 letters, digits or hyphens.")
    p["dob"]=date_value(p["dob"],"date of birth");require(p["dob"]<=date.today().isoformat(),"Date of birth cannot be in the future.")
    p["phone"]=phone(p["phone"]);p["experienceType"]=enum(b.get("experienceType"),["Fresher","Experienced"],"experience type")
    p["experience"]=number(b.get("experience"),0,60,"experience years")
    p["relocate"]=enum(b.get("relocate"),["Yes","No"],"relocation preference")
    require((p["experienceType"]=="Fresher" and p["experience"]==0) or (p["experienceType"]=="Experienced" and p["experience"]>0 and p["experienceDetails"]),"Experience type, years and details must agree.")
    qs=b.get("qualifications");ss=b.get("semesters",[])
    require(isinstance(qs,list) and 1<=len(qs)<=20,"Add at least one qualification (maximum 20).")
    require(isinstance(ss,list) and len(ss)<=60,"Maximum 60 semester records.")
    qualifications=[];semesters=[]
    for q in qs:
        require(isinstance(q,dict),"Invalid qualification.")
        qd={"level":enum(q.get("level"),LEVELS,"qualification level"),"degree":clean(q.get("degree"),160),
            "institution":clean(q.get("institution"),200),"year":number(q.get("year"),1950,2100,"passing year",True),
            "type":enum(q.get("type"),SCORES,"score type")}
        require(qd["degree"] and qd["institution"],"Complete qualification details.")
        qd["score"]=number(q.get("score"),0,100 if qd["type"]=="Percentage" else 10,"academic score")
        qualifications.append(qd)
    seen=set()
    for s in ss:
        require(isinstance(s,dict),"Invalid semester.")
        sd={"course":clean(s.get("course"),160),"number":number(s.get("number"),1,20,"semester",True),
            "type":enum(s.get("type"),SCORES,"score type"),"backlogs":number(s.get("backlogs",0),0,100,"backlogs",True)}
        require(sd["course"],"Semester course is required.")
        sd["score"]=number(s.get("score"),0,100 if sd["type"]=="Percentage" else 10,"academic score")
        key=(sd["course"].casefold(),sd["number"]);require(key not in seen,"Duplicate semester record.");seen.add(key);semesters.append(sd)
    return p,email(b.get("email")),qualifications,semesters

def completion(s):
    keys=["registration","firstName","lastName","dob","email","phone","location","department","course","technical","soft","skills","positions","locations","hobbies","interests"]
    checks=[bool(str(s.get(k) or "").strip()) for k in keys]+[bool(s.get("qualifications")),bool(s.get("semesters")),bool(s.get("resume")),s.get("experienceType")=="Fresher" or bool(s.get("experienceDetails"))]
    return round(sum(checks)/len(checks)*100)

def file_data(upload,kind):
    if not upload:return None
    filename,content=upload
    filename=PurePath(filename.replace("\\","/")).name
    require(0<len(filename)<=255 and not any(ord(c)<32 for c in filename),"Invalid filename.")
    ext=PurePath(filename).suffix.lower()
    formats=({"pdf":"application/pdf","doc":"application/msword","docx":"application/vnd.openxmlformats-officedocument.wordprocessingml.document"} if kind=="resume"
             else {"png":"image/png","jpg":"image/jpeg","jpeg":"image/jpeg","webp":"image/webp","gif":"image/gif"})
    ext=ext.lstrip(".");limit=5 if kind=="resume" else 2
    require(ext in formats and 0<len(content)<=limit*1024*1024,f"Invalid {kind} file type or size (maximum {limit} MB).")
    signatures={"pdf":content.startswith(b"%PDF-"),"doc":content.startswith(bytes.fromhex("D0CF11E0A1B11AE1")),
      "docx":content.startswith(b"PK"),"png":content.startswith(b"\x89PNG\r\n\x1a\n"),"jpg":content.startswith(b"\xff\xd8\xff"),
      "jpeg":content.startswith(b"\xff\xd8\xff"),"gif":content.startswith((b"GIF87a",b"GIF89a")),
      "webp":content.startswith(b"RIFF") and content[8:12]==b"WEBP"}
    require(signatures.get(ext),f"{kind} content does not match the file extension.")
    if ext=="docx":
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as z:
                require({"[Content_Types].xml","word/document.xml"}<=set(z.namelist()),"Not a valid DOCX document.")
        except zipfile.BadZipFile: raise PortalError("Not a valid DOCX document.")
    return {"name":filename,"mime":formats[ext],"size":len(content),"content":content}
def split(v): return [x.strip().lower() for x in re.split(r"[,;\n]",str(v or "")) if x.strip()]
def active(j,c): return bool(j and c and j["status"]=="Active" and c["status"]=="Active" and (not j["deadline"] or j["deadline"]>=date.today().isoformat()))
def eligibility(s,j,c):
    if not s or not j:return ["Student or job unavailable."]
    why=[]
    if s["approval"]!="Approved" or s["placement"]!="Approved":why.append("Student registration and placement must be approved.")
    if not active(j,c):why.append("Job is closed, expired or not published.")
    if not s.get("resume"):why.append("Upload your profile resume first.")
    matching=[q for q in s.get("qualifications",[]) if (j["academicLevel"]=="Any" or q["level"]==j["academicLevel"] or (j["academicLevel"]=="Graduation" and q["level"]=="Post Graduation")) and (not j["degree"] or any(d in q["degree"].lower() for d in split(j["degree"])))]
    if not matching:why.append("Required academic level/degree not met.")
    elif not any(float(q["score"])*(1 if q["type"]=="Percentage" else 10)>=float(j["score"]) for q in matching):why.append(f"Minimum academic percentage not met: {j['score']}%.")
    missing=sorted(set(split(j["required"])+split(j["must"]))-set(split(s["technical"])))
    if missing:why.append("Missing required skills: "+", ".join(missing)+".")
    if float(s["experience"])<float(j["experience"]):why.append(f"Minimum experience: {j['experience']} years.")
    if j["relocation"]=="Yes" and s["relocate"]!="Yes":why.append("Role requires willingness to relocate.")
    loc=j["location"].lower()
    if s["relocate"]!="Yes" and loc!="remote" and not any(v in loc or loc in v for v in split(s["locations"])) and s["location"].lower() not in loc:why.append("Job location does not match your preferences.")
    return why

class Portal:
    def __init__(self,store):self.s=store
    def account(self,who):
        row=self.s.one("SELECT id,role,email FROM accounts WHERE id=%s",(who,))
        require(row,"Please sign in.",401)
        if row["role"]=="student":
            s=self.s.one("SELECT firstName,lastName FROM students WHERE id=%s",(who,));require(s,"Student account missing.",401);row["name"]=s["firstName"]+" "+s["lastName"]
        elif row["role"]=="company":
            c=self.s.one("SELECT name,status FROM companies WHERE id=%s",(who,));require(c and c["status"]=="Active","Company access is inactive.",403);row["name"]=c["name"]
        else:row["name"]="Portal Admin"
        return row
    def login(self,role,mail,password):
        enum(role,["admin","student","company"],"role")
        a=self.s.one("SELECT * FROM accounts WHERE email=%s AND role=%s",(email(mail),role))
        require(a and password_ok(password,a["password_hash"]),"Invalid email or password.",401)
        return self.account(a["id"])
    def role(self,who,*roles):
        a=self.account(who);require(a["role"] in roles,"Access denied.",403);return a
    def company_access(self,who,cid):
        a=self.role(who,"admin","company");require(a["role"]=="admin" or who==cid,"Access denied to this company.",403);return a
    def note(self,target,message):
        self.s.insert("notifications",{"id":uid("N"),"target":target,"message":message,"date":now(),"read":0})
    def admins(self,message):
        for a in self.s.all("SELECT id FROM accounts WHERE role='admin'"):self.note(a["id"],message)
    def store_file(self,who,data,kind):
        if not data:return None
        key=uid("FILE");self.s.insert("files",{"id":key,"owner_id":who,"kind":kind,**data,"created":now()});return key
    def meta(self,key):
        return self.s.one("SELECT id,name,mime AS type,size FROM files WHERE id=%s",(key,)) if key else None
    def student(self,key,lock=False):
        p=self.s.one("SELECT s.*,a.email FROM students s JOIN accounts a ON a.id=s.id WHERE s.id=%s"+(" FOR UPDATE" if lock else ""), (key,))
        if not p:return None
        p["resume"]=self.meta(p.pop("resume_id"))
        p["qualifications"]=self.s.all("SELECT level,degree,institution,year,type,score FROM qualifications WHERE student_id=%s ORDER BY id",(key,))
        p["semesters"]=self.s.all("SELECT course,number,type,score,backlogs FROM semester_records WHERE student_id=%s ORDER BY id",(key,))
        p["history"]=self.s.all("SELECT date,action,fields FROM profile_history WHERE student_id=%s ORDER BY id",(key,))
        p["decisions"]=[{**h,"by":h.pop("reviewer_name")} for h in self.s.all("SELECT type,status,reviewer_name,date,remarks FROM approval_history WHERE student_id=%s ORDER BY id",(key,))]
        p["profileCompletion"]=completion(p);return p
    def company(self,key):
        c=self.s.one("SELECT c.*,a.email FROM companies c JOIN accounts a ON a.id=c.id WHERE c.id=%s",(key,))
        if c:c["logo"]=self.meta(c.pop("logo_id"))
        return c
    def job(self,key,lock=False):return self.s.one("SELECT * FROM jobs WHERE id=%s"+(" FOR UPDATE" if lock else ""),(key,))
    def application(self,key,lock=False):
        a=self.s.one("SELECT * FROM applications WHERE id=%s"+(" FOR UPDATE" if lock else ""),(key,))
        if a:
            a["resume"]=self.meta(a.pop("resume_id"))
            a["history"]=[{**h,"by":h.pop("reviewer_name")} for h in self.s.all("SELECT status,date,reviewer_name,remarks FROM application_history WHERE application_id=%s ORDER BY id",(key,))]
        return a
    def app_access(self,who,key,manager=False):
        actor=self.account(who);a=self.application(key);require(a,"Application not found.",404)
        j=self.job(a["jobId"]);require(actor["role"]=="admin" or (actor["role"]=="company" and j["companyId"]==who) or (not manager and actor["role"]=="student" and a["studentId"]==who),"Access denied to this application.",403)
        return actor,a,j
    def use_email(self,mail,who=None):
        a=self.s.one("SELECT id FROM accounts WHERE email=%s",(mail,));require(not a or a["id"]==who,"Email already registered.",409)
    def save_profile(self,b,upload=None,who=None):
        p,mail,qual,sem=validate_profile(b);file=file_data(upload,"resume");old=None
        if who:
            self.role(who,"student");old=self.student(who,True)
        self.use_email(mail,who)
        dup=self.s.one("SELECT id FROM students WHERE registration=%s",(p["registration"],))
        require(not dup or dup["id"]==who,"Registration number already registered.",409)
        if not who:
            who=uid("STU");self.s.insert("accounts",{"id":who,"role":"student","email":mail,"password_hash":password_hash(b.get("password")),"created":now()})
        else:self.s.update("accounts",{"email":mail},"id",who)
        resume_id=self.store_file(who,file,"resume") if file else (old.get("resume") or {}).get("id") if old else None
        p["resume_id"]=resume_id
        if old:self.s.update("students",p,"id",who)
        else:self.s.insert("students",{"id":who,**p,"approval":"Pending","placement":"Not Registered","approvalRemark":"","placementRemark":"","created":now()})
        self.s.execute("DELETE FROM qualifications WHERE student_id=%s",(who,));self.s.execute("DELETE FROM semester_records WHERE student_id=%s",(who,))
        for q in qual:self.s.insert("qualifications",{"student_id":who,**q})
        for q in sem:self.s.insert("semester_records",{"student_id":who,**q})
        changed=[k for k,v in p.items() if not old or k=="resume_id" and file or k!="resume_id" and old.get(k)!=v]
        if old and old["email"]!=mail:changed.append("email")
        if old and old["qualifications"]!=qual:changed.append("qualifications")
        if old and old["semesters"]!=sem:changed.append("semesters")
        self.s.insert("profile_history",{"student_id":who,"date":now(),"action":"Profile updated" if old else "Profile created","fields":", ".join(changed) if old else "Initial registration"})
        student=self.student(who)
        if not old:self.admins("New student registration: "+student["firstName"]+" "+student["lastName"]);self.note(who,"Registration submitted. Awaiting approval.")
        if student["profileCompletion"]<100:self.note(who,f"Your profile is incomplete ({student['profileCompletion']}%). Update missing details.")
        return who
    def placement(self,who):
        self.role(who,"student");p=self.student(who,True)
        require(p["approval"]=="Approved" and p["placement"] in ["Not Registered","Rejected"],"Placement registration is unavailable.")
        require(p["resume"],"Upload a resume before requesting placement access.")
        self.s.update("students",{"placement":"Pending","placementRemark":""},"id",who);self.note(who,"Placement registration pending approval.");self.admins("Placement request from "+p["firstName"]+" "+p["lastName"])
    def decision(self,who,key,b):
        actor=self.role(who,"admin");p=self.student(key,True);require(p,"Student not found.",404)
        typ=enum(b.get("type"),["registration","placement"],"decision type");st=enum(b.get("status"),["Approved","Rejected"],"decision status");remarks=clean(b.get("remarks"))
        require(st!="Rejected" or remarks,"Rejection remarks are required.")
        if typ=="placement":
            require(p["approval"]=="Approved" and p["placement"]!="Not Registered","Approve the student registration first and wait for a placement request.")
            self.s.update("students",{"placement":st,"placementRemark":remarks},"id",key)
        else:
            self.s.update("students",{"approval":st,"approvalRemark":remarks},"id",key)
            if st=="Rejected" and p["placement"] in ["Approved","Pending"]:
                self.s.update("students",{"placement":"Rejected","placementRemark":"Registration approval revoked."},"id",key)
                self.s.insert("approval_history",{"student_id":key,"type":"placement","status":"Rejected","reviewer_id":who,"reviewer_name":actor["name"],"date":now(),"remarks":"Registration approval revoked."})
        self.s.insert("approval_history",{"student_id":key,"type":typ,"status":st,"reviewer_id":who,"reviewer_name":actor["name"],"date":now(),"remarks":remarks})
        self.note(key,"You are now registered for the placement process." if typ=="placement" and st=="Approved" else f"{typ.capitalize()} registration {st.lower()}"+(f". {remarks}" if remarks else ""))
    def save_company(self,who,key,b,upload=None):
        actor=self.role(who,"admin","company");old=self.company(key) if key else None
        if key:require(old,"Company not found.",404);self.company_access(who,key)
        else:require(actor["role"]=="admin","Admin access required.",403)
        p=text_fields(b,["name","contact","phone","industry","location"],["website"])
        for k in ["name","contact","industry","location"]:p[k]=clean(p[k],200 if k=="name" else 160)
        p["phone"]=phone(p["phone"]);p["website"]=clean(p["website"],500)
        require(not p["website"] or re.fullmatch(r"https?://[^\s]+",p["website"]),"Website must be an http or https URL.")
        mail=email(b.get("email"));self.use_email(mail,key);logo=file_data(upload,"logo")
        p["status"]=enum(b.get("status","Active"),["Active","Inactive"],"company status") if actor["role"]=="admin" else old["status"]
        password=b.get("password","")
        if not old:
            key=uid("CO");self.s.insert("accounts",{"id":key,"role":"company","email":mail,"password_hash":password_hash(password),"created":now()})
        else:
            changes={"email":mail}
            if password:changes["password_hash"]=password_hash(password)
            self.s.update("accounts",changes,"id",key)
        p["logo_id"]=self.store_file(key,logo,"logo") if logo else (old.get("logo") or {}).get("id") if old else None
        if old:self.s.update("companies",p,"id",key)
        else:self.s.insert("companies",{"id":key,**p,"created":now()})
        return key
    def company_status(self,who,key,status):
        self.role(who,"admin");require(self.company(key),"Company not found.",404)
        self.s.update("companies",{"status":enum(status,["Active","Inactive"],"company status")},"id",key)
    def save_job(self,who,key,b):
        actor=self.role(who,"admin","company");old=self.job(key,True) if key else None
        if key:require(old,"Job not found.",404);self.company_access(who,old["companyId"])
        p=text_fields(b,["code","location","salary","industry","department","role","description"],["required","must","good","responsibilities","eligibility","degree"])
        p["code"]=clean(p["code"],60)
        for k in ["location","salary","industry","department","role"]:p[k]=clean(p[k],160)
        p["degree"]=clean(p["degree"],200)
        p["companyId"]=who if actor["role"]=="company" else clean(b.get("companyId"),40)
        c=self.company(p["companyId"]);require(c,"Select a company.")
        if old and old["companyId"]!=p["companyId"]:require(not self.s.one("SELECT id FROM applications WHERE jobId=%s",(key,)),"Cannot move a job with applications to another company.")
        dup=self.s.one("SELECT id FROM jobs WHERE code=%s",(p["code"],));require(not dup or dup["id"]==key,"Job code already exists.",409)
        p["vacancies"]=number(b.get("vacancies"),1,100000,"vacancies",True)
        if old:
            count=self.s.one("SELECT COUNT(*) AS n FROM applications WHERE jobId=%s AND status='Selected'",(key,))["n"];require(p["vacancies"]>=count,"Vacancies cannot be below the number selected.")
        p["employment"]=enum(b.get("employment"),["Full-time","Part-time","Internship","Contract"],"employment type")
        p["academicLevel"]=enum(b.get("academicLevel"),["Any"]+LEVELS,"academic level")
        p["score"]=number(b.get("score",0) or 0,0,100,"minimum percentage");p["experience"]=number(b.get("experience",0) or 0,0,60,"experience years")
        p["relocation"]=enum(b.get("relocation"),["Yes","No"],"relocation")
        p["deadline"]=date_value(b.get("deadline"),"deadline",True)
        p["status"]=enum(b.get("status"),["Active","Closed","Pending"],"job status")
        if actor["role"]=="company" and p["status"]!="Closed":p["status"]="Pending"
        if p["status"]=="Active":require(c["status"]=="Active","Activate company before publishing.")
        if old:self.s.update("jobs",p,"id",key)
        else:key=uid("JOB");self.s.insert("jobs",{"id":key,**p,"created":now()})
        if actor["role"]=="company" and p["status"]=="Pending":self.admins("Company submitted job "+p["code"]+" for review.")
        return key
    def job_status(self,who,key,status):
        j=self.job(key,True);require(j,"Job not found.",404);actor=self.company_access(who,j["companyId"])
        status=enum(status,["Active","Pending","Closed"],"job status")
        if actor["role"]=="company" and status!="Closed":status="Pending"
        if status=="Active":require(self.company(j["companyId"])["status"]=="Active","Activate company first.")
        self.s.update("jobs",{"status":status},"id",key)
        if status=="Pending":self.admins("Company requested publication of "+j["code"])
        elif status=="Active":self.note(j["companyId"],"Job "+j["code"]+" has been published.")
    def check_eligibility(self,who,key):
        self.role(who,"student");p=self.student(who);j=self.job(key)
        require(j,"Job not found.",404)
        require(p["approval"]=="Approved" and p["placement"]=="Approved","Placement approval required.",403)
        why=eligibility(p,j,self.company(j["companyId"]))
        if self.s.one("SELECT id FROM applications WHERE studentId=%s AND jobId=%s",(who,key)):why.append("You have already applied for this job.")
        return {"eligible":not why,"reasons":why}
    def apply(self,who,key,b,upload=None):
        self.role(who,"student");p=self.student(who,True);j=self.job(key,True);require(j,"Job not found.",404)
        require(not self.s.one("SELECT id FROM applications WHERE studentId=%s AND jobId=%s",(who,key)),"You have already applied for this job.",409)
        why=eligibility(p,j,self.company(j["companyId"]));require(not why," ".join(why),403)
        a=text_fields(b,["worked","project"]);require(b.get("confirm") in [True,"on","true"],"Confirm the application before submission.")
        a["experienced"]=enum(b.get("experienced"),["Fresher","Experienced"],"experience status");a["experience"]=number(b.get("experience"),0,60,"experience years");a["relocate"]=enum(b.get("relocate"),["Yes","No"],"relocation")
        require(a["experience"]>=float(j["experience"]) and ((a["experienced"]=="Fresher" and a["experience"]==0) or (a["experienced"]=="Experienced" and a["experience"]>0)) and (j["relocation"]!="Yes" or a["relocate"]=="Yes"),"Application answers do not meet eligibility.")
        f=file_data(upload,"resume");resume=self.store_file(who,f,"resume") if f else p["resume"]["id"]
        aid=uid("APP");self.s.insert("applications",{"id":aid,"studentId":who,"jobId":key,"date":now(),"status":"Applied",**a,"resume_id":resume,"eligibility":"Eligible under automatic checks; student confirmed written criteria.","remarks":""})
        self.s.insert("application_history",{"application_id":aid,"status":"Applied","date":now(),"reviewer_id":who,"reviewer_name":p["firstName"]+" "+p["lastName"],"remarks":""})
        self.note(who,"Application submitted: "+aid);self.admins("New application "+aid+" for "+j["role"]);self.note(j["companyId"],"New candidate application "+aid+" for "+j["role"])
        return aid
    def application_status(self,who,key,b):
        actor,a,j=self.app_access(who,key,True)
        # Serialize vacancy checks by locking the job row before changing applications.
        j=self.job(j["id"],True);a=self.application(key,True)
        status=enum(b.get("status"),STATUSES,"application status");remarks=clean(b.get("remarks"))
        require(status!="Rejected" or remarks,"Enter rejection remarks.")
        if status=="Selected":
            count=self.s.one("SELECT COUNT(*) AS n FROM applications WHERE jobId=%s AND status='Selected' AND id<>%s",(j["id"],key))["n"]
            require(count<j["vacancies"],"All vacancies have been filled.")
        self.s.update("applications",{"status":status,"remarks":remarks},"id",key)
        self.s.insert("application_history",{"application_id":key,"status":status,"date":now(),"reviewer_id":who,"reviewer_name":actor["name"],"remarks":remarks})
        self.note(a["studentId"],f"Application {key} is now {status}"+(f". Remarks: {remarks}" if remarks else ""))
        if actor["role"]=="company":self.admins(f"Company updated {key} to {status}.")
    def interview(self,who,key,b):
        actor,a,j=self.app_access(who,clean(b.get("applicationId"),40),True)
        old=self.s.one("SELECT * FROM interviews WHERE id=%s FOR UPDATE",(key,)) if key else None
        if key:require(old,"Interview not found.",404);self.app_access(who,old["applicationId"],True);require(old["applicationId"]==a["id"],"Cannot move an interview to another application.")
        p={"applicationId":a["id"],"round":enum(b.get("round"),ROUNDS,"interview round"),"when":clean(b.get("when"),25),
             "location":clean(b.get("location"),500),"attendance":enum(b.get("attendance"),ATTENDANCE,"attendance"),"feedback":clean(b.get("feedback"))}
        require(p["location"],"Enter a venue or meeting link.")
        try: d=datetime.fromisoformat(p["when"])
        except ValueError:raise PortalError("Enter a valid interview date and time.")
        # The displayed time is the local wall time selected by the administrator/recruiter.
        require(d.tzinfo is None and "T" in p["when"],"Use local date and time.")
        if not old:require(d>datetime.now(),"Choose a future interview date and time.")
        p["updated"]=now()
        if old:self.s.update("interviews",p,"id",key)
        else:key=uid("INT");self.s.insert("interviews",{"id":key,**p,"created":now()})
        self.note(a["studentId"],("Interview updated: " if old else "Interview scheduled: ")+p["round"]+" on "+p["when"].replace("T"," ")+" at "+p["location"]+". Attendance: "+p["attendance"]+(". Feedback: "+p["feedback"] if p["feedback"] else ""))
        if actor["role"]=="company":self.admins("Company updated interview for "+a["id"])
        return key
    def state(self,who):
        actor=self.account(who);role=actor["role"]
        if role=="admin":
            students=[r["id"] for r in self.s.all("SELECT id FROM students ORDER BY created")]
            companies=[r["id"] for r in self.s.all("SELECT id FROM companies ORDER BY created")]
            jobs=self.s.all("SELECT * FROM jobs ORDER BY created")
            apps=self.s.all("SELECT id FROM applications ORDER BY date")
        elif role=="company":
            jobs=self.s.all("SELECT * FROM jobs WHERE companyId=%s ORDER BY created",(who,))
            apps=self.s.all("SELECT a.id FROM applications a JOIN jobs j ON j.id=a.jobId WHERE j.companyId=%s ORDER BY a.date",(who,))
            students=[r["studentId"] for r in self.s.all("SELECT DISTINCT a.studentId FROM applications a JOIN jobs j ON j.id=a.jobId WHERE j.companyId=%s",(who,))]
            companies=[who]
        else:
            students=[who];p=self.student(who);apps=self.s.all("SELECT id FROM applications WHERE studentId=%s ORDER BY date",(who,))
            jobs=self.s.all("SELECT j.* FROM jobs j JOIN companies c ON c.id=j.companyId WHERE (j.status='Active' AND c.status='Active' AND (j.deadline='' OR j.deadline>=%s) AND %s=1) OR EXISTS (SELECT 1 FROM applications a WHERE a.studentId=%s AND a.jobId=j.id) ORDER BY j.created",(date.today().isoformat(),int(p["approval"]=="Approved" and p["placement"]=="Approved"),who))
            companies=list(dict.fromkeys(j["companyId"] for j in jobs))
        app_rows=[self.application(a["id"]) for a in apps]
        # Only associated interviews and notifications are returned, never other users' records.
        interviews=[]
        for a in app_rows:interviews.extend(self.s.all("SELECT * FROM interviews WHERE applicationId=%s ORDER BY `when`",(a["id"],)))
        return {"user":actor,"state":{"students":[self.student(x) for x in students],"companies":[self.company(x) for x in companies],"jobs":jobs,
                    "applications":app_rows,"interviews":interviews,"notifications":self.s.all("SELECT * FROM notifications WHERE target=%s ORDER BY date",(who,))}}
    def read_notifications(self,who):
        self.account(who);self.s.execute("UPDATE notifications SET `read`=1 WHERE target=%s",(who,))
    def file_access(self,who,key):
        actor=self.account(who);f=self.s.one("SELECT * FROM files WHERE id=%s",(key,));require(f,"File not found.",404)
        allowed=actor["role"]=="admin" or f["owner_id"]==who
        if not allowed and f["kind"]=="logo":
            c=self.s.one("SELECT id FROM companies WHERE logo_id=%s",(key,));require(c,"File not found.",404)
            if actor["role"]=="student":
                p=self.student(who)
                allowed=(p["approval"]=="Approved" and p["placement"]=="Approved" and any(active(j,self.company(c["id"])) for j in self.s.all("SELECT * FROM jobs WHERE companyId=%s",(c["id"],)))) or bool(self.s.one("SELECT a.id FROM applications a JOIN jobs j ON j.id=a.jobId WHERE a.studentId=%s AND j.companyId=%s",(who,c["id"])))
        if not allowed and actor["role"]=="company" and f["kind"]=="resume":
            allowed=bool(self.s.one("SELECT a.id FROM applications a JOIN jobs j ON j.id=a.jobId JOIN students s ON s.id=a.studentId WHERE j.companyId=%s AND (a.resume_id=%s OR s.resume_id=%s)",(who,key,key)))
        require(allowed,"Access denied to this file.",403);return f
    def seed(self,admin_password,company_password):
        require(admin_password!="", "Admin password required.")
        if not self.s.one("SELECT id FROM accounts WHERE role='admin'"):
            self.s.insert("accounts",{"id":"admin","role":"admin","email":"admin@jobportal.local","password_hash":password_hash(admin_password),"created":now()})
        if not self.s.one("SELECT id FROM accounts WHERE email=%s",("hr@abc.example",)):
            self.s.insert("accounts",{"id":"CO-001","role":"company","email":"hr@abc.example","password_hash":password_hash(company_password),"created":now()})
            self.s.insert("companies",{"id":"CO-001","name":"ABC Ltd","contact":"Priya Sharma","phone":"9876543210","website":"https://example.com","industry":"Technology","location":"Pune","status":"Active","logo_id":None,"created":now()})
        if not self.s.one("SELECT id FROM jobs WHERE code=%s",("JOB001",)):
            company=self.s.one("SELECT id FROM accounts WHERE email=%s",("hr@abc.example",))
            self.s.insert("jobs",{"id":"JOB-001","code":"JOB001","companyId":company["id"],"role":"Frontend Developer","vacancies":3,"location":"Pune","salary":"₹5–8 LPA","industry":"Technology","department":"Engineering","employment":"Full-time","description":"Build accessible web interfaces and collaborate with product teams.","required":"HTML, CSS, JavaScript","must":"HTML, CSS, JavaScript","good":"Git, React","responsibilities":"Build, test and maintain user interfaces.","eligibility":"Graduation with at least 60% and required technical skills.","degree":"","academicLevel":"Graduation","score":60,"experience":0,"relocation":"No","deadline":"","status":"Active","created":now()})
