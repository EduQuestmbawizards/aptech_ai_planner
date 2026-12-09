import logging
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect, text
from app.core.config import settings
from app.core.database import engine, Base, ensure_db_schema
import app.models # registers models
from app.api.v1 import (
    auth,
    admin,
    courses,
    enrollments,
    planner,
    tasks,
    progress,
    ai,
    integrations,
    attendance,
    profile_roadmap,
    chat
)

# Path to frontend build
FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("aptech_planner")

def _ensure_all_schema_columns():
    try:
        is_pg = engine.dialect.name == "postgresql"
        target_schema = settings.DB_SCHEMA.strip() if (is_pg and settings.DB_SCHEMA) else None
        schema_prefix = f"{target_schema}." if target_schema else ""

        inspector = inspect(engine)
        table_names = inspector.get_table_names(schema=target_schema)
        ts_def = "TIMESTAMPTZ DEFAULT NOW()" if is_pg else "TIMESTAMP"

        schema_migrations = {
            "study_plans": [
                ("approval_status", "VARCHAR(32) NOT NULL DEFAULT 'APPROVED'"),
                ("admin_review_note", "TEXT"),
                ("reviewed_by", "VARCHAR(36)"),
                ("reviewed_at", "TIMESTAMP"),
                ("version_number", "INTEGER NOT NULL DEFAULT 1"),
                ("has_pending_edit", "BOOLEAN NOT NULL DEFAULT FALSE"),
                ("pending_edit_data", "JSON" if is_pg else "TEXT"),
                ("generation_source", "VARCHAR(32) NOT NULL DEFAULT 'HYBRID_AI'"),
                ("created_at", ts_def),
                ("updated_at", ts_def),
            ],
            "student_profiles": [
                ("track_type", "VARCHAR(32) NOT NULL DEFAULT 'COURSE'"),
                ("phone", "VARCHAR(32)"),
                ("current_level", "VARCHAR(32) DEFAULT 'BEGINNER'"),
                ("target_career", "VARCHAR(128)"),
                ("profile_timeline", "VARCHAR(128)"),
                ("profile_start_date", "VARCHAR(64)"),
                ("profile_end_date", "VARCHAR(64)"),
                ("unavailable_start_date", "DATE"),
                ("unavailable_end_date", "DATE"),
                ("tentative_exam_date", "DATE"),
                ("course_completion_date", "DATE"),
                ("class_timetable_note", "TEXT"),
                ("class_timetable", "JSON" if is_pg else "TEXT"),
                ("created_at", ts_def),
                ("updated_at", ts_def),
            ],
            "users": [
                ("is_suspended", "BOOLEAN NOT NULL DEFAULT FALSE"),
                ("is_active", "BOOLEAN NOT NULL DEFAULT TRUE"),
                ("assigned_student_ids", "JSON" if is_pg else "TEXT"),
                ("created_at", ts_def),
                ("updated_at", ts_def),
            ],
            "enrollments": [
                ("access_type", "VARCHAR(16) NOT NULL DEFAULT 'FULL'"),
                ("enrolled_date", "DATE DEFAULT CURRENT_DATE"),
                ("valid_until", "DATE"),
                ("payment_reference", "VARCHAR(128)"),
                ("notes", "TEXT"),
                ("status", "VARCHAR(32) NOT NULL DEFAULT 'PENDING'"),
                ("created_at", ts_def),
                ("updated_at", ts_def),
            ],
            "attendances": [
                ("study_task_id", "VARCHAR(36)"),
                ("remarks", "TEXT"),
                ("marked_by", "VARCHAR(36)"),
                ("status", "VARCHAR(16) NOT NULL DEFAULT 'PRESENT'"),
                ("created_at", ts_def),
                ("updated_at", ts_def),
            ],
            "courses": [
                ("prerequisites", "JSON" if is_pg else "TEXT"),
                ("difficulty_level", "VARCHAR(32) DEFAULT 'INTERMEDIATE'"),
                ("category", "VARCHAR(64)"),
                ("syllabus_version", "VARCHAR(32) DEFAULT 'v1.0'"),
            ],
            "profile_roadmap_items": [
                ("meeting_topic", "VARCHAR(255)"),
                ("session_date", "VARCHAR(64)"),
                ("session_duration_minutes", "INTEGER"),
                ("meeting_notes", "TEXT"),
                ("completed_at", "TIMESTAMP"),
                ("marked_by", "VARCHAR(36)"),
                ("proposal_html_url", "VARCHAR(512)"),
                ("proposal_html_name", "VARCHAR(255)"),
                ("proposal_type", "VARCHAR(64) DEFAULT 'GLOBAL_COMPETITION'"),
                ("feedback_notes", "TEXT"),
                ("ai_blueprint", "TEXT"),
                ("target_timeline", "VARCHAR(128)"),
                ("priority", "VARCHAR(32) DEFAULT 'NORMAL'"),
                ("created_at", ts_def),
                ("updated_at", ts_def),
            ],
            "profile_session_attendances": [
                ("status", "VARCHAR(16) NOT NULL DEFAULT 'PRESENT'"),
                ("duration_minutes", "INTEGER NOT NULL DEFAULT 45"),
                ("remarks", "TEXT"),
                ("marked_by", "VARCHAR(36)"),
                ("document_url", "VARCHAR(512)"),
                ("document_name", "VARCHAR(255)"),
                ("document_type", "VARCHAR(64)"),
                ("document_size_bytes", "INTEGER"),
                ("attachments", "TEXT"),
                ("created_at", ts_def),
                ("updated_at", ts_def),
            ],
        }

        for table, cols in schema_migrations.items():
            if table not in table_names:
                continue
            try:
                existing_cols = {col["name"] for col in inspector.get_columns(table, schema=target_schema)}
            except Exception as insp_err:
                logger.warning(f"Failed to inspect columns for table {table}: {insp_err}")
                continue

            for col_name, col_def in cols:
                if col_name not in existing_cols:
                    stmt = f"ALTER TABLE {schema_prefix}{table} ADD COLUMN {col_name} {col_def}"
                    try:
                        with engine.begin() as conn:
                            conn.execute(text(stmt))
                        logger.info(f"Added column '{col_name}' to {schema_prefix}{table}.")
                    except Exception as col_err:
                        logger.warning(f"Notice migrating {schema_prefix}{table}.{col_name}: {col_err}")

        # Generic pass: ensure every column defined on every SQLAlchemy model exists in DB
        inspector = inspect(engine)
        table_names = set(inspector.get_table_names(schema=target_schema))
        for table_obj in Base.metadata.tables.values():
            table_name = table_obj.name
            if table_name not in table_names:
                continue
            try:
                db_col_infos = inspector.get_columns(table_name, schema=target_schema)
                existing_cols = {col["name"] for col in db_col_infos}
            except Exception as insp_err:
                logger.warning(f"Failed to inspect columns for table {table_name}: {insp_err}")
                continue

            for col in table_obj.columns:
                if col.name not in existing_cols:
                    try:
                        col_type = col.type.compile(dialect=engine.dialect)
                        default_clause = " DEFAULT CURRENT_TIMESTAMP" if col.name in ("created_at", "updated_at") else ""
                        stmt = f"ALTER TABLE {schema_prefix}{table_name} ADD COLUMN {col.name} {col_type}{default_clause}"
                        with engine.begin() as conn:
                            conn.execute(text(stmt))
                        logger.info(f"Added missing model column '{col.name}' ({col_type}) to {schema_prefix}{table_name}.")
                    except Exception as col_err:
                        logger.warning(f"Notice migrating {schema_prefix}{table_name}.{col.name}: {col_err}")

            # On PostgreSQL, drop NOT NULL on legacy/extra DB columns not in the model
            # (or columns that are nullable=True in the model) so INSERTs never fail with NotNullViolation.
            if engine.dialect.name == "postgresql":
                model_col_map = {col.name: col for col in table_obj.columns}
                for col_info in db_col_infos:
                    col_name = col_info["name"]
                    if col_name == "id":
                        continue
                    is_not_null_in_db = not col_info.get("nullable", True)
                    if not is_not_null_in_db:
                        continue
                    model_col = model_col_map.get(col_name)
                    if model_col is None or model_col.nullable:
                        try:
                            stmt = f"ALTER TABLE {schema_prefix}{table_name} ALTER COLUMN {col_name} DROP NOT NULL"
                            with engine.begin() as conn:
                                conn.execute(text(stmt))
                            logger.info(f"Dropped NOT NULL on legacy/nullable column '{col_name}' in {schema_prefix}{table_name}.")
                        except Exception as nn_err:
                            logger.warning(f"Notice dropping NOT NULL on {schema_prefix}{table_name}.{col_name}: {nn_err}")
    except Exception as e:
        logger.warning(f"Schema column migration notice: {str(e)}")


def _migrate_public_to_planner_schema():
    """One-time non-destructive copy of existing Planner rows from public.* into isolated schema.* (never modifies public.*)."""
    import json
    try:
        if engine.dialect.name != "postgresql":
            return
        target_schema = settings.DB_SCHEMA.strip() if settings.DB_SCHEMA else None
        if not target_schema or target_schema == "public":
            return

        inspector = inspect(engine)
        public_tables = set(inspector.get_table_names(schema="public"))
        target_tables = set(inspector.get_table_names(schema=target_schema))

        valid_user_ids = set()
        super_admin_id = None
        if "users" in target_tables:
            with engine.connect() as conn:
                u_rows = conn.execute(text(f"SELECT id, email FROM {target_schema}.users")).fetchall()
                valid_user_ids = {r[0] for r in u_rows}
                for uid, uemail in u_rows:
                    if uemail == "ankitk629990@gmail.com":
                        super_admin_id = uid

        for table_obj in Base.metadata.sorted_tables:
            table_name = table_obj.name
            if table_name not in public_tables or table_name not in target_tables:
                continue
            try:
                with engine.connect() as conn:
                    existing_count = conn.execute(text(f"SELECT COUNT(*) FROM {target_schema}.{table_name}")).scalar() or 0
                if existing_count > 0:
                    continue

                pub_cols = {c["name"] for c in inspector.get_columns(table_name, schema="public")}
                common_cols = [col.name for col in table_obj.columns if col.name in pub_cols]
                if not common_cols:
                    continue

                cols_csv = ", ".join(common_cols)
                try:
                    with engine.begin() as conn:
                        conn.execute(
                            text(
                                f"INSERT INTO {target_schema}.{table_name} ({cols_csv}) "
                                f"SELECT {cols_csv} FROM public.{table_name} ON CONFLICT DO NOTHING"
                            )
                        )
                    logger.info(f"Copied existing rows from public.{table_name} to {target_schema}.{table_name}.")
                except Exception:
                    # Fallback to row-by-row copy so a single orphaned/dangling FK row never blocks valid rows
                    if "users" in target_tables and not valid_user_ids:
                        with engine.connect() as conn:
                            u_rows = conn.execute(text(f"SELECT id, email FROM {target_schema}.users")).fetchall()
                            valid_user_ids = {r[0] for r in u_rows}
                            for uid, uemail in u_rows:
                                if uemail == "ankitk629990@gmail.com":
                                    super_admin_id = uid

                    nullable_user_fks = {
                        col.name
                        for col in table_obj.columns
                        if col.nullable and col.name in ("marked_by", "reviewed_by", "approved_by", "actor_id", "user_id")
                    }
                    params_csv = ", ".join(f":{c}" for c in common_cols)
                    insert_sql = text(
                        f"INSERT INTO {target_schema}.{table_name} ({cols_csv}) "
                        f"VALUES ({params_csv}) ON CONFLICT DO NOTHING"
                    )
                    with engine.connect() as conn:
                        rows = conn.execute(text(f"SELECT {cols_csv} FROM public.{table_name}")).mappings().all()

                    copied = 0
                    for r in rows:
                        row_dict = dict(r)
                        for fk_col in nullable_user_fks:
                            val = row_dict.get(fk_col)
                            if val and valid_user_ids and val not in valid_user_ids:
                                row_dict[fk_col] = super_admin_id if val == "36fc0c03-b2cb-46d2-962a-a6fb253cd637" else None
                        for k, v in list(row_dict.items()):
                            if isinstance(v, (dict, list)):
                                row_dict[k] = json.dumps(v)
                        try:
                            with engine.begin() as conn:
                                conn.execute(insert_sql, row_dict)
                            copied += 1
                        except Exception as row_err:
                            logger.warning(f"Skipped orphaned row in {table_name}: {row_err}")
                    logger.info(f"Row-by-row copied {copied}/{len(rows)} rows from public.{table_name} to {target_schema}.{table_name}.")

                if table_name == "users" and "users" in target_tables:
                    with engine.connect() as conn:
                        u_rows = conn.execute(text(f"SELECT id, email FROM {target_schema}.users")).fetchall()
                        valid_user_ids = {r[0] for r in u_rows}
                        for uid, uemail in u_rows:
                            if uemail == "ankitk629990@gmail.com":
                                super_admin_id = uid
            except Exception as copy_err:
                logger.warning(f"Notice copying {table_name} to {target_schema}: {copy_err}")
    except Exception as e:
        logger.warning(f"Schema data copy notice: {str(e)}")


# Ensure schema and column updates are applied on import
try:
    ensure_db_schema()
    Base.metadata.create_all(bind=engine)
    _ensure_all_schema_columns()
    _migrate_public_to_planner_schema()
except Exception as e:
    logger.warning(f"Schema auto-check notice: {str(e)}")


def _ensure_initial_data():
    try:
        from datetime import date
        from app.core.database import SessionLocal
        from app.core.security import get_password_hash
        from app.models.user import User, StudentProfile, UserRole
        from app.models.course import Course
        from app.services.course_service import CourseService
        import os

        db = SessionLocal()
        try:
            # Recover Aishwarya Sharma's timetable, exam date, completion target, and leave duration if missing
            aish_profile = db.query(StudentProfile).filter(StudentProfile.id == "aa9f127b-699a-4476-bb26-cfaa58b3e413").first()
            if aish_profile and aish_profile.tentative_exam_date is None and not aish_profile.class_timetable:
                aish_profile.tentative_exam_date = date(2027, 1, 29)
                aish_profile.course_completion_date = date(2027, 1, 16)
                aish_profile.unavailable_start_date = date(2026, 12, 25)
                aish_profile.unavailable_end_date = date(2026, 12, 31)
                aish_profile.class_timetable = [
                    {
                        "us_day": "Monday",
                        "india_day": "Monday",
                        "availability": "6:30 PM - 2:30 AM",
                        "sessions": [
                            {
                                "us_time": "7:00 AM CST",
                                "indian_time": "6:30 PM - 7:30 PM",
                                "topics": "Critical Analysis and Reasoning Skills (CARS)",
                                "teacher": "",
                            },
                            {
                                "us_time": "11:00 AM CST",
                                "indian_time": "10:30 PM - 11:30 PM",
                                "topics": "Chemical and Physical Foundations of Biological Systems (Chem/Phys)//Biological and Biochemical Foundations of Living Systems (Bio/Biochem)",
                                "teacher": "",
                            },
                        ],
                    },
                    {
                        "us_day": "Wednesday",
                        "india_day": "Wednesday",
                        "availability": "6:30 PM - 2:30 AM",
                        "sessions": [
                            {
                                "us_time": "7:00 AM CST",
                                "indian_time": "6:30 PM - 7:30 PM",
                                "topics": "Critical Analysis and Reasoning Skills (CARS)",
                                "teacher": "",
                            },
                            {
                                "us_time": "11:00 AM CST",
                                "indian_time": "10:30 PM - 11:30 PM",
                                "topics": "Chemical and Physical Foundations of Biological Systems (Chem/Phys)//Biological and Biochemical Foundations of Living Systems (Bio/Biochem)",
                                "teacher": "",
                            },
                        ],
                    },
                    {
                        "us_day": "Friday",
                        "india_day": "Friday",
                        "availability": "6:30 PM - 2:30 AM",
                        "sessions": [
                            {
                                "us_time": "7:00 AM CST",
                                "indian_time": "6:30 PM - 7:30 PM",
                                "topics": "Critical Analysis and Reasoning Skills (CARS)",
                                "teacher": "",
                            },
                            {
                                "us_time": "11:00 AM CST",
                                "indian_time": "10:30 PM - 11:30 PM",
                                "topics": "Chemical and Physical Foundations of Biological Systems (Chem/Phys)//Biological and Biochemical Foundations of Living Systems (Bio/Biochem)",
                                "teacher": "",
                            },
                        ],
                    },
                    {
                        "us_day": "Saturday",
                        "india_day": "Saturday",
                        "availability": "6:30 PM - 2:30 AM",
                        "sessions": [
                            {
                                "us_time": "11:30 AM CST",
                                "indian_time": "11:00 PM - 12:00 PM",
                                "topics": "Psychological, Social, and Biological Foundations of Behavior (Psych/Soc)",
                                "teacher": "",
                            },
                        ],
                    },
                    {
                        "us_day": "Sunday",
                        "india_day": "Sunday",
                        "availability": "6:30 PM - 2:30 AM",
                        "sessions": [
                            {
                                "us_time": "11:00 AM CST",
                                "indian_time": "10:30 PM - 11:30 PM",
                                "topics": "Chemical and Physical Foundations of Biological Systems (Chem/Phys)//Biological and Biochemical Foundations of Living Systems (Bio/Biochem)",
                                "teacher": "",
                            },
                            {
                                "us_time": "12:30 PM CST",
                                "indian_time": "12:00 AM - 1:00 AM",
                                "topics": "Psychological, Social, and Biological Foundations of Behavior (Psych/Soc)",
                                "teacher": "",
                            },
                        ],
                    },
                ]
                db.commit()
                logger.info("Restored Aishwarya Sharma's timetable, dates, and leave duration.")
            admin_email = (settings.ADMIN_EMAIL or "admin@aptech.edu").lower().strip()
            admin_pass = os.getenv("ADMIN_PASSWORD", "AptechAdmin@2026!")

            # 1. Ensure configured admin account exists (Rupali)
            existing_admin = db.query(User).filter(User.email == admin_email).first()
            if not existing_admin:
                logger.info(f"Auto-creating initial admin account ({admin_email})...")
                admin_user = User(
                    email=admin_email,
                    full_name="Administrator",
                    role=UserRole.ADMIN.value,
                    password_hash=get_password_hash(admin_pass),
                    is_active=True,
                    is_suspended=False
                )
                db.add(admin_user)
                db.commit()
                logger.info("Admin account created successfully.")
            elif not existing_admin.password_hash or not existing_admin.is_active:
                existing_admin.password_hash = get_password_hash(admin_pass)
                existing_admin.is_active = True
                existing_admin.is_suspended = False
                db.commit()

            # 2. Ensure Super Admin Ankit account exists with password
            ankit_email = "ankitk629990@gmail.com"
            ankit_pass = os.getenv("ANKIT_ADMIN_PASSWORD", "12345678")
            existing_ankit = db.query(User).filter(User.email == ankit_email).first()
            if not existing_ankit:
                logger.info(f"Auto-creating Super Admin account ({ankit_email})...")
                ankit_user = User(
                    email=ankit_email,
                    full_name="ANKIT KUMAR GUPTA",
                    role=UserRole.SUPER_ADMIN.value,
                    password_hash=get_password_hash(ankit_pass),
                    is_active=True,
                    is_suspended=False
                )
                db.add(ankit_user)
                db.commit()
                logger.info("Super Admin Ankit created successfully.")
            else:
                existing_ankit.role = UserRole.SUPER_ADMIN.value
                existing_ankit.full_name = "ANKIT KUMAR GUPTA"
                existing_ankit.password_hash = get_password_hash(ankit_pass)
                existing_ankit.is_active = True
                existing_ankit.is_suspended = False
                if existing_ankit.student_profile:
                    db.delete(existing_ankit.student_profile)
                db.commit()

            # 3. Ensure course catalogues are loaded (auto-import any new or missing courses)
            root_course_dir = Path(__file__).resolve().parent.parent.parent / "course_data"
            for catalogue_name in ("sample_courses.json", "aptech_courses.json"):
                courses_file = root_course_dir / catalogue_name
                if courses_file.exists():
                    with open(courses_file, "r", encoding="utf-8") as f:
                        CourseService.import_courses_from_json(db, f.read())
        finally:
            db.close()
    except Exception as e:
        logger.warning(f"Initial data setup notice: {str(e)}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing database schema...")
    try:
        Base.metadata.create_all(bind=engine)
        _ensure_all_schema_columns()
        _ensure_initial_data()
        logger.info("Database tables and seed data initialized successfully.")
    except Exception as e:
        logger.error(f"Database schema initialization notice: {str(e)}")
    yield
    logger.info("Shutting down Aptech AI Planner application...")

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Aptech AI Career & Study Planner Backend API Server",
    lifespan=lifespan
)

# CORS Middleware: allow_origin_regex=r".*" ensures ANY origin is allowed with credentials
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r".*",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
    max_age=86400,
)

# Explicit OPTIONS handler to guarantee preflight responses
@app.options("/{full_path:path}")
async def options_handler(request: Request, full_path: str):
    origin = request.headers.get("origin", "*")
    return Response(
        status_code=200,
        headers={
            "Access-Control-Allow-Origin": origin,
            "Access-Control-Allow-Credentials": "true",
            "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS, PATCH, HEAD",
            "Access-Control-Allow-Headers": request.headers.get("access-control-request-headers", "*"),
            "Access-Control-Max-Age": "86400",
        }
    )

# Global Exception Handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception at {request.url.path}: {str(exc)}", exc_info=True)
    origin = request.headers.get("origin")
    headers = {}
    if origin:
        headers["Access-Control-Allow-Origin"] = origin
        headers["Access-Control-Allow-Credentials"] = "true"
        headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS, PATCH, HEAD"
        headers["Access-Control-Allow-Headers"] = request.headers.get("access-control-request-headers", "*")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": f"An internal server error occurred: {str(exc)}"},
        headers=headers
    )

# Health Check
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION
    }

# Register API Routers under /api AND at root level for maximum frontend compatibility
api_prefix = settings.API_V1_STR
api_routers = [
    auth.router,
    admin.router,
    courses.router,
    enrollments.router,
    planner.router,
    tasks.router,
    progress.router,
    ai.router,
    integrations.router,
    attendance.router,
    profile_roadmap.router,
    chat.router
]

for r in api_routers:
    app.include_router(r, prefix=api_prefix)
    app.include_router(r)

# --- Serve Frontend Static Files ---
if FRONTEND_DIST.exists() and (FRONTEND_DIST / "index.html").exists():
    # Serve static assets (JS, CSS, images) under /assets
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    # SPA catch-all: any non-API route returns index.html
    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path.startswith("auth/"):
            return JSONResponse(status_code=404, content={"detail": "Not found"})
        file_path = FRONTEND_DIST / full_path
        if full_path and file_path.exists() and file_path.is_file():
            return FileResponse(str(file_path))
        return FileResponse(str(FRONTEND_DIST / "index.html"))

    logger.info(f"Serving frontend from {FRONTEND_DIST}")
else:
    logger.warning(f"Frontend dist not found at {FRONTEND_DIST}. Run 'npm run build' in frontend/.")

