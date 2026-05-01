from rest_framework import serializers
from department.models import Department       # Absolute import from department app
from college.models import College            # Needed if you reference College in serializer
from university.models import University      # Needed if you reference University in serializer

class DepartmentSerializer(serializers.ModelSerializer):
    college_name = serializers.CharField(source='id_college.college_name', read_only=True)

    class Meta:
        model = Department
        fields = [
            'id_department',
            'department_name',
            'is_active',
            'is_deleted',
            'whichapp',
            'college_name',   # ✅ Add this
            'id_college',
            'created_at'
        ]