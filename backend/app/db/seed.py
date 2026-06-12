"""Seed Neon with the June 2026 Excel data. Run: python -m app.db.seed"""
import os
from datetime import date
from sqlalchemy import select
from app.core.security import hash_password
from app.db.base import SessionLocal
from app.db.models import CompanyValue, MonthlyReview, Project, Task, User

MONTH = date(2026, 6, 1)

VALUES: list[dict] = [
    {"key": "customer_first", "label": "Customer first", "icon": "ti-heart",
     "colorClass": "bdg-blue", "tier": "standard"},
    {"key": "velocity", "label": "Velocity", "icon": "ti-rocket",
     "colorClass": "bdg-teal", "tier": "standard"},
    {"key": "ownership", "label": "Ownership", "icon": "ti-shield-check",
     "colorClass": "bdg-purple", "tier": "standard"},
    {"key": "people", "label": "People", "icon": "ti-users",
     "colorClass": "bdg-coral", "tier": "standard"},
    {"key": "be_bold", "label": "Be bold", "icon": "ti-bolt",
     "colorClass": "bdg-amber", "tier": "leadership"},
    {"key": "community", "label": "Community", "icon": "ti-plant-2",
     "colorClass": "bdg-green", "tier": "standard"},
]

PROJECTS: list[dict] = [
    {"name": "Infrastructure / Cloud", "description": "Cloud architecture, CI/CD, environments"},
    {"name": "AI Platform Development", "description": "ML pipeline, model training, evaluation"},
    {"name": "Web Applications", "description": "Customer-facing web apps"},
    {"name": "Core Platform", "description": "Backend APIs and platform features"},
    {"name": "Testing & Automation", "description": "QA, regression, automation"},
    {"name": "Operations", "description": "Sprint coordination, resource mapping"},
]

MEMBERS: list[dict] = [
    {
        "name": "Siddhant Jaiswal",
        "email": "siddhant.jaiswal@klypup.com",
        "roleTitle": "AI Engineer",
        "project": "AI Platform Development",
        "coreTasks": "Core ML pipeline, architecture deployment",
        "status": "On Track",
        "planned": 14,
        "completed": 13,
        "score": "4.6",
        "remarks": "Solid delivery on core model training",
        "isAdmin": True,
        "tasks": [
            {"title": "Core ML pipeline v2", "status": "In Progress", "pct": 80, "update": "Training loop stable, eval harness wired in"},
            {"title": "Model architecture deployment", "status": "In Progress", "pct": 70},
        ],
    },
    {
        "name": "Shivam Shrivastava",
        "email": "shivam.shrivastava@klypup.com",
        "roleTitle": "Sr. DevOps Engineer",
        "project": "Infrastructure / Cloud",
        "coreTasks": "CI/CD automation, cloud architecture management",
        "status": "On Track",
        "planned": 12,
        "completed": 12,
        "score": "4.8",
        "remarks": "None - Pipeline migration completed successfully",
        "manager": "Siddhant Jaiswal",
        "tasks": [
            {"title": "CI/CD pipeline migration", "status": "Done", "pct": 100, "update": "Migration completed successfully"},
            {"title": "Cloud architecture management", "status": "In Progress", "pct": 60},
        ],
    },
    {
        "name": "Saket Thakur",
        "email": "saket.thakur@klypup.com",
        "roleTitle": "AI Intern",
        "project": "AI Platform Development",
        "coreTasks": "Model evaluation, prompt engineering, fine-tuning scripts",
        "status": "On Track",
        "planned": 8,
        "completed": 7,
        "score": "4.2",
        "remarks": "Learning curve handling smoothly",
        "manager": "Siddhant Jaiswal",
        "tasks": [
            {"title": "Model evaluation suite", "status": "In Progress", "pct": 75},
            {"title": "Fine-tuning scripts", "status": "In Progress", "pct": 50, "update": "Baseline runs complete"},
        ],
    },
    {
        "name": "Paras Asanani",
        "email": "paras.asanani@klypup.com",
        "roleTitle": "Fullstack Intern",
        "project": "Web Applications",
        "coreTasks": "Frontend UI components, API integrations",
        "status": "Delayed",
        "planned": 10,
        "completed": 7,
        "score": "3.5",
        "remarks": "Blocker: Waiting on final backend API definitions",
        "manager": "Siddhant Jaiswal",
        "tasks": [
            {"title": "Frontend UI components", "status": "In Progress", "pct": 65},
            {"title": "API integrations", "status": "Blocked", "pct": 30, "blockers": "Waiting on final backend API definitions"},
        ],
    },
    {
        "name": "Akanksha",
        "email": "akanksha@klypup.com",
        "roleTitle": "Software Engineer",
        "project": "Core Platform",
        "coreTasks": "Backend API developments & feature updates",
        "status": "On Track",
        "planned": 10,
        "completed": 10,
        "score": "4.5",
        "remarks": "None",
        "manager": "Siddhant Jaiswal",
        "tasks": [
            {"title": "Backend API development", "status": "In Progress", "pct": 85},
            {"title": "Feature updates", "status": "Done", "pct": 100},
        ],
    },
    {
        "name": "Aditya",
        "email": "aditya@klypup.com",
        "roleTitle": "QA Engineer",
        "project": "Testing & Automation",
        "coreTasks": "Regression testing & bug tracking",
        "status": "On Track",
        "planned": 12,
        "completed": 11,
        "score": "4.2",
        "remarks": "None",
        "manager": "Siddhant Jaiswal",
        "tasks": [
            {"title": "Regression test suite", "status": "In Progress", "pct": 90},
            {"title": "Bug triage & tracking", "status": "In Progress", "pct": 80},
        ],
    },
    {
        "name": "Nandini",
        "email": "nandini@klypup.com",
        "roleTitle": "Management Intern",
        "project": "Operations",
        "coreTasks": "Sprint coordination & team resource mapping",
        "status": "On Track",
        "planned": 8,
        "completed": 8,
        "score": "4.4",
        "remarks": "None",
        "manager": "Siddhant Jaiswal",
        "tasks": [
            {"title": "Sprint coordination", "status": "In Progress", "pct": 88},
            {"title": "Team resource mapping", "status": "Done", "pct": 100},
        ],
    },
]


def seed_values(db) -> None:
    """Insert the 6 company values. Idempotent — skips if any CompanyValue exists."""
    if db.execute(select(CompanyValue.id).limit(1)).first():
        return
    for i, v in enumerate(VALUES):
        db.add(CompanyValue(key=v["key"], label=v["label"], icon=v["icon"],
                            color_class=v["colorClass"], tier=v["tier"],
                            active=True, sort_order=i))
    db.flush()


def main() -> None:
    db = SessionLocal()
    if db.execute(select(User.id).limit(1)).first():
        print("Users already exist — skipping. Truncate tables to re-seed.")
        return

    print("Seeding projects…")
    projects = {}
    for p in PROJECTS:
        row = Project(name=p["name"], description=p["description"])
        db.add(row)
        projects[p["name"]] = row
    db.flush()

    print("Seeding company values…")
    seed_values(db)

    print("Seeding users…")
    admin_hash = hash_password(os.environ.get("SEED_ADMIN_PASSWORD", "ChangeMe123!"))
    users = {}
    for m in MEMBERS:
        u = User(
            name=m["name"], email=m["email"].lower(),
            password_hash=admin_hash if m.get("isAdmin") else None,
            role_title=m["roleTitle"], is_admin=bool(m.get("isAdmin")),
            project_id=projects[m["project"]].id, allocation_pct=100,
        )
        db.add(u)
        users[m["name"]] = u
    db.flush()

    print("Linking managers…")
    for m in MEMBERS:
        if m.get("manager"):
            users[m["name"]].manager_id = users[m["manager"]].id

    print("Seeding June 2026 monthly reviews…")
    for m in MEMBERS:
        db.add(MonthlyReview(
            user_id=users[m["name"]].id, month=MONTH, project=m["project"],
            core_tasks=m["coreTasks"], allocation_pct=100, status=m["status"],
            tasks_planned=m["planned"], tasks_completed=m["completed"],
            perf_score=m["score"], remarks=m["remarks"]))

    print("Seeding tasks…")
    for m in MEMBERS:
        for t in m["tasks"]:
            db.add(Task(
                user_id=users[m["name"]].id, project_id=projects[m["project"]].id,
                month=MONTH, title=t["title"], status=t["status"],
                percent_complete=t["pct"], weekly_update=t.get("update"),
                blockers=t.get("blockers"), start_date=MONTH))

    db.commit()
    print("Done. Sign in as siddhant.jaiswal@klypup.com")


if __name__ == "__main__":
    main()
