from college.serializers import CollegeSerializer
from department.serializers import DepartmentSerializer
from rest_framework import permissions
from accounts.serializers import StudentProfileSerializer
from rest_framework.views import APIView
from rest_framework.response import Response
from django.utils import timezone
from django.db import transaction
from django.db.models import Q
import pandas as pd
from accounts.models import Mychallenges, Profile, Registrations, StudentProfile
from college.models import College
from department.models import Department
from university.models import University

import random
import string
from django.db import connection, transaction
from datetime import datetime
def generate_random_number(length=6):
    return ''.join(random.choices(string.digits, k=length))

def insert_challenges_structure(college_obj, college_name):
    created = 0

    if college_obj and college_obj.challenge_id:
        challenge_id = college_obj.challenge_id
    else:
        challenge_id = f"APTSCLG{college_obj.id}{generate_random_number()}" 
    print("dasdsad")
    college_obj.challenge_id = challenge_id
    college_obj.save(update_fields=["challenge_id"])

    print(challenge_id)
    with connection.cursor() as cursor:
        # Check if Parent exists
        cursor.execute("SELECT id FROM challenges150 WHERE challengeID = %s", [challenge_id])
        if not cursor.fetchone():
            # Insert Parent
            cursor.execute("""
                INSERT INTO challenges150 (
                    challengeID, rideName, category, categorytype, activityCategory, sportType, 
                    masterLeague, startedDate, endDate, status, finished, fotolityONTimeline, videoFeedONTimeline,
                    rideLogo, rideBanner, subTile, whichapp
                ) VALUES (%s, %s, 'masterleague', 'league', 'multiple', 'fitness', 
                    'CAMPUSLIFEMASTER2024', '2024-01-01', '2024-12-31', 1, 0, 1, 1, 
                    'https://cykul.in/dashboard/leagueAutomation/departments/vtu-university-tile.jpg', 
                    'https://cykul.in/dashboard/leagueAutomation/banners/vtu-banner.png', 0, 'campuslife')
            """, [challenge_id, college_name])

            # Insert 4 Children
            child_events = [
                (challenge_id+'EVENTS', 'Events', 'webview', 'https://cykul.in/dashboard/leagueAutomation/departments/events-tile-vtu.jpg', 'https://vtuapts.zdotapps.in/api/student/college-events/'),
                (challenge_id+'MYEVENTS', 'My Events', 'masterleague', 'https://cykul.in/dashboard/leagueAutomation/departments/events-tile-vtu.jpg', ''),
                (challenge_id+'MVJ', 'My Volunteer Journey', 'webview', 'https://cykul.in/dashboard/leagueAutomation/departments/my-volunteering-journey-vtu.jpg', 'https://vtuapts.zdotapps.in/api/student/journey/'),
                (challenge_id+'INSTS', 'Instructions', 'webview', 'https://cykul.in/dashboard/leagueAutomation/departments/instructions-tile-vtu.jpg', 'https://vtuapts.zdotapps.in/api/student/instructions/'),
                (challenge_id+'FAQ', 'FAQ', 'webview', 'https://cykul.com/leagueAutomation/departments/FAQs.JPG', 'https://vtuapts.zdotapps.in/api/student/faq/')
            ]

            

            for prefix, name, cat, logo, url in child_events:
                child_id = f"{prefix}"
                cursor.execute("""
                    INSERT INTO challenges150 (
                        challengeID, rideName, category, categorytype, activityCategory,
                        masterLeague, startedDate, endDate, status, finished, fotolityONTimeline, videoFeedONTimeline,
                        rideLogo, webURL, subTile, whichapp
                    ) VALUES (%s, %s, %s, 'opentoall', 'multiple', 
                        %s, '2024-01-01', '2024-12-31', 1, 0, 1, 1, 
                        %s, %s, 1, 'campuslife')
                """, [child_id, name, cat, challenge_id, logo, url])

                     # -----------------------------  
                # 3️⃣ Insert Subtile Only for "Events"
                # -----------------------------
                if prefix == 'APTSEVENTS':
                    current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

                    cursor.execute("""
                        INSERT INTO campu_subtiles (
                            campusid, campusAdminID, leaguetype, tileID, status, createdDate
                        ) VALUES (%s, %s, %s, %s, %s, %s)
                    """, [
                        challenge_id,       # campusid
                        challenge_id,       # campusAdminID
                        cat,                # leaguetype
                        child_id,           # tileID
                        1,                  # status
                        current_date
                    ])

            created += 1
    return challenge_id

def update_challenges_structure(college_obj, college_name):
    if not college_obj or not college_obj.challenge_id:
        return

    challenge_id = college_obj.challenge_id

    with connection.cursor() as cursor:

        # -------------------------
        # 1️⃣ Update Parent Challenge
        # -------------------------
        cursor.execute("""
            UPDATE challenges150
            SET rideName = %s
            WHERE challengeID = %s
        """, [college_name, challenge_id])


        # -------------------------
        # 2️⃣ Update Child Tiles
        # -------------------------
        child_updates = [
            (challenge_id + "EVENTS", "Events"),
            (challenge_id + "MYEVENTS", "My Events"),
            (challenge_id + "MVJ", "My Volunteer Journey"),
            (challenge_id + "INSTS", "Instructions"),
        ]

        for child_id, name in child_updates:
            cursor.execute("""
                UPDATE challenges150
                SET rideName = %s,
                    masterLeague = %s
                WHERE challengeID = %s
            """, [name, challenge_id, child_id])

    print("Challenges structure updated for:", challenge_id)