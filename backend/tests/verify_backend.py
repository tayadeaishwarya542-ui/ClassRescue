"""End-to-end verification script for ClassRescue backend."""
import os
import sys
import tempfile

# Use isolated temp SQLite database for verification
tmp_db = os.path.join(tempfile.gettempdir(), "classrescue_test_verify.db")
if os.path.exists(tmp_db):
    os.remove(tmp_db)
os.environ["DATABASE_URL"] = f"sqlite:///{tmp_db}"
os.environ["AUTH_RATE_LIMIT_PER_MINUTE"] = "200"
os.environ["AI_RATE_LIMIT_PER_MINUTE"] = "200"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from app.main import app


def run_all_tests():
    with TestClient(app) as client:
        # 1. Health check
        r = client.get("/api/health")
        assert r.status_code == 200, r.text
        print("[PASS] 1. Health check:", r.json())

        # 2. Protected route rejected without auth
        r = client.get("/api/dashboard/summary")
        assert r.status_code == 401, r.text
        print("[PASS] 2. Protected routes require JWT")

        # 3. Login with seeded coordinator account
        r = client.post("/api/auth/login", json={
            "email": "coordinator@rscoe.edu.in",
            "password": "ClassRescue@2026",
            "remember_me": True,
        })
        assert r.status_code == 200, r.text
        data = r.json()
        token = data["access_token"]
        refresh_tok = data["refresh_token"]
        headers = {"Authorization": f"Bearer {token}"}
        print("[PASS] 3. Login succeeded:", data["user"]["full_name"], data["user"]["college_name"])

        # 4. Duplicate registration rejected
        r = client.post("/api/auth/register", json={
            "full_name": "Dup User",
            "email": "coordinator@rscoe.edu.in",
            "password": "Password123!",
            "confirm_password": "Password123!",
            "college_name": "JSPM's RSCOE, Pune",
            "role": "coordinator",
        })
        assert r.status_code == 409, r.text
        print("[PASS] 4. Duplicate email prevented")

        # 5. Token refresh works
        r = client.post("/api/auth/refresh", json={"refresh_token": refresh_tok})
        assert r.status_code == 200, r.text
        headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        print("[PASS] 5. JWT refresh token rotation works")

        # 6. Dashboard summary shows exact AIgnite 2026 baseline
        r = client.get("/api/dashboard/summary", headers=headers)
        assert r.status_code == 200, r.text
        metrics = r.json()["metrics"]
        assert metrics["total_faculty"] == 4
        assert metrics["total_classes"] == 2
        assert metrics["total_rooms_and_labs"] == 5
        assert metrics["todays_lectures"] == 4
        assert metrics["clash_count"] == 0
        print("[PASS] 6. Baseline AIgnite 2026 dataset verified:", metrics)

        # 7. Ambiguous disruption asks for clarification (does NOT guess!)
        r = client.post("/api/disruptions/analyze", headers=headers, json={
            "message": "Patil sir is on leave",
        })
        assert r.status_code == 200, r.text
        assert r.json()["disruption"]["status"] == "needs_clarification"
        print("[PASS] 7. Ambiguous disruption asks for clarification:", r.json()["disruption"]["clarification_question"])

        # 8. Disruption 1: "Patil sir is on leave after 11"
        r = client.post("/api/disruptions/analyze", headers=headers, json={
            "message": "Patil sir is on leave after 11",
        })
        assert r.status_code == 200, r.text
        d1 = r.json()
        assert d1["plan"]["affected_count"] == 1
        assert d1["plan"]["resolved_count"] == 1
        sug1 = d1["plan"]["suggestions"][0]
        assert sug1["proposed_state"]["class_name"] == "SY-B"
        assert sug1["proposed_state"]["faculty_name"] == "Deshmukh"
        assert sug1["is_valid"] is True
        print("[PASS] 8. Disruption 1 parsed & planned:", sug1["explanation"])

        # Approve Disruption 1
        d1_id = d1["disruption"]["id"]
        r = client.post(f"/api/disruptions/{d1_id}/approve", headers=headers)
        assert r.status_code == 200, r.text
        app1 = r.json()
        assert app1["applied_count"] == 1
        assert len(app1["notices"]) == 1
        print("[PASS] 9. Disruption 1 applied + notice generated:", app1["notices"][0]["notice_text"])

        # 10. Verify Disruption 1 phrasing variant ("won't be there post 11") parses identically
        r = client.post("/api/disruptions/analyze", headers=headers, json={
            "message": "Patil sir won't be there post 11",
        })
        assert r.status_code == 200, r.text
        assert r.json()["disruption"]["unavailable_from"] == "11:00"
        assert r.json()["plan"]["affected_count"] == 0  # already reassigned!
        print("[PASS] 10. Alternate phrasing understood & already-updated timetable respected")

        # 11. Consecutive Disruption 2: "Lab 2 PCs are down today"
        r = client.post("/api/disruptions/analyze", headers=headers, json={
            "message": "Lab 2 PCs are down today",
        })
        assert r.status_code == 200, r.text
        d2 = r.json()
        assert d2["plan"]["affected_count"] == 1
        assert d2["plan"]["resolved_count"] == 1
        sug2 = d2["plan"]["suggestions"][0]
        assert sug2["proposed_state"]["class_name"] == "SY-A"
        assert sug2["proposed_state"]["room_number"] == "Lab 1"
        assert sug2["proposed_state"]["start_time"] == "12:00"
        assert sug2["proposed_state"]["end_time"] == "13:00"
        assert sug2["proposed_state"]["faculty_name"] == "Kulkarni"
        assert d2["plan"]["schedule_validation"]["is_valid"] is True
        print("[PASS] 11. Disruption 2 (multi-disruption) moved DBMS Lab to 12:00-13:00 Lab 1:", sug2["explanation"])

        # Approve Disruption 2
        d2_id = d2["disruption"]["id"]
        r = client.post(f"/api/disruptions/{d2_id}/approve", headers=headers)
        assert r.status_code == 200, r.text
        assert r.json()["schedule_validation"]["is_valid"] is True
        print("[PASS] 12. Disruption 2 applied; full schedule clash-free!")

        # 13. Verify Disruption 3 (NO valid solution): "Lab 1 is unavailable today"
        r = client.post("/api/disruptions/analyze", headers=headers, json={
            "message": "Lab 1 is unavailable today",
        })
        assert r.status_code == 200, r.text
        d3 = r.json()
        assert d3["plan"]["status"] == "unresolved"
        assert d3["plan"]["unresolved_count"] == 1
        assert "SY-A" in d3["plan"]["suggestions"][0]["explanation"]
        print("[PASS] 13. Impossible disruption honestly admitted:", d3["plan"]["suggestions"][0]["explanation"])

        # 14. Verify Undo works safely
        r = client.post("/api/timetable/undo-latest", headers=headers)
        assert r.status_code == 200, r.text
        print("[PASS] 14. Undo latest approved modification succeeded")

        # 15. Verify independent clash engine blocks manual lab-in-classroom edit
        tt = client.get("/api/timetable?day_of_week=today", headers=headers).json()
        dbms_entry = next(e for e in tt if e["subject_name"] == "DBMS Lab")
        rooms = client.get("/api/rooms", headers=headers).json()
        room_303 = next(rm for rm in rooms if rm["room_number"] == "303")
        r = client.put(f"/api/timetable/{dbms_entry['id']}", headers=headers, json={"room_id": room_303["id"]})
        assert r.status_code == 409, r.text
        print("[PASS] 15. Manual lab-in-classroom blocked by clash engine:", r.json()["detail"])

        # 16. Verify SMTP email does NOT falsely claim sent
        notices = client.get("/api/notifications", headers=headers).json()
        assert len(notices) >= 2
        r = client.post(f"/api/notifications/{notices[0]['id']}/send-email", headers=headers, json={
            "recipient_emails": ["student@example.com"],
        })
        assert r.status_code == 503, r.text
        print("[PASS] 16. Unconfigured SMTP refuses to fake sent status:", r.json()["detail"])

        # 17. Verify College Tenant Isolation
        r = client.post("/api/auth/register", json={
            "full_name": "Other Coordinator",
            "email": "other@othercollege.edu",
            "password": "Password123!",
            "confirm_password": "Password123!",
            "college_name": "Other College",
            "role": "coordinator",
        })
        assert r.status_code == 201, r.text
        other_headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        other_disruptions = client.get("/api/disruptions", headers=other_headers).json()
        assert len(other_disruptions) == 0
        print("[PASS] 17. College-level data isolation verified")

        # 18. Verify Audit Logs recorded everything
        logs = client.get("/api/audit", headers=headers).json()
        assert len(logs) >= 6
        print(f"[PASS] 18. Audit logs captured {len(logs)} events")

    print("\n=== ALL 18 BACKEND VERIFICATION CHECKS PASSED ===")


if __name__ == "__main__":
    run_all_tests()

