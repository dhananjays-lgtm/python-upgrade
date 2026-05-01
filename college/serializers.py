from rest_framework import serializers
from college.models import College, CollegeCertificate

class CollegeSerializer(serializers.ModelSerializer):
    university_name = serializers.SerializerMethodField()

    class Meta:
        model = College
        fields = ['id', 'college_name',  'university_id', 'university_name', 'is_active', 'is_deleted', 'created_at']

    def get_university_name(self, obj):
        return obj.university_id.name if obj.university_id else ""
    
class CollegeCertificateSerializer(serializers.ModelSerializer):
    class Meta:
        model = CollegeCertificate
        fields = '__all__'
