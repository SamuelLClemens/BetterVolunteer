"""Navigation items shared by the top bar and the phone bottom bar (each feature adds its entry here)."""

from dataclasses import dataclass

from django.utils.translation import gettext_lazy as _


@dataclass(frozen=True)
class NavItem:
    label: str
    url_name: str
    anchor: str = ""
    icon: str = "info"


NAV = (
    NavItem(_("Home"), "pages:home", "", "home"),
    NavItem(_("How it works"), "pages:home", "#how", "info"),
    NavItem(_("Join"), "pages:home", "#join", "heart"),
)
