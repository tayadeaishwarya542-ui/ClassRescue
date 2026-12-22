from datetime import datetime
from sqlalchemy.orm import Session

from app.models import (
    ClassGroup,
    College,
    Disruption,
    Faculty,
    Notification,
    ReschedulingSuggestion,
    Role,
    Room,
    Subject,
    TimetableChangeHistory,
    TimetableEntry,
    User,
)
from app.security import hash_password

DEFAULT_TIME_SLOTS = [
    "10:00-11:00",
    "11:00-12:00",
    "12:00-13:00",
]

DEFAULT_WORKING_DAYS = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
]


def get_today_day_name() -> str:
    return datetime.now().strftime("%A")


def ensure_roles(db: Session) -> dict[str, Role]:
    roles_spec = [
        ("admin", "College administrator with full resource, user, and timetable control"),
        ("coordinator", "Timetable coordinator who manages daily schedules and disruptions"),
    ]
    result = {}
    for name, desc in roles_spec:
        role = db.query(Role).filter(Role.name == name).first()
        if not role:
            role = Role(name=name, description=desc)
            db.add(role)
            db.flush()
        result[name] = role
    db.commit()
    return result


def seed_hackathon_data_for_college(db: Session, college: College, reset: bool = False) -> None:
    """
    Seeds the exact AIgnite 2026 problem statement dataset for a college.

    Original timetable:
      10–11 | SY-A | DSA      | Patil    | 301
      11–12 | SY-A | DBMS Lab | Kulkarni | Lab 2
      11–12 | SY-B | DSA      | Patil    | 302
      12–1  | SY-B | Maths    | Joshi    | 302

    Available resources (free periods STRICTLY as specified):
      Joshi    : 10:00-11:00, 11:00-12:00 (10–12)
      Deshmukh : 11:00-12:00, 12:00-13:00 (11–1)
      Kulkarni : 12:00-13:00 (12–1)
      Room 303 : 10:00-11:00, 11:00-12:00, 12:00-13:00 (10–1)
      Lab 1    : 12:00-13:00 (12–1)
    """
    if reset:
        db.query(Notification).filter(Notification.college_id == college.id).delete()
        db.query(TimetableChangeHistory).filter(TimetableChangeHistory.college_id == college.id).delete()
        disruption_ids = [
            d.id for d in db.query(Disruption).filter(Disruption.college_id == college.id).all()
        ]
        if disruption_ids:
            db.query(ReschedulingSuggestion).filter(
                ReschedulingSuggestion.disruption_id.in_(disruption_ids)
            ).delete(synchronize_session=False)
        db.query(TimetableEntry).filter(TimetableEntry.college_id == college.id).delete()
        db.query(Disruption).filter(Disruption.college_id == college.id).delete()
        db.query(Faculty).filter(Faculty.college_id == college.id).delete()
        db.query(ClassGroup).filter(ClassGroup.college_id == college.id).delete()
        db.query(Room).filter(Room.college_id == college.id).delete()
        db.query(Subject).filter(Subject.college_id == college.id).delete()
        db.flush()

    college.time_slots = list(DEFAULT_TIME_SLOTS)
    college.working_days = list(DEFAULT_WORKING_DAYS)

    # Subjects
    subjects_spec = [
        ("DSA", "CS201", "DSA", "theory"),
        ("DBMS Lab", "CS202L", "DBMS Lab", "practical"),
        ("Maths", "BS201", "Maths", "theory"),
    ]
    subjects: dict[str, Subject] = {}
    for name, code, expertise, stype in subjects_spec:
        obj = Subject(
            college_id=college.id,
            name=name,
            code=code,
            required_expertise=expertise,
            subject_type=stype,
            is_active=True,
        )
        db.add(obj)
        db.flush()
        subjects[name] = obj

    # Classes
    classes_spec = [
        ("SY-A", "SY", "A", "Computer Engineering", 60, "Second Year Division A"),
        ("SY-B", "SY", "B", "Computer Engineering", 60, "Second Year Division B"),
    ]
    classes: dict[str, ClassGroup] = {}
    for name, year, div, dept, count, info in classes_spec:
        obj = ClassGroup(
            college_id=college.id,
            name=name,
            year=year,
            division=div,
            department=dept,
            student_count=count,
            group_info=info,
            is_active=True,
        )
        db.add(obj)
        db.flush()
        classes[name] = obj

    # Faculty — free periods match the AIgnite 2026 PDF STRICTLY
    faculty_spec = [
        (
            "Patil",
            "patil@rscoe.edu.in",
            "Computer Engineering",
            ["DSA"],
            [],  # Scheduled 10–11 and 11–12; not listed as free in PDF
            "Scheduled: 10–11 (SY-A DSA), 11–12 (SY-B DSA). No extra free period listed.",
        ),
        (
            "Kulkarni",
            "kulkarni@rscoe.edu.in",
            "Computer Engineering",
            ["DBMS Lab"],
            ["12:00-13:00"],  # Free 12–1 strictly
            "Scheduled: 11–12 (SY-A DBMS Lab). Free period: 12–1.",
        ),
        (
            "Joshi",
            "joshi@rscoe.edu.in",
            "Applied Sciences",
            ["Maths"],
            ["10:00-11:00", "11:00-12:00"],  # Free 10–12 strictly
            "Scheduled: 12–1 (SY-B Maths). Free period: 10–12.",
        ),
        (
            "Deshmukh",
            "deshmukh@rscoe.edu.in",
            "Computer Engineering",
            ["DSA"],
            ["11:00-12:00", "12:00-13:00"],  # Free 11–1 strictly
            "Free period: 11–1. Configured expertise: DSA (for demonstration).",
        ),
    ]
    faculty: dict[str, Faculty] = {}
    for name, email, dept, expertise, avail, notes in faculty_spec:
        obj = Faculty(
            college_id=college.id,
            name=name,
            email=email,
            department=dept,
            subject_expertise=expertise,
            availability=avail,
            notes=notes,
            is_active=True,
        )
        db.add(obj)
        db.flush()
        faculty[name] = obj

    # Rooms & Labs — free periods match the AIgnite 2026 PDF STRICTLY
    rooms_spec = [
        ("301", "classroom", 65, [], ["Projector", "Whiteboard"]),
        ("302", "classroom", 65, [], ["Projector", "Whiteboard", "Mic"]),
        ("303", "classroom", 65, ["10:00-11:00", "11:00-12:00", "12:00-13:00"], ["Projector", "Whiteboard"]),
        ("Lab 1", "lab", 65, ["12:00-13:00"], ["35 Desktop PCs", "Ubuntu/Windows", "LAN", "Projector"]),
        ("Lab 2", "lab", 65, [], ["35 Desktop PCs", "DBMS Server", "LAN", "Projector"]),
    ]
    rooms: dict[str, Room] = {}
    for rnum, rtype, cap, avail, equip in rooms_spec:
        obj = Room(
            college_id=college.id,
            room_number=rnum,
            room_type=rtype,
            capacity=cap,
            availability=avail,
            equipment=equip,
            is_active=True,
        )
        db.add(obj)
        db.flush()
        rooms[rnum] = obj

    today_day = get_today_day_name()
    today_date = datetime.now().strftime("%Y-%m-%d")

    # Exact AIgnite 2026 Original Timetable for today
    entries_spec = [
        ("10:00", "11:00", "SY-A", "DSA", "Patil", "301"),
        ("11:00", "12:00", "SY-A", "DBMS Lab", "Kulkarni", "Lab 2"),
        ("11:00", "12:00", "SY-B", "DSA", "Patil", "302"),
        ("12:00", "13:00", "SY-B", "Maths", "Joshi", "302"),
    ]
    for st, et, cname, sname, fname, rnum in entries_spec:
        entry = TimetableEntry(
            college_id=college.id,
            day_of_week=today_day,
            schedule_date=today_date,
            start_time=st,
            end_time=et,
            class_id=classes[cname].id,
            subject_id=subjects[sname].id,
            faculty_id=faculty[fname].id,
            room_id=rooms[rnum].id,
            status="original",
            change_note=None,
            original_snapshot=None,
        )
        db.add(entry)

    db.commit()


def seed_initial_database(db: Session) -> None:
    roles = ensure_roles(db)

    college = db.query(College).filter(College.code == "RSCOE-COMP").first()
    if not college:
        college = College(
            name="JSPM's RSCOE, Pune",
            code="RSCOE-COMP",
            department="Computer Engineering",
            city="Pune",
            time_slots=list(DEFAULT_TIME_SLOTS),
            working_days=list(DEFAULT_WORKING_DAYS),
        )
        db.add(college)
        db.commit()
        db.refresh(college)
        seed_hackathon_data_for_college(db, college, reset=False)

    # Demo coordinator & admin accounts (clearly documented in README and login screen)
    demo_users = [
        ("Dr. Meera Kulkarni", "coordinator@rscoe.edu.in", "ClassRescue@2026", "coordinator"),
        ("Admin RSCOE", "admin@rscoe.edu.in", "AdminRescue@2026", "admin"),
    ]
    for full_name, email, pw, role_name in demo_users:
        existing = db.query(User).filter(User.email == email).first()
        if not existing:
            db.add(
                User(
                    college_id=college.id,
                    role_id=roles[role_name].id,
                    full_name=full_name,
                    email=email,
                    password_hash=hash_password(pw),
                    is_active=True,
                )
            )
    db.commit()

