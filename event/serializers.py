
from event.models import CheckinCheckoutTimestamp, EventLocation,EventCategory
from rest_framework import serializers



class EventLocationSerializer(serializers.ModelSerializer):

    class Meta:
        model = EventLocation
        fields = '__all__'

class CheckinCheckoutTimestampSerializer(serializers.ModelSerializer):
    class Meta:
        model = CheckinCheckoutTimestamp
        fields = '__all__'


class EventCategorySerializer(serializers.ModelSerializer):
    # college_name = serializers.CharField(source='id_college.college_name', read_only=True)
    class Meta:
        model = EventCategory
        fields = [
            'id',
            'category_name',
            'event_type',
            'reward_points',
            'activity_min_hours',
            'activity_max_hours',
            'is_deleted',
            'is_active'
        ]