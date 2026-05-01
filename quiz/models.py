"""
quiz/models.py

Read-only proxy models for the Quiz tables.
managed=False — tables live in the existing MySQL DB.
"""

from django.db import models


class QuizConditions(models.Model):
    """Maps to the existing `quizConditions` table."""
    id         = models.AutoField(primary_key=True)
    eventID    = models.CharField(max_length=100)
    category   = models.CharField(max_length=50)   # 'open' | others
    status     = models.IntegerField(default=1)

    class Meta:
        managed  = False
        db_table = "quizConditions"

    def __str__(self):
        return f"{self.eventID} ({self.category})"


class Quiz(models.Model):
    """Maps to the existing `quiz` table."""
    questionID      = models.AutoField(primary_key=True)
    eventID         = models.CharField(max_length=100)
    departmentID    = models.CharField(max_length=100, blank=True)
    questionContent = models.TextField()
    option1         = models.CharField(max_length=500, blank=True)
    option2         = models.CharField(max_length=500, blank=True)
    option3         = models.CharField(max_length=500, blank=True)
    option4         = models.CharField(max_length=500, blank=True)
    quesType        = models.CharField(max_length=50, blank=True)
    timer           = models.IntegerField(default=0)
    enableDateTime  = models.DateTimeField(blank=True, null=True)
    disableDateTime = models.DateTimeField(blank=True, null=True)
    status          = models.IntegerField(default=1)

    class Meta:
        managed  = False
        db_table = "quiz"

    def __str__(self):
        return f"Q{self.questionID}: {self.questionContent[:50]}"


class QuizPoints(models.Model):
    """Maps to the existing `quizPoints` table — tracks answered questions."""
    id          = models.AutoField(primary_key=True)
    riderID     = models.IntegerField()
    eventID     = models.CharField(max_length=100)
    departmentID = models.CharField(max_length=100, blank=True)
    questionID  = models.IntegerField()
    status      = models.IntegerField(default=1)
    created_date = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed  = False
        db_table = "quizPoints"
