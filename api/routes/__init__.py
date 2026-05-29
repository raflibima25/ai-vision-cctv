from .watchlist import router as watchlist_router
from .events import router as events_router
from .test import router as test_router

__all__ = ["watchlist_router", "events_router", "test_router"]
