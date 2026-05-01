
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
from setting.model import Role
from college.models import College
from department.models import Department
from university.models import University
from django.utils import timezone
# ----------------------
# Admin User Manager
# ----------------------
class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field is required')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        # Optional: create a superuser-like account if needed
        extra_fields.setdefault('is_admin', True)
        return self.create_user(email, password, **extra_fields)


# ----------------------
# Admin User Model
# ----------------------
class AdminUsers(AbstractBaseUser):
    id_adminuser = models.AutoField(primary_key=True)
    
    first_name = models.CharField(max_length=100)
    mobile = models.BigIntegerField()
    email = models.EmailField(max_length=150, unique=True)
    last_name = models.CharField(max_length=100)
    id_role = models.ForeignKey(
        Role, db_column="id_role", on_delete=models.SET_NULL, null=True, related_name="users"
    )
    status = models.IntegerField(default=1)
    password = models.TextField(blank=True, null=True)
    id_university = models.ForeignKey(
        University, db_column="id_university", on_delete=models.SET_NULL, null=True, related_name='club_participants'
    )
    id_college = models.ForeignKey(
        College, db_column="id_college", on_delete=models.SET_NULL, null=True, related_name='student_profiles'
    )
    id_department = models.ForeignKey(
        Department, db_column="id_department", on_delete=models.SET_NULL, null=True, related_name='student_profiles'
    )
    whichapp = models.CharField(max_length=20, blank=True, null=True)
    modify_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_login = models.DateTimeField(auto_now_add=True)
    is_deleted = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_admin = models.BooleanField(default=False)
    is_verify = models.IntegerField(default=0)
    additional_role = models.IntegerField(null=True, blank=True)
    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']

    class Meta:
        db_table = "apts_admins"
        verbose_name = "APTS Admin"
        verbose_name_plural = "APTS Admin"

    def __str__(self):
        return self.email

    # Permissions checks
    def has_perm(self, perm, obj=None):
        return self.is_admin

    def has_module_perms(self, app_label):
        return self.is_admin

class OTP(models.Model):
    id = models.AutoField(primary_key=True)
    admin_user = models.ForeignKey(AdminUsers, on_delete=models.CASCADE)
    otp_code = models.CharField(max_length=6)
    purpose = models.CharField(max_length=50)
    sent_to = models.EmailField()
    whichapp = models.CharField(max_length=50)
    is_used = models.BooleanField(default=False)
    is_verify = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()

    class Meta:
        db_table = "apts_otps"
        indexes = [
            models.Index(fields=['admin_user']),  # correct field name
        ]

    def is_expired(self):
        return timezone.now() > self.expires_at

    def mark_used(self):
        self.is_used = True
        self.save()

class Registrations(models.Model):
    rider_id = models.IntegerField()
    regfrom = models.CharField(db_column='regFrom', max_length=45)  # Field name made lowercase.
    cenergy_id = models.CharField(max_length=45)
    teamname = models.CharField(db_column='teamName', max_length=80)  # Field name made lowercase.
    challengeid = models.CharField(db_column='challengeID', max_length=20)  # Field name made lowercase.
    teamid = models.IntegerField(db_column='teamID')  # Field name made lowercase.
    displayname = models.CharField(db_column='displayName', max_length=60)  # Field name made lowercase.
    firstname = models.CharField(db_column='firstName', max_length=30)  # Field name made lowercase.
    lastname = models.CharField(db_column='lastName', max_length=30)  # Field name made lowercase.
    country = models.CharField(max_length=40)
    leaguemanager = models.CharField(max_length=40)
    countrycode = models.CharField(db_column='countryCode', max_length=7)  # Field name made lowercase.
    mobilenumber = models.CharField(db_column='mobileNumber', max_length=15)  # Field name made lowercase.
    domainid = models.CharField(db_column='domainID', max_length=20, blank=True, null=True)  # Field name made lowercase.
    organization = models.CharField(max_length=100)
    orgshortname = models.CharField(db_column='orgShortname', max_length=45, blank=True, null=True)  # Field name made lowercase.
    emailid = models.CharField(db_column='emailID', max_length=100)  # Field name made lowercase.
    location = models.CharField(max_length=50, blank=True, null=True)
    option1 = models.CharField(max_length=100)
    option2 = models.CharField(max_length=100)
    option3 = models.CharField(max_length=100, blank=True, null=True)
    registered_as = models.CharField(max_length=70)
    bcd = models.CharField(max_length=30)
    section = models.CharField(max_length=30)
    category = models.CharField(max_length=50)
    registered_type = models.CharField(db_column='registered_Type', max_length=45)  # Field name made lowercase.
    tokenid = models.TextField(db_column='tokenID', blank=True, null=True)  # Field name made lowercase.
    uuid = models.CharField(max_length=100, blank=True, null=True)
    os = models.CharField(max_length=50, blank=True, null=True)
    status = models.IntegerField()
    createddate = models.DateTimeField(db_column='createdDate')  # Field name made lowercase.
    updateddate = models.DateTimeField(db_column='updatedDate')  # Field name made lowercase.
    bibnumber = models.CharField(db_column='bibNumber', max_length=45)  # Field name made lowercase.
    profileurl = models.CharField(db_column='profileUrl', max_length=500)  # Field name made lowercase.
    usertype = models.CharField(db_column='userType', max_length=45)  # Field name made lowercase.
    stravaauthcode = models.CharField(db_column='stravaAuthCode', max_length=100)  # Field name made lowercase.
    workdays = models.CharField(db_column='workDays', max_length=100, blank=True, null=True)  # Field name made lowercase.
    starttime = models.CharField(db_column='startTime', max_length=100, blank=True, null=True)  # Field name made lowercase.
    endtime = models.CharField(db_column='endTime', max_length=100, blank=True, null=True)  # Field name made lowercase.
    shift = models.CharField(max_length=45, blank=True, null=True)
    cbtokenid = models.TextField(db_column='cbtokenID', blank=True, null=True)  # Field name made lowercase.
    cbos = models.CharField(max_length=45, blank=True, null=True)
    package = models.CharField(max_length=100, blank=True, null=True)
    referby = models.CharField(db_column='referBy', max_length=45, blank=True, null=True)  # Field name made lowercase.
    parentid = models.CharField(db_column='parentID', max_length=45, blank=True, null=True)  # Field name made lowercase.
    whichapp = models.CharField(db_column='whichApp', max_length=45, blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'registrations'


class Profile(models.Model):
    rider_id = models.IntegerField()
    mobilenumber = models.CharField(db_column='mobileNumber', max_length=15)  # Field name made lowercase.
    gender = models.CharField(max_length=30)
    dob = models.DateField(blank=True,null=True)
    weight = models.CharField(max_length=10)
    height = models.CharField(max_length=20)
    emailid = models.CharField(db_column='emailID', max_length=100)  # Field name made lowercase.
    country = models.CharField(max_length=30)
    state = models.CharField(max_length=20)
    district = models.CharField(max_length=50, blank=True, null=True)
    taluk = models.CharField(max_length=50, blank=True, null=True)
    city = models.CharField(max_length=20)
    othercity = models.CharField(db_column='otherCity', max_length=60, blank=True, null=True)  # Field name made lowercase.
    pincode = models.CharField(max_length=45)
    address = models.CharField(max_length=1500, blank=True, null=True)
    bmibefore = models.CharField(db_column='bmiBefore', max_length=250)  # Field name made lowercase.
    profilebefore = models.CharField(db_column='profileBefore', max_length=250)  # Field name made lowercase.
    bmiafter = models.CharField(db_column='bmiAfter', max_length=100, blank=True, null=True)  # Field name made lowercase.
    profileafter = models.CharField(db_column='profileAfter', max_length=250)  # Field name made lowercase.
    bmibeforedate = models.DateField(db_column='bmiBeforeDate')  # Field name made lowercase.
    bmiafterdate = models.DateField(db_column='bmiAfterDate')  # Field name made lowercase.
    building = models.CharField(max_length=100)
    community = models.CharField(max_length=100)
    upiid = models.CharField(db_column='UPIID', max_length=45)  # Field name made lowercase.
    pan = models.CharField(db_column='PAN', max_length=100, blank=True, null=True)  # Field name made lowercase.
    intervaltime = models.IntegerField(db_column='intervalTime')  # Field name made lowercase.
    currentdate = models.DateTimeField(db_column='currentDate')  # Field name made lowercase.
    status = models.IntegerField()
    accesstype = models.CharField(db_column='accessType', max_length=10)  # Field name made lowercase.
    levelhide = models.CharField(db_column='levelHide', max_length=45)  # Field name made lowercase.
    syncopt = models.CharField(db_column='syncOpt', max_length=45)  # Field name made lowercase.
    device = models.CharField(max_length=45)
    tshirtsize = models.CharField(db_column='tshirtSize', max_length=45, blank=True, null=True)  # Field name made lowercase.
    jerseysize = models.CharField(db_column='jerseySize', max_length=45)  # Field name made lowercase.
    shortsize = models.CharField(db_column='shortSize', max_length=45)  # Field name made lowercase.
    lcteam = models.IntegerField(db_column='lcTeam', blank=True, null=True)  # Field name made lowercase.
    agegroup = models.CharField(db_column='ageGroup', max_length=45, blank=True, null=True)  # Field name made lowercase.
    location = models.CharField(max_length=55, blank=True, null=True)
    medicalnote = models.TextField(db_column='medicalNote', blank=True, null=True)  # Field name made lowercase.
    lichessid = models.CharField(db_column='lichessID', max_length=50)  # Field name made lowercase.
    empid = models.CharField(db_column='empID', max_length=50, blank=True, null=True)  # Field name made lowercase.
    pannumber = models.CharField(db_column='panNumber', max_length=45, blank=True, null=True)  # Field name made lowercase.
    nationality = models.CharField(max_length=45, blank=True, null=True)
    marital_status = models.CharField(max_length=45, blank=True, null=True)
    parental_status = models.CharField(max_length=45, blank=True, null=True)
    weddinganniversary = models.DateField(db_column='weddingAnniversary', blank=True, null=True)  # Field name made lowercase.
    lifeevent_weddingstatus = models.IntegerField(db_column='lifeEvent_weddingStatus', blank=True, null=True)  # Field name made lowercase.
    workanniversary = models.DateField(db_column='workAnniversary', blank=True, null=True)  # Field name made lowercase.
    lifeevent_workannstatus = models.IntegerField(db_column='lifeEvent_workAnnStatus', blank=True, null=True)  # Field name made lowercase.
    lifeevent_birthdaystatus = models.IntegerField(db_column='lifeEvent_birthdayStatus', blank=True, null=True)  # Field name made lowercase.
    option1 = models.CharField(max_length=100, blank=True, null=True)
    option2 = models.CharField(max_length=100, blank=True, null=True)
    option3 = models.CharField(max_length=100, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'profile'

    
class StudentProfile(models.Model):
    id = models.AutoField(primary_key=True)
    rider_id = models.ForeignKey(
        Registrations, db_column="rider_id", on_delete=models.SET_NULL, null=True
    )
    usn = models.CharField(max_length=50)
    id_college = models.ForeignKey(
        College, db_column="id_college", on_delete=models.SET_NULL, null=True
    )

    id_department = models.ForeignKey(
        Department,
        on_delete=models.CASCADE,
        db_column='id_department'
    )

    admitted_year = models.IntegerField(null=True, blank=True)
    semester = models.IntegerField(null=True, blank=True)

    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    id_mentor = models.IntegerField(default=0)
    class Meta:
        db_table = 'apts_students'


class AssignStudentMentor(models.Model):
    id_assign_mentor = models.AutoField(primary_key=True)

    # FK to Admin Users (mentor)
    id_adminuser = models.ForeignKey(
        AdminUsers,
        db_column="id_adminuser",
        on_delete=models.SET_NULL,
        null=True,
        related_name="assigned_mentees"
    )
    id_student = models.ForeignKey(
        StudentProfile,
        db_column="id_student",
        on_delete=models.SET_NULL,
        null=True,
        related_name="mentor_assignments"
    )

   
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)

    # Timestamps
    createddate = models.DateTimeField(auto_now_add=True)
    updateddate = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "apts_assignstudentmentor"
        verbose_name = "Assigned Mentor"
        verbose_name_plural = "Assigned Mentors"




class Challenges150(models.Model):
    challengeid = models.CharField(db_column='challengeID', max_length=40)  # Field name made lowercase.
    ridename = models.CharField(db_column='rideName', max_length=50)  # Field name made lowercase.
    category = models.CharField(max_length=45)
    categorytype = models.CharField(max_length=100)
    activitycategory = models.CharField(db_column='activityCategory', max_length=45)  # Field name made lowercase.
    sporttype = models.CharField(db_column='sportType', max_length=45)  # Field name made lowercase.
    tabsorder = models.CharField(db_column='tabsOrder', max_length=170)  # Field name made lowercase.
    tileorder = models.IntegerField(db_column='tileOrder')  # Field name made lowercase.
    masterleague = models.CharField(db_column='masterLeague', max_length=45, blank=True)  # Field name made lowercase.
    date = models.DateTimeField()
    starteddate = models.CharField(db_column='startedDate', max_length=45)  # Field name made lowercase.
    enddate = models.CharField(db_column='endDate', max_length=45)  # Field name made lowercase.
    assignchalleges = models.IntegerField(db_column='assignChalleges')  # Field name made lowercase.
    status = models.IntegerField()
    finished = models.IntegerField()
    fotolityontimeline = models.IntegerField(db_column='fotolityONTimeline')  # Field name made lowercase.
    videofeedontimeline = models.IntegerField(db_column='videoFeedONTimeline', blank=True)  # Field name made lowercase.
    ridelogo = models.CharField(db_column='rideLogo', max_length=250)  # Field name made lowercase.
    ridebanner = models.TextField(db_column='rideBanner', blank=True)  # Field name made lowercase.
    about = models.TextField(blank=True)
    challengeinfo = models.CharField(db_column='challengeInfo', max_length=500, blank=True)  # Field name made lowercase.
    invitetext = models.TextField(blank=True)
    rewards = models.CharField(max_length=500, blank=True)
    header = models.CharField(max_length=100, blank=True)
    tabheader = models.CharField(max_length=100, blank=True)
    countdowntime = models.CharField(max_length=50, blank=True)
    feedbackurl = models.CharField(max_length=150, blank=True)
    eventtype = models.CharField(db_column='eventType', max_length=50, db_comment='if type is Private it will goes to payment and public goes to direct join.')  # Field name made lowercase.
    eventtypes = models.CharField(max_length=45, blank=True)
    event_category = models.CharField(db_column='event_category', max_length=255, blank=True)
    totalamount = models.CharField(db_column='totalAmount', max_length=50)  # Field name made lowercase.
    amountrised = models.CharField(db_column='amountRised', max_length=50)  # Field name made lowercase.
    menuitems = models.CharField(max_length=500, blank=True)
    challengeinfobuttons = models.CharField(max_length=500, blank=True)
    challengeinfobuttonstwo = models.CharField(max_length=500, blank=True)
    leaderboard = models.CharField(max_length=20, blank=True)
    promo = models.CharField(max_length=10, blank=True)
    filter = models.CharField(max_length=20)
    popup = models.CharField(db_column='popUp', max_length=500)  # Field name made lowercase.
    amount = models.CharField(max_length=10)
    donationcard = models.IntegerField(db_column='donationCard', blank=True)  # Field name made lowercase.
    milestonecard = models.IntegerField(db_column='milestoneCard', blank=True)  # Field name made lowercase.
    teamsize = models.CharField(db_column='teamSize', max_length=5)  # Field name made lowercase.
    city = models.CharField(max_length=45, blank=True)
    weburl = models.CharField(db_column='webURL', max_length=250, blank=True)  # Field name made lowercase.
    mcardcreatives = models.TextField(db_column='mcardCreatives', blank=True)  # Field name made lowercase.
    dcardcreatives = models.TextField(db_column='dcardCreatives', blank=True)  # Field name made lowercase.
    subtile = models.IntegerField(db_column='subTile', blank=True)  # Field name made lowercase.
    leaguemanagers = models.CharField(db_column='leagueManagers', max_length=45, blank=True)  # Field name made lowercase.
    juryenable = models.IntegerField(db_column='juryEnable', blank=True)  # Field name made lowercase.
    whichapp = models.CharField(max_length=45, blank=True)
    searchable = models.IntegerField(blank=True)
    enableexitleague = models.IntegerField(db_column='enableExitLeague', blank=True)  # Field name made lowercase.
    privatemode = models.IntegerField(db_column='privateMode', blank=True)  # Field name made lowercase.
    title = models.IntegerField(blank=True)
    event_category = models.CharField(max_length=255, blank=True)
    class Meta:
        managed = False
        db_table = 'challenges150'




class Mychallenges(models.Model):
    rider_id = models.IntegerField()
    challengeid = models.CharField(db_column='challengeID', max_length=45)  # Field name made lowercase.
    favourite = models.IntegerField()
    joindate = models.DateTimeField(db_column='joinDate')  # Field name made lowercase.
    paymentmode = models.CharField(db_column='paymentMode', max_length=20)  # Field name made lowercase.
    challengestatus = models.IntegerField(db_column='challengeStatus')  # Field name made lowercase.
    status = models.IntegerField()
    regvia = models.CharField(db_column='regVia', max_length=10)  # Field name made lowercase.
    target = models.CharField(max_length=10)
    amount = models.FloatField(blank=True, null=True)
    donationamount = models.CharField(db_column='donationAmount', max_length=45, blank=True, null=True)  # Field name made lowercase.
    groupid = models.CharField(db_column='GroupID', max_length=45, blank=True, null=True)  # Field name made lowercase.
    promocode = models.CharField(max_length=45, blank=True, null=True)
    remarks = models.CharField(max_length=45, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'mychallenges'




class Leaguechallenges(models.Model):
    eventid = models.CharField(db_column='eventID', max_length=15, blank=True, null=True)  # Field name made lowercase.
    organization = models.CharField(max_length=45)
    activitymode = models.CharField(db_column='activityMode', max_length=15, blank=True, null=True)  # Field name made lowercase.
    category = models.CharField(max_length=45, blank=True, null=True)
    mintarget = models.CharField(db_column='minTarget', max_length=45, blank=True, null=True)  # Field name made lowercase.
    target = models.CharField(max_length=10, blank=True, null=True)
    startdate = models.DateTimeField(db_column='startDate', blank=True, null=True)  # Field name made lowercase.
    enddate = models.DateTimeField(db_column='endDate', blank=True, null=True)  # Field name made lowercase.
    certificate = models.CharField(max_length=250, blank=True, null=True)
    status = models.IntegerField(blank=True, null=True)
    createddate = models.DateTimeField(db_column='createdDate', blank=True, null=True)  # Field name made lowercase.
    medal = models.CharField(max_length=250, blank=True, null=True)
    milestonecard = models.CharField(db_column='milestoneCard', max_length=250, blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'leagueChallenges'


class Leagueconfiguration(models.Model):
    leagueid = models.CharField(db_column='leagueID', max_length=500, blank=True, null=True)  # Field name made lowercase.
    leaguename = models.CharField(db_column='leagueName', max_length=250, blank=True, null=True)  # Field name made lowercase.
    leagueshortname = models.CharField(db_column='leagueShortName', max_length=150, blank=True, null=True)  # Field name made lowercase.
    activitymode = models.CharField(db_column='activityMode', max_length=200, blank=True, null=True)  # Field name made lowercase.
    xpaastemplateid = models.IntegerField(db_column='xPaasTemplateID', blank=True, null=True)  # Field name made lowercase.
    invitationcode = models.CharField(db_column='invitationCode', max_length=50, blank=True, null=True)  # Field name made lowercase.
    paidleague = models.IntegerField(db_column='paidLeague', blank=True, null=True)  # Field name made lowercase.
    currency = models.CharField(max_length=45, blank=True, null=True)
    joiningfee = models.IntegerField(db_column='joiningFee', blank=True, null=True)  # Field name made lowercase.
    donations = models.IntegerField(blank=True, null=True)
    challenges = models.CharField(max_length=250, blank=True, null=True)
    goal = models.CharField(max_length=45, blank=True, null=True)
    format = models.CharField(max_length=45, blank=True, null=True)
    teamoption = models.IntegerField(db_column='teamOption', blank=True, null=True)  # Field name made lowercase.
    teamsize = models.IntegerField(db_column='teamSize', blank=True, null=True)  # Field name made lowercase.
    ecertificate = models.IntegerField(db_column='eCertificate', blank=True, null=True)  # Field name made lowercase.
    emedal = models.IntegerField(db_column='eMedal', blank=True, null=True)  # Field name made lowercase.
    milestonecard = models.IntegerField(db_column='milestoneCard', blank=True, null=True)  # Field name made lowercase.
    ngoname = models.CharField(db_column='ngoName', max_length=200, blank=True, null=True)  # Field name made lowercase.
    slidercard = models.IntegerField(db_column='sliderCard', blank=True, null=True)  # Field name made lowercase.
    rewards = models.IntegerField(blank=True, null=True)
    rewardoptions = models.CharField(db_column='rewardOptions', max_length=250, blank=True, null=True)  # Field name made lowercase.
    gametime = models.DateTimeField(db_column='gameTime', blank=True, null=True)  # Field name made lowercase.
    createdby = models.IntegerField(db_column='createdBy', blank=True, null=True)  # Field name made lowercase.
    createdon = models.DateTimeField(db_column='createdOn', blank=True, null=True)  # Field name made lowercase.
    status = models.IntegerField(blank=True, null=True)
    option1 = models.CharField(max_length=200, blank=True, null=True)
    option2 = models.CharField(max_length=200, blank=True, null=True)
    option3 = models.CharField(max_length=200, blank=True, null=True)
    option4 = models.CharField(max_length=45, blank=True, null=True)
    option5 = models.CharField(max_length=45, blank=True, null=True)
    startdate = models.DateTimeField(db_column='startDate', blank=True, null=True)  # Field name made lowercase.
    enddate = models.DateTimeField(db_column='endDate', blank=True, null=True)  # Field name made lowercase.
    template = models.IntegerField(blank=True, null=True)
    targetunit = models.CharField(db_column='targetUnit', max_length=45, blank=True, null=True)  # Field name made lowercase.
    password = models.CharField(max_length=45, blank=True, null=True)
    agenda = models.TextField(blank=True, null=True)
    maplink = models.CharField(db_column='mapLink', max_length=500, blank=True, null=True)  # Field name made lowercase.
    location = models.CharField(max_length=100, blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    event_category = models.CharField(max_length=100, blank=True, null=True)
    organizeremails = models.CharField(db_column='organizerEmails', max_length=500, blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'leagueConfiguration'



class Departments(models.Model):
    eventid = models.CharField(db_column='eventID', max_length=45, default='')  # Field name made lowercase.
    departmentid = models.CharField(db_column='departmentID', max_length=45, default='')  # Field name made lowercase.
    status = models.IntegerField(blank=True, null=True)
    name = models.CharField(max_length=100, default='')
    category = models.CharField(max_length=50, default='')
    gametypecategory = models.CharField(db_column='gameTypeCategory', max_length=65, default='')  # Field name made lowercase.
    activity = models.CharField(max_length=200, default='')
    activitybased = models.CharField(db_column='activityBased', max_length=45, default='')  # Field name made lowercase.
    tabsheader = models.CharField(db_column='tabsHeader', max_length=100 , default='')  # Field name made lowercase.
    header = models.CharField(max_length=150, default='')
    challengenames = models.CharField(db_column='challengeNames', max_length=250, default='', db_comment='for stair climbing leaderboard ')  # Field name made lowercase.
    weburl = models.CharField(db_column='webUrl', default='', max_length=200)  # Field name made lowercase.
    imageurl = models.CharField(db_column='imageUrl',max_length=200, default='')  # Field name made lowercase.
   
    alertmessage = models.TextField(db_column='alertMessage', default='')  # Field name made lowercase.
    successmessage = models.TextField(db_column='successMessage', default='')  # Field name made lowercase.
    failuremessage = models.TextField(db_column='failureMessage', default='')  # Field name made lowercase.
    listorder = models.IntegerField(db_column='listOrder', default='')  # Field name made lowercase.
    newimageurl = models.CharField(db_column='newImageUrl', max_length=250, default='')  # Field name made lowercase.
   
    statedate = models.DateTimeField(null=True, blank=True)
    enddate = models.DateTimeField(null=True, blank=True)
    enabledtime = models.DateTimeField(null=True, blank=True)
    disabledtime = models.DateTimeField(null=True, blank=True)
    title = models.CharField(max_length=100, blank=True, default='')
    visibilitytype = models.IntegerField(db_column='visibilityType',null=True, blank=True, default='1')  # Field name made lowercase.
    datefilter = models.IntegerField(db_column='dateFilter',null=True, blank=True, default='0')  # Field name made lowercase.
    melangereport = models.IntegerField(db_column='melangeReport',null=True, blank=True, default='0')  # Field name made lowercase.
    reporttable = models.CharField(db_column='reportTable', max_length=100,null=True, blank=True, default='0')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'departments'




class One50Activites(models.Model):

    id = models.AutoField(primary_key=True)  # ✅ Explicit PK

    challengeid = models.CharField(db_column='challengeID', max_length=45)
    teamid = models.IntegerField(db_column='teamID')
    activityid = models.BigIntegerField(db_column='activityID', blank=True, null=True)
    rider_id = models.IntegerField()
    aiflag = models.IntegerField(db_column='aiFlag')
    speed = models.CharField(max_length=20)
    avgspeed = models.CharField(max_length=20)
    mavgspeed = models.FloatField()
    distance = models.CharField(max_length=10)
    stardistance = models.CharField(db_column='starDistance', max_length=10)
    activitymode = models.CharField(db_column='activityMode', max_length=30)
    timelinecardtype = models.CharField(db_column='timelineCardType', max_length=45)
    activitybased = models.CharField(db_column='activityBased', max_length=200)
    activitysubmode = models.CharField(db_column='activitySubMode', max_length=45)
    elapsedtime = models.CharField(db_column='elapsedTime', max_length=20)
    movingtime = models.CharField(db_column='movingTime', max_length=20)
    pace = models.CharField(max_length=45)
    sets = models.CharField(max_length=45)
    pedocount = models.CharField(db_column='pedoCount', max_length=45)
    status = models.IntegerField()
    starteddate = models.CharField(db_column='startedDate', max_length=100)
    enddate = models.CharField(db_column='endDate', max_length=100)
    activitydate = models.DateTimeField(db_column='activityDate')
    actualdate = models.DateTimeField(db_column='actualDate')
    deviceinfo = models.CharField(db_column='deviceInfo', max_length=150)
    uuid = models.CharField(max_length=150)
    remarks = models.TextField()
    accesstype = models.CharField(db_column='accessType', max_length=45)
    maprestrict = models.CharField(db_column='mapRestrict', max_length=10)
    datarestrict = models.CharField(db_column='dataRestrict', max_length=10)
    description = models.TextField(db_collation='utf8mb4_unicode_ci')
    activityname = models.CharField(
        db_column='activityName',
        max_length=200,
        db_collation='utf8mb4_unicode_ci',
        blank=True,
        null=True
    )
    cadence = models.CharField(max_length=45)
    avgcadence = models.CharField(db_column='avgCadence', max_length=45)
    recordedby = models.CharField(db_column='recordedBy', max_length=45)
    filepath = models.CharField(max_length=500)
    activityimage = models.TextField(db_column='activityImage')
    oppriderid = models.IntegerField(db_column='oppRiderID', blank=True)
    goals = models.CharField(max_length=45, blank=True)
    moves = models.CharField(max_length=45, blank=True)
    matchid = models.IntegerField(db_column='matchID', blank=True)
    analysis = models.TextField()
    analysisduration = models.TextField(db_column='analysisDuration', blank=True)
    analysisdistance = models.TextField(db_column='analysisDistance', blank=True)
    analysisspeed = models.TextField(db_column='analysisSpeed', blank=True)
    analysistime = models.TextField(db_column='analysisTime', blank=True)
    deviceriderid = models.IntegerField(db_column='deviceRiderID', blank=True)
    lats = models.CharField(max_length=100, blank=True)
    longs = models.CharField(max_length=100, blank=True)
    adjusteddata = models.CharField(db_column='adjustedData', max_length=10, blank=True, null=True)
    appversion = models.CharField(db_column='appVersion', max_length=45)
    visibilitytype = models.CharField(db_column='visibilityType', max_length=45)
    weburl = models.CharField(db_column='webUrl', max_length=250)
    leaderboard = models.CharField(max_length=45)
    claimed = models.IntegerField(blank=True, null=True)
    stravaactivityid = models.CharField(db_column='stravaActivityID', max_length=45, blank=True, null=True)
    start_latlng = models.CharField(max_length=45, blank=True, null=True)
    end_latlng = models.CharField(max_length=45, blank=True, null=True)
    elevation_gain = models.CharField(max_length=45, blank=True, null=True)
    polyline = models.TextField(blank=True, null=True)
    verifyimage = models.CharField(db_column='verifyImage', max_length=200, blank=True, null=True)
    synctype = models.CharField(db_column='syncType', max_length=45)
    matchresult = models.CharField(db_column='matchResult', max_length=100)
    rounds = models.CharField(max_length=5)
    myscore = models.CharField(db_column='myScore', max_length=5)
    oppscore = models.CharField(db_column='oppScore', max_length=5)
    summaryid = models.IntegerField(db_column='summaryId', blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'one50activites'


class Agentica2Registrations(models.Model):

    id = models.BigAutoField(primary_key=True)

    team_id = models.CharField(max_length=50, null=True, blank=True)

    rider_id = models.IntegerField(default=0)

    team_name = models.CharField(max_length=255, null=True, blank=True)

    candidate_role = models.CharField(max_length=50, null=True, blank=True)

    candidate_name = models.CharField(max_length=255, null=True, blank=True)

    candidate_email = models.CharField(max_length=255, null=True, blank=True)

    candidate_mobile = models.CharField(max_length=20, null=True, blank=True)

    gender = models.CharField(max_length=10, null=True, blank=True)

    location = models.CharField(max_length=255, null=True, blank=True)

    user_type = models.CharField(max_length=100, null=True, blank=True)

    domain = models.CharField(max_length=100, null=True, blank=True)

    course = models.CharField(max_length=255, null=True, blank=True)

    specialization = models.CharField(max_length=255, null=True, blank=True)

    course_type = models.CharField(max_length=50, null=True, blank=True)

    course_duration = models.IntegerField(null=True, blank=True)

    class_grade = models.CharField(max_length=50, null=True, blank=True)

    year_of_graduation = models.IntegerField(null=True, blank=True)

    organisation = models.CharField(max_length=255, null=True, blank=True)

    registration_time = models.CharField(max_length=55, null=True, blank=True)

    differently_abled = models.CharField(max_length=20, null=True, blank=True)

    work_experience = models.CharField(max_length=50, null=True, blank=True)

    reg_status = models.CharField(max_length=50, null=True, blank=True)

    ref_code = models.CharField(max_length=50, null=True, blank=True)

    resume = models.TextField(null=True, blank=True)

    update_status = models.IntegerField(default=0)

    class Meta:
        db_table = "agentica2_registrations"
        managed = False   # since table already exists


class TileAccess(models.Model):
    id = models.AutoField(primary_key=True)
    riderID = models.IntegerField(null=True, blank=True)
    eventID = models.CharField(max_length=40, null=True, blank=True)
    departmentID = models.CharField(max_length=40, null=True, blank=True)
    status = models.IntegerField(null=True, blank=True)
    createdDate = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'tileAccess'   # 🔥 Important (same table name)
        managed = False          # 🔥 Because table already exists

    def __str__(self):
        return f"{self.riderID} - {self.eventID}"