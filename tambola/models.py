"""
tambola/models.py

Read-only proxy models for the Tambola game tables.
managed=False — tables live in the existing MySQL DB.
"""

from django.db import models


class TambolaGames(models.Model):
    """Maps to the existing `tambolaGames` table."""
    gameID      = models.AutoField(primary_key=True)
    challengeID = models.CharField(max_length=100)
    status      = models.IntegerField(default=1)
    createdDate = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed  = False
        db_table = "tambolaGames"

    def __str__(self):
        return f"Game {self.gameID} – {self.challengeID}"


class TambolaTickets(models.Model):
    """Maps to the existing `tambolaTickets` table."""
    ticketID = models.AutoField(primary_key=True)
    riderID  = models.IntegerField()
    gameID   = models.IntegerField()
    row1     = models.CharField(max_length=200)
    row2     = models.CharField(max_length=200)
    row3     = models.CharField(max_length=200)
    status   = models.IntegerField(default=1)   # 1=active, 3=exited

    class Meta:
        managed  = False
        db_table = "tambolaTickets"

    def __str__(self):
        return f"Ticket {self.ticketID} – Rider {self.riderID}"


class TambolaCapturedStrikes(models.Model):
    """Maps to the existing `tambolaCapturedStrikes` table."""
    id           = models.AutoField(primary_key=True)
    challengeID  = models.CharField(max_length=100)
    gameID       = models.IntegerField()
    riderID      = models.IntegerField()
    ticketID     = models.IntegerField()
    rowID        = models.CharField(max_length=10, blank=True)
    struckValue  = models.IntegerField()
    status       = models.IntegerField(default=1)
    createdDate  = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed  = False
        db_table = "tambolaCapturedStrikes"


class TambolaWinners(models.Model):
    """Maps to the existing `tambolaWinners` table."""
    id             = models.AutoField(primary_key=True)
    gameID         = models.IntegerField()
    ticketID       = models.IntegerField()
    riderID        = models.IntegerField()
    winningPointID = models.CharField(max_length=20)   # JD5, FHOUSE, TROW, MROW, BROW, QCORN
    status         = models.IntegerField(default=1)
    createdDate    = models.DateTimeField(blank=True, null=True)
    claimCardID    = models.CharField(max_length=200, blank=True)

    class Meta:
        managed  = False
        db_table = "tambolaWinners"


class TambolaNumCalled(models.Model):
    """Maps to the existing `tambolaNumCalled` table."""
    id          = models.AutoField(primary_key=True)
    challengeID = models.CharField(max_length=100)
    gameID      = models.IntegerField()
    randNum     = models.IntegerField()
    status      = models.IntegerField(default=1)
    createdDate = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed  = False
        db_table = "tambolaNumCalled"
