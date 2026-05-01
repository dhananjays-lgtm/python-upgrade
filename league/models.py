"""
league/models.py

Read-only proxy models for the legacy tables used by the league listing screen.
All tables are managed=False (they live in the existing MySQL DB).
"""

from django.db import models


class Challenges150(models.Model):
    """Maps to the existing challenges150 table."""
    id               = models.AutoField(primary_key=True)
    challengeid      = models.CharField(db_column='challengeID', max_length=40)
    ridename         = models.CharField(db_column='rideName', max_length=50)
    category         = models.CharField(max_length=45)
    categorytype     = models.CharField(max_length=100)
    activitycategory = models.CharField(db_column='activityCategory', max_length=45)
    sporttype        = models.CharField(db_column='sportType', max_length=45)
    tabsorder        = models.CharField(db_column='tabsOrder', max_length=170)
    tileorder        = models.IntegerField(db_column='tileOrder')
    date             = models.DateTimeField()
    assignchalleges  = models.IntegerField(db_column='assignChalleges')
    status           = models.IntegerField()
    finished         = models.IntegerField()
    ridelogo         = models.CharField(db_column='rideLogo', max_length=250)
    ridebanner       = models.TextField(db_column='rideBanner', blank=True)
    about            = models.TextField(blank=True)
    challengeinfo    = models.CharField(db_column='challengeInfo', max_length=500, blank=True)
    invitetext       = models.TextField(db_column='inviteText', blank=True)
    rewards          = models.CharField(max_length=500, blank=True)
    header           = models.CharField(max_length=100, blank=True)
    tabheader        = models.CharField(db_column='tabHeader', max_length=100, blank=True)
    countdowntime    = models.CharField(db_column='countdownTime', max_length=50, blank=True)
    feedbackurl      = models.CharField(db_column='feedbackURL', max_length=150, blank=True)
    eventtype        = models.CharField(db_column='eventType', max_length=50, blank=True)
    eventtypes       = models.CharField(db_column='eventTypes', max_length=45, blank=True)
    totalamount      = models.CharField(db_column='totalAmount', max_length=50)
    amountrised      = models.CharField(db_column='amountRised', max_length=50)
    menuitems        = models.CharField(db_column='menuItems', max_length=500, blank=True)
    challengeinfobuttons     = models.CharField(db_column='challengeInfoButtons', max_length=500, blank=True)
    challengeinfobuttonstwo  = models.CharField(db_column='challengeInfoButtonsTwo', max_length=500, blank=True)
    leaderboard      = models.CharField(max_length=20, blank=True)
    promo            = models.CharField(max_length=10, blank=True)
    filter           = models.CharField(max_length=20)
    popup            = models.CharField(db_column='popUp', max_length=500)
    amount           = models.CharField(max_length=10)
    weburl           = models.CharField(db_column='webURL', max_length=250, blank=True)
    subtile          = models.IntegerField(db_column='subTile', blank=True, null=True)
    whichapp         = models.CharField(max_length=45, blank=True)

    class Meta:
        managed  = False
        db_table = 'challenges150'

    def __str__(self):
        return self.challengeid


class MyChallenges(models.Model):
    """Maps to the existing mychallenges table."""
    id           = models.AutoField(primary_key=True)
    rider_id     = models.IntegerField()
    challengeid  = models.CharField(db_column='challengeID', max_length=45)
    joindate     = models.DateTimeField(db_column='joinDate')
    paymentmode  = models.CharField(db_column='paymentMode', max_length=20)
    status       = models.IntegerField()

    class Meta:
        managed  = False
        db_table = 'mychallenges'


class Banners(models.Model):
    """Maps to the existing banners table."""
    id           = models.AutoField(primary_key=True)
    eventid      = models.CharField(db_column='eventID', max_length=45)
    bannername   = models.CharField(db_column='bannerName', max_length=200)
    image        = models.CharField(max_length=500)
    created_date = models.DateTimeField()
    status       = models.IntegerField()
    country      = models.CharField(max_length=45, blank=True)
    type         = models.CharField(max_length=45, blank=True)
    category     = models.CharField(max_length=45, blank=True)
    weburl       = models.CharField(db_column='webUrl', max_length=500, blank=True)
    bannerorder  = models.IntegerField(db_column='bannerOrder', default=0)
    whichapp     = models.CharField(db_column='whichApp', max_length=45, blank=True)

    class Meta:
        managed  = False
        db_table = 'banners'
