"""
Event Info Views - Public webview for displaying event details
URL: /api/events/event-info/?riderID=xxx&eventID=xxx&departmentID=xxx
"""
from django.shortcuts import render
from django.db import connection
from .models import EventLocation


def fetch_single_row(query, params=()):
    """Helper to fetch a single row as dict"""
    with connection.cursor() as cursor:
        cursor.execute(query, params)
        row = cursor.fetchone()
        if row:
            desc = [col[0] for col in cursor.description]
            return dict(zip(desc, row))
        return None


def event_info(request):
    """
    Display event information page.
    
    URL params:
    - eventID: The challengeID from challenges150 table
    - riderID: The logged-in user's rider ID (optional, for future use)
    - departmentID: The department ID (optional, for future use)
    """
    event_id = request.GET.get('eventID', '')
    rider_id = request.GET.get('riderID', '')
    department_id = request.GET.get('departmentID', '')
    
    context = {
        'event': None,
        'location': None,
        'error': None,
        'rider_id': rider_id,
        'department_id': department_id,
    }
    
    # Validate eventID
    if not event_id:
        context['error'] = 'Event ID is required. Please access this page from the app.'
        return render(request, 'event_info.html', context)
    
    # Fetch event data from challenges150
    event_query = """
        SELECT 
            challengeID,
            rideName,
            rideLogo,
            rideBanner,
            about,
            startedDate,
            endDate,
            event_category,
            eventType,
            status,
            finished
        FROM challenges150 
        WHERE challengeID = %s 
        LIMIT 1
    """
    event = fetch_single_row(event_query, (event_id,))
    
    if not event:
        context['error'] = 'Event not found. The event may have been removed or the link is invalid.'
        return render(request, 'event_info.html', context)
    
    context['event'] = event
    
    # Fetch location data from apts_event_locations
    try:
        location = EventLocation.objects.filter(eventID=event_id).first()
        if location:
            map_url = location.locationMap.strip() if location.locationMap else None
            if map_url and not map_url.startswith(('http://', 'https://')):
                map_url = 'https://' + map_url

            context['location'] = {
                'eventLocation': location.eventLocation,
                'address': location.address,
                'locationMap': map_url,
                'contactDetail': location.contactDetail,
                'facultyEmail': location.facultyEmail,
                'POC': location.POC,
                'collegeName': location.collegeName,
            }
    except Exception as e:
        # Location is optional, continue without it
        pass
    
    return render(request, 'event_info.html', context)
