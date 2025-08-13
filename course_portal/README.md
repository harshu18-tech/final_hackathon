# Course Registration Portal (Flask + MongoDB)

A minimal course registration portal that enforces **prerequisites**, **capacity checks**, and **instructor approval**.

## Features
- Students request/enroll into courses
- Prerequisite validation before allowing a request
- Capacity checks on request (for auto-approve courses) and again on instructor approval
- Instructor queue to approve/reject requests
- Simple seeded data for quick demo

## Quickstart

1. **Install dependencies**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

2. **Run MongoDB**
   - Use a local instance (default `mongodb://localhost:27017`) or set `MONGO_URI` to your cluster.
   - Example for Atlas:
     ```bash
     export MONGO_URI="mongodb+srv://<user>:<pass>@<cluster>/"
     ```

3. **Launch the app**
   ```bash
   export FLASK_SECRET_KEY="dev-secret"
   export MONGO_URI="mongodb://localhost:27017"
   python app.py
   ```
   Visit http://localhost:5000

4. **Try it**
   - Student dashboard: open `/student/S1001` or `/student/S1002`
   - Instructor portal: `/instructor?name=Dr.%20Turing` (or Dr. Ada / Dr. Hopper)

## Notes
- Data is seeded on first request if collections are empty.
- Collections:
  - `courses(code, name, prerequisites[], capacity, enrolled, instructor, requires_approval)`
  - `students(student_id, name, completed[], enrollments[])`
  - `registrations(student_id, course_code, status[pending|approved|rejected], instructor)`
- This is a demo; no authentication is implemented. Add proper auth before production use.
