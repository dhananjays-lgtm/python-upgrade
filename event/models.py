from datetime import timezone
from django.db import models

from college.models import College

class EventCategory(models.Model):
    id = models.AutoField(primary_key=True)
    category_name = models.TextField()
    event_type = models.CharField(max_length=100, blank=True, null=True)
    # id_college = models.ForeignKey(College, on_delete=models.CASCADE, related_name='EventCategory',db_column='id_college')
    reward_points = models.IntegerField(default=0)   
    activity_min_hours = models.IntegerField(default=0)   
    activity_max_hours = models.IntegerField(default=0)   
    is_deleted = models.BooleanField(default=False)
    is_active = models.BooleanField(default=False)

    class Meta:
        db_table = "apts_event_category"
        verbose_name = "Event Category"
        verbose_name_plural = "Event Categories"

    def __str__(self):
        return self.category_name

class EventLocation(models.Model):
    """
    Model matching the actual database table structure.
    Note: This table does NOT have id_college, id_category, eventTitle, description, 
    eventVisibility, eventBanner, eventImage, facultyEmail, contactDetail columns.
    """
    id = models.AutoField(primary_key=True)
    eventTitle = models.CharField(max_length=255, blank=True, null=True)    
    description = models.CharField(max_length=255, blank=True, null=True) 
    eventID = models.CharField(max_length=45, blank=True, null=True)
    programID = models.IntegerField(blank=True, null=True)
    collegeName = models.CharField(max_length=100, blank=True, null=True)
    eventLocation = models.CharField(max_length=300, blank=True, null=True)   
    locationMap = models.TextField(blank=True, null=True)
    latitude = models.CharField(max_length=255, blank=True, null=True)   
    longitude = models.CharField(max_length=255, blank=True, null=True)   
    address = models.TextField(blank=True, null=True)
    status = models.IntegerField(blank=True, null=True)    
    category = models.CharField(max_length=45, blank=True, null=True)
    regType = models.CharField(max_length=45, blank=True, null=True)
    POC = models.CharField(max_length=45, blank=True, null=True)
    addedBy = models.CharField(max_length=45, blank=True, null=True)
    createdDate = models.DateTimeField(blank=True, null=True)
    startDate = models.DateTimeField(blank=True, null=True)
    endDate = models.DateTimeField(blank=True, null=True)
    facultyEmail = models.CharField(max_length=45, blank=True, null=True)
    contactDetail = models.CharField(max_length=45, blank=True, null=True)
    id_college = models.ForeignKey(College, on_delete=models.CASCADE, related_name='EventLocation',db_column='id_college')
    id_category = models.ForeignKey(
        EventCategory,
        on_delete=models.CASCADE,
        related_name='EventLocation',
        db_column='id_category',
        null=True,            # ← add
        blank=True            # ← add
    )
    eventBanner = models.TextField(blank=True, null=True)    
    eventImage = models.TextField(blank=True, null=True)
    parent_id = models.IntegerField(default=0)
    class Meta:
        managed = False  # Don't let Django manage this table
        db_table = "apts_event_locations"
        verbose_name = "Event Location"
        verbose_name_plural = "Event Locations"

    def __str__(self):
        return f"{self.collegeName} - {self.eventLocation}"
    
class CheckinCheckoutTimestamp(models.Model):
    id = models.AutoField(primary_key=True)
    activityID = models.CharField(max_length=85, blank=True, null=True)
    eventID = models.CharField(max_length=50, blank=True, null=True)
    departmentID = models.CharField(max_length=45, blank=True, null=True)
    riderID = models.CharField(max_length=30, blank=True, null=True)
    checkinTime = models.DateTimeField(blank=True, null=True)
    checkoutTime = models.DateTimeField(blank=True, null=True)
    duration = models.TimeField(blank=True, null=True)
    sevaKendra = models.CharField(max_length=300, blank=True, null=True)
    sevakendraID = models.BigIntegerField(blank=True, null=True)
    activityName = models.CharField(max_length=200, blank=True, null=True)
    dataType = models.CharField(max_length=100, blank=True, null=True)
    createDate = models.DateTimeField(blank=True, null=True)
    insertedBy = models.IntegerField(blank=True, null=True)
    status = models.IntegerField(blank=True, null=True)
    remarks = models.CharField(max_length=200, blank=True, null=True)
    class Meta:
        db_table = "checkinCheckoutTimestamps"
        verbose_name = "Check-in Checkout Timestamp"
        verbose_name_plural = "Check-in Checkout Timestamps"

    def __str__(self):
        return f"{self.riderID} - {self.activityName}"
    

class Adminscanactivities(models.Model):
    qrcode = models.CharField(db_column='qrCode', max_length=45, blank=True, null=True)  # Field name made lowercase.
    country = models.CharField(max_length=20)
    status = models.IntegerField(blank=True, null=True)
    eventid = models.CharField(db_column='eventID', max_length=45)  # Field name made lowercase.
    departmentid = models.CharField(db_column='departmentID', max_length=45)  # Field name made lowercase.
    departmentname = models.CharField(db_column='departmentName', max_length=100)  # Field name made lowercase.
    rsvp = models.IntegerField(blank=True, null=True)
    checkin = models.IntegerField(blank=True, null=True)
    category = models.CharField(max_length=20)
    alertmessage = models.CharField(db_column='alertMessage', max_length=100)  # Field name made lowercase.
    image = models.CharField(max_length=150)
    itemcategory = models.CharField(db_column='itemCategory', max_length=50)  # Field name made lowercase.
    stallname = models.CharField(db_column='stallName', max_length=100)  # Field name made lowercase.
    itemcount = models.IntegerField(db_column='itemCount', blank=True, null=True)  # Field name made lowercase.
    points = models.IntegerField(blank=True, null=True)
    reward = models.IntegerField(blank=True, null=True)
    successmessage = models.TextField(db_column='successMessage', blank=True, null=True)  # Field name made lowercase.
    failuremessage = models.TextField(db_column='failureMessage', blank=True, null=True)  # Field name made lowercase.
    enabledate = models.DateTimeField(db_column='enableDate', blank=True, null=True)  # Field name made lowercase.
    created_date = models.DateTimeField(blank=True, null=True)
    allowedcountries = models.CharField(db_column='allowedCountries', max_length=45, blank=True, null=True)  # Field name made lowercase.
    tailorder = models.IntegerField(db_column='tailOrder', blank=True, null=True)  # Field name made lowercase.
    url = models.TextField(blank=True, null=True)
    activity = models.CharField(max_length=45, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'adminScanActivities'



class Imagefeedsettings(models.Model):
    eventid = models.CharField(db_column='eventID', max_length=50, blank=True, null=True)  # Field name made lowercase.
    enableuploabutton = models.IntegerField(db_column='enableUploaButton', blank=True, null=True)  # Field name made lowercase.
    uploadcount = models.IntegerField(db_column='uploadCount', blank=True, null=True)  # Field name made lowercase.
    dailylimit = models.IntegerField(db_column='dailyLimit', blank=True, null=True)  # Field name made lowercase.
    eventrsvp = models.IntegerField(db_column='eventRSVP', blank=True, null=True)  # Field name made lowercase.
    enabeljury = models.IntegerField(db_column='enabelJury', blank=True, null=True)  # Field name made lowercase.
    enablevote = models.IntegerField(db_column='enableVote', blank=True, null=True)  # Field name made lowercase.
    enabletitle = models.IntegerField(db_column='enableTitle', blank=True, null=True)  # Field name made lowercase.
    uservotinglimit = models.IntegerField(db_column='userVotingLimit', blank=True, null=True)  # Field name made lowercase.
    genre = models.TextField(blank=True, null=True)
    enablehighresupload = models.IntegerField(db_column='enableHighResUpload', blank=True, null=True)  # Field name made lowercase.
    alertmessage = models.TextField(db_column='alertMessage', blank=True, null=True)  # Field name made lowercase.
    status = models.IntegerField(blank=True, null=True)
    createddate = models.DateTimeField(db_column='createdDate', blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'imageFeedSettings'



class Videofeedsettings(models.Model):
    eventid = models.CharField(db_column='eventID', max_length=50, blank=True, null=True)  # Field name made lowercase.
    enableuploabutton = models.IntegerField(db_column='enableUploaButton', blank=True, null=True)  # Field name made lowercase.
    uploadcount = models.IntegerField(db_column='uploadCount', blank=True, null=True)  # Field name made lowercase.
    dailylimit = models.IntegerField(db_column='dailyLimit', blank=True, null=True)  # Field name made lowercase.
    durationallowed = models.CharField(db_column='durationAllowed', max_length=45, blank=True, null=True)  # Field name made lowercase.
    eventrsvp = models.IntegerField(db_column='eventRSVP', blank=True, null=True)  # Field name made lowercase.
    enabeljury = models.IntegerField(db_column='enabelJury', blank=True, null=True)  # Field name made lowercase.
    enablevote = models.IntegerField(db_column='enableVote', blank=True, null=True)  # Field name made lowercase.
    enabletitle = models.IntegerField(db_column='enableTitle', blank=True, null=True)  # Field name made lowercase.
    uservotinglimit = models.IntegerField(db_column='userVotingLimit', blank=True, null=True)  # Field name made lowercase.
    genre = models.TextField(blank=True, null=True)
    enablehighresupload = models.IntegerField(db_column='enableHighResUpload', blank=True, null=True)  # Field name made lowercase.
    alertmessage = models.TextField(db_column='alertMessage', blank=True, null=True)  # Field name made lowercase.
    status = models.IntegerField(blank=True, null=True)
    createddate = models.DateTimeField(db_column='createdDate', blank=True, null=True)  # Field name made lowercase.
    label1 = models.CharField(max_length=100, blank=True, null=True)
    label2 = models.CharField(max_length=100, blank=True, null=True)
    label3 = models.CharField(max_length=100, blank=True, null=True)
    sizelimit = models.CharField(db_column='sizeLimit', max_length=45, blank=True, null=True)  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'videoFeedSettings'


class Socialmediacontent(models.Model):
    challengeid = models.CharField(db_column='challengeID', max_length=45, db_collation='latin1_swedish_ci')  # Field name made lowercase.
    departmentid = models.CharField(db_column='departmentID', max_length=45, db_collation='latin1_swedish_ci')  # Field name made lowercase.
    tile = models.CharField(max_length=20, db_collation='latin1_swedish_ci')
    sms = models.TextField(db_collation='utf8mb4_unicode_ci')
    wimage = models.CharField(db_column='wImage', max_length=250, db_collation='latin1_swedish_ci')  # Field name made lowercase.
    wtext = models.TextField(db_collation='utf8mb4_unicode_ci')
    limage = models.CharField(db_column='lImage', max_length=250, db_collation='latin1_swedish_ci')  # Field name made lowercase.
    ltext = models.TextField(db_collation='utf8mb4_unicode_ci')
    fimage = models.CharField(db_column='fImage', max_length=250, db_collation='latin1_swedish_ci')  # Field name made lowercase.
    ftext = models.TextField(db_collation='utf8mb4_unicode_ci')
    iimage = models.CharField(db_column='iImage', max_length=250, db_collation='latin1_swedish_ci')  # Field name made lowercase.
    itext = models.TextField(db_collation='utf8mb4_unicode_ci')
    timage = models.CharField(db_column='tImage', max_length=250, db_collation='latin1_swedish_ci')  # Field name made lowercase.
    ttext = models.TextField(db_collation='utf8mb4_unicode_ci')
    status = models.IntegerField()
    createddate = models.DateTimeField(db_column='createdDate')  # Field name made lowercase.

    class Meta:
        managed = False
        db_table = 'socialMediaContent'

class CampuSubTiles(models.Model):
    id = models.AutoField(primary_key=True)
    campusid = models.TextField()  # Equivalent to MySQL TEXT
    campusAdminID = models.TextField()  # TEXT field
    leagueType = models.CharField(max_length=100)  # VARCHAR(100)
    tileID = models.TextField()  # TEXT field
    status = models.IntegerField(default=1)  # tinyint(1)
    createddate = models.DateTimeField(db_column='createdDate')  # Field name made lowercase.

    class Meta:
        db_table = "campu_subtiles"
        verbose_name = "Campus Sub Tile"
        verbose_name_plural = "Campus Sub Tiles"

    def __str__(self):
        return f"{self.campusid} - {self.tileID}"
    

class Rewardwinners(models.Model):
    riderid = models.IntegerField(db_column='riderID')  # Field name made lowercase.
    privacy = models.CharField(max_length=45)
    campaignid = models.IntegerField(db_column='campaignID')  # Field name made lowercase.
    cardid = models.IntegerField(db_column='cardID')  # Field name made lowercase.
    status = models.IntegerField()
    createddate = models.DateTimeField(db_column='createdDate')  # Field name made lowercase.
    assigned = models.IntegerField(blank=True, null=True)
    claimed = models.IntegerField()
    paidstatus = models.IntegerField(db_column='paidStatus')  # Field name made lowercase.
    leaguemanager = models.CharField(db_column='leagueManager', max_length=45)  # Field name made lowercase.
    category = models.CharField(max_length=45)
    subcategory = models.CharField(db_column='subCategory', max_length=45)  # Field name made lowercase.
    challengeid = models.CharField(db_column='challengeID', max_length=45)  # Field name made lowercase.
    trophyimage = models.CharField(db_column='trophyImage', max_length=250)  # Field name made lowercase.
    medalimage = models.CharField(db_column='medalImage', max_length=250)  # Field name made lowercase.
    badges = models.CharField(max_length=250, blank=True, null=True)
    leaguechaid = models.IntegerField(db_column='leagueChaID')  # Field name made lowercase.
    runcategory = models.CharField(db_column='runCategory', max_length=45, blank=True, null=True)  # Field name made lowercase.
    message = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'rewardWinners'


class Activity(models.Model):
    id = models.AutoField(primary_key=True)
    eventID = models.CharField(max_length=100)
    bibNumber = models.CharField(max_length=100)
    departmentID = models.CharField(max_length=100)
    activity = models.CharField(max_length=45, blank=True, null=True)
    created_date = models.CharField(max_length=45)
    status = models.PositiveSmallIntegerField(default=1)
    points = models.IntegerField()
    qrCode = models.CharField(max_length=45, blank=True, null=True)
    insertedBy = models.IntegerField(blank=True, null=True)
    raffle = models.PositiveSmallIntegerField(default=0)
    donate = models.PositiveSmallIntegerField(default=0)
    lattitude = models.CharField(max_length=45, blank=True, null=True)
    longitude = models.CharField(max_length=45, blank=True, null=True)
    address = models.TextField(blank=True, null=True)

    class Meta:
        db_table = "activities"
        verbose_name = "Activity"
        verbose_name_plural = "Activities"
        indexes = [
            models.Index(fields=['bibNumber'], name='customerID'),
            models.Index(fields=['eventID']),
            models.Index(fields=['departmentID']),
        ]

    def __str__(self):
        return f"{self.bibNumber} - {self.eventID}"