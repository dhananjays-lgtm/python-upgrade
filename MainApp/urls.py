from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView

urlpatterns = [
    path('admin/', admin.site.urls),

    # ── OpenAPI schema + Swagger UI + ReDoc ──────────────────────────
    path('api/schema/',         SpectacularAPIView.as_view(),        name='schema'),
    path('api/docs/',           SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/',          SpectacularRedocView.as_view(url_name='schema'),   name='redoc'),

    # ── App URLs ──────────────────────────────────────────────────────
    path('api/dashboard/',    include('dashboard.urls')),
    path('api/accounts/',     include('accounts.urls')),
    path('api/college/',      include('college.urls')),
    path('api/department/',   include('department.urls')),
    path('api/setting/',      include('setting.urls')),
    path('api/student/',      include('student.urls')),
    path('api/events/',       include('event.urls')),
    path('api/staff/',        include('staff.urls')),
    path('api/university/',   include('university.urls')),
    path('api/configure/',    include('configure.urls')),
    path('api/appsettings/',  include('appsettings.urls')),
    path('api/league/',       include('league.urls')),
    path('api/tambola/',      include('tambola.urls')),
    path('api/cricket/',      include('cricket.urls')),
    path('api/quiz/',         include('quiz.urls')),
    path('api/activity/',     include('activity.urls')),
    path('api/imagefeeds/',   include('imagefeeds.urls')),
    path('api/stairclimbing/',include('stairclimbing.urls')),
    path('api/videofeed/',    include('videofeed.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
else:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)