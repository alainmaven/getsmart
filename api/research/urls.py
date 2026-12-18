from rest_framework.routers import DefaultRouter

from .views import ResearchRunViewSet

router = DefaultRouter()
router.register("research-runs", ResearchRunViewSet, basename="research-run")

urlpatterns = router.urls
