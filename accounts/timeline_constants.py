"""
timeline_constants.py
All static maps, lists and constants used across the timeline modules.
Mirrors the PHP arrays defined in timelineActivitiesV20.php.
"""

PAGE_LIMIT = 10

ICON_PATH  = "https://cykul.in/app/lifeCykul/images/icon/"
IMAGE_PATH = "http://cykul.in/app/lifeCykul/images/activityImages/"
AWS_PATH   = "https://cykul.in/app/lifeCykul/images/activityImages/"

# Activity icon map  (PHP: $iconActivityArray)
ICON_ACTIVITY_MAP = {
    "Walking":        ICON_PATH + "activity_walk_icon.png",
    "Cycling":        ICON_PATH + "activity_cycle_icon.png",
    "Running":        ICON_PATH + "activity_run_icon.png",
    "Plank":          ICON_PATH + "activity_plank_icon.png",
    "Stair Climbing": ICON_PATH + "activity_stairclimbing_icon.png",
    "Ashta Chamma":   "http://cykul.in/app/lifeCykul/images/hyseaSports/SM_AshtachammaV2.png",
    "Rubik's Cube":   "http://cykul.in/app/lifeCykul/images/logos/rubiks-cube_icon.png",
    "Surya Namaskar": "http://cykul.in/app/lifeCykul/images/logos/sun_icon.png",
    "Push-Ups":       "http://cykul.in/app/lifeCykul/images/logos/pushups_icon.png",
    "Flat Foot Squat":"http://cykul.in/app/lifeCykul/images/logos/pushups_icon.png",
    "Yoga":           "http://cykul.in/app/lifeCykul/images/logos/yoga(100x100).png",
    "Workout":        "http://cykul.in/app/lifeCykul/images/logos/workout(100x100).png",
    "Skipping":       "http://cykul.in/app/lifeCykul/images/logos/skipping(100x100).png",
    "Indoor Sports":  "http://cykul.in/app/lifeCykul/images/logos/indoor-games(100x100).png",
    "Cardio":         "http://cykul.in/app/lifeCykul/images/logos/cardio(100x100).png",
    "Quiz":           "http://cykul.in/app/lifeCykul/images/logos/Quiz-Icon-white(100x100).png",
}

# Multi-image / card background map  (PHP: $actMultiImageArray)
MULTI_IMAGE_MAP = {
    "Rubik's Cube":           "http://cykul.in/app/lifeCykul/images/logos/rubicks_activity.png",
    "Surya Namaskar":         "http://cykul.in/app/lifeCykul/images/logos/13-Surya-Namaskar-Card(784x500).jpg",
    "Push-Ups":               "http://cykul.in/app/lifeCykul/images/logos/14-Push-Ups-Card(784x500).jpg",
    "Flat Foot Squat":        "http://cykul.in/app/lifeCykul/images/logos/12-Flat-Foot-Squat-Card(784x500).jpg",
    "Elbow Plank":            "http://cykul.in/app/lifeCykul/images/logos/01-Elbow-Plank-Card(784x500)-b.jpg",
    "Basic Plank":            "http://cykul.in/app/lifeCykul/images/logos/02-Basic-Plank-Card(784x500).jpg",
    "Elevated Side Plank":    "http://cykul.in/app/lifeCykul/images/logos/03-Elevated-Side-Plank-Card(784x500).jpg",
    "Plank Leg Raise":        "http://cykul.in/app/lifeCykul/images/logos/04-Plank-Leg-Raise-Card(784x500).jpg",
    "Plank Arm Reach":        "http://cykul.in/app/lifeCykul/images/logos/05-Plank-Arm-Reach-Card(784x500).jpg",
    "Side Plank":             "http://cykul.in/app/lifeCykul/images/logos/06-Side-Plank-Card(784x500).jpg",
    "Side Plank Knee Tuck(1)":"http://cykul.in/app/lifeCykul/images/logos/07-Side-Plank-Knee-Tuck[1]-Card(784x500).jpg",
    "Side Plank Leg Lift":    "http://cykul.in/app/lifeCykul/images/logos/08-Side-Plank-Leg-Lift[1]-Card(784x500).jpg",
    "Side Plank Knee Tuck(2)":"http://cykul.in/app/lifeCykul/images/logos/09-Side-Plank-Knee-Tuck[2]-Card(784x500).jpg",
    "Reverse Plank":          "http://cykul.in/app/lifeCykul/images/logos/10-Reverse-Plank-Card(784x500).jpg",
    "Plank":                  "http://cykul.in/app/lifeCykul/images/activityImages/plank_image.png",
    "Yoga":                   "http://cykul.in/app/lifeCykul/images/logos/14-yoga(512x240px).jpg",
    "Workout":                "http://cykul.in/app/lifeCykul/images/logos/15-workouts(512x240px).jpg",
    "Skipping":               "http://cykul.in/app/lifeCykul/images/logos/16-skipping(512x240px).jpg",
    "Indoor Sports":          "http://cykul.in/app/lifeCykul/images/logos/17-indoor-games(512x240px).jpg",
    "Cardio":                 "http://cykul.in/app/lifeCykul/images/logos/18-cardio(512x240px).jpg",
    "Steps":                  "http://cykul.in/app/lifeCykul/images/logos/Step-On-Card-ii(784x500).jpg",
}

# Ashta Chamma background images  (PHP: $ashtaBgImage)
ASHTA_BG_IMAGES = [
    "http://cykul.in/app/lifeCykul/images/triggers/LCCB2.jpg",
    "http://cykul.in/app/lifeCykul/images/triggers/LCCB4.jpg",
    "http://cykul.in/app/lifeCykul/images/triggers/LCCB5.jpg",
    "http://cykul.in/app/lifeCykul/images/triggers/LCCB6.jpg",
]

# Stair climbing fallback card
STAIR_FALLBACK_IMAGE = IMAGE_PATH + "App-Card4.jpg"

# Ashta Chamma card images
ASHTA_IMAGES = [
    "Ashta-Chamma-App-Card1.jpg", "Ashta-Chamma-App-Card2.jpg",
    "Ashta-Chamma-App-Card3.jpg", "Ashta-Chamma-App-Card4.jpg",
    "Ashta-Chamma-App-Card5.jpg",
]
ASHTA_IMAGES_CHAUKA = [
    "Chauka-Bara_App-Card-1.jpg", "Chauka-Bara-App-Card-2.jpg",
    "Chauka-Bara-App-Card-3.jpg", "Chauka-Bara-App-Card-4.jpg",
    "Chauka-Bara-App-Card-5.jpg",
]

# Histogram card images per activity
HISTOGRAM_IMAGES = {
    "Walking": "https://cykul.in/app/lifeCykul/images/icon/Deloitte-walk-histogram(784x500).jpg",
    "Running": "https://cykul.in/app/lifeCykul/images/icon/Deloitte-run-histogram(784x500).jpg",
    "Cycling": "https://cykul.in/app/lifeCykul/images/icon/cycle-histogram(784x500).jpg",
}

# Plank sub-modes (used for aggregate card time summation)
PLANK_MODES = [
    "Plank", "Elbow Plank", "Basic Plank", "Elevated Side Plank",
    "Plank Leg Raise", "Plank Arm Reach", "Side Plank",
    "Side Plank Knee Tuck(1)", "Side Plank Leg Lift",
    "Side Plank Knee Tuck(2)", "Reverse Plank",
]

# All modes that get grouped into aggregate workout cards
AGGREGATE_MODES = ["Flat Foot Squat", "Push-Ups"] + PLANK_MODES

# Modes excluded from the main activity feed
EXCLUDED_MODES = [
    "advertisement", "event", "news", "welcome", "masterLeague",
    "league", "voucher", "Starlist", "amount", "Dailysummarycard",
    "certificate", "promotion", "record", "follow",
    "Starsofmonth", "announceCardSlider", "wridl",
]

# Domains that disable sharing
SHARE_RESTRICTED_DOMAINS = {"deloitte.com", "legato.com", "legatohealth.com", "elevancehealth.com"}

# Aggregate workout summary card image
AGGREGATE_SUMMARY_IMAGE = "https://cykul.in/app/lifeCykul/images/logos/Your-Daily-Workout-Summary(512x512).png"

# Word-game aggregate card image
WORD_GAME_AGGREGATE_IMAGE = "https://cykul.in/app/lifeCykul/images/logos/Power-Communicators-League-Octagon(512x512).png"

# Special card images for word games
HANGMAN_IMAGE    = "https://cykul.in/app/lifeCykul/images/activityImages/Hangman-Result-Card-ix(784x500).jpg"
BULLS_BEARS_IMAGE = "https://cykul.in/app/lifeCykul/images/activityImages/Bulls-and-Bears-Post-Activity-Timeline-Card-V1b(784x500).jpg"
WRIDL_IMAGE      = "https://cykul.in/app/lifeCykul/images/activityImages/wridl_dummy.jpg"

# Modes that are special cards (not pushed to resultStatus directly)
SPECIAL_CARD_MODES = {"greeting", "sendaCard", "quizResult", "wordGames", "wridlResult"}

# Do-not-show event IDs in following feed
DO_NOT_SHOW_EVENTS = (
    "ANNAPOORNAONERUPEE", "LEGATOMELANGE2022",
    "CARELONMYLERNINGS", "STARTUPNAME1", "STARTUPNAME2",
)
