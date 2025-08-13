from flask import Flask, render_template, request, redirect, url_for, flash
from pymongo import MongoClient, ASCENDING
from bson.objectid import ObjectId
import os

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-secret")

# ---- MongoDB connection ----
MONGO_URI = os.environ.get("MONGO_URI", "mongodb+srv://harshu:nagharshu18@database.6uwjspe.mongodb.net/")
client = MongoClient(MONGO_URI)
db = client["course_registration"]

courses = db.courses
students = db.students
registrations = db.registrations

def seed_data():
    """Seed sample data if collections are empty."""
    if courses.count_documents({}) == 0:
        courses.insert_many([
            {
                "code": "CS101",
                "name": "Intro to Computer Science",
                "prerequisites": [],
                "capacity": 3,
                "enrolled": 0,
                "instructor": "Dr. Ada",
                "requires_approval": False,
                "description": "Foundations of programming and problem solving."
            },
            {
                "code": "CS102",
                "name": "Data Structures",
                "prerequisites": ["CS101"],
                "capacity": 2,
                "enrolled": 0,
                "instructor": "Dr. Turing",
                "requires_approval": True,
                "description": "Arrays, lists, trees, graphs; complexity and implementation."
            },
            {
                "code": "CS201",
                "name": "Algorithms",
                "prerequisites": ["CS102"],
                "capacity": 2,
                "enrolled": 0,
                "instructor": "Dr. Hopper",
                "requires_approval": True,
                "description": "Algorithm design techniques and analysis."
            }
        ])
    if students.count_documents({}) == 0:
        students.insert_many([
            {
                "student_id": "S1001",
                "name": "Riya",
                "completed": ["CS101"],
                "enrollments": [],
                "requests": []
            },
            {
                "student_id": "S1002",
                "name": "Arjun",
                "completed": [],
                "enrollments": [],
                "requests": []
            }
        ])
    # Indexes for fast lookups
    courses.create_index([("code", ASCENDING)], unique=True)
    students.create_index([("student_id", ASCENDING)], unique=True)
    registrations.create_index([("student_id", ASCENDING), ("course_code", ASCENDING)], unique=True)

# Initialize seed data right when the app starts
seed_data()


# ---- Helper checks ----
def has_prereqs(student, course):
    needed = set(course.get("prerequisites", []))
    done = set(student.get("completed", [])) | set(student.get("enrollments", []))
    missing = list(needed - done)
    return missing

def at_capacity(course):
    return int(course.get("enrolled", 0)) >= int(course.get("capacity", 0))

def already_enrolled_or_pending(student_id, course_code):
    st = students.find_one({"student_id": student_id})
    if not st:
        return False
    if course_code in st.get("enrollments", []):
        return True
    # check pending/approved registrations
    reg = registrations.find_one({"student_id": student_id, "course_code": course_code})
    return reg is not None

# ---- Routes ----
@app.route("/")
def home():
    all_courses = list(courses.find({}).sort("code", ASCENDING))
    return render_template("index.html", courses=all_courses)

@app.route("/student/<student_id>")
def student_dashboard(student_id):
    st = students.find_one({"student_id": student_id})
    if not st:
        flash("Student not found.", "error")
        return redirect(url_for("home"))
    all_courses = list(courses.find({}).sort("code", ASCENDING))
    regs = list(registrations.find({"student_id": student_id}).sort([("status", ASCENDING)]))
    return render_template("student.html", student=st, courses=all_courses, registrations=regs)

@app.route("/courses/<code>")
def course_detail(code):
    course = courses.find_one({"code": code})
    if not course:
        flash("Course not found.", "error")
        return redirect(url_for("home"))
    return render_template("course.html", course=course)

@app.route("/register", methods=["POST"])
def register():
    student_id = request.form.get("student_id", "").strip()
    course_code = request.form.get("course_code", "").strip()

    st = students.find_one({"student_id": student_id})
    course = courses.find_one({"code": course_code})
    if not st or not course:
        flash("Invalid student or course.", "error")
        return redirect(url_for("home"))

    if already_enrolled_or_pending(student_id, course_code):
        flash("You are already enrolled or have a pending/approved request for this course.", "warning")
        return redirect(url_for("student_dashboard", student_id=student_id))

    missing = has_prereqs(st, course)
    if missing:
        flash(f"Missing prerequisites: {', '.join(missing)}", "error")
        return redirect(url_for("student_dashboard", student_id=student_id))

    if (not course.get("requires_approval")) and at_capacity(course):
        flash("Course is full.", "error")
        return redirect(url_for("student_dashboard", student_id=student_id))

    status = "pending" if course.get("requires_approval") else "approved"

    reg_id = registrations.insert_one({
        "student_id": student_id,
        "course_code": course_code,
        "status": status,
        "instructor": course.get("instructor"),
        "messages": []
    }).inserted_id

    # Immediate enrollment if no approval required
    if status == "approved":
        # Double-check capacity at enrollment
        if at_capacity(course):
            registrations.update_one({"_id": reg_id}, {"$set": {"status": "rejected"}})
            flash("Course became full. Registration rejected.", "error")
        else:
            students.update_one({"student_id": student_id}, {"$addToSet": {"enrollments": course_code}})
            courses.update_one({"code": course_code}, {"$inc": {"enrolled": 1}})
            flash("Enrolled successfully!", "success")
    else:
        flash("Request submitted for instructor approval.", "info")

    return redirect(url_for("student_dashboard", student_id=student_id))

# ---- Instructor review ----
@app.route("/instructor")
def instructor_landing():
    name = request.args.get("name", "").strip()
    if not name:
        return render_template("instructor_login.html")
    pending = list(registrations.find({"instructor": name, "status": "pending"}))
    approved = list(registrations.find({"instructor": name, "status": "approved"}))
    rejected = list(registrations.find({"instructor": name, "status": "rejected"}))
    return render_template("instructor.html", name=name, pending=pending, approved=approved, rejected=rejected)

@app.route("/instructor/decision", methods=["POST"])
def instructor_decision():
    name = request.form.get("name", "").strip()
    reg_id = request.form.get("reg_id", "").strip()
    action = request.form.get("action", "").strip()

    reg = registrations.find_one({"_id": ObjectId(reg_id), "instructor": name})
    if not reg:
        flash("Registration not found.", "error")
        return redirect(url_for("instructor_landing", name=name))

    course = courses.find_one({"code": reg["course_code"]})
    student = students.find_one({"student_id": reg["student_id"]})

    if action == "approve":
        # capacity re-check at approval time
        if at_capacity(course):
            registrations.update_one({"_id": reg["_id"]}, {"$set": {"status": "rejected"}})
            flash("Course is full. Cannot approve.", "error")
        else:
            registrations.update_one({"_id": reg["_id"]}, {"$set": {"status": "approved"}})
            students.update_one({"student_id": reg["student_id"]}, {"$addToSet": {"enrollments": reg["course_code"]}})
            courses.update_one({"code": reg["course_code"]}, {"$inc": {"enrolled": 1}})
            flash("Approved and enrolled student.", "success")
    elif action == "reject":
        registrations.update_one({"_id": reg["_id"]}, {"$set": {"status": "rejected"}})
        flash("Request rejected.", "warning")
    else:
        flash("Unknown action.", "error")

    return redirect(url_for("instructor_landing", name=name))

# ---- Utilities ----
@app.template_filter("csv")
def csv(items):
    return ", ".join(items or [])

@app.context_processor
def inject_counts():
    return {
        "total_courses": courses.count_documents({}),
        "total_students": students.count_documents({}),
        "pending_count": registrations.count_documents({"status": "pending"})
    }

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
