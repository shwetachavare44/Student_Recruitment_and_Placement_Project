"""Flask HTTP API and vanilla HTML/CSS/JS frontend. Run from the project directory."""
from pathlib import Path
from functools import wraps
from datetime import timedelta
from io import BytesIO
import json, os, secrets, sys
from dotenv import load_dotenv
from flask import Flask, jsonify, request, session, send_file, render_template
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge
from db import Store, connect
from services import Portal, PortalError, require

ROOT=Path(__file__).resolve().parent
load_dotenv(ROOT/".env",interpolate=False)

def create_app():
    app=Flask(__name__,template_folder=str(ROOT/"templates"),static_folder=str(ROOT/"static"))
    secret=os.getenv("FLASK_SECRET_KEY","")
    if len(secret)<32 or secret.startswith("REPLACE"):raise RuntimeError("Run python configure.py first (FLASK_SECRET_KEY must be a random secret).")
    app.config.update(SECRET_KEY=secret,MAX_CONTENT_LENGTH=7*1024*1024,SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE="Lax",SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE","0")=="1",
                      PERMANENT_SESSION_LIFETIME=timedelta(hours=8))

    def db_route(fn):
        @wraps(fn)
        def wrapped(*args,**kwargs):
            conn=connect()
            try:
                conn.start_transaction(isolation_level="READ COMMITTED")
                result=fn(Portal(Store(conn)),*args,**kwargs)
                conn.commit()
                return result
            except Exception:
                conn.rollback();raise
            finally:conn.close()
        return wrapped
    def who(): 
        user=session.get("user_id")
        require(user,"Please sign in.",401)
        return user
    def payload():
        if request.mimetype=="multipart/form-data":
            try:data=json.loads(request.form.get("payload","{}"))
            except (TypeError,ValueError):raise PortalError("Invalid form data.")
        else:data=request.get_json(silent=True)
        require(isinstance(data,dict),"Expected a JSON object.")
        return data
    def upload(name):
        f=request.files.get(name)
        return (f.filename,f.read()) if f and f.filename else None
    def csrf():
        if "csrf" not in session:session["csrf"]=secrets.token_urlsafe(32)
        return session["csrf"]
    def ok(**values):return jsonify({"ok":True,**values})

    @app.before_request
    def csrf_guard():
        if request.path.startswith("/api/") and request.method not in ("GET","HEAD","OPTIONS"):
            expected=session.get("csrf","")
            supplied=request.headers.get("X-CSRF-Token","")
            require(expected and secrets.compare_digest(expected,supplied),"Session token expired. Refresh the page.",403)

    @app.after_request
    def headers(response):
        response.headers["X-Content-Type-Options"]="nosniff"
        response.headers["Referrer-Policy"]="same-origin"
        response.headers["X-Frame-Options"]="SAMEORIGIN"
        response.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; frame-src 'self' blob:; object-src 'none'; connect-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'"
        if request.path.startswith("/api/"):response.headers["Cache-Control"]="no-store"
        return response

    @app.errorhandler(PortalError)
    def portal_error(err):return jsonify(message=str(err)),err.code
    @app.errorhandler(RequestEntityTooLarge)
    def big_file(err):return jsonify(message="Upload too large. Resume maximum 5 MB; logo maximum 2 MB."),413
    @app.errorhandler(Exception)
    def errors(err):
        if isinstance(err,HTTPException):return jsonify(message=err.description),err.code
        # MySQL unique-index collision is a final line of protection against concurrent requests.
        if getattr(err,"errno",None)==1062:return jsonify(message="Duplicate record: this email, registration, job code or application already exists."),409
        if getattr(err,"errno",None) in {1044,1045,1049,1146,2002,2003,2005,2013}:
            app.logger.exception("Database connection/schema error")
            return jsonify(message="MySQL connection or schema unavailable. Check MySQL service, .env credentials and database/schema.sql."),503
        app.logger.exception("Unhandled API error")
        return jsonify(message="Server error. Check the Flask terminal."),500

    @app.get("/")
    def home():return render_template("index.html")

    @app.get("/api/session")
    def session_info():
        # Establish the CSRF token even for anonymous registration/login.
        token=csrf()
        if not session.get("user_id"):return ok(user=None,csrf=token)
        conn=connect()
        try:
            conn.start_transaction(isolation_level="READ COMMITTED")
            data=Portal(Store(conn)).state(session["user_id"]);conn.commit()
            return ok(csrf=token,**data)
        except PortalError as err:
            conn.rollback()
            if err.code in (401,403):
                session.clear();return ok(user=None,csrf=csrf())
            raise
        finally:conn.close()

    @app.post("/api/login")
    @db_route
    def login(portal):
        b=payload();a=portal.login(b.get("role"),b.get("email"),b.get("password"))
        session.clear();session["user_id"]=a["id"];session.permanent=True
        return ok(csrf=csrf(),**portal.state(a["id"]))

    @app.post("/api/logout")
    def logout():
        session.clear();return ok(csrf=csrf())

    @app.get("/api/state")
    @db_route
    def state(portal):return ok(**portal.state(who()))

    @app.post("/api/register")
    @db_route
    def register(portal):
        require(not session.get("user_id"),"Sign out before registering.",403)
        key=portal.save_profile(payload(),upload("resume"))
        return ok(id=key,message="Student registration submitted. Await admin approval."),201

    @app.put("/api/profile")
    @db_route
    def profile(portal):
        portal.save_profile(payload(),upload("resume"),who())
        return ok(message="Profile updated.")

    @app.post("/api/placement")
    @db_route
    def placement(portal):
        portal.placement(who());return ok(message="Placement request submitted.")

    @app.post("/api/admin/students/<key>/decision")
    @db_route
    def decision(portal,key):
        portal.decision(who(),key,payload());return ok(message="Decision recorded and student notified.")

    @app.post("/api/companies")
    @db_route
    def create_company(portal):return ok(id=portal.save_company(who(),None,payload(),upload("logo"))),201

    @app.put("/api/companies/<key>")
    @db_route
    def edit_company(portal,key):return ok(id=portal.save_company(who(),key,payload(),upload("logo")))

    @app.patch("/api/companies/<key>/status")
    @db_route
    def company_status(portal,key):
        portal.company_status(who(),key,payload().get("status"));return ok()

    @app.post("/api/jobs")
    @db_route
    def create_job(portal):return ok(id=portal.save_job(who(),None,payload())),201

    @app.put("/api/jobs/<key>")
    @db_route
    def edit_job(portal,key):return ok(id=portal.save_job(who(),key,payload()))

    @app.patch("/api/jobs/<key>/status")
    @db_route
    def job_status(portal,key):
        portal.job_status(who(),key,payload().get("status"));return ok()

    @app.delete("/api/jobs/<key>")
    @db_route
    def deactivate_job(portal,key):
        portal.role(who(),"admin");portal.job_status(who(),key,"Closed");return ok(message="Job deactivated; applications retained.")

    @app.get("/api/jobs/<key>/eligibility")
    @db_route
    def eligibility(portal,key):return ok(**portal.check_eligibility(who(),key))

    @app.post("/api/jobs/<key>/apply")
    @db_route
    def apply(portal,key):
        aid=portal.apply(who(),key,payload(),upload("resume"));return ok(applicationId=aid),201

    @app.patch("/api/applications/<key>/status")
    @db_route
    def app_status(portal,key):
        portal.application_status(who(),key,payload());return ok(message="Application status updated.")

    @app.post("/api/interviews")
    @db_route
    def schedule(portal):return ok(id=portal.interview(who(),None,payload())),201

    @app.put("/api/interviews/<key>")
    @db_route
    def update_interview(portal,key):return ok(id=portal.interview(who(),key,payload()))

    @app.post("/api/notifications/read")
    @db_route
    def notifications(portal):
        portal.read_notifications(who());return ok()

    @app.get("/api/files/<key>")
    @db_route
    def files(portal,key):
        f=portal.file_access(who(),key)
        download=request.args.get("download")=="1" or f["mime"] in {"application/msword","application/vnd.openxmlformats-officedocument.wordprocessingml.document"}
        return send_file(BytesIO(f["content"]),mimetype=f["mime"],as_attachment=download,download_name=f["name"],max_age=0)

    @app.get("/api/applications/export")
    @db_route
    def export(portal):
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill
        portal.role(who(),"admin","company")
        data=portal.state(who())["state"]
        students={x["id"]:x for x in data["students"]};jobs={x["id"]:x for x in data["jobs"]};companies={x["id"]:x for x in data["companies"]}
        wb=Workbook();ws=wb.active;ws.title="Applications"
        ws.append(["Application ID","Student","Registration","Email","Job Code","Company","Position","Applied Date","Status","Eligibility","Experience (years)","Relocation","Interview remarks"])
        query=request.args.get("query","").casefold()
        for a in data["applications"]:
            j=jobs[a["jobId"]];s=students[a["studentId"]];c=companies[j["companyId"]]
            if request.args.get("job") and request.args["job"]!=j["id"]:continue
            if request.args.get("company") and request.args["company"]!=c["id"]:continue
            if request.args.get("status") and request.args["status"]!=a["status"]:continue
            if query and query not in " ".join([a["id"],s["firstName"],s["lastName"],j["code"],j["role"],c["name"]]).casefold():continue
            row=[a["id"],s["firstName"]+" "+s["lastName"],s["registration"],s["email"],j["code"],c["name"],j["role"],a["date"],a["status"],a["eligibility"],a["experience"],a["relocate"],a["remarks"]]
            ws.append(row)
            # Prevent spreadsheet formula injection from user-supplied strings.
            for cell in ws[ws.max_row]:
                if isinstance(cell.value,str):cell.data_type="s"
        for cell in ws[1]:cell.font=Font(bold=True,color="FFFFFF");cell.fill=PatternFill("solid",fgColor="7945D0")
        ws.freeze_panes="A2";ws.auto_filter.ref=ws.dimensions
        for col,width in zip("ABCDEFGHIJKLM",[26,23,20,30,15,24,26,25,18,45,20,14,40]):ws.column_dimensions[col].width=width
        out=BytesIO();wb.save(out);out.seek(0)
        return send_file(out,mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",as_attachment=True,download_name="placement-applications.xlsx")
    return app

def init_demo():
    conn=connect()
    try:
        conn.start_transaction(isolation_level="READ COMMITTED")
        Portal(Store(conn)).seed(os.getenv("DEMO_ADMIN_PASSWORD","Admin123!"),os.getenv("DEMO_COMPANY_PASSWORD","Company123!"))
        conn.commit();print("Demo seed complete. Existing accounts were not overwritten.")
        print("Admin: admin@jobportal.local | Company: hr@abc.example")
    except Exception:conn.rollback();raise
    finally:conn.close()

if __name__=="__main__":
    if len(sys.argv)>1 and sys.argv[1]=="init-demo":
        init_demo()
    else:
        app=create_app()
        conn=connect()
        try: Store(conn).one("SELECT COUNT(*) AS n FROM accounts")
        finally:conn.close()
        print("MySQL connection successful. Database: "+os.getenv("DB_NAME","placement_crm"))
        print("Job Portal: open http://127.0.0.1:"+os.getenv("PORT","5000"))
        app.run(host="127.0.0.1",port=int(os.getenv("PORT","5000")),debug=False)
