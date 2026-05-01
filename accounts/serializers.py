from rest_framework import serializers
from .models import AdminUsers, Challenges150, Departments, One50Activites, Registrations, StudentProfile



class AdminUsersSerializer(serializers.ModelSerializer):

    # Read-only display fields
    department_name = serializers.CharField(
        source="id_department.department_name", read_only=True
    )
    college_name = serializers.CharField(
        source="id_college.college_name", read_only=True
    )
    university_name = serializers.CharField(
        source="id_university.name", read_only=True
    )
    role_name = serializers.CharField(
        source="id_role.name", read_only=True
    )
    role_code = serializers.CharField(
        source="id_role.code", read_only=True
    )
    role_hierarchy = serializers.IntegerField(
        source="id_role.hierarchy", read_only=True
    )
    
    # FIX: Ensure foreign keys return null instead of 0
    id_department = serializers.IntegerField(source='id_department_id', allow_null=True, required=False)
    id_college = serializers.IntegerField(source='id_college_id', allow_null=True, required=False)
    id_university = serializers.IntegerField(source='id_university_id', allow_null=True, required=False)
    id_role = serializers.IntegerField(source='id_role_id', allow_null=True, required=False)

    class Meta:
        model = AdminUsers
        fields = [
            "id_adminuser",
            "first_name",
            "last_name",
            "mobile",
            "email",
            "status",
            "id_department",
            "id_university",
            "id_college",
            "id_role",
            "department_name",
            "college_name",
            "university_name",
            "role_name",
            "role_code",
            "role_hierarchy",
            "is_active",
            "is_deleted",
            "created_at",
            "additional_role"
        ]



class StudentProfileSerializer(serializers.ModelSerializer):
    # Fields from Registrations Model
    firstName = serializers.CharField(source="rider_id.firstname", read_only=True)
    lastName = serializers.CharField(source="rider_id.lastname", read_only=True)
    mobileNumber = serializers.CharField(source="rider_id.mobilenumber", read_only=True)
    emailID = serializers.CharField(source="rider_id.emailid", read_only=True)

    id_university = serializers.SerializerMethodField()
    id_college = serializers.SerializerMethodField()
    department_name = serializers.CharField(source="id_department.department_name", read_only=True)
    college_name = serializers.SerializerMethodField()
    university_name = serializers.SerializerMethodField()

    mentor_name = serializers.SerializerMethodField()

    class Meta:
        model = StudentProfile
        fields = [
            "id",
            "rider_id",
            "usn",
            "id_department",
            "id_university",
            "id_college",

            # joined personal info
            "firstName",
            "lastName",
            "mobileNumber",
            "emailID",

            # joined names
            "department_name",
            "college_name",
            "university_name",

            # ★★★★★ ADD HERE ★★★★★
            "mentor_name",

            "admitted_year",
            "semester",
            "is_active",
            "is_deleted",
            "created_at",
        ]

    def get_id_university(self, obj):
        """Get university ID - prioritize direct id_college, fallback to department's college"""
        if obj.id_college and obj.id_college.university_id:
            return obj.id_college.university_id.id_university
        elif obj.id_department and obj.id_department.id_college and obj.id_department.id_college.university_id:
            return obj.id_department.id_college.university_id.id_university
        return None

    def get_id_college(self, obj):
        """Get college ID - prioritize direct id_college, fallback to department's college"""
        if obj.id_college:
            return obj.id_college.id
        elif obj.id_department and obj.id_department.id_college:
            return obj.id_department.id_college.id
        return None

    def get_college_name(self, obj):
        """Get college name - prioritize direct id_college, fallback to department's college"""
        if obj.id_college:
            return obj.id_college.college_name
        elif obj.id_department and obj.id_department.id_college:
            return obj.id_department.id_college.college_name
        return ""

    def get_university_name(self, obj):
        """Get university name - prioritize direct id_college, fallback to department's college"""
        if obj.id_college and obj.id_college.university_id:
            return obj.id_college.university_id.name
        elif obj.id_department and obj.id_department.id_college and obj.id_department.id_college.university_id:
            return obj.id_department.id_college.university_id.name
        return ""

    def get_mentor_name(self, obj):
        if not obj.id_mentor:
            return ""
        try:
            mentor = AdminUsers.objects.get(id_adminuser=obj.id_mentor)
            return f"{mentor.first_name} {mentor.last_name}"
        except AdminUsers.DoesNotExist:
            return ""


class Challenges150Serializer(serializers.ModelSerializer):
    class Meta:
        model = Challenges150
        fields = '__all__'
        extra_kwargs = {
            
            'ri': {
                'required': False,
                'allow_blank': True,
                'allow_null': True
            }
        }

class DepartmentsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Departments
        fields = '__all__'
        extra_kwargs = {
            'weburl': {
                'required': False,
                'allow_blank': True,
                'allow_null': True
            },
            'activity': {
                'required': False,
                'allow_blank': True,
                'allow_null': True
            },

            # ✅ DateTimeFields → NO allow_blank
            'statedate': {
                'required': False,
                'allow_null': True
            },
            'enddate': {
                'required': False,
                'allow_null': True
            },
            'enabledtime': {
                'required': False,
                'allow_null': True
            },
            'disabledtime': {
                'required': False,
                'allow_null': True
            },

            'title': {
                'required': False,
                'allow_blank': True,
                'allow_null': True
            }
        }



class One50ActivitiesSerializer(serializers.ModelSerializer):
    riderName = serializers.SerializerMethodField()

    class Meta:
        model = One50Activites
        # Include all fields explicitly plus riderName
        fields = [
            "id",
            "challengeid",
            "teamid",
            "activityid",
            "rider_id",
            "aiflag",
            "speed",
            "avgspeed",
            "mavgspeed",
            "distance",
            "stardistance",
            "activitymode",
            "timelinecardtype",
            "activitybased",
            "activitysubmode",
            "elapsedtime",
            "movingtime",
            "pace",
            "sets",
            "pedocount",
            "status",
            "starteddate",
            "enddate",
            "activitydate",
            "actualdate",
            "deviceinfo",
            "uuid",
            "remarks",
            "accesstype",
            "maprestrict",
            "datarestrict",
            "description",
            "activityname",
            "cadence",
            "avgcadence",
            "recordedby",
            "filepath",
            "activityimage",
            "oppriderid",
            "goals",
            "moves",
            "matchid",
            "analysis",
            "analysisduration",
            "analysisdistance",
            "analysisspeed",
            "analysistime",
            "deviceriderid",
            "lats",
            "longs",
            "adjusteddata",
            "appversion",
            "visibilitytype",
            "weburl",
            "leaderboard",
            "claimed",
            "stravaactivityid",
            "start_latlng",
            "end_latlng",
            "elevation_gain",
            "polyline",
            "verifyimage",
            "synctype",
            "matchresult",
            "rounds",
            "myscore",
            "oppscore",
            "summaryid",
            "riderName",  # added from Registrations
        ]

    def get_riderName(self, obj):
        try:
            # Lookup registration based on rider_id
            registration = Registrations.objects.filter(rider_id=obj.rider_id).first()
            return registration.displayname if registration else None
        except:
            return None
