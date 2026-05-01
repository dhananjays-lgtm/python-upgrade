from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Sum, Count, Q, F, Value
from django.db.models.functions import Coalesce
from datetime import datetime, timedelta
import json

# Import models from their original apps (no duplicates!)
from event.models import CheckinCheckoutTimestamp
from accounts.models import Challenges150, StudentProfile, Leagueconfiguration
from college.models import College
from accounts.utils.audit_logs import create_audit_log

@csrf_exempt
@require_http_methods(["GET"])
def my_volunteer_journey(request):
    """
    Display volunteer's journey with check-in/check-out records
    URL: /mvj/journey/?riderID=<rider_id>
    """
    rider_id = request.GET.get('riderID')
    
    if not rider_id:
        return render(request, 'error.html', {
            'error_message': 'Rider ID is required',
            'suggestion': 'Please provide a valid Rider ID in the URL'
        }, status=400)
    
    # Get all check-in/check-out records for the rider
    records = CheckinCheckoutTimestamp.objects.filter(
        riderID=rider_id,
        status=1
    ).order_by('-checkinTime')
    
    # Manually join with Challenges150 to get rideName
    records_with_names = []
    for record in records:
        try:
            # Note: accounts.Challenges150 uses lowercase field names
            challenge = Challenges150.objects.filter(challengeid=record.eventID).first()
            activity_name = challenge.ridename if challenge else record.activityName
        except:
            activity_name = record.activityName
        
        record.resolved_activity_name = activity_name or 'Unknown Activity'
        records_with_names.append(record)
    
    if not records.exists():
        return render(request, 'journey.html', {
            'rider_id': rider_id,
            'journey_data': [],
            'summary': {
                'total_events': 0,
                'total_duration': '0:00:00',
                'total_hours': 0,
                'unique_activities': 0,
                'unique_seva_kendras': 0
            }
        })
    
    # Group records by event and calculate total hours per event
    journey_data = []
    event_map = {}
    
    for record in records_with_names:
        event_key = record.eventID
        
        if event_key not in event_map:
            event_map[event_key] = {
                'eventID': record.eventID,
                'eventName': record.resolved_activity_name,
                'totalHours': 0,
                'records': []
            }
        
        # Calculate duration in seconds for this record
        record_seconds = 0
        if record.duration:
            parts = str(record.duration).split(':')
            hours = int(parts[0]) if len(parts) > 0 else 0
            minutes = int(parts[1]) if len(parts) > 1 else 0
            seconds = int(parts[2]) if len(parts) > 2 else 0
            record_seconds = hours * 3600 + minutes * 60 + seconds
        
        event_map[event_key]['records'].append({
            'activityID': record.activityID,
            'checkinTime': record.checkinTime.strftime('%d-%m-%Y %H:%M:%S') if record.checkinTime else 'N/A',
            'checkoutTime': record.checkoutTime.strftime('%d-%m-%Y %H:%M:%S') if record.checkoutTime else 'Not checked out',
            'duration': str(record.duration) if record.duration else 'N/A',
            'sevaKendra': record.sevaKendra or 'Unknown Location',
            'departmentID': record.departmentID,
            'remarks': record.remarks
        })
    
    # Calculate total hours for each event
    for event_key, event_data in event_map.items():
        total_seconds = 0
        for record in event_data['records']:
            if record['duration'] != 'N/A':
                parts = record['duration'].split(':')
                hours = int(parts[0]) if len(parts) > 0 else 0
                minutes = int(parts[1]) if len(parts) > 1 else 0
                seconds = int(parts[2]) if len(parts) > 2 else 0
                total_seconds += hours * 3600 + minutes * 60 + seconds
        
        total_hours = total_seconds / 3600
        event_data['totalHours'] = round(total_hours, 2)
    
    journey_data = list(event_map.values())
    
    # Calculate summary statistics
    total_records = len(records_with_names)
    
    unique_activities_set = set()
    for record in records_with_names:
        unique_activities_set.add(record.resolved_activity_name)
    unique_activities = len(unique_activities_set)
    
    unique_seva_kendras = records.values('sevaKendra').distinct().count()
    
    # Calculate total duration
    total_seconds = 0
    for record in records_with_names:
        if record.duration:
            parts = str(record.duration).split(':')
            hours = int(parts[0]) if len(parts) > 0 else 0
            minutes = int(parts[1]) if len(parts) > 1 else 0
            seconds = int(parts[2]) if len(parts) > 2 else 0
            total_seconds += hours * 3600 + minutes * 60 + seconds
    
    total_hours = total_seconds / 3600
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    total_duration = f"{hours}:{minutes:02d}:{seconds:02d}"
    

    total_hours_int = total_seconds // 3600
    total_minutes = (total_seconds % 3600) // 60
    total_secs = total_seconds % 60

    total_duration = f"{total_hours_int}:{total_minutes:02d}:{total_secs:02d}"
    summary = {
        'total_events': total_records,
        'total_duration': total_duration,
         'total_hours': total_hours_int,  # optional
        'unique_activities': unique_activities,
        'unique_seva_kendras': unique_seva_kendras
    }
    
    return render(request, 'journey.html', {
        'rider_id': rider_id,
        'journey_data': journey_data,
        'summary': summary
    })


@csrf_exempt
@require_http_methods(["GET"])
def volunteer_journey_api(request):
    """
    API endpoint to fetch volunteer journey data as JSON
    URL: /mvj/api/journey/?riderID=<rider_id>
    """
    rider_id = request.GET.get('riderID')
    
    if not rider_id:
        return JsonResponse({
            'status': 'error',
            'message': 'Rider ID is required'
        }, status=400)
    
    records = CheckinCheckoutTimestamp.objects.filter(
        riderID=rider_id,
        status=1
    ).order_by('-checkinTime')
    
    # Manually join with Challenges150 to get rideName
    records_with_names = []
    for record in records:
        try:
            challenge = Challenges150.objects.filter(challengeid=record.eventID).first()
            activity_name = challenge.ridename if challenge else record.activityName
        except:
            activity_name = record.activityName
        
        record.resolved_activity_name = activity_name or 'Unknown Activity'
        records_with_names.append(record)
    
    if not records_with_names:
        return JsonResponse({
            'status': 'success',
            'data': [],
            'summary': {
                'total_events': 0,
                'total_duration': '0:00:00',
                'total_hours': 0,
                'unique_activities': 0,
                'unique_seva_kendras': 0
            }
        })
    
    # Build response data
    journey_records = []
    for record in records_with_names:
        journey_records.append({
            'activityID': record.activityID,
            'eventID': record.eventID,
            'activityName': record.resolved_activity_name,
            'checkinTime': record.checkinTime.isoformat() if record.checkinTime else None,
            'checkoutTime': record.checkoutTime.isoformat() if record.checkoutTime else None,
            'duration': str(record.duration) if record.duration else None,
            'sevaKendra': record.sevaKendra,
            'departmentID': record.departmentID,
            'remarks': record.remarks
        })
    
    # Calculate summary
    total_seconds = 0
    for record in records_with_names:
        if record.duration:
            parts = str(record.duration).split(':')
            hours = int(parts[0]) if len(parts) > 0 else 0
            minutes = int(parts[1]) if len(parts) > 1 else 0
            seconds = int(parts[2]) if len(parts) > 2 else 0
            total_seconds += hours * 3600 + minutes * 60 + seconds
    
    total_hours = total_seconds / 3600
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    total_duration = f"{hours}:{minutes:02d}:{seconds:02d}"
    
    unique_activities_set = set()
    for record in records_with_names:
        unique_activities_set.add(record.resolved_activity_name)
    
    summary = {
        'total_events': len(records_with_names),
        'total_duration': total_duration,
        'total_hours': round(total_hours, 2),
        'unique_activities': len(unique_activities_set),
        'unique_seva_kendras': records.values('sevaKendra').distinct().count()
    }
    
    return JsonResponse({
        'status': 'success',
        'data': journey_records,
        'summary': summary
    })



@csrf_exempt
@require_http_methods(["GET"])
def college_events(request):
    """
    Display events for a student's college based on rider_id
    URL: /mvj/college-events/?riderID=<rider_id>
    """
    rider_id = request.GET.get('riderID')
    
    if not rider_id:
        return render(request, 'error.html', {
            'error_message': 'Rider ID is required',
            'suggestion': 'Please provide a valid Rider ID in the URL'
        }, status=400)
    
    try:
        # Get student record - StudentProfile has rider_id as FK
        student = StudentProfile.objects.filter(rider_id__id=int(rider_id)).first()
        
        if not student:
            return render(request, 'error.html', {
                'error_message': 'Student not found',
                'suggestion': f'No student record found for Rider ID: {rider_id}'
            }, status=404)
        
        # Get college details using id_college FK
        college = student.id_college
        
        if not college:
            return render(request, 'error.html', {
                'error_message': 'College not found',
                'suggestion': 'College information is not available'
            }, status=404)
        
        # Get the master league ID for this college
        master_league_id = college.challenge_id
        
        if not master_league_id:
            return render(request, 'college_events.html', {
                'rider_id': rider_id,
                'student': student,
                'college': college,
                'master_event': None,
                'child_events': [],
                'message': 'No events configured for this college'
            })
        
        # Get the master league event (college)
        # Note: Challenges150 uses lowercase field names
        master_event = Challenges150.objects.filter(
            challengeid=master_league_id,
            status=1
        ).first()
        
        if not master_event:
            return render(request, 'college_events.html', {
                'rider_id': rider_id,
                'student': student,
                'college': college,
                'master_event': None,
                'child_events': [],
                'message': 'Master event not found'
            })
        
        # Get "My Events" (the intermediate parent)
        my_events_id = master_league_id + "MYEVENTS"
        my_events = Challenges150.objects.filter(
            challengeid=my_events_id,
            status=1
        ).first()
        
        # Get all child events
        if my_events:
            child_events = Challenges150.objects.filter(
                masterleague=my_events_id,
                status=1,
                finished=0
            ).order_by('tileorder', '-date')
        else:
            child_events = Challenges150.objects.filter(
                masterleague=master_league_id,
                status=1,
                finished=0
            ).exclude(
                challengeid__endswith='MYEVENTS'
            ).exclude(
                challengeid__endswith='EVENTS'
            ).exclude(
                challengeid__endswith='INSTS'
            ).exclude(
                challengeid__endswith='MVJ'
            ).order_by('tileorder', '-date')
        
        # Bulk fetch league configurations to avoid N+1 queries
        event_ids = [event.challengeid for event in child_events]
        league_configs = Leagueconfiguration.objects.filter(
            leagueid__in=event_ids
        )
        league_config_map = {lc.leagueid: lc for lc in league_configs}
        
        # Organize events by event_category
        events_by_category = {}
        all_categories = set()
        
        for event in child_events:
            # Attach league config from pre-fetched map
            event.league_config = league_config_map.get(event.challengeid)
            
            # Use event_category field (already lowercase in model)
            category = event.event_category or 'Other'
            all_categories.add(category)
            
            if category not in events_by_category:
                events_by_category[category] = []
            events_by_category[category].append(event)
        
        # Sort categories alphabetically
        all_categories = sorted(list(all_categories))
        
        return render(request, 'college_events.html', {
            'rider_id': rider_id,
            'student': student,
            'college': college,
            'master_event': master_event,
            'child_events': child_events,
            'events_by_category': events_by_category,
            'all_categories': all_categories,
            'total_events': child_events.count()
        })
        
    except Exception as e:
        return render(request, 'error.html', {
            'error_message': 'An error occurred',
            'suggestion': str(e)
        }, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def instructions(request):
    """
    Display instructions page
    URL: /mvj/instructions/?riderID=<rider_id>
    """
    rider_id = request.GET.get('riderID')
    
    return render(request, 'instructions.html', {
        'rider_id': rider_id
    })


@csrf_exempt
@require_http_methods(["GET"])
def college_events_api(request):
    """
    API endpoint to fetch college events as JSON with tab filtering and pagination.
    Uses EventLocation startDate/endDate for accurate status (same logic as EventDataTableAPIView).
    Params: riderID, page, tab (current|upcoming|closed|all), search, category, page_size
    """
    from django.utils import timezone as tz
    from event.models import EventLocation

    rider_id  = request.GET.get('riderID')
    page      = int(request.GET.get('page', 1))
    page_size = int(request.GET.get('page_size', 5))
    tab       = request.GET.get('tab', 'all')   # current | upcoming | closed | all
    search    = request.GET.get('search', '').strip().lower()
    category  = request.GET.get('category', '').strip()

    if not rider_id:
        return JsonResponse({'status': 'error', 'message': 'Rider ID is required'}, status=400)

    try:
        student = StudentProfile.objects.filter(rider_id__id=int(rider_id)).first()
        if not student:
            return JsonResponse({'status': 'error', 'message': f'No student found for Rider ID: {rider_id}'}, status=404)

        college = student.id_college
        if not college:
            return JsonResponse({'status': 'error', 'message': 'College not found'}, status=404)

        master_league_id = college.challenge_id
        if not master_league_id:
            return JsonResponse({'status': 'success', 'data': {
                'events': [], 'total_events': 0,
                'counts': {'current': 0, 'upcoming': 0, 'closed': 0}
            }})

        master_event = Challenges150.objects.filter(challengeid=master_league_id, status=1).first()

        my_events_id = master_league_id + "MYEVENTS"
        my_events = Challenges150.objects.filter(challengeid=my_events_id, status=1).first()

        if my_events:
            child_events = Challenges150.objects.filter(
                masterleague=my_events_id, status=1
            ).order_by('tileorder', '-date')
        else:
            child_events = Challenges150.objects.filter(
                masterleague=master_league_id, status=1
            ).exclude(challengeid__endswith='MYEVENTS').exclude(challengeid__endswith='EVENTS'
            ).exclude(challengeid__endswith='INSTS').exclude(challengeid__endswith='MVJ'
            ).order_by('tileorder', '-date')

        event_ids = [e.challengeid for e in child_events]

        # Bulk fetch league configs
        lc_map = {lc.leagueid: lc for lc in Leagueconfiguration.objects.filter(leagueid__in=event_ids)}

        # Bulk fetch EventLocation (first active location per event) — same as reference API
        locations = EventLocation.objects.filter(eventID__in=event_ids, status=1)
        location_map = {}
        for loc in locations:
            if loc.eventID not in location_map:
                location_map[loc.eventID] = loc

        now = tz.now()

        def get_status(event, loc):
            """Derive tab status from EventLocation dates (mirrors EventDataTableAPIView logic)."""
            if event.finished:
                return 'closed'
            if loc:
                start = loc.startDate
                end   = loc.endDate
                if start and end:
                    if now < start:
                        return 'upcoming'
                    if start <= now <= end:
                        return 'current'
                    if now > end:
                        return 'closed'
            # fallback: no location dates
            return 'current' if event.status == 1 else 'closed'

        # Build full list with status
        all_data = []
        for e in child_events:
            lc  = lc_map.get(e.challengeid)
            loc = location_map.get(e.challengeid)
            tab_status = get_status(e, loc)
            all_data.append({
                'id':             e.id,
                'challengeID':    e.challengeid,
                'rideName':       e.ridename,
                'rideLogo':       e.ridelogo,
                'rideBanner':     e.ridebanner,
                'about':          e.about,
                'startedDate':    loc.startDate.isoformat() if loc and loc.startDate else None,
                'endDate':        loc.endDate.isoformat()   if loc and loc.endDate   else None,
                'status':         e.status,
                'finished':       e.finished,
                'event_category': e.event_category,
                'tab_status':     tab_status,
                'invitationCode': lc.invitationcode if lc and lc.invitationcode else None,
            })

        # Counts per tab (before search/category filter)
        counts = {t: sum(1 for x in all_data if x['tab_status'] == t) for t in ['current', 'upcoming', 'closed']}

        # Apply tab filter
        filtered = [x for x in all_data if x['tab_status'] == tab] if tab in ('current', 'upcoming', 'closed') else all_data

        # Apply search
        if search:
            filtered = [x for x in filtered if
                search in (x['rideName'] or '').lower() or
                search in (x['event_category'] or '').lower() or
                search in (x['about'] or '').lower()]

        # Apply category
        if category:
            filtered = [x for x in filtered if x['event_category'] == category]

        # Pagination
        total       = len(filtered)
        total_pages = max(1, -(-total // page_size))
        start       = (page - 1) * page_size
        page_data   = filtered[start:start + page_size]

        all_categories = sorted(set(x['event_category'] for x in all_data if x['event_category']))

        return JsonResponse({
            'status': 'success',
            'data': {
                'student':      {'usn': student.usn, 'rider_id': student.rider_id.id if student.rider_id else None},
                'college':      {'id': college.id, 'name': college.college_name},
                'master_event': {'challengeID': master_event.challengeid, 'rideName': master_event.ridename, 'rideLogo': master_event.ridelogo} if master_event else None,
                'events':        page_data,
                'total_events':  total,
                'total_pages':   total_pages,
                'current_page':  page,
                'page_size':     page_size,
                'counts':        counts,
                'all_categories': all_categories,
            }
        })

    except Exception as e:
        return JsonResponse({'status': 'error', 'message': str(e)}, status=500)
    
    if not rider_id:
        return JsonResponse({
            'status': 'error',
            'message': 'Rider ID is required'
        }, status=400)
    
    try:
        # Get student record - StudentProfile has rider_id as FK
        student = StudentProfile.objects.filter(rider_id__id=int(rider_id)).first()
        
        if not student:
            return JsonResponse({
                'status': 'error',
                'message': f'No student record found for Rider ID: {rider_id}'
            }, status=404)
        
        # Get college details using id_college FK
        college = student.id_college
        
        if not college:
            return JsonResponse({
                'status': 'error',
                'message': 'College information is not available'
            }, status=404)
        
        # Get the master league ID for this college
        master_league_id = college.challenge_id
        
        if not master_league_id:
            return JsonResponse({
                'status': 'success',
                'data': {
                    'college': {
                        'id': college.id,
                        'name': college.college_name,
                        'logo': college.logo
                    },
                    'master_event': None,
                    'events': []
                }
            })
        
        # Get the master league event (college)
        master_event = Challenges150.objects.filter(
            challengeid=master_league_id,
            status=1
        ).first()
        
        # Get "My Events" (the intermediate parent)
        my_events_id = master_league_id + "MYEVENTS"
        my_events = Challenges150.objects.filter(
            challengeid=my_events_id,
            status=1
        ).first()
        
        # Get all child events
        if my_events:
            child_events = Challenges150.objects.filter(
                masterleague=my_events_id,
                status=1,
                finished=0
            ).order_by('tileorder', '-date')
        else:
            child_events = Challenges150.objects.filter(
                masterleague=master_league_id,
                status=1,
                finished=0
            ).exclude(
                challengeid__endswith='MYEVENTS'
            ).exclude(
                challengeid__endswith='EVENTS'
            ).exclude(
                challengeid__endswith='INSTS'
            ).exclude(
                challengeid__endswith='MVJ'
            ).order_by('tileorder', '-date')
        
        # Build response - use lowercase field names from accounts.Challenges150
        events_data = []
        for event in child_events:
            league_config = Leagueconfiguration.objects.filter(
                leagueid=event.challengeid
            ).first()
            
            event_data = {
                'id': event.id,
                'challengeID': event.challengeid,  # API returns camelCase for frontend
                'rideName': event.ridename,
                'category': event.category,
                'categorytype': event.categorytype,
                'rideLogo': event.ridelogo,
                'rideBanner': event.ridebanner,
                'about': event.about,
                'startedDate': event.starteddate,
                'endDate': event.enddate,
                'status': event.status,
                'finished': event.finished,
                'event_category': event.event_category
            }
            
            if league_config and league_config.invitationcode:
                event_data['invitationCode'] = league_config.invitationcode

            events_data.append(event_data)
        
        return JsonResponse({
            'status': 'success',
            'data': {
                'student': {
                    'usn': student.usn,
                    'rider_id': student.rider_id.id if student.rider_id else None
                },
                'college': {
                    'id': college.id,
                    'name': college.college_name,
                    'logo': college.logo,
                    'banner': college.banner_image
                },
                'master_event': {
                    'challengeID': master_event.challengeid,
                    'rideName': master_event.ridename,
                    'rideLogo': master_event.ridelogo,
                    'rideBanner': master_event.ridebanner
                } if master_event else None,
                'events': events_data,
                'total_events': len(events_data)
            }
        })
        
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': str(e)
        }, status=500)


def students_faq_page(request):
    return render(request, 'faq-page.html')







@csrf_exempt
@require_http_methods(["GET"])
def college_events_details(request):
    """
    Display events for a student's college based on rider_id
    URL: /mvj/college-events/?riderID=<rider_id>
    """
    rider_id = request.GET.get('riderID')
    
    if not rider_id:
        return render(request, 'error.html', {
            'error_message': 'Rider ID is required',
            'suggestion': 'Please provide a valid Rider ID in the URL'
        }, status=400)
    
    try:
        # Get student record - StudentProfile has rider_id as FK
        student = StudentProfile.objects.filter(rider_id__id=int(rider_id)).first()
        
        if not student:
            return render(request, 'error.html', {
                'error_message': 'Student not found',
                'suggestion': f'No student record found for Rider ID: {rider_id}'
            }, status=404)
        
        # Get college details using id_college FK
        college = student.id_college
        
        if not college:
            return render(request, 'error.html', {
                'error_message': 'College not found',
                'suggestion': 'College information is not available'
            }, status=404)
        
        # Get the master league ID for this college
        master_league_id = college.challenge_id
        
        if not master_league_id:
            return render(request, 'college_events.html', {
                'rider_id': rider_id,
                'student': student,
                'college': college,
                'master_event': None,
                'child_events': [],
                'message': 'No events configured for this college'
            })
        
        # Get the master league event (college)
        # Note: Challenges150 uses lowercase field names
        master_event = Challenges150.objects.filter(
            challengeid=master_league_id,
            status=1
        ).first()
        
        if not master_event:
            return render(request, 'college_events.html', {
                'rider_id': rider_id,
                'student': student,
                'college': college,
                'master_event': None,
                'child_events': [],
                'message': 'Master event not found'
            })
        
        # Get "My Events" (the intermediate parent)
        my_events_id = master_league_id + "MYEVENTS"
        my_events = Challenges150.objects.filter(
            challengeid=my_events_id,
            status=1
        ).first()
        
        # Get all child events
        if my_events:
            child_events = Challenges150.objects.filter(
                masterleague=my_events_id,
                status=1,
                finished=0
            ).order_by('tileorder', '-date')
        else:
            child_events = Challenges150.objects.filter(
                masterleague=master_league_id,
                status=1,
                finished=0
            ).exclude(
                challengeid__endswith='MYEVENTS'
            ).exclude(
                challengeid__endswith='EVENTS'
            ).exclude(
                challengeid__endswith='INSTS'
            ).exclude(
                challengeid__endswith='MVJ'
            ).order_by('tileorder', '-date')
        
        # Bulk fetch league configurations to avoid N+1 queries
        event_ids = [event.challengeid for event in child_events]
        league_configs = Leagueconfiguration.objects.filter(
            leagueid__in=event_ids
        )
        league_config_map = {lc.leagueid: lc for lc in league_configs}
        
        # Organize events by event_category
        events_by_category = {}
        all_categories = set()
        
        for event in child_events:
            # Attach league config from pre-fetched map
            event.league_config = league_config_map.get(event.challengeid)
            
            # Use event_category field (already lowercase in model)
            category = event.event_category or 'Other'
            all_categories.add(category)
            
            if category not in events_by_category:
                events_by_category[category] = []
            events_by_category[category].append(event)
        
        # Sort categories alphabetically
        all_categories = sorted(list(all_categories))
        
        return render(request, 'college_events_details.html', {
            'rider_id': rider_id,
            'student': student,
            'college': college,
            'master_event': master_event,
            'child_events': child_events,
            'events_by_category': events_by_category,
            'all_categories': all_categories,
            'total_events': child_events.count()
        })
        
    except Exception as e:
        return render(request, 'error.html', {
            'error_message': 'An error occurred',
            'suggestion': str(e)
        }, status=500)
